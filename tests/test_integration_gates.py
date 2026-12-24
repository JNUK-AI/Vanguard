"""Integration and regression tests for test_matrix, British English, and hardened gates."""

from __future__ import annotations

import json
import pathlib
import stat
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.coverage_check import (
    _build_coverage_summary,
    _check_aggregate_thresholds,
    _check_per_file_thresholds,
    meets_coverage_threshold,
    run_coverage_check,
)
from vanguard.proofs import run_smt_proofs
from vanguard.sanitisers_check import run_sanitisers_check
from vanguard.ste100_check import check_british_english, check_metric_si_units
from vanguard.sysml import check_strict_hygiene
from vanguard.traceability import audit_requirements_and_traceability, audit_zero_orphan_code
from vanguard.test_matrix import (
    CANONICAL_TEST_CATEGORIES,
    _check_python_coverage_thresholds,
    _run_gate_in_supervisor,
    resolve_test_matrix_plan,
    run_test_matrix,
    verify_executed_test_closure,
    write_report_provenance,
)


class TestMatrixIntegrationTests(unittest.TestCase):
    def _minimal_config(self, root: pathlib.Path, body: str):
        (root / "vanguard.toml").write_text(body, encoding="utf-8")
        return load_config(root)

    def test_profile_requires_gates_or_justified_waivers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._minimal_config(root, '[testing]\nprofile = "cli_tool"\n')
            with self.assertRaises(RuntimeError) as ctx:
                resolve_test_matrix_plan(cfg)
            self.assertIn("missing gates or explicit waivers", str(ctx.exception))

            bad_waiver = self._minimal_config(
                root,
                '[testing]\nprofile = "library"\n'
                '[[testing.waivers]]\ncategory = "usability"\nrationale = ""\n',
            )
            with self.assertRaises(RuntimeError):
                resolve_test_matrix_plan(bad_waiver)

            lines = ['[testing]', 'profile = "library"']
            for cat in CANONICAL_TEST_CATEGORIES:
                lines.append(f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Test fixture waiver."\n')
            ok_cfg = self._minimal_config(root, "\n".join(lines) + "\n")
            profile, gates, waivers = resolve_test_matrix_plan(ok_cfg)
            self.assertEqual(profile, "library")
            self.assertEqual(gates, [])
            self.assertEqual(len(waivers), len(CANONICAL_TEST_CATEGORIES))

    def test_command_driver_budget_regex_and_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._minimal_config(
                root,
                '[testing]\nprofile = "full"\nrequire_explicit_waivers = false\n'
                + "\n".join(
                    f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Skipped in fixture."\n'
                    for c in CANONICAL_TEST_CATEGORIES
                    if c != "smoke"
                )
                + '\n[[testing.gates]]\nid = "smoke_ok"\ncategory = "smoke"\ndriver = "command"\n'
                'cmd = ["{python}", "-c", "print(\'READY\')"]\nstdout_regex = "READY"\nmax_wall_s = 5.0\n',
            )
            report = run_test_matrix(cfg)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["gates"][0]["tests_run"], 1)

            slow_cfg = self._minimal_config(
                root,
                '[testing]\nrequire_explicit_waivers = false\n'
                + "\n".join(
                    f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Skipped."\n'
                    for c in CANONICAL_TEST_CATEGORIES
                    if c != "resilience"
                )
                + '\n[[testing.gates]]\nid = "timeout_probe"\ncategory = "resilience"\ndriver = "command"\n'
                'cmd = ["{python}", "-c", "import time; time.sleep(5)"]\ntimeout_s = 0.2\n',
            )
            with self.assertRaises(RuntimeError) as ctx:
                run_test_matrix(slow_cfg)
            self.assertIn("timed out", str(ctx.exception))

    def test_ctest_driver_rejects_zero_tests_and_accepts_executed_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            bdir.mkdir()
            mock_ctest = root / "mock_ctest.py"
            mock_ctest.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                "if 'empty' in sys.argv:\n    print('No tests were found!!!')\nelse:\n"
                "    print('100% tests passed, 0 tests failed out of 3')\n",
                encoding="utf-8",
            )
            mock_ctest.chmod(mock_ctest.stat().st_mode | stat.S_IXUSR)
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c != "integration"
            )
            bad = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n[[testing.gates]]\nid = "ct_zero"\ncategory = "integration"\n'
                f'driver = "ctest"\nctest_bin = "{mock_ctest}"\nlabel = "empty"\n',
            )
            with self.assertRaises(RuntimeError):
                run_test_matrix(bad, bdir)

            good = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n[[testing.gates]]\nid = "ct_ok"\ncategory = "integration"\n'
                f'driver = "ctest"\nctest_bin = "{mock_ctest}"\nlabel = "core"\nmin_tests = 3\n',
            )
            report = run_test_matrix(good, bdir)
            self.assertEqual(report["gates"][0]["tests_run"], 3)

    def test_python_unittest_and_coverage_drivers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "pkg" / "math_ops.py").write_text(
                "def classify(n: int) -> str:\n"
                "    if n > 0:\n"
                "        return 'pos'\n"
                "    return 'nonpos'\n",
                encoding="utf-8",
            )
            (root / "test_math.py").write_text(
                "import unittest\nfrom pkg.math_ops import classify\n"
                "class T(unittest.TestCase):\n"
                "    def test_pos(self):\n        self.assertEqual(classify(1), 'pos')\n",
                encoding="utf-8",
            )
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c not in ("unit", "coverage")
            )
            cfg_fail = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\ntargets = ["test_math"]\n'
                '[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "python_coverage"\n'
                'scope_dirs = ["pkg"]\ntargets = ["test_math"]\nmin_branch_pct = 90.0\n',
            )
            with self.assertRaises(RuntimeError) as ctx:
                run_test_matrix(cfg_fail, root / "build")
            self.assertIn("branches", str(ctx.exception))

            (root / "test_math.py").write_text(
                "import unittest\nfrom pkg.math_ops import classify\n"
                "class T(unittest.TestCase):\n"
                "    def test_both(self):\n"
                "        self.assertEqual(classify(1), 'pos')\n"
                "        self.assertEqual(classify(0), 'nonpos')\n",
                encoding="utf-8",
            )
            report = run_test_matrix(cfg_fail, root / "build")
            self.assertEqual(report["gates"][1]["details"]["branch_pct"], 100.0)

    def test_python_fuzz_driver_passes_and_rejects_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "fuzz_ok.py").write_text(
                "def run(iterations=10, seed=1):\n    return {'iterations': iterations, 'crashes': 0}\n",
                encoding="utf-8",
            )
            (root / "fuzz_bad.py").write_text(
                "def run(iterations=10, seed=1):\n    return {'iterations': iterations, 'crashes': 1}\n",
                encoding="utf-8",
            )
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c != "fuzz"
            )
            ok = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n[[testing.gates]]\nid = "fz"\ncategory = "fuzz"\n'
                'driver = "python_fuzz"\ntarget = "fuzz_ok:run"\niterations = 25\nmin_iterations = 20\n',
            )
            self.assertEqual(run_test_matrix(ok)["gates"][0]["tests_run"], 25)
            bad = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n[[testing.gates]]\nid = "fz"\ncategory = "fuzz"\n'
                'driver = "python_fuzz"\ntarget = "fuzz_bad:run"\niterations = 25\nmin_iterations = 20\n',
            )
            with self.assertRaises(RuntimeError):
                run_test_matrix(bad)

    def test_static_security_driver_detects_risky_patterns_and_sarif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bad_py = root / "bad.py"
            bad_py.write_text(
                "import subprocess\n"
                "subprocess.run('ls', shell=True)\n"
                "eval('1')\n"
                f"URL = 'ht' + 'tp://insecure.example'\n",
                encoding="utf-8",
            )
            sarif = root / "scan.sarif"
            sarif.write_text(
                json.dumps(
                    {
                        "runs": [
                            {
                                "results": [
                                    {"level": "error", "ruleId": "SEC001", "message": {"text": "Bad sink"}}
                                ]
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c != "security"
            )
            cfg = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n[[testing.gates]]\nid = "sec"\ncategory = "security"\n'
                'driver = "static_security"\nscan_roots = ["bad.py"]\nsarif_files = ["scan.sarif"]\n',
            )
            with self.assertRaises(RuntimeError) as ctx:
                run_test_matrix(cfg)
            msg = str(ctx.exception)
            self.assertIn("shell=True", msg)
            self.assertIn("eval", msg)
            self.assertIn("SARIF error", msg)

    def test_structured_report_driver_formats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "junit.xml").write_text(
                '<testsuite name="s" tests="2" failures="0" errors="0">'
                '<testcase classname="s" name="t1"/>'
                '<testcase classname="s" name="t2"/>'
                '</testsuite>',
                encoding="utf-8",
            )
            (root / "metrics.json").write_text(json.dumps({"latency_ms": 12.0, "throughput": 500.0}), encoding="utf-8")
            (root / "audit.json").write_text(
                json.dumps({"protocol": "WCAG-2.2", "auditor": "QA", "checks_passed": 4, "failures": 0, "status": "PASS"}),
                encoding="utf-8",
            )
            (root / "ok.sarif").write_text(json.dumps({"runs": [{"results": []}]}), encoding="utf-8")
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c not in ("unit", "performance", "security", "accessibility")
            )
            cfg = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n'
                '[[testing.gates]]\nid = "j"\ncategory = "unit"\ndriver = "structured_report"\n'
                'format = "junit_xml"\nreport_file = "junit.xml"\nmin_tests = 2\n'
                '[[testing.gates]]\nid = "m"\ncategory = "performance"\ndriver = "structured_report"\n'
                'format = "metrics_json"\nreport_file = "metrics.json"\n'
                '[testing.gates.max_metrics]\nlatency_ms = 20.0\n'
                '[testing.gates.min_metrics]\nthroughput = 100.0\n'
                '[[testing.gates]]\nid = "s"\ncategory = "security"\ndriver = "structured_report"\n'
                'format = "sarif_json"\nreport_file = "ok.sarif"\n'
                '[[testing.gates]]\nid = "a"\ncategory = "accessibility"\ndriver = "structured_report"\n'
                'format = "audit_json"\nreport_file = "audit.json"\nmin_checks = 4\n',
            )
            for gate in cfg.testing["gates"]:
                write_report_provenance(cfg, root / str(gate["report_file"]), "run-001", gate)
            report = run_test_matrix(cfg)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(len(report["gates"]), 4)
            self.assertEqual(report["gates"][0]["details"]["evidence_level"], "testcase")
            self.assertIn("build_context", report)

    def test_cli_ux_and_accessibility_driver(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            waivers = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES
                if c not in ("usability", "accessibility")
            )
            cfg = self._minimal_config(
                ROOT,
                "",
            ) if False else load_config(root) if False else None
            del cfg
            (root / "cli.py").write_text(
                "import argparse, sys\n"
                "p = argparse.ArgumentParser(description='Plain British tool.')\n"
                "sub = p.add_subparsers(dest='cmd', required=True)\n"
                "sub.add_parser('check', help='Run check.')\n"
                "p.parse_args()\n",
                encoding="utf-8",
            )
            good = self._minimal_config(
                root,
                f'[testing]\n{waivers}\n'
                '[[testing.gates]]\nid = "ux"\ncategory = "usability"\ndriver = "cli_ux_a11y"\n'
                'mode = "usability"\nentrypoint = "cli.py"\nsubcommands = ["check"]\n'
                '[[testing.gates]]\nid = "a11y"\ncategory = "accessibility"\ndriver = "cli_ux_a11y"\n'
                'mode = "accessibility"\nentrypoint = "cli.py"\n',
            )
            self.assertEqual(run_test_matrix(good)["status"], "PASS")

            (root / "cli.py").write_text(
                "import sys\nif '--help' in sys.argv:\n    print('usage: cli\\n\\x1b[31mRed\\x1b[0m')\n    sys.exit(0)\n"
                "print('Unknown command', file=sys.stderr)\nsys.exit(1)\n",
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError) as ctx:
                run_test_matrix(good)
            self.assertIn("ANSI", str(ctx.exception))

    def test_executed_test_closure_rejects_unexecuted_and_mismatched_targets(self) -> None:
        matrix = {
            "gates": [
                {"id": "unit_a", "category": "unit", "status": "PASS", "tests_run": 3},
                {"id": "zero_b", "category": "fuzz", "status": "PASS", "tests_run": 0},
            ]
        }
        verify_executed_test_closure(
            [{"id": "REQ-1", "test_categories": ["unit"], "test_targets": ["unit_a"]}],
            matrix,
        )
        for bad_row in (
            {"id": "REQ-2", "test_categories": ["fuzz"], "test_targets": ["zero_b"]},
            {"id": "REQ-3", "test_categories": ["security"], "test_targets": []},
            {"id": "REQ-4", "test_categories": ["smoke"], "test_targets": ["unit_a"]},
        ):
            with self.subTest(row=bad_row), self.assertRaises(RuntimeError):
                verify_executed_test_closure([bad_row], matrix)

    def test_sanitisers_empty_fails_and_coverage_branch_threshold_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg_empty = self._minimal_config(root, "[sanitisers]\n")
            self.assertEqual(run_sanitisers_check(cfg_empty, root / "build"), 1)

            cfg_allow = self._minimal_config(root, "[sanitisers]\nallow_empty = true\n")
            self.assertEqual(run_sanitisers_check(cfg_allow, root / "build"), 0)

            (root / "tests" / "host").mkdir(parents=True)
            (root / "tests" / "host" / "t.cpp").write_text("int main() { return 0; }\n", encoding="utf-8")
            fake_gcov = root / "fake_gcov.py"
            fake_gcov.write_text(
                "#!/usr/bin/env python3\nimport json, sys\n"
                f"target = '{(root / 'include' / 'a.hpp').resolve()}'\n"
                "payload = {'files': [{'file': target, 'lines': [{'line_number': 1, 'count': 1, "
                "'branches': [{'count': 1}, {'count': 0}]}], 'functions': [{'name': 'f', 'execution_count': 1}]}]}\n"
                "print(json.dumps(payload))\n",
                encoding="utf-8",
            )
            fake_gcov.chmod(fake_gcov.stat().st_mode | stat.S_IXUSR)
            fake_cxx = root / "fake_cxx.py"
            fake_cxx.write_text(
                "#!/usr/bin/env python3\nimport pathlib, stat, sys\n"
                "if '-o' in sys.argv:\n    out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
                "    out.write_text('#!/usr/bin/env python3\\nimport sys\\nsys.exit(0)\\n')\n"
                "    out.chmod(out.stat().st_mode | stat.S_IXUSR)\n",
                encoding="utf-8",
            )
            fake_cxx.chmod(fake_cxx.stat().st_mode | stat.S_IXUSR)
            (root / "include").mkdir()
            (root / "include" / "a.hpp").write_text("int f() { return 0; }\n", encoding="utf-8")
            cfg_cov = self._minimal_config(
                root,
                f'[coverage]\ncompiler = "{fake_cxx}"\ngcov_bin = "{fake_gcov}"\n'
                'min_line_pct = 100.0\nmin_function_pct = 100.0\nmin_branch_pct = 80.0\n',
            )
            self.assertEqual(run_coverage_check(cfg_cov, root / "build"), 1)

    def test_british_english_checker_catches_american_spellings(self) -> None:
        md_issues = check_british_english(
            "README.md",
            "This tool honors behavior and uses a sanitizer.\n",  # uk-compat
            kind="markdown",
        )
        self.assertEqual(len(md_issues), 3)

        py_issues = check_british_english(
            "mod.py",
            "def run_color_check():\n    '''Normalize output.'''\n    return 0\n",  # uk-compat
            kind="python",
        )
        self.assertEqual(len(py_issues), 2)

        sysml_issues = check_british_english(
            "m.sysml",
            "package Demo { doc /* Verify artifacts. */ }\n",  # uk-compat
            kind="sysml",
        )
        self.assertEqual(len(sysml_issues), 1)

        # British adjective 'rigorous' must remain accepted while the US noun is flagged.
        self.assertEqual(check_british_english("ok.md", "Apply rigorous British checks.\n", kind="markdown"), [])
        self.assertEqual(len(check_british_english("bad.md", "Apply rigor.\n", kind="markdown")), 1)  # uk-compat

    def test_proof_timeout_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            smt_dir = root / "smt"
            smt_dir.mkdir()
            (smt_dir / "hang.py").write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
            cfg = self._minimal_config(root, '[proofs]\nsmt_dirs = ["smt"]\ntimeout_s = 0.2\n')
            with self.assertRaises(RuntimeError) as ctx:
                run_smt_proofs(cfg, {"z3": {"python": sys.executable}})
            self.assertIn("timed out", str(ctx.exception))

            # Backward-compatible legacy timeout_sec key remains honoured.  # si-compat
            legacy_cfg = self._minimal_config(root, '[proofs]\nsmt_dirs = ["smt"]\ntimeout_sec = 0.2\n')  # si-compat
            with self.assertRaises(RuntimeError) as ctx_legacy:
                run_smt_proofs(legacy_cfg, {"z3": {"python": sys.executable}})
            self.assertIn("timed out", str(ctx_legacy.exception))

    def test_metric_and_si_unit_enforcement(self) -> None:
        bad_imperial = check_metric_si_units(
            "spec.md",
            "Length is 12 inches at 65 mph and 14.7 psi and 72 \u00b0F.\n",  # si-compat
            kind="markdown",
        )
        self.assertGreaterEqual(len(bad_imperial), 4)

        bad_non_si = check_metric_si_units(
            "physics.md",
            "Budget: 500 kcal, 100 ergs, 1 bar, 760 mmHg, and 512 KiB.\n",  # si-compat
            kind="markdown",
        )
        self.assertGreaterEqual(len(bad_non_si), 5)

        bad_format = check_metric_si_units(
            "cfg.py",
            "timeout_sec = 10  # 10 sec, 64 KB, 15ms, 0.5s\nmass_lbs = 2\n",  # si-compat
            kind="python",
        )
        self.assertGreaterEqual(len(bad_format), 5)

        bad_fstr = check_metric_si_units(
            "fmt.py",
            'msg = f"Done in {elapsed}s"\n',  # si-compat
            kind="python",
        )
        self.assertEqual(len(bad_fstr), 1)

        valid_text = (
            "Elapsed 15 ms, timeout 0.5 s, budget 250 kB, temp 300 K or 25 \u00b0C, "
            "pressure 101.325 kPa, 1 in 10 checks, 1940s era, hex 0x9A.\n"
        )
        self.assertEqual(check_metric_si_units("ok.md", valid_text, kind="markdown"), [])
        self.assertEqual(check_metric_si_units("m.sysml", "attribute len : ISQ::LengthValue; // SI::metre\n", kind="sysml"), [])

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            model = root / "units.sysml"
            model.write_text("package Demo { doc /* Non-SI. */ attribute d : USCustomaryUnits::ft; }\n", encoding="utf-8")  # si-compat
            errs = check_strict_hygiene(root, [model])
            self.assertTrue(any("non-SI unit package" in e for e in errs))

    def test_requirement_granularity_linguistic_and_structural_rules(self) -> None:
        base_toml = (
            "[traceability]\n"
            'impl_roots = ["src"]\n'
            'python_symbol_roots = ["src"]\n'
            'inline_req_roots = ["src"]\n'
            'inline_req_regex = "\\\\bREQ-G-\\\\d+(?:-\\\\d+)?\\\\b"\n'
            'satisfies_id_regex = "\\\\bREQ-G-\\\\d+(?:-\\\\d+)?\\\\b"\n'
            "strict_symbol_component_match = true\n"
            'extensions = [".py"]\n'
            "[granularity]\n"
            "enabled = true\n"
            "max_sentences = 1\n"
            "max_words = 25\n"
            "require_single_shall = true\n"
            "max_conjunctions = 2\n"
            "forbid_and_or = true\n"
            "enforce_ste100_on_requirements = true\n"
            "min_children_per_parent = 2\n"
            "require_leaf_symbol_binding = true\n"
            "forbid_directory_components = true\n"
            "max_components_per_leaf = 1\n"
            "max_symbols_per_leaf = 2\n"
        )
        base_model = (
            "package Demo {\n"
            "  doc /* Demo package. */\n"
            "  requirement def <'REQ-G-001'> ParentRule {\n"
            "    doc /* System shall enforce two cohesive checks. */\n"
            "    @NormativeRef { 'standard' = \"ISO\"; volume = \"1\"; clause = \"1\"; normType = \"shall\"; }\n"
            "  }\n"
            "  requirement def <'REQ-G-001-01'> LeafAlpha :> ParentRule {\n"
            "    doc /* System shall validate alpha input records. */\n"
            "    @NormativeRef { 'standard' = \"ISO\"; volume = \"1\"; clause = \"1.1\"; normType = \"shall\"; }\n"
            "  }\n"
            "  requirement def <'REQ-G-001-02'> LeafBeta :> ParentRule {\n"
            "    doc /* System shall validate beta input records. */\n"
            "    @NormativeRef { 'standard' = \"ISO\"; volume = \"1\"; clause = \"1.2\"; normType = \"shall\"; }\n"
            "  }\n"
            "  verification def V0 {\n"
            "    doc /* Parent trace. */\n"
            '    @VerificationTrace { requirementId = "REQ-G-001"; status = "audited_tcb"; component = "src/a.py, src/b.py"; }\n'
            "  }\n"
            "  verification def V1 {\n"
            "    doc /* Leaf alpha trace. */\n"
            '    @VerificationTrace { requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py"; }\n'
            "  }\n"
            "  verification def V2 {\n"
            "    doc /* Leaf beta trace. */\n"
            '    @VerificationTrace { requirementId = "REQ-G-001-02"; status = "audited_tcb"; component = "src/b.py"; }\n'
            "  }\n"
            "}\n"
        )
        alpha_py = (
            'def fn_a1() -> int:\n    """Alpha one.\n\n    @satisfies REQ-G-001-01\n    """\n    return 1\n'
            'def fn_a2() -> int:\n    """Alpha two.\n\n    @satisfies REQ-G-001-01\n    """\n    return 2\n'
        )
        beta_py = 'def fn_b1() -> int:\n    """Beta one.\n\n    @satisfies REQ-G-001-02\n    """\n    return 1\n'

        def run_case(model_text: str, a_src: str = alpha_py, b_src: str = beta_py) -> dict[str, object]:
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "src").mkdir()
                (root / "src/a.py").write_text(a_src, encoding="utf-8")
                (root / "src/b.py").write_text(b_src, encoding="utf-8")
                model_path = root / "m.sysml"
                model_path.write_text(model_text, encoding="utf-8")
                cfg = self._minimal_config(root, base_toml)
                _, rows = audit_requirements_and_traceability(cfg, [model_path])
                return audit_zero_orphan_code(cfg, rows)

        res = run_case(base_model)
        self.assertEqual(res["granularity"], {"parents": 1, "leaves": 2, "max_leaf_symbols": 2})

        ling_mutations = (
            # Multi-sentence requirement doc.
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall validate alpha records. Second sentence follows.",
            ),
            # Over 25 words.
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall validate every single incoming alpha record against every configured schema rule field range constraint limit threshold boundary condition format code and header flag today.",
            ),
            # Missing 'shall'.
            base_model.replace(
                "System shall validate alpha input records.",
                "System validates alpha input records.",
            ),
            # Duplicate 'shall'.
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall validate alpha records and shall log status.",
            ),
            # Excessive conjunctions (> 2).
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall parse and validate and log or reject alpha records.",
            ),
            # Forbidden 'and/or'.
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall validate alpha and/or beta records.",
            ),
            # Forbidden STE100 modal.
            base_model.replace(
                "System shall validate alpha input records.",
                "System shall validate records that should pass.",
            ),
            # Single-child parent (< 2 children).
            base_model.replace("LeafBeta :> ParentRule", "LeafBeta"),
            # Cyclic parent-child hierarchy.
            base_model.replace("ParentRule {", "ParentRule :> LeafAlpha {"),
            # Leaf owning a directory component.
            base_model.replace(
                'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py";',
                'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src";',
            ),
            # Leaf owning > 1 component file.
            base_model.replace(
                'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py";',
                'requirementId = "REQ-G-001-01"; status = "audited_tcb"; component = "src/a.py, src/b.py";',
            ),
        )
        for bad_model in ling_mutations:
            with self.subTest(bad_model=bad_model[:100]), self.assertRaises(RuntimeError):
                run_case(bad_model)

        # Symbol citing a non-leaf parent requirement must fail closed.
        parent_citing = (
            'def fn_a1() -> int:\n    """Bad.\n\n    @satisfies REQ-G-001\n    """\n    return 1\n'
            'def fn_a2() -> int:\n    """Alpha two.\n\n    @satisfies REQ-G-001-01\n    """\n    return 2\n'
        )
        with self.assertRaises(RuntimeError):
            run_case(base_model, a_src=parent_citing)

        # Leaf exceeding max_symbols_per_leaf (2) must fail closed.
        too_many = (
            alpha_py
            + 'def fn_a3() -> int:\n    """Alpha three.\n\n    @satisfies REQ-G-001-01\n    """\n    return 3\n'
        )
        with self.assertRaises(RuntimeError):
            run_case(base_model, a_src=too_many)


class VerificationIntegrityRegressionTests(unittest.TestCase):
    def _cfg(self, root: pathlib.Path, body: str):
        (root / "vanguard.toml").write_text(body, encoding="utf-8")
        return load_config(root)

    def _waivers_except(self, *active: str) -> str:
        return "\n".join(
            f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
            for c in CANONICAL_TEST_CATEGORIES
            if c not in active
        )

    def test_python_unittest_and_coverage_reject_skipped_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "pkg" / "m.py").write_text("def add(x: int) -> int:\n    return x + 1\n", encoding="utf-8")
            (root / "t_skip.py").write_text(
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    @unittest.skip('skipped')\n"
                "    def test_only_skip(self):\n        pass\n",
                encoding="utf-8",
            )
            (root / "t_mixed.py").write_text(
                "import unittest\nfrom pkg.m import add\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n        self.assertEqual(add(1), 2)\n"
                "    @unittest.skip('skipped')\n"
                "    def test_skip(self):\n        pass\n",
                encoding="utf-8",
            )
            waivers = self._waivers_except("unit", "coverage")
            cfg_skip = self._cfg(
                root,
                f'[testing]\n{waivers}\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\n'
                'targets = ["t_skip"]\nmin_tests = 1\n'
                '[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "python_coverage"\n'
                'scope_dirs = ["pkg"]\ntargets = ["t_skip"]\nmin_line_pct = 0.0\nmin_function_pct = 0.0\nmin_branch_pct = 0.0\n',
            )
            with self.assertRaisesRegex(RuntimeError, "passed 0 unit tests"):
                run_test_matrix(cfg_skip)

            cfg_cov_skip = self._cfg(
                root,
                f'[testing]\n{self._waivers_except("coverage")}\n'
                '[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "python_coverage"\n'
                'scope_dirs = ["pkg"]\ntargets = ["t_skip"]\nmin_line_pct = 0.0\nmin_function_pct = 0.0\nmin_branch_pct = 0.0\n',
            )
            with self.assertRaisesRegex(RuntimeError, "passed 0 tests"):
                run_test_matrix(cfg_cov_skip)

            cfg_mixed_ok = self._cfg(
                root,
                f'[testing]\n{self._waivers_except("unit")}\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\n'
                'targets = ["t_mixed"]\nmin_tests = 1\n',
            )
            rep = run_test_matrix(cfg_mixed_ok)
            self.assertEqual(rep["gates"][0]["tests_run"], 1)
            self.assertEqual(rep["gates"][0]["details"]["passed"], 1)
            self.assertEqual(rep["gates"][0]["details"]["skipped"], 1)
            verify_executed_test_closure([{"id": "R1", "test_categories": ["unit"], "test_targets": ["u"]}], rep)

            cfg_mixed_fail = self._cfg(
                root,
                f'[testing]\n{self._waivers_except("unit")}\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "python_unittest"\n'
                'targets = ["t_mixed"]\nmin_tests = 2\n',
            )
            with self.assertRaisesRegex(RuntimeError, "passed 1 unit tests"):
                run_test_matrix(cfg_mixed_fail)

            all_skipped_report = {
                "gates": [{"id": "u", "category": "unit", "status": "PASS", "tests_run": 1, "details": {"passed": 0}}]
            }
            with self.assertRaises(RuntimeError):
                verify_executed_test_closure([{"id": "R1", "test_categories": ["unit"], "test_targets": ["u"]}], all_skipped_report)

    def test_junit_xml_case_level_and_summary_policy(self) -> None:
        def run_junit(xml: str, extra: str = "", min_tests: int = 1):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "j.xml").write_text(xml, encoding="utf-8")
                cfg = self._cfg(
                    root,
                    f'[testing]\n{self._waivers_except("unit")}\n'
                    '[[testing.gates]]\nid = "j"\ncategory = "unit"\ndriver = "structured_report"\n'
                    f'format = "junit_xml"\nreport_file = "j.xml"\nmin_tests = {min_tests}\n{extra}',
                )
                write_report_provenance(cfg, root / "j.xml", "r1", cfg.testing["gates"][0])
                return run_test_matrix(cfg)

        # All-skipped testcase fails.
        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" skipped="1" failures="0" errors="0"><testcase name="a"><skipped/></testcase></testsuite>')

        # Failing testcase hidden behind zero suite failures fails.
        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" failures="0" errors="0"><testcase name="a"><failure>boom</failure></testcase></testsuite>')

        # Nested parent and child reporting the same single passing case earn 1 credit.
        nested = (
            '<testsuites tests="1" failures="0" errors="0">'
            '<testsuite name="parent" tests="1" failures="0" errors="0">'
            '<testsuite name="child" tests="1" failures="0" errors="0">'
            '<testcase name="only"/>'
            '</testsuite></testsuite></testsuites>'
        )
        rep = run_junit(nested, min_tests=1)
        self.assertEqual(rep["gates"][0]["tests_run"], 1)
        self.assertEqual(rep["gates"][0]["details"]["evidence_level"], "testcase")
        with self.assertRaises(RuntimeError):
            run_junit(nested, min_tests=2)

        # Summary-only fails by default, passes only with explicit opt-in, and rejects all-skipped.
        summary_xml = '<testsuite name="s" tests="2" failures="0" errors="0"/>'
        with self.assertRaisesRegex(RuntimeError, "no <testcase> records"):
            run_junit(summary_xml, min_tests=2)
        rep_sum = run_junit(summary_xml, extra="allow_summary_only = true\n", min_tests=2)
        self.assertEqual(rep_sum["gates"][0]["details"]["evidence_level"], "summary_only")
        with self.assertRaises(RuntimeError):
            run_junit('<testsuite name="s" tests="1" skipped="1" failures="0" errors="0"/>', extra="allow_summary_only = true\n")

    def test_isolated_peak_memory_across_gate_orders(self) -> None:
        big_cmd = '["{python}", "-c", "a = bytearray(64*1024*1024); a[0]=1; a[-1]=1"]'
        small_cmd = '["{python}", "-c", "pass"]'
        limit_kb = 35000
        for order in (("big", "small"), ("small", "big")):
            with self.subTest(order=order), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                first_cmd = big_cmd if order[0] == "big" else small_cmd
                second_cmd = big_cmd if order[1] == "big" else small_cmd
                cfg = self._cfg(
                    root,
                    f'[testing]\n{self._waivers_except("performance", "smoke")}\n'
                    f'[[testing.gates]]\nid = "{order[0]}"\ncategory = "performance"\ndriver = "command"\n'
                    f'cmd = {first_cmd}\nmax_rss_kb = {limit_kb}\n'
                    f'[[testing.gates]]\nid = "{order[1]}"\ncategory = "smoke"\ndriver = "command"\n'
                    f'cmd = {second_cmd}\nmax_rss_kb = {limit_kb}\n',
                )
                with self.assertRaisesRegex(RuntimeError, "Gate 'big' exceeded RSS budget"):
                    run_test_matrix(cfg)

                # Verify the small gate passes cleanly immediately after a large allocation.
                cfg_big_unlimited = self._cfg(
                    root,
                    f'[testing]\n{self._waivers_except("performance", "smoke")}\n'
                    f'[[testing.gates]]\nid = "{order[0]}"\ncategory = "performance"\ndriver = "command"\n'
                    f'cmd = {first_cmd}\n' + (f'max_rss_kb = {limit_kb}\n' if order[0] == "small" else '') +
                    f'[[testing.gates]]\nid = "{order[1]}"\ncategory = "smoke"\ndriver = "command"\n'
                    f'cmd = {second_cmd}\n' + (f'max_rss_kb = {limit_kb}\n' if order[1] == "small" else ''),
                )
                rep = run_test_matrix(cfg_big_unlimited)
                by_id = {g["id"]: g for g in rep["gates"]}
                self.assertGreater(by_id["big"]["max_rss_kb"], limit_kb)
                self.assertLess(by_id["small"]["max_rss_kb"], limit_kb)

        # Verify supervisor isolation for coverage/sanitisers gate wrapper.
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg_sup = self._cfg(root, "[sanitisers]\nallow_empty = true\n")
            rc, _elapsed, peak_rss, _tail = _run_gate_in_supervisor("sanitisers", cfg_sup, root / "build", 10.0)
            self.assertEqual(rc, 0)
            self.assertLess(peak_rss, 35000)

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

        # Zero-branch file reports branch_pct=None and passes branch floor.
        summary = _build_coverage_summary("include", {("include/a.hpp", 1): 1}, {("include/a.hpp", "f"): 1}, {})
        self.assertIsNone(summary["branch_pct"])
        self.assertIsNone(summary["per_file"]["include/a.hpp"]["branch_pct"])  # type: ignore[index]
        self.assertEqual(_check_per_file_thresholds(summary["per_file"], 100.0, 100.0), 0)  # type: ignore[arg-type]

        # 2000/2001 fails both aggregate and per-file 100% gates despite 100.0% display rounding.
        near_full = {
            "lines_covered": 2000, "lines_total": 2001, "line_pct": 100.0,
            "functions_covered": 10, "functions_total": 10, "function_pct": 100.0,
            "branches_covered": 0, "branches_total": 0, "branch_pct": None,
        }
        self.assertEqual(_check_aggregate_thresholds(near_full, {"min_line_pct": 100.0, "min_function_pct": 100.0}), 1)
        self.assertEqual(_check_per_file_thresholds({"include/a.hpp": near_full}, 100.0, 100.0), 1)
        with self.assertRaises(RuntimeError):
            _check_python_coverage_thresholds("cov", {"min_line_pct": 100.0, "min_function_pct": 100.0, "min_branch_pct": 0.0}, near_full)

    def test_metrics_json_rejects_nan_infinity_booleans_and_inverted_bounds(self) -> None:
        def run_metrics(payload: str, min_m: str = "", max_m: str = "", extra: str = ""):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                (root / "m.json").write_text(payload, encoding="utf-8")
                toml = (
                    f'[testing]\n{self._waivers_except("performance")}\n'
                    '[[testing.gates]]\nid = "m"\ncategory = "performance"\ndriver = "structured_report"\n'
                    f'format = "metrics_json"\nreport_file = "m.json"\n{extra}'
                )
                if min_m:
                    toml += f"\n[testing.gates.min_metrics]\n{min_m}\n"
                if max_m:
                    toml += f"\n[testing.gates.max_metrics]\n{max_m}\n"
                cfg = self._cfg(root, toml)
                write_report_provenance(cfg, root / "m.json", "r1", cfg.testing["gates"][0])
                return run_test_matrix(cfg)

        # Valid inclusive interval [1, 5].
        self.assertEqual(run_metrics('{"x": 1}', min_m="x = 1", max_m="x = 5")["gates"][0]["tests_run"], 2)
        self.assertEqual(run_metrics('{"x": 5}', min_m="x = 1", max_m="x = 5")["gates"][0]["tests_run"], 2)
        for bad in (
            '{"x": 0.99}',
            '{"x": 5.01}',
            '{"x": "NaN"}',
            '{"x": NaN}',
            '{"x": Infinity}',
            '{"x": -Infinity}',
            '{"x": true}',
            '{"x": null}',
            '{}',
        ):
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
            report_path = root / "audit.json"
            report_path.write_text(
                json.dumps({"protocol": "QA", "auditor": "bot", "checks_passed": 1, "failures": 0, "status": "PASS"}),
                encoding="utf-8",
            )
            cfg_body = (
                f'[testing]\n{self._waivers_except("accessibility")}\n'
                '[[testing.gates]]\nid = "a"\ncategory = "accessibility"\ndriver = "structured_report"\n'
                'format = "audit_json"\nreport_file = "audit.json"\nmin_checks = 1\n'
            )
            cfg = self._cfg(root, cfg_body)
            # Missing provenance fails closed.
            with self.assertRaisesRegex(RuntimeError, "missing report provenance"):
                run_test_matrix(cfg)

            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            self.assertEqual(run_test_matrix(cfg)["status"], "PASS")

            # Strict run ID mismatch fails; cached policy allows reuse when digests match.
            cfg_strict = self._cfg(root, cfg_body + 'expected_run_id = "rev-b"\n')
            write_report_provenance(cfg_strict, report_path, "rev-a", cfg_strict.testing["gates"][0])
            with self.assertRaisesRegex(RuntimeError, "run identifier mismatch"):
                run_test_matrix(cfg_strict)
            cfg_cached = self._cfg(root, cfg_body + 'reuse_policy = "cached"\nexpected_run_id = "rev-b"\n')
            write_report_provenance(cfg_cached, report_path, "rev-a", cfg_cached.testing["gates"][0])
            self.assertEqual(run_test_matrix(cfg_cached)["status"], "PASS")

            # Altered report bytes fail with report digest mismatch.
            report_path.write_text(report_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "report digest mismatch"):
                run_test_matrix(cfg_cached)

            # Restore report bytes and modify source file -> source digest mismatch.
            report_path.write_text(
                json.dumps({"protocol": "QA", "auditor": "bot", "checks_passed": 1, "failures": 0, "status": "PASS"}),
                encoding="utf-8",
            )
            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            (root / "src.py").write_text("VALUE = 2\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "source digest mismatch"):
                run_test_matrix(cfg)

            # Re-stamp, then change config -> configuration digest mismatch.
            write_report_provenance(cfg, report_path, "rev-a", cfg.testing["gates"][0])
            cfg_changed = self._cfg(root, cfg_body.replace("min_checks = 1", "min_checks = 2"))
            with self.assertRaisesRegex(RuntimeError, "configuration digest mismatch"):
                run_test_matrix(cfg_changed)


if __name__ == "__main__":
    unittest.main()
