"""Negative verification fixtures paired with valid controls across Vanguard gates.

Solver timeout and inconclusive tests in this module use simulated local executables
and remain distinct from live Z3, TLC, or ESBMC integration verification.
"""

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
from vanguard.config_schema import ManifestSchemaError
from vanguard.proofs import run_smt_proofs, run_tla_checks, verify_executed_proofs
from vanguard.test_matrix import CANONICAL_TEST_CATEGORIES, run_test_matrix, write_report_provenance
from vanguard.toolchain import sha256_file, verify_toolchain_lock
from vanguard.traceability import audit_requirements_and_traceability, audit_zero_orphan_code


def _waivers_except(*kept: str) -> str:
    kept_set = set(kept)
    return "\n".join(
        f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Excluded in fixture."\n'
        for cat in CANONICAL_TEST_CATEGORIES
        if cat not in kept_set
    )


def _write_exec(path: pathlib.Path, source: str) -> pathlib.Path:
    path.write_text(source, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


class NegativeVerificationTests(unittest.TestCase):
    """Verify each negative verification fixture fails for its intended diagnostic."""

    def _cfg(self, root: pathlib.Path, body: str):
        (root / "vanguard.toml").write_text(body, encoding="utf-8")
        return load_config(root)

    def test_matrix_command_min_tests_and_coverage_threshold_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            waivers_u = _waivers_except("unit")
            bad_cmd = self._cfg(
                root,
                f'[testing]\n{waivers_u}\n[[testing.gates]]\nid = "u"\ncategory = "unit"\n'
                'driver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 2\n',
            )
            with self.assertRaisesRegex(RuntimeError, "measured test-count evidence"):
                run_test_matrix(bad_cmd)
            good_cmd = self._cfg(
                root,
                f'[testing]\n{waivers_u}\n[[testing.gates]]\nid = "u"\ncategory = "unit"\n'
                'driver = "command"\ncmd = ["{python}", "-c", "print(\'OK=2\')"]\n'
                'tests_run_regex = "OK=(\\\\d+)"\nmin_tests = 2\n',
            )
            self.assertEqual(run_test_matrix(good_cmd)["gates"][0]["tests_run"], 2)

            (root / "pkg").mkdir()
            (root / "pkg" / "mod.py").write_text("def f(x):\n    if x:\n        return 1\n    return 0\n", encoding="utf-8")
            (root / "t_cov.py").write_text(
                "import unittest\nfrom pkg.mod import f\n"
                "class T(unittest.TestCase):\n    def test_one(self): self.assertEqual(f(True), 1)\n",
                encoding="utf-8",
            )
            waivers_c = _waivers_except("coverage")
            bad_cov = self._cfg(
                root,
                f'[testing]\n{waivers_c}\n[[testing.gates]]\nid = "c"\ncategory = "coverage"\n'
                'driver = "python_coverage"\nscope_dirs = ["pkg"]\ntargets = ["t_cov"]\n'
                'min_line_pct = 90.0\nmin_function_pct = 100.0\nmin_branch_pct = 100.0\n',
            )
            with self.assertRaisesRegex(RuntimeError, "coverage below threshold"):
                run_test_matrix(bad_cov, root / "b1")
            good_cov = self._cfg(
                root,
                f'[testing]\n{waivers_c}\n[[testing.gates]]\nid = "c"\ncategory = "coverage"\n'
                'driver = "python_coverage"\nscope_dirs = ["pkg"]\ntargets = ["t_cov"]\n'
                'min_line_pct = 75.0\nmin_function_pct = 100.0\nmin_branch_pct = 50.0\n',
            )
            self.assertEqual(run_test_matrix(good_cov, root / "b2")["status"], "PASS")

    def test_traceability_missing_impl_and_orphan_requirement_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "mod.py").write_text("# traced\n", encoding="utf-8")
            model = root / "m.sysml"
            good_text = (
                "package P { doc /* Doc. */\n"
                "  requirement def <'R1'> Req1 {\n"
                "    doc /* Tool shall validate input. */\n"
                '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1"; normType = "shall"; }\n'
                "  }\n"
                "  verification def V1 { doc /* Trace. */\n"
                '    @VerificationTrace { requirementId = "R1"; status = "audited_tcb"; component = "mod.py"; '
                'smtProof = ""; bmcProof = ""; tlaModel = ""; runtimeTest = ""; }\n'
                "  }\n"
                "}\n"
            )
            model.write_text(good_text, encoding="utf-8")
            cfg = self._cfg(root, '[traceability]\nextensions = [".py"]\n')
            _, rows = audit_requirements_and_traceability(cfg, [model])
            audit_zero_orphan_code(cfg, rows)

            # Missing implementation component reference.
            model.write_text(good_text.replace('component = "mod.py"', 'component = "missing.py"'), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "traceability audit failed"):
                audit_requirements_and_traceability(cfg, [model])

            # Orphaned requirement with no verification trace.
            model.write_text(
                good_text.replace(
                    "  verification def V1",
                    "  requirement def <'R2'> Req2 { doc /* Tool shall log faults. */\n"
                    '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "2"; normType = "shall"; }\n  }\n'
                    "  verification def V1",
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "traceability audit failed"):
                audit_requirements_and_traceability(cfg, [model])

    def test_formal_proof_unexecuted_reference_pair(self) -> None:
        rows = [{"id": "REQ-1", "status": "verified", "proofs": ["verification/smt/p.py"]}]
        with self.assertRaisesRegex(RuntimeError, "unexecuted proof artefacts"):
            verify_executed_proofs(rows, set())
        verify_executed_proofs(rows, {"verification/smt/p.py"})

    def test_simulated_solver_timeout_and_inconclusive_tla_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            smt_dir = root / "smt"
            tla_dir = root / "tla"
            smt_dir.mkdir()
            tla_dir.mkdir()
            # Simulated SMT timeout and valid control.
            (smt_dir / "p.py").write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
            smt_cfg = self._cfg(root, '[proofs]\nsmt_dirs = ["smt"]\ntimeout_s = 0.2\n')
            with self.assertRaisesRegex(RuntimeError, "timed out"):
                run_smt_proofs(smt_cfg, {"z3": {"python": sys.executable}})
            (smt_dir / "p.py").write_text("print('simulated ok')\n", encoding="utf-8")
            self.assertEqual(run_smt_proofs(smt_cfg, {"z3": {"python": sys.executable}})[0]["status"], "PASS")

            # Simulated TLC inconclusive output and valid control.
            (tla_dir / "Demo.tla").write_text("---- MODULE Demo ----\n====\n", encoding="utf-8")
            (tla_dir / "Demo.cfg").write_text("INIT Init\n", encoding="utf-8")
            fake_java = _write_exec(
                root / "fake_java.py",
                "#!/usr/bin/env python3\nimport os\n"
                "if os.environ.get('SIM_TLC_OK') == '1':\n"
                "    print('Model checking completed. No error has been found.')\n"
                "else:\n"
                "    print('Model checking inconclusive: state space limit reached.')\n",
            )
            fake_jar = root / "tla2tools.jar"
            fake_jar.write_bytes(b"simulated")
            tla_cfg = self._cfg(root, '[proofs]\ntla_dirs = ["tla"]\ntimeout_s = 5.0\n')
            tools = {"tlc": {"java": str(fake_java), "jar": str(fake_jar)}}
            with self.assertRaisesRegex(RuntimeError, "TLA\\+ model check failed"):
                run_tla_checks(tla_cfg, tools)
            import os
            os.environ["SIM_TLC_OK"] = "1"
            try:
                self.assertEqual(run_tla_checks(tla_cfg, tools)[0]["status"], "PASS")
            finally:
                os.environ.pop("SIM_TLC_OK", None)

    def test_toolchain_missing_tool_and_bad_digest_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tool_bin = _write_exec(root / "syster", "#!/usr/bin/env python3\nprint('syster 1.0.0')\n")
            digest = sha256_file(tool_bin)
            lock_path = root / "toolchain.lock"
            good_lock = {"tools": {"sysml_validator": {"executable": "syster", "sha256": digest, "version": "syster 1.0.0"}}}
            lock_path.write_text(json.dumps(good_lock), encoding="utf-8")
            cfg = self._cfg(root, '[toolchain]\nlock_file = "toolchain.lock"\n')
            self.assertIn("sysml_validator", verify_toolchain_lock(cfg))

            bad_sha = {"tools": {"sysml_validator": {"executable": "syster", "sha256": "0" * 64, "version": "syster 1.0.0"}}}
            lock_path.write_text(json.dumps(bad_sha), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                verify_toolchain_lock(cfg)

            missing = {"tools": {"sysml_validator": {"executable": "absent_bin", "sha256": digest, "version": "syster 1.0.0"}}}
            lock_path.write_text(json.dumps(missing), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "missing"):
                verify_toolchain_lock(cfg)

    def test_config_schema_waiver_and_regex_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            with self.assertRaisesRegex(ManifestSchemaError, "must be a number"):
                self._cfg(root, '[testing]\ndefault_timeout_s = "slow"\n')
            with self.assertRaisesRegex(ManifestSchemaError, "Unrecognised key"):
                self._cfg(root, '[testing]\nunknown_key = 1\n')
            waivers = _waivers_except("unit", "smoke")
            bad_waiver = self._cfg(
                root,
                f'[testing]\n{waivers}\n[[testing.waivers]]\ncategory = "unit"\nrationale = ""\n'
                '[[testing.gates]]\nid = "sm"\ncategory = "smoke"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\n',
            )
            with self.assertRaisesRegex(RuntimeError, "non-empty rationale"):
                run_test_matrix(bad_waiver)
            with self.assertRaisesRegex(ManifestSchemaError, "not a valid regex"):
                self._cfg(
                    root,
                    f'[testing]\n{_waivers_except("unit")}\n[[testing.gates]]\nid = "u"\ncategory = "unit"\n'
                    'driver = "command"\ncmd = ["{python}", "-c", "print(\'1\')"]\ntests_run_regex = "(\\\\d+"\n',
                )

    def test_stale_report_provenance_and_resource_budget_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "app.py"
            src.write_text("VALUE = 1\n", encoding="utf-8")
            junit = root / "junit.xml"
            junit.write_text('<testsuite name="s" tests="1"><testcase classname="s" name="t"/></testsuite>', encoding="utf-8")
            cfg = self._cfg(
                root,
                f'[testing]\n{_waivers_except("unit")}\n[[testing.gates]]\nid = "j"\ncategory = "unit"\n'
                'driver = "structured_report"\nformat = "junit_xml"\nreport_file = "junit.xml"\n'
                'reuse_policy = "strict"\nexpected_run_id = "run-1"\n',
            )
            write_report_provenance(cfg, junit, "run-1", cfg.testing["gates"][0])
            self.assertEqual(run_test_matrix(cfg)["status"], "PASS")
            src.write_text("VALUE = 2\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "source digest mismatch"):
                run_test_matrix(cfg)

            # Wall-time and RSS budget enforcement vs within-budget control.
            over_wall = self._cfg(
                root,
                f'[testing]\n{_waivers_except("smoke")}\n[[testing.gates]]\nid = "w"\ncategory = "smoke"\n'
                'driver = "command"\ncmd = ["{python}", "-c", "import time; time.sleep(0.25)"]\nmax_wall_s = 0.05\n',
            )
            with self.assertRaisesRegex(RuntimeError, "wall-time budget"):
                run_test_matrix(over_wall)
            over_rss = self._cfg(
                root,
                f'[testing]\n{_waivers_except("smoke")}\n[[testing.gates]]\nid = "r"\ncategory = "smoke"\n'
                'driver = "command"\ncmd = ["{python}", "-c", "pass"]\nmax_rss_kb = 1\n',
            )
            with self.assertRaisesRegex(RuntimeError, "RSS budget"):
                run_test_matrix(over_rss)


if __name__ == "__main__":
    unittest.main()
