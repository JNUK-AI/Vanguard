"""Integration and regression tests for test_matrix, British English, and hardened gates."""

from __future__ import annotations

import json
import pathlib
import stat
import subprocess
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
            self.assertEqual(report["gates"][0]["tests_run"], 0)
            self.assertEqual(report["gates"][0]["details"]["count_source"], "exit_code_only")
            self.assertEqual(report["gates"][0]["details"]["check_mode"], "exit_only")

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

    def test_fuzz_completeness_assertions_and_zero_cov(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            fdir = root / "tests" / "fuzz"
            bdir.mkdir(parents=True)
            fdir.mkdir(parents=True)
            (fdir / "f1.cpp").write_text("int LLVMFuzzerTestOneInput(const char*, long) { return 0; }\n", encoding="utf-8")
            (fdir / "f2.cpp").write_text("#include <cassert>\nint main() { assert(1); return 0; }\n", encoding="utf-8")
            mock_cc = root / "mock_cc.py"
            mock_cc.write_text(
                "#!/usr/bin/env python3\nimport pathlib, stat, sys\n"
                "out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
                "out.write_text('#!/usr/bin/env python3\\nimport sys; print(\"Done 5 runs\\\\ncov: 0\", file=sys.stderr)\\n', encoding='utf-8')\n"
                "out.chmod(out.stat().st_mode | stat.S_IXUSR)\n",
                encoding="utf-8",
            )
            mock_cc.chmod(mock_cc.stat().st_mode | stat.S_IXUSR)
            for extra, src in (
                ('require_all_fuzz_glob = "tests/fuzz/*.cpp"\n', "tests/fuzz/f1.cpp"),
                ("require_fuzz_assertions = true\n", "tests/fuzz/f1.cpp"),
                ("require_fuzz_assertions = true\n", "tests/fuzz/f2.cpp"),
            ):
                cfg = self._minimal_config(
                    root,
                    f'[sanitisers]\ncompiler = "{mock_cc}"\n{extra}'
                    f'[[sanitisers.fuzz_targets]]\nname = "ft"\nsource = "{src}"\n',
                )
                self.assertEqual(run_sanitisers_check(cfg, bdir), 1)

    def test_command_gtest_count_and_native_cli_probes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            bdir.mkdir()
            waivers_u = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES if c != "unit"
            )
            bad_gtest = self._minimal_config(
                root,
                f'[testing]\n{waivers_u}\n[[testing.gates]]\nid = "g_bad"\ncategory = "unit"\ndriver = "command"\n'
                'cmd = ["{python}", "-c", "print(\'[  PASSED  ] 1 test.\')"]\ntests_run = 3\n',
            )
            with self.assertRaisesRegex(RuntimeError, "exceeds GoogleTest passed"):
                run_test_matrix(bad_gtest, bdir)
            native_cli = bdir / "demo_cli"
            native_cli.write_text(
                "#!/usr/bin/env python3\nimport sys\n"
                "a = sys.argv[1] if len(sys.argv) > 1 else '--help'\n"
                "if a in ('--help', 'status'):\n    print('Usage: demo_cli <status|--help>')\n    sys.exit(0)\n"
                "print('[ERROR] unknown command', file=sys.stderr)\nsys.exit(2)\n",
                encoding="utf-8",
            )
            native_cli.chmod(native_cli.stat().st_mode | stat.S_IXUSR)
            waivers_a = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES if c not in {"usability", "accessibility"}
            )
            native_cfg = self._minimal_config(
                root,
                f'[testing]\n{waivers_a}\n'
                '[[testing.gates]]\nid = "ux"\ncategory = "usability"\ndriver = "cli_ux_a11y"\n'
                'mode = "usability"\nentrypoint = "{build_dir}/demo_cli"\n'
                '[[testing.gates]]\nid = "a11y"\ncategory = "accessibility"\ndriver = "cli_ux_a11y"\n'
                'mode = "accessibility"\nentrypoint = "{build_dir}/demo_cli"\nextra_probes = [["status"]]\n',
            )
            self.assertEqual(run_test_matrix(native_cfg, bdir)["gates"][1]["tests_run"], 3)

    def _run_single_unit_command(self, root: pathlib.Path, body: str) -> dict[str, object]:
        waivers_u = "\n".join(
            f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
            for c in CANONICAL_TEST_CATEGORIES if c != "unit"
        )
        return run_test_matrix(self._minimal_config(root, f'[testing]\n{waivers_u}\n{body}\n'))

    def test_command_driver_enforces_measured_test_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "measured test-count evidence"):
                self._run_single_unit_command(
                    root,
                    '[[testing.gates]]\nid = "no-tests"\ncategory = "unit"\ndriver = "command"\n'
                    'cmd = ["{python}", "-c", "pass"]\nmin_tests = 10\n',
                )
            rx = 'tests_run_regex = "RAN=(\\\\d+)"\nmin_tests = 10\n'
            with self.assertRaisesRegex(RuntimeError, "ran 9 tests"):
                self._run_single_unit_command(
                    root, f'[[testing.gates]]\nid = "m9"\ncategory = "unit"\ndriver = "command"\ncmd = ["{{python}}", "-c", "print(\'RAN=9\')"]\n{rx}'
                )
            for n in (10, 11):
                rep = self._run_single_unit_command(
                    root, f'[[testing.gates]]\nid = "m{n}"\ncategory = "unit"\ndriver = "command"\ncmd = ["{{python}}", "-c", "print(\'RAN={n}\')"]\n{rx}'
                )
                self.assertEqual(rep["gates"][0]["tests_run"], n)
                self.assertEqual(rep["gates"][0]["details"]["count_source"], "tests_run_regex")
                self.assertTrue(rep["gates"][0]["details"]["measured_tests"])
            with self.assertRaisesRegex(RuntimeError, "exceeds measured count"):
                self._run_single_unit_command(
                    root,
                    '[[testing.gates]]\nid = "decl"\ncategory = "unit"\ndriver = "command"\n'
                    'cmd = ["{python}", "-c", "print(\'RAN=2\')"]\ntests_run_regex = "RAN=(\\\\d+)"\ntests_run = 5\n',
                )

    def test_command_driver_rejects_bad_regex_and_unmeasured_resilience(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for bad_out, rx_bad in (("NO_COUNT", "RAN=(\\\\d+)"), ("RAN=0", "RAN=(-?\\\\d+)"), ("RAN=-3", "RAN=(-?\\\\d+)"), ("RAN=abc", "RAN=(\\\\w+)")):
                with self.subTest(bad_out=bad_out), self.assertRaises(RuntimeError):
                    self._run_single_unit_command(
                        root, f'[[testing.gates]]\nid = "bad"\ncategory = "unit"\ndriver = "command"\ncmd = ["{{python}}", "-c", "print(\'{bad_out}\')"]\ntests_run_regex = "{rx_bad}"\n'
                    )
            for bad_rx in ("[unclosed", "RAN=\\\\d+"):
                with self.subTest(bad_rx=bad_rx), self.assertRaises(RuntimeError):
                    self._run_single_unit_command(
                        root, f'[[testing.gates]]\nid = "rx"\ncategory = "unit"\ndriver = "command"\ncmd = ["{{python}}", "-c", "print(\'RAN=1\')"]\ntests_run_regex = "{bad_rx}"\n'
                    )
            waivers_s = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES if c != "smoke"
            )
            smoke_rep = run_test_matrix(self._minimal_config(
                root,
                f'[testing]\n{waivers_s}\n[[testing.gates]]\nid = "sm"\ncategory = "smoke"\n'
                'driver = "command"\ncmd = ["{python}", "-c", "pass"]\nexpected_exit_code = 0\n',
            ))
            self.assertEqual(smoke_rep["gates"][0]["tests_run"], 0)
            self.assertEqual(smoke_rep["gates"][0]["details"]["check_mode"], "exit_only")
            verify_executed_test_closure([{"id": "R1", "test_categories": ["smoke"], "test_targets": ["sm"]}], smoke_rep)
            waivers_r = "\n".join(
                f'[[testing.waivers]]\ncategory = "{c}"\nrationale = "Fixture."\n'
                for c in CANONICAL_TEST_CATEGORIES if c != "resilience"
            )
            with self.assertRaisesRegex(RuntimeError, "measured executed-test count enforcement"):
                run_test_matrix(self._minimal_config(
                    root,
                    f'[testing]\nrequire_resilience_rollback_gates = true\n{waivers_r}\n'
                    '[[testing.gates]]\nid = "fi"\ncategory = "resilience"\ndriver = "command"\n'
                    'fault_injection = true\ntests_run = 3\ncmd = ["{python}", "-c", "pass"]\n',
                ))


class CTestReuseTests(unittest.TestCase):
    def setUp(self):
        from vanguard.config import VanguardConfig
        from vanguard import ctest_evidence
        self.ev = ctest_evidence
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = pathlib.Path(work.name).resolve()
        self.build = self.root / "build"
        self.build.mkdir()
        self.binary = self.build / "compiler"
        self.binary.write_bytes(b"v1")
        self.gate = dict(id="boot", category="smoke", driver="ctest", label="^live$", min_tests=1)
        policy = {"gates": ["boot"], "inputs": ["build/compiler"], "outputs": ["dashboard.html"]}
        self.config = VanguardConfig(self.root, self.root / "vanguard.toml",
                                     {"custom": {"ctest_reuse": policy}, "testing": {"gates": [self.gate]}})
        self.inventory = self.build / "CTestTestfile.cmake"
        self.inventory.write_text(f'add_test(boot "{sys.executable}" "-c" "print(42)")\n'
                                  'set_tests_properties(boot PROPERTIES LABELS "live")\n')
        self.token = self.ev.record(self.config, self.build, "^other$")
        self.assertTrue(self.token)

    def reuse(self):
        return self.ev.verified(self.config, self.build, self.token)

    def test_positive_and_tampered(self):
        (self.root / "dashboard.html").write_text("generated")
        row = self.reuse()["boot"]
        self.assertEqual((row["status"], row["tests_run"]), ("PASS", 1))
        path = pathlib.Path(row["details"]["summary_path"])
        path.write_bytes(path.read_bytes() + b" ")
        self.assertFalse(self.reuse())
        path.unlink()
        self.assertFalse(self.reuse())

    def test_context(self):
        for file in (self.binary, self.inventory, self.root / "source"):
            original = file.read_bytes() if file.exists() else None
            file.write_bytes((original or b"") + b"\n")
            self.assertFalse(self.reuse())
            if original is None:
                file.unlink()
            else:
                file.write_bytes(original)
        self.config.config_path.write_text("changed=true")
        self.assertFalse(self.reuse())
        self.config.config_path.unlink()
        self.gate["min_tests"] = 2
        self.assertFalse(self.reuse())

    def test_fallback(self):
        from unittest.mock import patch
        import os
        with patch.dict(os.environ, {"VANGUARD_CTEST_SESSION": "different-invocation"}):
            self.assertFalse(self.reuse())
        with patch.dict(os.environ, {"CTEST_PARALLEL_LEVEL": "29"}):
            self.assertFalse(self.reuse())
        for bad in ("", "bad", "../unknown", self.token + "0"):
            self.assertFalse(self.ev.verified(self.config, self.build, bad))
        self.assertFalse(self.ev.verified(self.config, self.root, self.token))

    def test_failed_capture(self):
        self.inventory.write_text('add_test(boot "unavailable-executable")\n')
        with self.assertRaises(subprocess.CalledProcessError):
            self.ev.record(self.config, self.build, "^other$")

    def test_ineligible(self):
        for extra in ({"max_wall_s": 1}, {"max_rss_kb": 1}, {"driver": "command"},
                      {"category": "performance"}, {"build_dir": "build-cov"}, {"min_tests": 2}):
            self.assertFalse(self.ev.eligible({**self.gate, **extra}))

    def test_matrix_consumption_and_fallback(self):
        from unittest.mock import patch
        from vanguard import test_matrix as matrix
        plan = ("cli_tool", [self.gate], [])
        with patch.object(matrix, "resolve_test_matrix_plan", return_value=plan):
            report = matrix.run_test_matrix(self.config, self.build, ctest_receipt=self.token)
            row, = report["gates"]
            self.assertTrue(row["details"]["reused"])
            self.assertTrue(self.ev.current(self.config, self.build, [row]))
            self.assertFalse(self.ev.current(self.config, self.build, [{**row, "tests_run": 2}]))
            manifest = json.loads((self.build / "verification/run_manifest.json").read_text())
            self.assertIn(self.token.split(":")[0], manifest["artefacts"])
            self.binary.write_bytes(b"v2")
            self.assertFalse(self.ev.current(self.config, self.build, [row]))
            fresh = matrix.run_test_matrix(self.config, self.build, ctest_receipt=self.token)
            self.assertEqual(fresh["gates"][0]["details"], {"label": "^live$"})

    def test_inventory_and_missing_evidence(self):
        self.inventory.write_text(self.inventory.read_text() +
                                  'add_test(second "unused")\nset_tests_properties(second PROPERTIES LABELS "live")\n')
        self.assertFalse(self.reuse())
        self.assertFalse(self.ev.snapshot(self.config, self.build)[0])
        self.config.raw["custom"].clear()
        self.assertFalse(self.reuse())

    def test_incomplete_xml(self):
        xml = '<testsuite tests="1" failures="0" skipped="0" disabled="0">' \
              '<testcase name="boot" time="2" status="run"/></testsuite>'
        self.assertEqual(self.ev.passing_cases(xml.encode()), {"boot": 2.0})
        for old, new in [('status="run"', 'status="notrun"'), ('tests="1"', 'tests="2"'),
                         ('time="2"', 'time="nan"'), ('time="2"', 'time="-1"'),
                         ('/>', '><skipped/></testcase>'), ('/>', '><failure/></testcase>'),
                         ('/>', '/><testcase name="boot" status="run" time="2"/>')]:
            self.assertFalse(self.ev.passing_cases(xml.replace(old, new).encode()))


class BootstrapEvidenceTests(unittest.TestCase):
    def test_dependency_and_object_identity(self):
        from vanguard.object_evidence import ObjectEvidence
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "main.cpp"
            header = root / "include.hpp"
            obj = root / "unit.o"
            dep = root / "unit.d"
            src.write_text('#include "include.hpp"')
            header.write_text("first")
            dep.write_text(f"{obj}: {src} {header}\\\n  {header}\n")
            obj.write_bytes(b"compiled")
            def cache(key="stage2"):
                return ObjectEvidence(root / "cache", [key], [src, header])
            first = cache()
            self.assertFalse(first.restore(src, obj))
            first.store(src, obj, dep)
            obj.unlink()
            self.assertTrue(cache().restore(src, obj))
            self.assertEqual(obj.read_bytes(), b"compiled")
            self.assertFalse(cache("stage3").restore(src, obj))
            header.write_text("other")
            self.assertFalse(cache().restore(src, obj))
            header.write_text("first")
            src.write_text("different")
            self.assertFalse(cache().restore(src, obj))
            src.write_text('#include "include.hpp"')
            for item in (root / "cache").rglob("*.o"):
                item.write_bytes(b"damaged")
            self.assertFalse(cache().restore(src, obj))
            for item in (root / "cache").rglob("*.json"):
                item.write_text("{")
            self.assertFalse(cache().restore(src, obj))

    def test_missing_inputs_and_shadowing(self):
        from vanguard.object_evidence import ObjectEvidence
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src, obj, dep = (root / name for name in ("main.cpp", "a.o", "a.d"))
            src.write_text("source")
            obj.write_bytes(b"object")
            cache = ObjectEvidence(root / "cache", [], [src])
            for invalid in ("", "broken", f"{obj}: {src} missing.hpp", f"{obj}: "):
                dep.write_text(invalid)
                cache.store(src, obj, dep)
                self.assertFalse(cache.restore(src, obj))
            dep.write_text(f"{obj}: {src}")
            cache.store(src, obj, dep)
            shadow = root / "shadow.hpp"
            shadow.touch()
            changed = ObjectEvidence(root / "cache", [], [src, shadow])
            self.assertFalse(changed.restore(src, obj))


if __name__ == "__main__":
    unittest.main()
