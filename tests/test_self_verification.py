"""Parser soundness regression tests and anti-vacuity mutation tests for Vanguard."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.config import load_config
from vanguard.coverage_check import run_coverage_check
from vanguard.hooks import install_pre_commit_hook, load_hook_module
from vanguard.proofs import run_bmc_proofs, verify_executed_proofs
from vanguard.sanitisers_check import run_sanitisers_check
from vanguard.sysml import (
    check_docs_and_wired_defs,
    extract_block,
    has_direct_doc,
    strip_sysml_comments,
)
from vanguard.toolchain import verify_toolchain_lock
from vanguard.traceability import (
    audit_requirements_and_traceability,
    audit_zero_orphan_code,
)


class ParserSoundnessTests(unittest.TestCase):
    def test_extract_block_ignores_comments_and_strings(self) -> None:
        text = 'part def Demo { /* } */ // }\n  attribute a : String = "}";\n  attribute b : String = \'{\';\n}'
        open_idx = text.index("{")
        body = extract_block(text, open_idx)
        self.assertIn('attribute a : String = "}";', body)
        self.assertIn("attribute b : String = '{';", body)
        self.assertEqual(extract_block(text, 0), "")
        self.assertEqual(extract_block(text, -1), "")

    def test_has_direct_doc_ignores_doc_in_string_literals(self) -> None:
        fake = ' attribute s : String = "doc /* fake */"; '
        self.assertFalse(has_direct_doc(fake))
        with_brace_in_str = ' attribute s : String = "{"; doc /* real doc */ '
        self.assertTrue(has_direct_doc(with_brace_in_str))

    def test_strip_sysml_comments_preserves_urls_in_strings(self) -> None:
        src = '/* block */\nuri = "https://example.com/spec"; // trailing\n'
        cleaned = strip_sysml_comments(src)
        self.assertIn('"https://example.com/spec"', cleaned)
        self.assertNotIn("block", cleaned)
        self.assertNotIn("trailing", cleaned)

    def test_check_docs_and_wired_defs_ignores_commented_declarations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            model = root / "m.sysml"
            model.write_text(
                "package Real {\n"
                "  doc /* Real package. */\n"
                "  // part def CommentedOut {}\n"
                "  /* package Ghost {} */\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(check_docs_and_wired_defs(root, [model]), [])

    def test_traceability_ignores_commented_normative_ref_and_handles_braces_in_strings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text("", encoding="utf-8")
            (root / "mod.py").write_text("# mod\n", encoding="utf-8")
            model = root / "req.sysml"
            model.write_text(
                "package Demo {\n"
                "  doc /* Demo. */\n"
                "  requirement def <'REQ-1'> R1 {\n"
                "    doc /* R1. */\n"
                '    // @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.1"; normType = "shall"; }\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            cfg = load_config(root)
            with self.assertRaises(RuntimeError):
                audit_requirements_and_traceability(cfg, [model])

            model.write_text(
                "package Demo {\n"
                "  doc /* Demo. */\n"
                "  requirement def <'REQ-1'> R1 {\n"
                "    doc /* R1. */\n"
                '    @NormativeRef { \'standard\' = "ISO}"; volume = "1"; clause = "1.1"; normType = "shall"; uri = "https://example.com/{id}"; }\n'
                "  }\n"
                "  verification def V1 {\n"
                "    doc /* V1. */\n"
                '    @VerificationTrace { requirementId = "REQ-1"; subsystem = "Core"; status = "audited_tcb"; targetPhase = "Phase 1"; component = "mod.py"; smtProof = ""; bmcProof = ""; tlaModel = ""; runtimeTest = ""; }\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            reqs, rows = audit_requirements_and_traceability(cfg, [model])
            self.assertEqual(len(reqs), 1)
            self.assertEqual(reqs[0]["normative_ref"]["uri"], "https://example.com/{id}")
            self.assertEqual(rows[0]["standard"], "ISO}")


class SelfVerificationMutationTests(unittest.TestCase):
    def _copy_self_metadata(self, dst: pathlib.Path) -> None:
        shutil.copy2(ROOT / "vanguard.toml", dst / "vanguard.toml")
        shutil.copy2(ROOT / "vanguard.py", dst / "vanguard.py")
        for folder in ("sysml", "models", "vanguard", "scripts", "verification", "tests", "data"):
            shutil.copytree(
                ROOT / folder,
                dst / folder,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )

    def test_orphan_file_mutation_fails_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            _, rows = audit_requirements_and_traceability(cfg, sysml_files)
            (dst / "vanguard" / "rogue.py").write_text("# orphan\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                audit_zero_orphan_code(cfg, rows)

    def test_missing_normative_ref_mutation_fails_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            req_file = dst / "models" / "sysml" / "vanguard_requirements.sysml"
            text = req_file.read_text(encoding="utf-8")
            mutated = text.replace(
                '            clause = "Toolchain Pinning";\n',
                '            clause = "";\n',
                1,
            )
            req_file.write_text(mutated, encoding="utf-8")
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            with self.assertRaises(RuntimeError):
                audit_requirements_and_traceability(cfg, sysml_files)

    def test_orphan_python_symbol_fails_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            abi_py = dst / "vanguard" / "abi.py"
            abi_py.write_text(abi_py.read_text(encoding="utf-8") + "\ndef rogue_helper() -> int:\n    return 0\n", encoding="utf-8")
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            _, rows = audit_requirements_and_traceability(cfg, sysml_files)
            with self.assertRaises(RuntimeError) as ctx:
                audit_zero_orphan_code(cfg, rows)
            self.assertIn("symbol orphans", str(ctx.exception))

    def test_dangling_python_symbol_id_fails_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            abi_py = dst / "vanguard" / "abi.py"
            abi_py.write_text(
                abi_py.read_text(encoding="utf-8")
                + '\ndef rogue_dangling() -> int:\n    """Bad.\n\n    @satisfies REQ-VG-999\n    """\n    return 0\n',
                encoding="utf-8",
            )
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            _, rows = audit_requirements_and_traceability(cfg, sysml_files)
            with self.assertRaises(RuntimeError) as ctx:
                audit_zero_orphan_code(cfg, rows)
            self.assertIn("dangling IDs", str(ctx.exception))

    def test_component_mismatch_python_symbol_fails_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            abi_py = dst / "vanguard" / "abi.py"
            abi_py.write_text(
                abi_py.read_text(encoding="utf-8")
                + '\ndef wrong_owner() -> int:\n    """Wrong req.\n\n    @satisfies REQ-VG-001\n    """\n    return 0\n',
                encoding="utf-8",
            )
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            _, rows = audit_requirements_and_traceability(cfg, sysml_files)
            with self.assertRaises(RuntimeError) as ctx:
                audit_zero_orphan_code(cfg, rows)
            self.assertIn("component mismatches", str(ctx.exception))

    def test_orphan_verification_trace_fails_bijection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            ver_file = dst / "models" / "sysml" / "vanguard_verification.sysml"
            text = ver_file.read_text(encoding="utf-8")
            extra_trace = (
                "    verification def OrphanTrace {\n"
                "        doc /* Orphan trace. */\n"
                "        @VerificationTrace {\n"
                '            requirementId = "REQ-VG-999";\n'
                '            subsystem = "Ghost";\n'
                '            status = "audited_tcb";\n'
                '            targetPhase = "Phase 1";\n'
                '            component = "vanguard/abi.py";\n'
                '            smtProof = "";\n'
                '            bmcProof = "";\n'
                '            tlaModel = "";\n'
                '            runtimeTest = "";\n'
                "        }\n"
                "    }\n}\n"
            )
            idx = text.rfind("}")
            ver_file.write_text(text[:idx] + extra_trace, encoding="utf-8")
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            with self.assertRaises(RuntimeError):
                audit_requirements_and_traceability(cfg, sysml_files)

    def test_missing_tcb_path_fails_strict_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            self._copy_self_metadata(dst)
            tcb_md = dst / "verification" / "TCB.md"
            tcb_md.write_text(
                tcb_md.read_text(encoding="utf-8") + "\n- TCB_FILE: `vanguard/missing.py` — Stale entry.\n",
                encoding="utf-8",
            )
            cfg = load_config(dst)
            sysml_files = sorted((dst / "sysml").rglob("*.sysml")) + sorted((dst / "models" / "sysml").rglob("*.sysml"))
            _, rows = audit_requirements_and_traceability(cfg, sysml_files)
            with self.assertRaises(RuntimeError) as ctx:
                audit_zero_orphan_code(cfg, rows)
            self.assertIn("missing TCB files", str(ctx.exception))

    def test_unexecuted_verified_proof_fails_closure(self) -> None:
        rows = [
            {
                "id": "REQ-VG-001",
                "status": "verified",
                "proofs": ["verification/smt/toolchain_pin_soundness.py"],
            }
        ]
        with self.assertRaises(RuntimeError):
            verify_executed_proofs(rows, set())
        verify_executed_proofs(rows, {"verification/smt/toolchain_pin_soundness.py"})
        import contextlib, io

        proofless = [{"id": "REQ-VG-002", "status": "verified", "proofs": []}]
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf), self.assertRaisesRegex(RuntimeError, "unexecuted proof artefacts"):
            verify_executed_proofs(proofless, set())
        self.assertIn("no formal proof artefact", err_buf.getvalue())
        verify_executed_proofs(proofless, set(), allow_proofless=True)

    def test_proofless_verified_trace_rejected_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            model = root / "m.sysml"
            (root / "a.py").write_text("# mod\n", encoding="utf-8")
            (root / "vanguard.toml").write_text('[traceability]\nextensions = [".py"]\n', encoding="utf-8")
            model.write_text(
                "package P { doc /* Doc. */\n"
                '  requirement def <\'R1\'> Req1 {\n'
                '    @NormativeRef { \'standard\' = "S"; volume = "1"; clause = "1"; normType = "shall"; }\n'
                '    doc /* System shall check input. */\n'
                "  }\n"
                "  verification def V1 { doc /* Trace. */\n"
                '    @VerificationTrace { requirementId = "R1"; status = "verified"; component = "a.py"; smtProof = ""; bmcProof = ""; tlaModel = ""; runtimeTest = ""; }\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            import contextlib, io

            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf), self.assertRaisesRegex(RuntimeError, "traceability audit failed"):
                audit_requirements_and_traceability(load_config(root), [model])
            self.assertIn("no formal proof artefact", err_buf.getvalue())
            (root / "vanguard.toml").write_text(
                '[traceability]\nextensions = [".py"]\nallow_proofless_verified = true\n',
                encoding="utf-8",
            )
            _, rows = audit_requirements_and_traceability(load_config(root), [model])
            self.assertEqual(len(rows), 1)

    def test_symbolic_obligation_queries(self):
        tools = pathlib.Path(os.environ.get("VANGUARD_TOOLS_DIR", ROOT / ".cache/verify-tools"))
        python = tools / "z3-venv/bin/python"
        if not python.is_file():
            self.skipTest("Provision Z3 to exercise the SMT runner")
        with tempfile.TemporaryDirectory() as tmp:
            proof = pathlib.Path(tmp) / "R01.py"
            command = [str(python), str(ROOT / "verification/check_obligation.py"), str(proof)]
            source = (
                '"""Positive successor."""\nfrom z3 import Int\nx = Int("x")\n'
                "domain = x >= 0\nclaim = x + 1 > 0\nwitness = x == 1\nmutant = x > 0\n"
            )
            for broken, expected in [
                (source.replace("x + 1", "x - 1"), "counterexample"),
                (source.replace("x == 1", "x < 0"), "witness"),
                (source.replace("mutant = x > 0", "mutant = claim"), "mutant"),
                (source.replace("mutant = x > 0", "mutant = x < 0"), "mutant_feasible"),
            ]:
                proof.write_text(broken)
                result = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected + ": expected", result.stderr)
            proof.write_text(source.replace("claim = x + 1 > 0", "claim = x >= 0"))
            taut_res = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(taut_res.returncode, 0)
            self.assertIn("Tautological obligation", taut_res.stderr)
            proof.write_text(source.replace("mutant = x > 0", "mutant_domain = x >= -2"))
            relaxed_ok = json.loads(subprocess.check_output(command, text=True))
            self.assertEqual(relaxed_ok["mutant"], "sat")
            self.assertEqual(relaxed_ok["mutant_feasible"], "sat")
            proof.write_text(source.replace("mutant = x > 0", "mutant_domain = x >= 0"))
            relaxed_bad = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(relaxed_bad.returncode, 0)
            self.assertIn("mutant: expected", relaxed_bad.stderr)
            proof.write_text(source)
            result = json.loads(subprocess.check_output(command, text=True))
            self.assertEqual(result["counterexample"], "unsat")
            self.assertEqual(result["witness_model"], {"x": "1"})
            self.assertEqual(result["mutant_model"], {"x": "0"})
            for name in ("counterexample", "witness", "mutant", "mutant_feasible"):
                self.assertIn("(check-sat)", result["smt2"][name])

    def test_scoped_proof_closure(self):
        from vanguard.proofs import check_smt_coverage

        row = dict(id="R01", status="verified", proofs=["smt/R01.py"], proof_scope="Valid index")
        result = dict(file="smt/R01.py", scope="Valid index")
        check_smt_coverage([row], [result])
        for rows, results in [
            ([row], []),
            ([row, row], [result]),
            ([dict(row, status="runtime")], [result]),
            ([dict(row, id="R02")], [result]),
            ([row], [dict(result, scope="Other")]),
            ([row], [result, dict(result, file="other.py")]),
            ([dict(row, proofs=[])], [result]),
        ]:
            with self.subTest(rows=rows, results=results), self.assertRaises(RuntimeError):
                check_smt_coverage(rows, results)

    def test_tampered_toolchain_sha_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp)
            (dst / "verification").mkdir()
            (dst / "vanguard.toml").write_text('[toolchain]\nlock_file = "verification/toolchain.lock"\n', encoding="utf-8")
            fake_tool = dst / "syster"
            fake_tool.write_text("#!/bin/sh\necho 'syster 0.0.0'\n", encoding="utf-8")
            fake_tool.chmod(fake_tool.stat().st_mode | stat.S_IXUSR)
            lock = {
                "tools": {
                    "sysml_validator": {
                        "executable": "syster",
                        "version": "syster 0.0.0",
                        "sha256": "0" * 64,
                    }
                }
            }
            (dst / "verification" / "toolchain.lock").write_text(json.dumps(lock), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                verify_toolchain_lock(load_config(dst))

    def test_hook_loader_and_cli_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[hooks]\nmodule = "missing_hook.py"\n', encoding="utf-8")
            with self.assertRaises(RuntimeError):
                load_hook_module(load_config(root))

            hook = root / "ok_hook.py"
            hook.write_text("VALUE = 42\n", encoding="utf-8")
            (root / "vanguard.toml").write_text('[hooks]\nmodule = "ok_hook.py"\n', encoding="utf-8")
            mod = load_hook_module(load_config(root))
            self.assertIsNotNone(mod)
            self.assertEqual(mod.VALUE, 42)

            # Missing toolchain.lock causes sysml-verify CLI to return exit code 1.
            self.assertEqual(vanguard_main(["sysml-verify", str(root)]), 1)

    def test_hook_run_cli_fail_closed_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # Missing vanguard.toml fails closed.
            self.assertEqual(vanguard_main(["hook-run", "pre-commit", str(root)]), 1)

            # Unknown gate name fails closed.
            (root / "vanguard.toml").write_text('[hooks.pre_commit]\ngates = ["unknown-gate"]\n', encoding="utf-8")
            self.assertEqual(vanguard_main(["hook-run", "pre-commit", str(root)]), 1)

            # commit-report in commit-msg hook requires --commit-msg-file.
            (root / "vanguard.toml").write_text('[hooks.commit_msg]\ngates = ["commit-report"]\n', encoding="utf-8")
            self.assertEqual(vanguard_main(["hook-run", "commit-msg", str(root)]), 1)

            # Build-dependent gates fail closed when no build directory exists.
            for gate in ("doxygen", "coverage", "sanitisers"):
                with self.subTest(gate=gate):
                    (root / "vanguard.toml").write_text(
                        f'[hooks.pre_commit]\ngates = ["{gate}"]\n',
                        encoding="utf-8",
                    )
                    self.assertEqual(vanguard_main(["hook-run", "pre-commit", str(root)]), 1)

    def test_sanitisers_require_all_glob_rejects_omitted_test(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tests_dir = root / "tests" / "host"
            tests_dir.mkdir(parents=True)
            (tests_dir / "AlphaTest.cpp").write_text("", encoding="utf-8")
            (tests_dir / "BetaTest.cpp").write_text("", encoding="utf-8")
            build_dir = root / "build"
            build_dir.mkdir()
            mock_cc = root / "mock_cc.py"
            mock_cc.write_text(
                "#!/usr/bin/env python3\n"
                "import pathlib, stat, sys\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
                "out.write_text('#!/usr/bin/env python3\\nimport sys; sys.exit(0)\\n', encoding='utf-8')\n"
                "out.chmod(out.stat().st_mode | stat.S_IXUSR)\n",
                encoding="utf-8",
            )
            mock_cc.chmod(mock_cc.stat().st_mode | stat.S_IXUSR)

            # Missing BetaTest.cpp must fail before compiling.
            (root / "vanguard.toml").write_text(
                f'[sanitisers]\ncompiler = "{mock_cc}"\nrequire_all_glob = "tests/host/*.cpp"\n'
                '[[sanitisers.test_suites]]\nname = "suite"\nsources = ["tests/host/AlphaTest.cpp"]\n',
                encoding="utf-8",
            )
            import io, contextlib
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = run_sanitisers_check(load_config(root), build_dir)
            self.assertEqual(rc, 1)
            self.assertIn("tests/host/BetaTest.cpp", err_buf.getvalue())

            # Including both files passes completeness check and runs the mock suite.
            (root / "vanguard.toml").write_text(
                f'[sanitisers]\ncompiler = "{mock_cc}"\nrequire_all_glob = "tests/host/*.cpp"\n'
                '[[sanitisers.test_suites]]\nname = "suite"\n'
                'sources = ["tests/host/AlphaTest.cpp", "tests/host/BetaTest.cpp"]\n',
                encoding="utf-8",
            )
            self.assertEqual(run_sanitisers_check(load_config(root), build_dir), 0)

    def test_correspondence_audit_and_docs_stay_synchronised(self) -> None:
        """Reject drift across SysML requirements, CORRESPONDENCE_AUDIT.md, AGENTS.md, and vanguard.toml."""
        import re
        import tomllib

        reqs: set[str] = set()
        for sf in sorted((ROOT / "models" / "sysml").glob("*.sysml")):
            reqs.update(re.findall(r"requirement\s+def\s+<'([^']+)'>", sf.read_text(encoding="utf-8")))
        audit_text = (ROOT / "verification" / "CORRESPONDENCE_AUDIT.md").read_text(encoding="utf-8")
        total_match = re.search(r"Total traced requirements:\s*\*\*(\d+)\*\*\.", audit_text)
        self.assertIsNotNone(total_match)
        self.assertEqual(int(total_match.group(1)), len(reqs))
        audit_reqs = set(re.findall(r"^\|\s*`(REQ-VG-[^`]+)`\s*\|", audit_text, flags=re.M))
        self.assertEqual(audit_reqs, reqs)

        agents_text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        by_parent: dict[str, set[int]] = {}
        for rid in reqs:
            parts = rid.removeprefix("REQ-VG-").split("-")
            parent = f"REQ-VG-{parts[0]}"
            by_parent.setdefault(parent, set())
            if len(parts) > 1:
                by_parent[parent].add(int(parts[1]))
        for parent, leaves in sorted(by_parent.items()):
            self.assertIn(f"| `{parent}` |", agents_text)
            if leaves:
                max_leaf = f"{parent}-{max(leaves):02d}"
                self.assertIn(f"`{max_leaf}`", agents_text)

        toml_data = tomllib.loads((ROOT / "vanguard.toml").read_text(encoding="utf-8"))
        configured = {t for g in toml_data["testing"]["gates"] for t in g.get("targets", [])}
        test_mods = {f"tests.{p.stem}" for p in (ROOT / "tests").glob("test_*.py")}
        self.assertEqual(sorted(test_mods - configured), [])

    def test_install_hooks_resolves_submodule_and_worktree_gitdir_files(self) -> None:
        """Install hooks through submodule and worktree .git pointer files and reject broken pointers."""
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            # Submodule layout: .git file points to superproject .git/modules/<subpath>.
            sub_hooks = base / "super" / ".git" / "modules" / "tools" / "vanguard" / "hooks"
            sub_hooks.mkdir(parents=True)
            sub_root = base / "super" / "tools" / "vanguard"
            sub_root.mkdir(parents=True)
            (sub_root / ".git").write_text("gitdir: ../../.git/modules/tools/vanguard\n", encoding="utf-8")
            self.assertEqual(install_pre_commit_hook(sub_root), 0)
            for name in ("pre-commit", "commit-msg", "pre-push"):
                hook = sub_hooks / name
                self.assertTrue(hook.is_file() and (hook.stat().st_mode & stat.S_IXUSR))
                self.assertIn("unset GIT_DIR", hook.read_text(encoding="utf-8"))

            # Worktree layout: .git file points to worktree dir whose commondir points to repo .git.
            wt_hooks = base / "repo" / ".git" / "hooks"
            wt_hooks.mkdir(parents=True)
            wt_git_dir = base / "repo" / ".git" / "worktrees" / "wt"
            wt_git_dir.mkdir(parents=True)
            (wt_git_dir / "commondir").write_text("../..\n", encoding="utf-8")
            wt_root = base / "wt"
            wt_root.mkdir()
            (wt_root / ".git").write_text(f"gitdir: {wt_git_dir}\n", encoding="utf-8")
            self.assertEqual(install_pre_commit_hook(wt_root), 0)
            for name in ("pre-commit", "commit-msg", "pre-push"):
                hook = wt_hooks / name
                self.assertTrue(hook.is_file() and (hook.stat().st_mode & stat.S_IXUSR))

            # Broken gitdir target must fail closed.
            broken_root = base / "broken"
            broken_root.mkdir()
            (broken_root / ".git").write_text("gitdir: ../missing_git_dir\n", encoding="utf-8")
            self.assertEqual(install_pre_commit_hook(broken_root), 1)

            # Python test driver must scrub inherited GIT_DIR before spawning unittest subprocesses.
            from unittest import mock
            from vanguard.test_matrix_drivers import _run_python_unittest_driver

            cfg = load_config(ROOT)
            gate = {"id": "git_iso", "category": "unit", "targets": ["tests.test_code_standards"], "min_tests": 1}
            with mock.patch.dict(os.environ, {"GIT_DIR": str(base / "bogus_git_dir")}):
                res = _run_python_unittest_driver(cfg, gate, None, 60.0)
            self.assertEqual(res["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
