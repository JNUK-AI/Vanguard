"""Unit tests for the Vanguard formal verification framework."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.abi import compare_maps, parse_cpp_enum, parse_sysml_int_part, verify_abi_refinement
from vanguard.config import load_config
from vanguard.dag_check import check_library_isolation, load_allowed_edges
from vanguard.ste100_check import run_ste100_check
from vanguard.sysml import _check_syster_json_output, check_docs_and_wired_defs, check_strict_hygiene, has_direct_doc
from vanguard.traceability import audit_requirements_and_traceability, audit_zero_orphan_code, trace_gtest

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


if __name__ == "__main__":
    unittest.main()
