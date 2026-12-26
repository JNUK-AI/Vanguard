"""Verification integrity, requirement granularity, and regression tests."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.coverage_check import (
    _build_coverage_summary,
    _check_aggregate_thresholds,
    _check_per_file_thresholds,
    meets_coverage_threshold,
)
from vanguard.test_matrix import (
    CANONICAL_TEST_CATEGORIES,
    _check_python_coverage_thresholds,
    _run_gate_in_supervisor,
    run_test_matrix,
    verify_executed_test_closure,
    write_report_provenance,
)
from vanguard.traceability import audit_requirements_and_traceability, audit_zero_orphan_code

_GRAN_TOML = (
    "[traceability]\n"
    'impl_roots = ["src"]\npython_symbol_roots = ["src"]\ninline_req_roots = ["src"]\n'
    'inline_req_regex = "\\\\bREQ-G-\\\\d+(?:-\\\\d+)?\\\\b"\n'
    'satisfies_id_regex = "\\\\bREQ-G-\\\\d+(?:-\\\\d+)?\\\\b"\n'
    'strict_symbol_component_match = true\nextensions = [".py"]\n'
    "[granularity]\nenabled = true\nmax_sentences = 1\nmax_words = 25\n"
    "require_single_shall = true\nmax_conjunctions = 2\nforbid_and_or = true\n"
    "enforce_ste100_on_requirements = true\nmin_children_per_parent = 2\n"
    "require_leaf_symbol_binding = true\nforbid_directory_components = true\n"
    "max_components_per_leaf = 1\nmax_symbols_per_leaf = 2\n"
)
_GRAN_MODEL = (
    "package Demo {\n  doc /* Demo package. */\n"
    "  requirement def <'REQ-G-001'> ParentRule {\n"
    "    doc /* System shall enforce two cohesive checks. */\n"
    '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1"; normType = "shall"; }\n  }\n'
    "  requirement def <'REQ-G-001-01'> LeafAlpha :> ParentRule {\n"
    "    doc /* System shall validate alpha input records. */\n"
    '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.1"; normType = "shall"; }\n  }\n'
    "  requirement def <'REQ-G-001-02'> LeafBeta :> ParentRule {\n"
    "    doc /* System shall validate beta input records. */\n"
    '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.2"; normType = "shall"; }\n  }\n'
    '  verification def V0 { doc /* Parent trace. */ @VerificationTrace { requirementId = "REQ-G-001"; status = "audited_tcb"; component = "src/a.py, src/b.py"; } }\n'
    '  verification def V1 { doc /* Leaf alpha trace. */ @VerificationTrace { requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py"; } }\n'
    '  verification def V2 { doc /* Leaf beta trace. */ @VerificationTrace { requirementId = "REQ-G-001-02"; status = "audited_tcb"; component = "src/b.py"; } }\n}\n'
)
_ALPHA_PY = 'def fn_a1() -> int:\n    """Alpha one.\n\n    @satisfies REQ-G-001-01\n    """\n    return 1\ndef fn_a2() -> int:\n    """Alpha two.\n\n    @satisfies REQ-G-001-01\n    """\n    return 2\n'
_BETA_PY = 'def fn_b1() -> int:\n    """Beta one.\n\n    @satisfies REQ-G-001-02\n    """\n    return 1\n'


class RequirementGranularityTests(unittest.TestCase):
    def _run_case(self, model_text: str, a_src: str = _ALPHA_PY, b_src: str = _BETA_PY) -> dict[str, object]:
        """Run requirement granularity and zero-orphan audits on a temp fixture."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            (root / "src/a.py").write_text(a_src, encoding="utf-8")
            (root / "src/b.py").write_text(b_src, encoding="utf-8")
            model_path = root / "m.sysml"
            model_path.write_text(model_text, encoding="utf-8")
            (root / "vanguard.toml").write_text(_GRAN_TOML, encoding="utf-8")
            cfg = load_config(root)
            _, rows = audit_requirements_and_traceability(cfg, [model_path])
            return audit_zero_orphan_code(cfg, rows)

    def test_requirement_granularity_linguistic_and_structural_rules(self) -> None:
        self.assertEqual(self._run_case(_GRAN_MODEL)["granularity"], {"parents": 1, "leaves": 2, "max_leaf_symbols": 2})
        alpha_doc = "System shall validate alpha input records."
        mutations = (
            _GRAN_MODEL.replace(alpha_doc, "System shall validate alpha records. Second sentence follows."),
            _GRAN_MODEL.replace(alpha_doc, "System shall validate every single incoming alpha record against every configured schema rule field range constraint limit threshold boundary condition format code and header flag today."),
            _GRAN_MODEL.replace(alpha_doc, "System validates alpha input records."),
            _GRAN_MODEL.replace(alpha_doc, "System shall validate alpha records and shall log status."),
            _GRAN_MODEL.replace(alpha_doc, "System shall parse and validate and log or reject alpha records."),
            _GRAN_MODEL.replace(alpha_doc, "System shall validate alpha and/or beta records."),
            _GRAN_MODEL.replace(alpha_doc, "System shall validate records that should pass."),
            _GRAN_MODEL.replace("LeafBeta :> ParentRule", "LeafBeta"),
            _GRAN_MODEL.replace("ParentRule {", "ParentRule :> LeafAlpha {"),
            _GRAN_MODEL.replace('requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py";', 'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src";'),
            _GRAN_MODEL.replace('requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py";', 'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py, src/b.py";'),
        )
        for bad_model in mutations:
            with self.subTest(bad_model=bad_model[:90]), self.assertRaises(RuntimeError):
                self._run_case(bad_model)
        with self.assertRaises(RuntimeError):
            self._run_case(_GRAN_MODEL, a_src=_ALPHA_PY.replace("REQ-G-001-01", "REQ-G-001", 1))
        with self.assertRaises(RuntimeError):
            self._run_case(_GRAN_MODEL, a_src=_ALPHA_PY + 'def fn_a3() -> int:\n    """Three.\n\n    @satisfies REQ-G-001-01\n    """\n    return 3\n')


class VerificationIntegrityRegressionTests(unittest.TestCase):
    def _cfg(self, root: pathlib.Path, body: str):
        (root / "vanguard.toml").write_text(body, encoding="utf-8")
        return load_config(root)

    def _waivers_except(self, *active: str) -> str:
        return "\n".join(f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n' for c in CANONICAL_TEST_CATEGORIES if c not in active)

    def _stage_skip_fixture(self, root: pathlib.Path) -> None:
        """Stage a Python package with all-skipped and mixed unittest modules."""
        (root / "pkg").mkdir()
        (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (root / "pkg" / "m.py").write_text("def add(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
        (root / "t_skip.py").write_text("import unittest\nclass T(unittest.TestCase):\n    @unittest.skip('skipped')\n    def test_only_skip(self):\n        return None\n", encoding="utf-8")
        (root / "t_mixed.py").write_text("import unittest\nfrom pkg.m import add\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertEqual(add(1), 2)\n    @unittest.skip('skipped')\n    def test_skip(self):\n        return None\n", encoding="utf-8")

    def test_python_unittest_and_coverage_reject_skipped_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._stage_skip_fixture(root)
            cfg_skip = self._cfg(root, f'[testing]\n{self._waivers_except("unit")}\n[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\ntargets = ["t_skip"]\nmin_tests = 1\n')
            with self.assertRaisesRegex(RuntimeError, "passed 0 unit tests"):
                run_test_matrix(cfg_skip)
            cfg_cov = self._cfg(root, f'[testing]\n{self._waivers_except("coverage")}\n[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "python_coverage"\nscope_dirs = ["pkg"]\ntargets = ["t_skip"]\nmin_line_pct = 0.0\nmin_function_pct = 0.0\nmin_branch_pct = 0.0\n')
            with self.assertRaisesRegex(RuntimeError, "passed 0 tests"):
                run_test_matrix(cfg_cov)
            cfg_ok = self._cfg(root, f'[testing]\n{self._waivers_except("unit")}\n[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\ntargets = ["t_mixed"]\nmin_tests = 1\n')
            rep = run_test_matrix(cfg_ok)
            self.assertEqual((rep["gates"][0]["tests_run"], rep["gates"][0]["details"]["skipped"]), (1, 1))
            verify_executed_test_closure([{"id": "R1", "test_categories": ["unit"], "test_targets": ["u"]}], rep)
            with self.assertRaisesRegex(RuntimeError, "passed 1 unit tests"):
                run_test_matrix(self._cfg(root, cfg_ok.config_path.read_text(encoding="utf-8").replace("min_tests = 1", "min_tests = 2")))
            with self.assertRaises(RuntimeError):
                verify_executed_test_closure([{"id": "R1", "test_categories": ["unit"], "test_targets": ["u"]}], {"gates": [{"id": "u", "category": "unit", "status": "PASS", "tests_run": 1, "details": {"passed": 0}}]})

    def test_junit_xml_case_level_and_summary_policy(self) -> None:
        def run_junit(xml: str, extra: str = "", min_tests: int = 1):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "j.xml").write_text(xml, encoding="utf-8")
                cfg = self._cfg(root, f'[testing]\n{self._waivers_except("unit")}\n[[testing.gates]]\nid = "j"\ncategory = "unit"\ndriver = "structured_report"\nformat = "junit_xml"\nreport_file = "j.xml"\nmin_tests = {min_tests}\n{extra}')
                write_report_provenance(cfg, root / "j.xml", "r1", cfg.testing["gates"][0])
                return run_test_matrix(cfg)

        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" skipped="1" failures="0" errors="0"><testcase name="a"><skipped/></testcase></testsuite>')
        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" failures="0" errors="0"><testcase name="a"><failure>boom</failure></testcase></testsuite>')
        nested = '<testsuites tests="1" failures="0" errors="0"><testsuite name="p" tests="1" failures="0" errors="0"><testsuite name="c" tests="1" failures="0" errors="0"><testcase name="only"/></testsuite></testsuite></testsuites>'
        rep = run_junit(nested, min_tests=1)
        self.assertEqual((rep["gates"][0]["tests_run"], rep["gates"][0]["details"]["evidence_level"]), (1, "testcase"))
        with self.assertRaises(RuntimeError):
            run_junit(nested, min_tests=2)
        summary_xml = '<testsuite name="s" tests="2" failures="0" errors="0"/>'
        with self.assertRaisesRegex(RuntimeError, "no <testcase> records"):
            run_junit(summary_xml, min_tests=2)
        self.assertEqual(run_junit(summary_xml, extra="allow_summary_only = true\n", min_tests=2)["gates"][0]["details"]["evidence_level"], "summary_only")
        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" skipped="1" failures="0" errors="0"/>', extra="allow_summary_only = true\n")

    def test_isolated_peak_memory_across_gate_orders(self) -> None:
        big_cmd, small_cmd, limit_kb = '["{python}", "-c", "a = bytearray(64*1024*1024); a[0]=1; a[-1]=1"]', '["{python}", "-c", "pass"]', 35000
        for order in (("big", "small"), ("small", "big")):
            with self.subTest(order=order), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                cmds = (big_cmd if order[0] == "big" else small_cmd, big_cmd if order[1] == "big" else small_cmd)
                body = f'[testing]\n{self._waivers_except("performance", "smoke")}\n[[testing.gates]]\nid = "{order[0]}"\ncategory = "performance"\ndriver = "command"\ncmd = {cmds[0]}\nmax_rss_kb = {limit_kb}\n[[testing.gates]]\nid = "{order[1]}"\ncategory = "smoke"\ndriver = "command"\ncmd = {cmds[1]}\nmax_rss_kb = {limit_kb}\n'
                with self.assertRaisesRegex(RuntimeError, "Gate 'big' exceeded RSS budget"):
                    run_test_matrix(self._cfg(root, body))
                body_ok = f'[testing]\n{self._waivers_except("performance", "smoke")}\n[[testing.gates]]\nid = "{order[0]}"\ncategory = "performance"\ndriver = "command"\ncmd = {cmds[0]}\n' + (f'max_rss_kb = {limit_kb}\n' if order[0] == "small" else "") + f'[[testing.gates]]\nid = "{order[1]}"\ncategory = "smoke"\ndriver = "command"\ncmd = {cmds[1]}\n' + (f'max_rss_kb = {limit_kb}\n' if order[1] == "small" else "")
                by_id = {g["id"]: g for g in run_test_matrix(self._cfg(root, body_ok))["gates"]}
                self.assertGreater(by_id["big"]["max_rss_kb"], limit_kb)
                self.assertLess(by_id["small"]["max_rss_kb"], limit_kb)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            rc, _elapsed, peak_rss, _tail = _run_gate_in_supervisor("sanitisers", self._cfg(root, "[sanitisers]\nallow_empty = true\n"), root / "build", 10.0)
            self.assertEqual(rc, 0)
            self.assertLess(peak_rss, limit_kb)

    def test_exact_coverage_thresholds_and_zero_denominators(self) -> None:
        self.assertFalse(meets_coverage_threshold(2000, 2001, 100.0))
        self.assertTrue(meets_coverage_threshold(2001, 2001, 100.0))
        self.assertTrue(meets_coverage_threshold(3, 8, 37.5))
        self.assertFalse(meets_coverage_threshold(3, 8, 37.6))
        self.assertFalse(meets_coverage_threshold(299, 800, 37.5))
        self.assertTrue(meets_coverage_threshold(0, 0, 100.0, zero_total_passes=True))
        self.assertFalse(meets_coverage_threshold(0, 0, 100.0, zero_total_passes=False))
        with self.assertRaises(RuntimeError):
            meets_coverage_threshold(1, 1, True)
        summary = _build_coverage_summary("include", {("include/a.hpp", 1): 1}, {("include/a.hpp", "f"): 1}, {})
        self.assertIsNone(summary["branch_pct"])
        self.assertEqual(_check_per_file_thresholds(summary["per_file"], 100.0, 100.0), 0)  # type: ignore[arg-type]
        near_full = {"lines_covered": 2000, "lines_total": 2001, "line_pct": 100.0, "functions_covered": 10, "functions_total": 10, "function_pct": 100.0, "branches_covered": 0, "branches_total": 0, "branch_pct": None}
        self.assertEqual(_check_aggregate_thresholds(near_full, {"min_line_pct": 100.0, "min_function_pct": 100.0}), 1)
        self.assertEqual(_check_per_file_thresholds({"include/a.hpp": near_full}, 100.0, 100.0), 1)
        with self.assertRaises(RuntimeError):
            _check_python_coverage_thresholds("cov", {"min_line_pct": 100.0, "min_function_pct": 100.0, "min_branch_pct": 0.0}, near_full)

    def test_metrics_json_rejects_nan_infinity_booleans_and_inverted_bounds(self) -> None:
        def run_metrics(payload: str, min_m: str = "", max_m: str = ""):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "m.json").write_text(payload, encoding="utf-8")
                toml = f'[testing]\n{self._waivers_except("performance")}\n[[testing.gates]]\nid = "m"\ncategory = "performance"\ndriver = "structured_report"\nformat = "metrics_json"\nreport_file = "m.json"\n'
                if min_m:
                    toml += f"\n[testing.gates.min_metrics]\n{min_m}\n"
                if max_m:
                    toml += f"\n[testing.gates.max_metrics]\n{max_m}\n"
                cfg = self._cfg(root, toml)
                write_report_provenance(cfg, root / "m.json", "r1", cfg.testing["gates"][0])
                return run_test_matrix(cfg)

        self.assertEqual(run_metrics('{"x": 1}', min_m="x = 1", max_m="x = 5")["gates"][0]["tests_run"], 2)
        self.assertEqual(run_metrics('{"x": 5}', min_m="x = 1", max_m="x = 5")["gates"][0]["tests_run"], 2)
        for bad in ('{"x": 0.99}', '{"x": 5.01}', '{"x": "NaN"}', '{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}', '{"x": true}', '{"x": null}', "{}"):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                run_metrics(bad, min_m="x = 1", max_m="x = 5")
        with self.assertRaisesRegex(RuntimeError, "inverted bounds"):
            run_metrics('{"x": 3}', min_m="x = 5", max_m="x = 1")
        with self.assertRaisesRegex(RuntimeError, "finite"):
            run_metrics('{"x": 3}', max_m="x = inf")

    def test_structured_report_provenance_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src.py").write_text("VALUE = 1\n", encoding="utf-8")
            good = json.dumps({"protocol": "QA", "auditor": "bot", "checks_passed": 1, "failures": 0, "status": "PASS"})
            report_path = root / "audit.json"
            report_path.write_text(good, encoding="utf-8")
            cfg_body = f'[testing]\n{self._waivers_except("accessibility")}\n[[testing.gates]]\nid = "a"\ncategory = "accessibility"\ndriver = "structured_report"\nformat = "audit_json"\nreport_file = "audit.json"\nmin_checks = 1\n'
            cfg = self._cfg(root, cfg_body)
            with self.assertRaisesRegex(RuntimeError, "missing report provenance"):
                run_test_matrix(cfg)
            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            self.assertEqual(run_test_matrix(cfg)["status"], "PASS")
            cfg_strict = self._cfg(root, cfg_body + 'expected_run_id = "rev-b"\n')
            write_report_provenance(cfg_strict, report_path, "rev-a", cfg_strict.testing["gates"][0])
            with self.assertRaisesRegex(RuntimeError, "run identifier mismatch"):
                run_test_matrix(cfg_strict)
            cfg_cached = self._cfg(root, cfg_body + 'reuse_policy = "cached"\nexpected_run_id = "rev-b"\n')
            write_report_provenance(cfg_cached, report_path, "rev-a", cfg_cached.testing["gates"][0])
            self.assertEqual(run_test_matrix(cfg_cached)["status"], "PASS")
            report_path.write_text(good + " ", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "report digest mismatch"):
                run_test_matrix(cfg_cached)
            report_path.write_text(good, encoding="utf-8")
            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            (root / "src.py").write_text("VALUE = 2\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "source digest mismatch"):
                run_test_matrix(cfg)
            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            with self.assertRaisesRegex(RuntimeError, "configuration digest mismatch"):
                run_test_matrix(self._cfg(root, cfg_body.replace("min_checks = 1", "min_checks = 2")))

    def test_cpp_doxygen_granularity_runs_without_ratchet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc_dir = root / "include" / "core"
            xml_dir = root / "xml"
            inc_dir.mkdir(parents=True)
            xml_dir.mkdir(parents=True)
            (inc_dir / "a.hpp").write_text("/// @satisfies REQ-C-001-01\nstruct A {};\n", encoding="utf-8")
            (inc_dir / "b.hpp").write_text("/// @satisfies REQ-C-001-02\nstruct B {};\n", encoding="utf-8")
            model = root / "m.sysml"
            model.write_text(
                "package Demo {\n  doc /* Demo. */\n"
                "  requirement def <'REQ-C-001'> P { doc /* System shall split checks. */\n"
                '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1"; normType = "shall"; } }\n'
                "  requirement def <'REQ-C-001-01'> L1 :> P { doc /* System shall verify alpha. */\n"
                '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.1"; normType = "shall"; } }\n'
                "  requirement def <'REQ-C-001-02'> L2 :> P { doc /* System shall verify beta. */\n"
                '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.2"; normType = "shall"; } }\n'
                '  verification def VP { doc /* P. */ @VerificationTrace { requirementId = "REQ-C-001"; status = "audited_tcb"; component = "include/core/a.hpp, include/core/b.hpp"; } }\n'
                '  verification def V1 { doc /* L1. */ @VerificationTrace { requirementId = "REQ-C-001-01"; status = "audited_tcb"; component = "include/core/a.hpp"; } }\n'
                '  verification def V2 { doc /* L2. */ @VerificationTrace { requirementId = "REQ-C-001-02"; status = "audited_tcb"; component = "include/core/b.hpp"; } }\n}\n',
                encoding="utf-8",
            )
            (xml_dir / "a.xml").write_text(
                "<doxygen>"
                "<compounddef kind='struct'><compoundname>A</compoundname>"
                f"<location file='{inc_dir / 'a.hpp'}'/>"
                "<detaileddescription><simplesect><title>Satisfies:</title><para>REQ-C-001-01</para></simplesect></detaileddescription>"
                "</compounddef>"
                "<compounddef kind='namespace'><compoundname>core</compoundname>"
                f"<memberdef kind='function'><name>f1</name><location file='{inc_dir / 'a.hpp'}'/><detaileddescription><simplesect><title>Satisfies:</title><para>REQ-C-001-01</para></simplesect></detaileddescription></memberdef>"
                f"<memberdef kind='function'><name>f2</name><location file='{inc_dir / 'a.hpp'}'/><detaileddescription><simplesect><title>Satisfies:</title><para>REQ-C-001-01</para></simplesect></detaileddescription></memberdef>"
                "</compounddef></doxygen>",
                encoding="utf-8",
            )
            cfg = self._cfg(
                root,
                '[traceability]\nimpl_roots = ["include"]\ninline_req_roots = ["include"]\n'
                'inline_req_regex = "\\\\bREQ-C-\\\\d+(?:-\\\\d+)?\\\\b"\n'
                'satisfies_id_regex = "\\\\bREQ-C-\\\\d+(?:-\\\\d+)?\\\\b"\n'
                'strict_symbol_component_match = true\nextensions = [".hpp"]\n'
                "[granularity]\nenabled = true\nmax_symbols_per_leaf = 2\nrequire_leaf_symbol_binding = true\n"
                '[doxygen]\ndoxyfile = "Doxyfile"\n',
            )
            _, rows = audit_requirements_and_traceability(cfg, [model])
            with self.assertRaisesRegex(RuntimeError, "fan-out"):
                audit_zero_orphan_code(cfg, rows, xml_dir)
            with self.assertRaisesRegex(RuntimeError, "Doxygen XML directory missing"):
                audit_zero_orphan_code(cfg, rows, None)


if __name__ == "__main__":
    unittest.main()
