"""Unit tests for the Vanguard formal verification framework."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.abi import compare_maps, parse_cpp_enum, parse_sysml_int_part, verify_abi_refinement
from vanguard.config import load_config
from vanguard.dag_check import check_library_isolation, load_allowed_edges, run_dag_check
from vanguard.hooks import (
    DEFAULT_HOOK_GATES,
    HookRunContext,
    normalise_hook_name,
    resolve_hook_policy,
    run_hook_gates,
)
from vanguard.proofs import _make_rlimit_as_preexec, run_bmc_proofs, run_smt_proofs, run_tla_checks
from vanguard.ste100_check import _build_style_options, _check_markdown_file, run_ste100_check
from vanguard.sysml import _check_syster_json_output, check_docs_and_wired_defs, check_strict_hygiene, has_direct_doc
from vanguard.traceability import (
    audit_requirements_and_traceability,
    audit_zero_orphan_code,
    trace_gtest,
    write_traceability_markdown,
)

MODEL = """
requirement <R01> walking { subject system : Game; }
assert satisfy walking by player;
verification def Walking { subject sut : Game; objective { verify walking; } }
"""


class TraceTests(unittest.TestCase):
    def test_links(self):
        listing = "Walking.\n  Moves\n"
        self.assertEqual(trace_gtest(MODEL, listing), ["R01 walking -> player -> Walking"])
        for model in (
            MODEL + MODEL,
            MODEL.replace("assert", "// assert"),
            MODEL.replace("walking by", "absent by"),
            MODEL.replace("verify walking", "verify missing"),
            MODEL.replace("objective", "/* objective").replace("; } }", "; } */ }"),
            MODEL + " assert satisfy walking by player;",
        ):
            with self.subTest(model=model), self.assertRaises(ValueError):
                trace_gtest(model, listing)
        for broken in (
            "",
            "Walking.\n  DISABLED_Moves\n",
            listing + "Extra.\n  Runs\n",
        ):
            with self.subTest(listing=broken), self.assertRaises(ValueError):
                trace_gtest(MODEL, broken)

    def test_contracts(self):
        listing = "Walking.\n  Moves\n"
        declaration = "attribute speed;"
        model = MODEL + "doc /* speed */ " + declaration
        self.assertTrue(trace_gtest(model, listing, contracts=[declaration]))
        for invalid in ("", [" "], [1], declaration):
            with self.assertRaises(ValueError):
                trace_gtest(model, listing, contracts=invalid)
        with self.assertRaises(ValueError):
            trace_gtest(model, listing, single_host=0)

    def test_profiles(self):
        listing = "Walking.\n  Moves\n"
        shared = MODEL + "assert satisfy walking by editor;"
        self.assertEqual(
            trace_gtest(shared, listing, single_host=False), ["R01 walking -> player, editor -> Walking"]
        )
        with self.assertRaises(ValueError):
            trace_gtest(shared, listing)
        for broken in ("", listing, "DISABLED_Demo.\n  Moves\n"):
            with self.assertRaises(ValueError):
                trace_gtest(MODEL, broken, isolated=True)
        self.assertEqual(trace_gtest(MODEL, "Demo.\n  Moves\n", isolated=True), ["Demo"])
        for extra in ("/* attribute speed; */", '"attribute speed;"', "// attribute speed;"):
            with self.assertRaises(ValueError):
                trace_gtest(MODEL + extra, listing, contracts=["attribute speed;"])
        self.assertTrue(trace_gtest(MODEL + "attribute   speed;", listing, contracts=["attribute speed;"]))


class VanguardTests(unittest.TestCase):
    def test_staged_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            stage = root / "stage"
            error = {"file": str(stage / "core_0/Game.sysml"), "message": "undefined type"}
            library = {"file": str(root / "library/Unit.sysml")}
            with self.assertRaises(RuntimeError):
                _check_syster_json_output(json.dumps({"diagnostics": [error, library]}), 1, "",
                                          [str(stage)], [], root)
            _check_syster_json_output(json.dumps({"diagnostics": [library]}), 1, "",
                                      [str(stage)], [], root)
            with self.assertRaises(RuntimeError):
                _check_syster_json_output(json.dumps({"diagnostics": [error]}), 1, "",
                                          ["stage"], [], root)

    def test_config_loading_and_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            cfg = load_config(root)
            self.assertEqual(cfg.project_name, "demo")
            self.assertEqual(cfg.toolchain_lock_file, "verification/toolchain.lock")

    def test_abi_refinement_and_enum_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "abi.sysml").write_text(
                "part def Ops {\n  attribute Read : Integer = 0;\n  attribute Write : Integer = 1;\n}\n"
                "part def Sizes {\n  attribute kHeader : Integer = 8;\n  attribute kTotal : Integer = 16;\n  attribute kPayload : Integer = 8;\n}\n",
                encoding="utf-8",
            )
            (root / "abi.hpp").write_text(
                "enum class Op : uint32_t {\n  Read = 0,\n  Write = 1,\n};\n"
                "enum class OrdOp { Read, Write };\n"
                "inline constexpr uint64_t kHeader = 8;\n"
                "static_assert(sizeof(Msg) == 16U);\n",
                encoding="utf-8",
            )
            self.assertEqual(parse_sysml_int_part((root / "abi.sysml").read_text(), "Ops"), {"Read": 0, "Write": 1})
            self.assertEqual(parse_sysml_int_part("part def Codes {\nattribute A : ScalarValues::Integer = 2;\n}", "Codes"), {"A": 2})
            self.assertEqual(parse_cpp_enum((root / "abi.hpp").read_text(), "OrdOp", ordinal_fallback=True), {"Read": 0, "Write": 1})
            errs: list[str] = []
            compare_maps("t", {"a": 1}, {"a": 2}, errs)
            self.assertEqual(len(errs), 1)
            (root / "vanguard.toml").write_text(
                '[[abi.enums]]\nlabel = "Op"\nsysml_file = "abi.sysml"\nsysml_part = "Ops"\ncpp_file = "abi.hpp"\ncpp_enum = "Op"\ngroup = "ops"\n'
                '[[abi.constants]]\nlabel = "Sizes"\nsysml_file = "abi.sysml"\nsysml_part = "Sizes"\ncpp_file = "abi.hpp"\nconstexpr = ["kHeader"]\n'
                '[abi.constants.sizeof]\nkTotal = "Msg"\n'
                '[abi.constants.derived.kPayload]\nop = "sub"\nlhs = "kTotal"\nrhs = "kHeader"\n',
                encoding="utf-8",
            )
            res = verify_abi_refinement(load_config(root))
            self.assertEqual(res, {"ops": 2, "layout_constants": 3})

    def test_sysml_doc_wired_and_strict_hygiene(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            model = root / "m.sysml"
            model.write_text(
                "package Demo {\n  doc /* Demo pkg. */\n  part def Widget {\n    doc /* Widget. */\n  }\n  part w : Widget;\n}\n",
                encoding="utf-8",
            )
            self.assertTrue(has_direct_doc(" doc /* ok */ "))
            self.assertFalse(has_direct_doc(" part def X { doc /* nested */ } "))
            self.assertEqual(check_docs_and_wired_defs(root, [model]), [])
            self.assertEqual(check_strict_hygiene(root, [model]), [])

            bad = root / "bad.sysml"
            bad.write_text("package Bad {\n  doc /* Bad. */\n  part def Unused {\n    doc /* u */\n  }\n}\n", encoding="utf-8")
            errs = check_docs_and_wired_defs(root, [bad])
            self.assertTrue(any("Unused" in e for e in errs))

    def test_traceability_and_zero_orphan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            impl = root / "src" / "mod.hpp"
            impl.write_text("/// Test.\n", encoding="utf-8")
            model = root / "req.sysml"
            model.write_text(
                "package Demo {\n  doc /* Demo. */\n  requirement def <'REQ-1'> R1 {\n    doc /* R1. */\n"
                '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.1"; normType = "shall"; }\n  }\n'
                "  verification def V1 {\n    doc /* V1. */\n"
                '    @VerificationTrace { requirementId = "REQ-1"; subsystem = "Core"; status = "audited_tcb"; targetPhase = "Phase 1"; component = "src/mod.hpp"; smtProof = ""; bmcProof = ""; tlaModel = ""; runtimeTest = ""; }\n  }\n}\n',
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[traceability]\nimpl_roots = ["src"]\nextensions = [".hpp"]\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            reqs, rows = audit_requirements_and_traceability(cfg, [model])
            self.assertEqual(len(reqs), 1)
            audit = audit_zero_orphan_code(cfg, rows)
            self.assertEqual(audit["files_checked"], 1)

            usage = model.read_text().replace("def <'REQ-1'>", "<R01>").replace("REQ-1", "R01")
            usage = usage.replace("audited_tcb", "runtime").replace(
                'runtimeTest = ""', 'runtimeTest = "test.cpp"'
            )
            model.write_text(usage)
            (root / "test.cpp").touch()
            self.assertEqual(audit_requirements_and_traceability(cfg, [model])[1][0]["id"], "R01")
            for invalid in (
                usage.replace("test.cpp", "missing.cpp"),
                usage.replace("test.cpp", ""),
                usage.replace('smtProof = ""', 'smtProof = "proof.py"'),
                usage + usage,
            ):
                model.write_text(invalid)
                with self.assertRaises(RuntimeError):
                    audit_requirements_and_traceability(cfg, [model])

    def test_scoped_trace_requires_runner_and_matching_objective(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            model = root / "Test.sysml"
            config = root / "vanguard.toml"
            for name in ("R01.py", "Test.cpp"):
                (root / name).touch()
            valid = """requirement <R01> walking {
                @NormativeRef { 'standard' = "Test"; volume = "1"; clause = "1"; normType = "shall"; }
            }
            verification def Walking {
                doc /* Check walking. */
                objective { verify walking; }
                @VerificationTrace {
                    requirementId = "R01"; component = "Test.cpp"; status = "verified";
                    runtimeTest = "Test.cpp"; smtProof = "R01.py"; proofScope = "Forward progress";
                }
            }"""
            model.write_text(valid)
            config.write_text('[gtest]\nmodel = "Test.sysml"\n')
            with self.assertRaises(RuntimeError):
                audit_requirements_and_traceability(load_config(root), [model])
            config.write_text(config.read_text() + "[proofs]\nper_requirement = true\n")
            cfg = load_config(root)
            for invalid in (
                valid.replace("verify walking", "verify flying"),
                valid.replace('runtimeTest = "Test.cpp"', 'runtimeTest = ""'),
                valid.replace('smtProof = "R01.py"', 'smtProof = ""'),
            ):
                model.write_text(invalid)
                with self.assertRaises(RuntimeError):
                    audit_requirements_and_traceability(cfg, [model])
            model.write_text(valid)
            self.assertEqual(audit_requirements_and_traceability(cfg, [model])[1][0]["id"], "R01")

    def test_ste100_merges_allowlists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "README.md").write_text("# Demo\n\nThis tool checks SMT and CUSTOMX rules.\n", encoding="utf-8")
            (root / "allow.json").write_text('{"custom": ["CUSTOMX"]}\n', encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[ste100]\nacronym_allowlist = "allow.json"\nmarkdown_files = ["README.md"]\n',
                encoding="utf-8",
            )
            self.assertEqual(run_ste100_check(load_config(root)), 0)

    def test_dag_and_library_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sysml = root / "dag.sysml"
            sysml.write_text('part def ModuleDagSpec {\n  attribute aDeps : String = "";\n  attribute bDeps : String = "a";\n}\n', encoding="utf-8")
            self.assertEqual(load_allowed_edges(sysml), {"a": set(), "b": {"a"}})
            (root / "lib" / "foo").mkdir(parents=True)
            (root / "lib" / "foo" / "foo.hpp").write_text('#include "src/app.hpp"\n', encoding="utf-8")
            errs = check_library_isolation(root, "lib", ["src/"], ["/src/"], {".hpp"})
            self.assertEqual(len(errs), 1)

    def test_ste100_doxygen_xml_mode_and_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            xml_dir = root / "xml"
            xml_dir.mkdir()
            (xml_dir / "class_demo.xml").write_text(
                "<doxygen><compounddef><briefdescription><para>Check target layout.</para></briefdescription></compounddef></doxygen>",
                encoding="utf-8",
            )
            diag_cpp = root / "Diagnostics.cpp"
            diag_cpp.write_text('const char* f() { return "Expected semicolon."; }\n', encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[ste100]\nmode = "doxygen_xml"\ndiagnostics_files = ["Diagnostics.cpp"]\n',
                encoding="utf-8",
            )
            self.assertEqual(run_ste100_check(load_config(root), doxygen_xml_dir=xml_dir), 0)

            bad_cpp = root / "BadDiag.cpp"
            bad_cpp.write_text('const char* f() { return "This should fail properly."; }\n', encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[ste100]\nmode = "doxygen_xml"\ndiagnostics_files = ["BadDiag.cpp"]\n',
                encoding="utf-8",
            )
            self.assertEqual(run_ste100_check(load_config(root), doxygen_xml_dir=xml_dir), 1)

    def test_rlimit_as_preexec_enforces_cap_and_allows_disable(self) -> None:
        self.assertIsNone(_make_rlimit_as_preexec(0))
        self.assertIsNone(_make_rlimit_as_preexec(-1))
        preexec = _make_rlimit_as_preexec(256)
        self.assertIsNotNone(preexec)
        proc = subprocess.run(
            [sys.executable, "-c", "buf = bytearray(512 * 1024 * 1024)"],
            capture_output=True,
            text=True,
            preexec_fn=preexec,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("MemoryError", proc.stderr)

    def _fake_bmc_run(self, seen_cmds: list[list[str]], cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        """Record ESBMC command flags and simulate pass/vacuity probe outputs."""
        seen_cmds.append(cmd)
        self.assertEqual(kwargs.get("timeout"), 60.0)
        has_prlimit = any("prlimit" in str(tok) for tok in cmd[:2]) or any(str(tok).startswith("--as=") for tok in cmd[:3])
        self.assertTrue(kwargs.get("preexec_fn") is not None or has_prlimit)
        if "-DBMC_VACUITY_PROBE" in cmd:
            return subprocess.CompletedProcess(
                cmd, 1,
                "Counterexample:\n  State 1: ok = 0\nViolated property:\n"
                "  assertion VANGUARD_VACUITY_PROBE\nVERIFICATION FAILED\n", "",
            )
        return subprocess.CompletedProcess(cmd, 0, "VERIFICATION SUCCESSFUL\n", "")

    def test_bmc_proofs_apply_default_limits_respect_overrides_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc_dir = root / "verification" / "bmc"
            bmc_dir.mkdir(parents=True)
            harness = bmc_dir / "sample_bmc.cpp"
            harness.write_text("int main() { return 0; }\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["verification/bmc"]\nbmc_max_mem_mb = 2048\nbmc_timeout_s = 45\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            tools = {"esbmc": {"executable": "/usr/bin/esbmc"}}
            seen_cmds: list[list[str]] = []
            fake = lambda cmd, **kw: self._fake_bmc_run(seen_cmds, cmd, **kw)
            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake):
                self.assertEqual(len(run_bmc_proofs(cfg, tools)), 1)
            self.assertIn("--memlimit", seen_cmds[0])
            self.assertIn("2048m", seen_cmds[0])  # si-compat
            self.assertIn("--timeout", seen_cmds[0])
            self.assertIn("45s", seen_cmds[0])  # si-compat

            harness.write_text("// @esbmc-extra-flags: --memlimit=1024m --timeout=15s\nint main() { return 0; }\n", encoding="utf-8")  # si-compat
            seen_cmds.clear()
            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake):
                run_bmc_proofs(cfg, tools)
            self.assertEqual(sum(1 for tok in seen_cmds[0] if tok.startswith("--memlimit")), 1)
            self.assertEqual(sum(1 for tok in seen_cmds[0] if tok.startswith("--timeout")), 1)

            oom = subprocess.CompletedProcess(["esbmc"], 2, "[ERROR] Out of memory\n", "")
            with mock.patch("vanguard.proofs.subprocess.run", return_value=oom):
                with self.assertRaisesRegex(RuntimeError, "exceeded memory limit"):
                    run_bmc_proofs(cfg, tools)
            with mock.patch("vanguard.proofs.subprocess.run", side_effect=subprocess.TimeoutExpired(["esbmc"], 60)):
                with self.assertRaisesRegex(RuntimeError, r"timed out after 60\.0 s"):
                    run_bmc_proofs(cfg, tools)
            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["verification/bmc"]\nbmc_max_mem_mb = 2048\nbmc_timeout_sec = 45\n', encoding="utf-8")  # si-compat
            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake):
                self.assertEqual(len(run_bmc_proofs(load_config(root), tools)), 1)

    def test_tla_and_smt_runners_apply_configured_limits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tla_dir = root / "verification" / "tla"
            smt_dir = root / "verification" / "smt"
            tla_dir.mkdir(parents=True)
            smt_dir.mkdir(parents=True)
            (tla_dir / "Demo.tla").write_text("---- MODULE Demo ----\n====\n", encoding="utf-8")
            (tla_dir / "Demo.cfg").write_text("INIT Init\n", encoding="utf-8")
            (smt_dir / "demo_proof.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[proofs]\n"
                'tla_dirs = ["verification/tla"]\ntla_max_heap = "1536m"\ntla_timeout_s = 90\n'  # si-compat
                'smt_dirs = ["verification/smt"]\nsmt_max_mem_mb = 1024\nsmt_timeout_s = 30\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            tools = {
                "tlc": {"java": "/usr/bin/java", "jar": "/tmp/tla2tools.jar"},
                "z3": {"python": sys.executable},
            }

            def fake_tla(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                self.assertIn("-Xmx1536m", cmd)  # si-compat
                self.assertEqual(kwargs.get("timeout"), 90.0)
                self.assertIsNone(kwargs.get("preexec_fn"))
                return subprocess.CompletedProcess(cmd, 0, "No error has been found.\n", "")

            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake_tla):
                self.assertEqual(len(run_tla_checks(cfg, tools)), 1)

            def fake_smt(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                self.assertEqual(kwargs.get("timeout"), 30.0)
                self.assertIsNotNone(kwargs.get("preexec_fn"))
                return subprocess.CompletedProcess(cmd, 0, "ok\n", "")

            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake_smt):
                self.assertEqual(len(run_smt_proofs(cfg, tools)), 1)

            with mock.patch(
                "vanguard.proofs.subprocess.run",
                side_effect=subprocess.TimeoutExpired(["python3"], 30),
            ):
                with self.assertRaisesRegex(RuntimeError, r"timed out after 30\.0 s"):
                    run_smt_proofs(cfg, tools)


class HookPolicyTests(unittest.TestCase):
    def test_normalise_hook_name_and_reject_unknown(self) -> None:
        self.assertEqual(normalise_hook_name("pre_commit"), "pre-commit")
        self.assertEqual(normalise_hook_name("commit-msg"), "commit-msg")
        self.assertEqual(normalise_hook_name(" pre_push "), "pre-push")
        with self.assertRaisesRegex(ValueError, "Unsupported Git hook"):
            normalise_hook_name("post-merge")

    def test_resolve_hook_policy_defaults_and_custom_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            cfg = load_config(root)
            for name, expected in DEFAULT_HOOK_GATES.items():
                gates, build_dir = resolve_hook_policy(cfg, name)
                self.assertEqual(gates, list(expected))
                self.assertIsNone(build_dir)

            (root / "vanguard.toml").write_text(
                '[hooks]\nmodule = "custom_hook.py"\nbuild_dir = "out"\n'
                '[hooks.pre_commit]\ngates = ["format", "ste100"]\n'
                '[hooks.pre-push]\ngates = ["sysml-verify", "test-matrix"]\nbuild_dir = "build-ci"\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            self.assertEqual(resolve_hook_policy(cfg, "pre-commit"), (["format", "ste100"], (root / "out").resolve()))
            self.assertEqual(
                resolve_hook_policy(cfg, "pre-push"),
                (["sysml-verify", "test-matrix"], (root / "build-ci").resolve()),
            )
            self.assertEqual(resolve_hook_policy(cfg, "commit-msg"), (["commit-report"], (root / "out").resolve()))

    def test_resolve_hook_policy_rejects_invalid_configs(self) -> None:
        bad_manifests = [
            ('[hooks.pre_commit]\ngates = ["a"]\n[hooks.pre-commit]\ngates = ["b"]\n', "Conflicting hook tables"),
            ('[hooks]\npre_commit = "bad"\n', "must be a TOML table"),
            ('[hooks.pre_commit]\ngates = "ste100"\n', "must be a list"),
            ('[hooks.pre_commit]\ngates = [""]\n', "non-empty strings"),
            ('[hooks.pre_commit]\ngates = ["nonexistent"]\n', "Unknown gate"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for content, pattern in bad_manifests:
                with self.subTest(pattern=pattern):
                    (root / "vanguard.toml").write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, pattern):
                        resolve_hook_policy(load_config(root), "pre-commit")

    def test_run_hook_gates_order_skip_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[hooks.pre_commit]\ngates = []\n', encoding="utf-8")
            seen: list[str] = []
            rc_skip = run_hook_gates(
                load_config(root),
                HookRunContext(hook_name="pre-commit"),
                lambda gate, _cfg, _ctx: seen.append(gate) or 0,
            )
            self.assertEqual(rc_skip, 0)
            self.assertEqual(seen, [])

            (root / "vanguard.toml").write_text(
                '[hooks.pre_commit]\ngates = ["format", "ste100", "code-standards"]\n',
                encoding="utf-8",
            )
            seen.clear()
            rc_ok = run_hook_gates(
                load_config(root),
                HookRunContext(hook_name="pre-commit"),
                lambda gate, _cfg, _ctx: seen.append(gate) or 0,
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual(seen, ["format", "ste100", "code-standards"])

            seen.clear()
            rc_fail = run_hook_gates(
                load_config(root),
                HookRunContext(hook_name="pre-commit"),
                lambda gate, _cfg, _ctx: seen.append(gate) or (2 if gate == "ste100" else 0),
            )
            self.assertEqual(rc_fail, 2)
            self.assertEqual(seen, ["format", "ste100"])

    def test_dag_enforces_array_library_isolation_extensions_and_cpp_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "arch.sysml").write_text(
                'part def ModuleDagSpec {\n  attribute aDeps : String = "b";\n  attribute bDeps : String = "a";\n}\n',
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[dag]\nsysml_file = "arch.sysml"\n', encoding="utf-8")
            self.assertEqual(run_dag_check(load_config(root)), 1)

            (root / "arch.sysml").write_text('part def ModuleDagSpec {\n  attribute coreDeps : String = "";\n}\n', encoding="utf-8")
            (root / "lib_a").mkdir()
            (root / "lib_b").mkdir()
            (root / "lib_a" / "ok.h").write_text('#include <cstdint>\n', encoding="utf-8")
            (root / "lib_b" / "bad.h").write_text('#include "app/secret.h"\n', encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[dag]\nsysml_file = "arch.sysml"\nextensions = [".h"]\n'
                '[[dag.library_isolation]]\nlib_dir = "lib_a"\nextensions = [".h"]\nforbidden_prefixes = ["app/"]\n'
                '[[dag.library_isolation]]\nlib_dir = "lib_b"\nextensions = [".h"]\nforbidden_prefixes = ["app/"]\n',
                encoding="utf-8",
            )
            self.assertEqual(run_dag_check(load_config(root)), 1)
            (root / "lib_b" / "bad.h").write_text('#include <cstddef>\n', encoding="utf-8")
            self.assertEqual(run_dag_check(load_config(root)), 0)

    def test_ste100_scans_uppercase_md_four_backtick_fences_and_traceability_matrix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            plans = root / "docs" / "plans" / "phases"
            plans.mkdir(parents=True)
            (plans / "phase-001.MD").write_text(
                "# Phase 001\n\n````markdown\n```mermaid\nflowchart LR\n  A[color] --> B[512 KiB]\n```\n````\n\n"  # uk-compat # si-compat
                "Active British prose checks colour within `5 MB`.\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[ste100]\nmarkdown_dirs = ["docs/plans"]\n', encoding="utf-8")
            self.assertEqual(run_ste100_check(load_config(root)), 0)

            (plans / "phase-002.MD").write_text("# Phase 002\n\nCheck color in 512 KiB.\n", encoding="utf-8")  # uk-compat # si-compat
            self.assertEqual(run_ste100_check(load_config(root)), 1)

            matrix_md = root / "traceability_matrix.md"
            rows = [{
                "id": "REQ-VG-003-01", "subsystem": "Traceability", "standard": "DO-330",
                "clause": "Citation Bijection", "component": "vanguard/traceability.py",
                "proofs": ["verification/smt/p.py"], "runtime_test": "tests/t.py",
                "test_categories": ["unit"], "test_targets": ["unit_core"],
                "status": "verified", "target_phase": "Phase 1",
            }]
            write_traceability_markdown(matrix_md, rows, {"verified": 1, "audited_tcb": 0, "planned": 0})
            viols: list[str] = []
            _check_markdown_file(matrix_md, _build_style_options(load_config(root)), viols)
            self.assertEqual(viols, [])

    def test_unbound_abi_parts_unused_dag_edges_and_unconnected_ports(self) -> None:
        """Flag unbound ABI integer parts, unused DAG edges, and unconnected SysML ports."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "include" / "a").mkdir(parents=True)
            (root / "include" / "b").mkdir(parents=True)
            (root / "include" / "a" / "a.hpp").write_text("#pragma once\n", encoding="utf-8")
            (root / "include" / "b" / "b.hpp").write_text("#pragma once\n", encoding="utf-8")
            (root / "arch.sysml").write_text(
                "part def ModuleDagSpec {\n"
                '  attribute aDeps : String = "";\n'
                '  attribute bDeps : String = "a";\n'
                "}\n"
                "port def LinkPort { doc /* sample */ }\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[dag]\nsysml_file = "arch.sysml"\nscan_roots = ["include"]\n'
                'include_regex = "^\\\\s*#\\\\s*include\\\\s+\\"([^/]+)/[^\\"]+\\""\n'
                'module_path_regex = "(?:^|/)include/([a-z0-9_]+)/"\n'
                'extensions = [".hpp"]\nforbid_unused_dag_edges = true\nforbid_unconnected_ports = true\n',
                encoding="utf-8",
            )
            self.assertEqual(run_dag_check(load_config(root)), 1)
            (root / "include" / "b" / "b.hpp").write_text('#include "a/a.hpp"\n', encoding="utf-8")
            self.assertEqual(run_dag_check(load_config(root)), 1)
            (root / "arch.sysml").write_text(
                "part def ModuleDagSpec {\n"
                '  attribute aDeps : String = "";\n'
                '  attribute bDeps : String = "a";\n'
                "}\n"
                "port def LinkPort { doc /* sample */ }\n"
                "connect a.p to b.p;\n",
                encoding="utf-8",
            )
            self.assertEqual(run_dag_check(load_config(root)), 0)

            (root / "proto.sysml").write_text(
                "part def BoundConst { attribute kOne : Integer = 1; }\n"
                "part def ExtraOps { attribute Open : Integer = 2; }\n"
                "part def Bundle { part c : BoundConst; }\n",
                encoding="utf-8",
            )
            (root / "defs.hpp").write_text("inline constexpr uint32_t kOne = 1U;\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[abi]\nforbid_unbound_abi_parts = true\n"
                '[[abi.constants]]\nsysml_file = "proto.sysml"\nsysml_part = "BoundConst"\n'
                'cpp_file = "defs.hpp"\nconstexpr = ["kOne"]\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "ABI model-to-code refinement failed"):
                verify_abi_refinement(load_config(root))


if __name__ == "__main__":
    unittest.main()
