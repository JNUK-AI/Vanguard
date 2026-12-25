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
from vanguard.hooks import load_hook_module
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
        for folder in ("sysml", "models", "vanguard", "scripts", "verification", "tests"):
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

    def test_proof_hygiene_bmc_and_tla_checks(self) -> None:
        from vanguard.proof_hygiene import audit_proof_hygiene

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include" / "core"
            bmc = root / "bmc"
            tla = root / "tla"
            inc.mkdir(parents=True)
            bmc.mkdir()
            tla.mkdir()
            (inc / "math.hpp").write_text("// math\n", encoding="utf-8")
            (inc / "extra.hpp").write_text("// extra\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\ntla_dirs = ["tla"]\n'
                'bmc_include_dirs = ["include"]\nforbid_no_unwinding_assertions = true\n',
                encoding="utf-8",
            )
            good_bmc = (
                '#include "core/math.hpp"\n'
                'extern unsigned nondet_uint(void);\n'
                '#define VERIFY_ASSUME(c) __ESBMC_assume(c)\n'
                'int main() { return (int)nondet_uint(); }\n'
            )
            (bmc / "good_bmc.cpp").write_text(good_bmc, encoding="utf-8")
            (tla / "FutexLiveness.tla").write_text(
                "---- MODULE FutexLiveness ----\n"
                "VARIABLE x\n"
                "SafeInv == x >= 0\n"
                "Prog == <>(x = 1)\n"
                "====\n",
                encoding="utf-8",
            )
            (tla / "FutexLiveness.cfg").write_text(
                "SPECIFICATION Spec\nINVARIANTS\n  SafeInv\nPROPERTIES\n  Prog\n",
                encoding="utf-8",
            )
            rows = [
                {
                    "id": "REQ-P",
                    "status": "verified",
                    "is_parent": True,
                    "component": "include/core/math.hpp, include/core/extra.hpp",
                    "proofs": ["bmc/good_bmc.cpp"],
                },
                {
                    "id": "REQ-L",
                    "status": "verified",
                    "is_parent": False,
                    "component": "include/core/math.hpp",
                    "proofs": ["bmc/good_bmc.cpp"],
                },
            ]
            cfg = load_config(root)
            res = audit_proof_hygiene(cfg, rows)
            self.assertEqual(res, {"bmc_harnesses_audited": 1, "tla_specs_audited": 1})

            # 1. Orphan BMC harness fails.
            (bmc / "orphan_bmc.cpp").write_text(good_bmc, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            (bmc / "orphan_bmc.cpp").unlink()

            # 2. Prototype-only nondet declaration fails.
            (bmc / "good_bmc.cpp").write_text(
                '#include "core/math.hpp"\nextern unsigned nondet_uint(void);\nint main() { return 0; }\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)

            # 3. Silent returning assume macro fails.
            (bmc / "good_bmc.cpp").write_text(
                '#include "core/math.hpp"\nextern unsigned nondet_uint(void);\n'
                '#define MY_ASSUME(c) do { if (!(c)) return; } while (0)\n'
                'int main() { return (int)nondet_uint(); }\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)

            # 4. Unwaived --no-unwinding-assertions fails, waived passes.
            (bmc / "good_bmc.cpp").write_text(
                "// @esbmc-extra-flags: --unwind 4 --no-unwinding-assertions\n" + good_bmc,
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\ntla_dirs = ["tla"]\n'
                'bmc_include_dirs = ["include"]\nforbid_no_unwinding_assertions = true\n'
                'unwinding_waivers = ["bmc/good_bmc.cpp"]\n',
                encoding="utf-8",
            )
            audit_proof_hygiene(load_config(root), rows)

            # 5. Leaf missing traced header fails.
            (bmc / "good_bmc.cpp").write_text(good_bmc, encoding="utf-8")
            bad_rows = [
                *rows,
                {
                    "id": "REQ-L2",
                    "status": "verified",
                    "is_parent": False,
                    "component": "include/core/extra.hpp",
                    "proofs": ["bmc/good_bmc.cpp"],
                },
            ]
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, bad_rows)

            # 6. TLA+ tautology invariant fails.
            (tla / "FutexLiveness.tla").write_text(
                "---- MODULE FutexLiveness ----\n"
                "VARIABLE x\n"
                "SafeInv == TRUE\n"
                "Prog == <>(x = 1)\n"
                "====\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)

            # 7. Liveness-named TLA+ spec without PROPERTY fails.
            (tla / "FutexLiveness.tla").write_text(
                "---- MODULE FutexLiveness ----\n"
                "VARIABLE x\n"
                "SafeInv == x >= 0\n"
                "====\n",
                encoding="utf-8",
            )
            (tla / "FutexLiveness.cfg").write_text(
                "SPECIFICATION Spec\nINVARIANTS\n  SafeInv\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)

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
            ]:
                proof.write_text(broken)
                result = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(expected + ": expected", result.stderr)
            proof.write_text(source)
            result = json.loads(subprocess.check_output(command, text=True))
            self.assertEqual(result["counterexample"], "unsat")
            self.assertEqual(result["witness_model"], {"x": "1"})
            self.assertEqual(result["mutant_model"], {"x": "0"})
            for name in ("counterexample", "witness", "mutant"):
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

    def test_bmc_vacuity_probe_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc_dir = root / "bmc"
            bmc_dir.mkdir()
            (bmc_dir / "h.cpp").write_text("// harness\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\n',
                encoding="utf-8",
            )
            cfg = load_config(root)

            def write_mock(script_body: str) -> pathlib.Path:
                mock = root / "mock_esbmc.py"
                mock.write_text(f"#!/usr/bin/env python3\n{script_body}\n", encoding="utf-8")
                mock.chmod(mock.stat().st_mode | stat.S_IXUSR)
                return mock

            # Case 1: vacuous harness (passes under vacuity macro) -> must fail.
            mock1 = write_mock("import sys\nprint('VERIFICATION SUCCESSFUL')\nsys.exit(0)")
            with self.assertRaises(RuntimeError):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock1)}})

            # Case 2: vacuity crash without VERIFICATION FAILED -> must fail.
            mock2 = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('INTERNAL ERROR')\n"
                "    sys.exit(2)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            with self.assertRaises(RuntimeError):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock2)}})

            # Case 3: generic VERIFICATION FAILED without matching probe ID -> must fail.
            mock_wrong = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('Violated property:\\n  assertion unrelated_check\\nVERIFICATION FAILED')\n"
                "    sys.exit(6)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            with self.assertRaisesRegex(RuntimeError, "wrong property"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_wrong)}})

            # Case 4: solver timeout / signal crash -> must fail as inconclusive.
            mock_timeout = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('Timed out\\nVERIFICATION FAILED')\n"
                "    sys.exit(124)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            with self.assertRaisesRegex(RuntimeError, "inconclusive"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_timeout)}})

            # Case 5: signal crash (-11) -> must fail as inconclusive.
            mock_crash = write_mock(
                "import os, signal, sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('VERIFICATION FAILED', flush=True)\n"
                "    os.kill(os.getpid(), signal.SIGSEGV)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            with self.assertRaisesRegex(RuntimeError, "inconclusive"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_crash)}})

            # Case 6: normal succeeds and vacuity probe fails with named probe ID -> passes and retains evidence.
            mock3 = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('Counterexample:\\n  State 1: x = 0')\n"
                "    print('Violated property:\\n  file h.cpp line 10 function main\\n  assertion VANGUARD_VACUITY_PROBE')\n"
                "    print('VERIFICATION FAILED')\n"
                "    sys.exit(6)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            results = run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock3)}})
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["vacuity_probe"], "FAILED_AS_EXPECTED")
            self.assertEqual(results[0]["vacuity_probe_id"], "VANGUARD_VACUITY_PROBE")
            self.assertIn("VANGUARD_VACUITY_PROBE", results[0]["violated_property"])
            self.assertIn("State 1: x = 0", results[0]["counterexample"])

            # Case 7: custom @esbmc-vacuity-probe-id directive overrides default probe ID.
            (bmc_dir / "h.cpp").write_text("// @esbmc-vacuity-probe-id: CUSTOM_PROBE\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "CUSTOM_PROBE"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock3)}})

            # Case 8: recorded ESBMC 8.9.0 output with [Counterexample] and ** Results: parses cleanly.
            (bmc_dir / "h.cpp").write_text("// harness\n", encoding="utf-8")
            mock_v89 = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('[Counterexample]')\n"
                "    print('State 1 file h.cpp line 9 function main thread 0')\n"
                "    print('----------------------------------------------------')\n"
                "    print('Violated property:\\n  file h.cpp line 9 function main\\n  VANGUARD_VACUITY_PROBE\\n  0')\n"
                "    print('\\n** Results:\\n  FAILED [main.assertion.2] line 9 VANGUARD_VACUITY_PROBE')\n"
                "    print('VERIFICATION FAILED')\n"
                "    sys.exit(1)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            res_v89 = run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_v89)}})
            self.assertIn("VANGUARD_VACUITY_PROBE", res_v89[0]["violated_property"])
            self.assertIn("[Counterexample]", res_v89[0]["counterexample"])
            self.assertIn("State 1 file h.cpp line 9", res_v89[0]["counterexample"])

            # Case 9: ESBMC 8.9.0 [ERROR] marker fails as inconclusive even with VERIFICATION FAILED.
            mock_err_bracket = write_mock(
                "import sys\n"
                "if '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('[ERROR] PARSING ERROR\\nVERIFICATION FAILED')\n"
                "    sys.exit(6)\n"
                "print('VERIFICATION SUCCESSFUL')\n"
                "sys.exit(0)"
            )
            with self.assertRaisesRegex(RuntimeError, "inconclusive"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_err_bracket)}})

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

    def test_coverage_per_file_floors_reject_hidden_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc_dir = root / "include"
            tests_dir = root / "tests" / "host"
            inc_dir.mkdir(parents=True)
            tests_dir.mkdir(parents=True)
            good_hdr = inc_dir / "Good.hpp"
            weak_hdr = inc_dir / "Weak.hpp"
            good_hdr.write_text("", encoding="utf-8")
            weak_hdr.write_text("", encoding="utf-8")
            (tests_dir / "DummyTest.cpp").write_text("", encoding="utf-8")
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

            # Good.hpp: 19/19 lines (100%), 10/10 branches (100%).
            # Weak.hpp: 1/2 lines (50%), 1/2 branches (50%).
            # Aggregate: 20/21 lines (95.2%), 11/12 branches (91.7%) -> passes aggregate floors!
            payload = {
                "files": [
                    {
                        "file": str(good_hdr),
                        "lines": [
                            {
                                "line_number": i,
                                "count": 1,
                                "branches": [{"count": 1}] if i <= 10 else [],
                            }
                            for i in range(1, 20)
                        ],
                        "functions": [{"name": "goodFn", "execution_count": 1}],
                    },
                    {
                        "file": str(weak_hdr),
                        "lines": [
                            {"line_number": 1, "count": 1, "branches": [{"count": 1}]},
                            {"line_number": 2, "count": 0, "branches": [{"count": 0}]},
                        ],
                        "functions": [{"name": "weakFn", "execution_count": 1}],
                    },
                ]
            }
            mock_gcov = root / "mock_gcov.py"
            mock_gcov.write_text(
                "#!/usr/bin/env python3\n"
                f"print({json.dumps(json.dumps(payload))})\n",
                encoding="utf-8",
            )
            mock_gcov.chmod(mock_gcov.stat().st_mode | stat.S_IXUSR)

            import io, contextlib
            base_cfg = (
                f'[coverage]\ncompiler = "{mock_cc}"\ngcov_bin = "{mock_gcov}"\n'
                'test_glob = "tests/host/*.cpp"\nscope_dir = "include"\n'
                'min_line_pct = 90.0\nmin_function_pct = 95.0\nmin_branch_pct = 70.0\n'
            )

            # Fails on min_file_line_pct even though aggregate passes.
            (root / "vanguard.toml").write_text(base_cfg + "min_file_line_pct = 80.0\n", encoding="utf-8")
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = run_coverage_check(load_config(root), build_dir)
            self.assertEqual(rc, 1)
            self.assertIn("include/Weak.hpp: lines 1/2 (50.0%) (min 80.0%)", err_buf.getvalue())

            # Fails on min_file_branch_pct independently.
            (root / "vanguard.toml").write_text(base_cfg + "min_file_branch_pct = 60.0\n", encoding="utf-8")
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                rc = run_coverage_check(load_config(root), build_dir)
            self.assertEqual(rc, 1)
            self.assertIn("include/Weak.hpp: branches 1/2 (50.0%) (min 60.0%)", err_buf.getvalue())

            # Passes when per-file thresholds are satisfied.
            (root / "vanguard.toml").write_text(
                base_cfg + "min_file_line_pct = 50.0\nmin_file_branch_pct = 50.0\n",
                encoding="utf-8",
            )
            self.assertEqual(run_coverage_check(load_config(root), build_dir), 0)


if __name__ == "__main__":
    unittest.main()
