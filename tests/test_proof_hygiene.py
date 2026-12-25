"""Proof hygiene, BMC vacuity probe, and per-file coverage floor regression tests."""

from __future__ import annotations

import contextlib
import io
import json
import pathlib
import stat
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.coverage_check import run_coverage_check
from vanguard.proof_hygiene import audit_proof_hygiene
from vanguard.proofs import run_bmc_proofs


def _write_mock_script(root: pathlib.Path, name: str, body: str) -> pathlib.Path:
    """Write an executable Python mock script under root and return its path."""
    path = root / name
    path.write_text(f"#!/usr/bin/env python3\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


class ProofHygieneAndVacuityTests(unittest.TestCase):
    def _stage_hygiene_fixture(self, root: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, str, list[dict[str, object]]]:
        """Create baseline BMC, TLA+, header, and verification trace fixtures."""
        inc, bmc, tla = root / "include" / "core", root / "bmc", root / "tla"
        for folder in (inc, bmc, tla):
            folder.mkdir(parents=True)
        (inc / "math.hpp").write_text("// math\n", encoding="utf-8")
        (inc / "extra.hpp").write_text("// extra\n", encoding="utf-8")
        (root / "vanguard.toml").write_text(
            '[proofs]\nbmc_dirs = ["bmc"]\ntla_dirs = ["tla"]\n'
            'bmc_include_dirs = ["include"]\nforbid_no_unwinding_assertions = true\n',
            encoding="utf-8",
        )
        good_bmc = (
            '#include "core/math.hpp"\nextern unsigned nondet_uint(void);\n'
            '#define VERIFY_ASSUME(c) __ESBMC_assume(c)\nint main() { return (int)nondet_uint(); }\n'
        )
        (bmc / "good_bmc.cpp").write_text(good_bmc, encoding="utf-8")
        (tla / "FutexLiveness.tla").write_text(
            "---- MODULE FutexLiveness ----\nVARIABLE x\nSafeInv == x >= 0\nProg == <>(x = 1)\n====\n",
            encoding="utf-8",
        )
        (tla / "FutexLiveness.cfg").write_text(
            "SPECIFICATION Spec\nINVARIANTS\n  SafeInv\nPROPERTIES\n  Prog\n",
            encoding="utf-8",
        )
        rows: list[dict[str, object]] = [
            {"id": "REQ-P", "status": "verified", "is_parent": True, "component": "include/core/math.hpp, include/core/extra.hpp", "proofs": ["bmc/good_bmc.cpp"]},
            {"id": "REQ-L", "status": "verified", "is_parent": False, "component": "include/core/math.hpp", "proofs": ["bmc/good_bmc.cpp"]},
        ]
        return bmc, tla, good_bmc, rows

    def test_proof_hygiene_bmc_harness_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc, _, good_bmc, rows = self._stage_hygiene_fixture(root)
            cfg = load_config(root)
            self.assertEqual(audit_proof_hygiene(cfg, rows), {"bmc_harnesses_audited": 1, "tla_specs_audited": 1})
            (bmc / "orphan_bmc.cpp").write_text(good_bmc, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            (bmc / "orphan_bmc.cpp").unlink()
            for bad_src in (
                '#include "core/math.hpp"\nextern unsigned nondet_uint(void);\nint main() { return 0; }\n',
                '#include "core/math.hpp"\nextern unsigned nondet_uint(void);\n#define MY_ASSUME(c) do { if (!(c)) return; } while (0)\nint main() { return (int)nondet_uint(); }\n',
                "// @esbmc-extra-flags: --unwind 4 --no-unwinding-assertions\n" + good_bmc,
            ):
                (bmc / "good_bmc.cpp").write_text(bad_src, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                    audit_proof_hygiene(cfg, rows)
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\ntla_dirs = ["tla"]\nbmc_include_dirs = ["include"]\n'
                'forbid_no_unwinding_assertions = true\nunwinding_waivers = ["bmc/good_bmc.cpp"]\n',
                encoding="utf-8",
            )
            audit_proof_hygiene(load_config(root), rows)

    def test_proof_hygiene_linkage_and_tla_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc, tla, good_bmc, rows = self._stage_hygiene_fixture(root)
            cfg = load_config(root)
            (bmc / "good_bmc.cpp").write_text(good_bmc, encoding="utf-8")
            bad_rows = [*rows, {"id": "REQ-L2", "status": "verified", "is_parent": False, "component": "include/core/extra.hpp", "proofs": ["bmc/good_bmc.cpp"]}]
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, bad_rows)
            (tla / "FutexLiveness.tla").write_text(
                "---- MODULE FutexLiveness ----\nVARIABLE x\nSafeInv == TRUE\nProg == <>(x = 1)\n====\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            (tla / "FutexLiveness.tla").write_text(
                "---- MODULE FutexLiveness ----\nVARIABLE x\nSafeInv == x >= 0\n====\n",
                encoding="utf-8",
            )
            (tla / "FutexLiveness.cfg").write_text("SPECIFICATION Spec\nINVARIANTS\n  SafeInv\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)

    def test_bmc_vacuity_probe_rejects_defective_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "bmc").mkdir()
            (root / "bmc" / "h.cpp").write_text("// harness\n", encoding="utf-8")
            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["bmc"]\n', encoding="utf-8")
            cfg = load_config(root)
            cases = (
                ("import sys\nprint('VERIFICATION SUCCESSFUL')\nsys.exit(0)", None),
                ("import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n    print('INTERNAL ERROR'); sys.exit(2)\nprint('VERIFICATION SUCCESSFUL'); sys.exit(0)", None),
                ("import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n    print('Violated property:\\n  assertion unrelated_check\\nVERIFICATION FAILED'); sys.exit(6)\nprint('VERIFICATION SUCCESSFUL'); sys.exit(0)", "wrong property"),
                ("import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n    print('Timed out\\nVERIFICATION FAILED'); sys.exit(124)\nprint('VERIFICATION SUCCESSFUL'); sys.exit(0)", "inconclusive"),
                ("import os, signal, sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n    print('VERIFICATION FAILED', flush=True); os.kill(os.getpid(), signal.SIGSEGV)\nprint('VERIFICATION SUCCESSFUL'); sys.exit(0)", "inconclusive"),
                ("import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n    print('[ERROR] PARSING ERROR\\nVERIFICATION FAILED'); sys.exit(6)\nprint('VERIFICATION SUCCESSFUL'); sys.exit(0)", "inconclusive"),
            )
            for idx, (body, pattern) in enumerate(cases):
                mock = _write_mock_script(root, f"mock_{idx}.py", body)
                if pattern:
                    with self.assertRaisesRegex(RuntimeError, pattern):
                        run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock)}})
                else:
                    with self.assertRaises(RuntimeError):
                        run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock)}})

    def test_bmc_vacuity_probe_accepts_named_failure_and_v89_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc_dir = root / "bmc"
            bmc_dir.mkdir()
            (bmc_dir / "h.cpp").write_text("// harness\n", encoding="utf-8")
            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["bmc"]\n', encoding="utf-8")
            cfg = load_config(root)
            mock_ok = _write_mock_script(
                root, "mock_ok.py",
                "import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('Counterexample:\\n  State 1: x = 0\\nViolated property:\\n  file h.cpp line 10 function main\\n  assertion VANGUARD_VACUITY_PROBE\\nVERIFICATION FAILED'); sys.exit(6)\n"
                "print('VERIFICATION SUCCESSFUL'); sys.exit(0)",
            )
            res = run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_ok)}})
            self.assertEqual(res[0]["vacuity_probe"], "FAILED_AS_EXPECTED")
            self.assertEqual(res[0]["vacuity_probe_id"], "VANGUARD_VACUITY_PROBE")
            self.assertIn("State 1: x = 0", res[0]["counterexample"])
            (bmc_dir / "h.cpp").write_text("// @esbmc-vacuity-probe-id: CUSTOM_PROBE\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "CUSTOM_PROBE"):
                run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_ok)}})
            (bmc_dir / "h.cpp").write_text("// harness\n", encoding="utf-8")
            mock_v89 = _write_mock_script(
                root, "mock_v89.py",
                "import sys\nif '-DBMC_VACUITY_PROBE' in sys.argv:\n"
                "    print('[Counterexample]\\nState 1 file h.cpp line 9 function main thread 0\\nViolated property:\\n  VANGUARD_VACUITY_PROBE\\n** Results:\\n  FAILED line 9 VANGUARD_VACUITY_PROBE\\nVERIFICATION FAILED'); sys.exit(1)\n"
                "print('VERIFICATION SUCCESSFUL'); sys.exit(0)",
            )
            res_v89 = run_bmc_proofs(cfg, {"esbmc": {"executable": str(mock_v89)}})
            self.assertIn("VANGUARD_VACUITY_PROBE", res_v89[0]["violated_property"])
            self.assertIn("[Counterexample]", res_v89[0]["counterexample"])

    def _build_per_file_gcov_fixture(self, root: pathlib.Path) -> tuple[pathlib.Path, str]:
        """Stage mock compiler and gcov JSON payload where aggregate passes but Weak.hpp fails."""
        inc_dir, tests_dir, build_dir = root / "include", root / "tests" / "host", root / "build"
        for folder in (inc_dir, tests_dir, build_dir):
            folder.mkdir(parents=True)
        good_hdr, weak_hdr = inc_dir / "Good.hpp", inc_dir / "Weak.hpp"
        good_hdr.write_text("", encoding="utf-8")
        weak_hdr.write_text("", encoding="utf-8")
        (tests_dir / "DummyTest.cpp").write_text("", encoding="utf-8")
        mock_cc = _write_mock_script(
            root, "mock_cc.py",
            "import pathlib, stat, sys\n"
            "out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
            "out.write_text('#!/usr/bin/env python3\\nimport sys; sys.exit(0)\\n', encoding='utf-8')\n"
            "out.chmod(out.stat().st_mode | stat.S_IXUSR)",
        )
        payload = {"files": [
            {"file": str(good_hdr), "lines": [{"line_number": i, "count": 1, "branches": [{"count": 1}] if i <= 10 else []} for i in range(1, 20)], "functions": [{"name": "goodFn", "execution_count": 1}]},
            {"file": str(weak_hdr), "lines": [{"line_number": 1, "count": 1, "branches": [{"count": 1}]}, {"line_number": 2, "count": 0, "branches": [{"count": 0}]}], "functions": [{"name": "weakFn", "execution_count": 1}]},
        ]}
        mock_gcov = _write_mock_script(root, "mock_gcov.py", f"print({json.dumps(json.dumps(payload))})")
        base_cfg = (
            f'[coverage]\ncompiler = "{mock_cc}"\ngcov_bin = "{mock_gcov}"\n'
            'test_glob = "tests/host/*.cpp"\nscope_dir = "include"\n'
            'min_line_pct = 90.0\nmin_function_pct = 95.0\nmin_branch_pct = 70.0\n'
        )
        return build_dir, base_cfg

    def test_coverage_per_file_floors_reject_hidden_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            build_dir, base_cfg = self._build_per_file_gcov_fixture(root)
            for extra, expected in (
                ("min_file_line_pct = 80.0\n", "include/Weak.hpp: lines 1/2 (50.0%) (min 80.0%)"),
                ("min_file_branch_pct = 60.0\n", "include/Weak.hpp: branches 1/2 (50.0%) (min 60.0%)"),
            ):
                (root / "vanguard.toml").write_text(base_cfg + extra, encoding="utf-8")
                err_buf = io.StringIO()
                with contextlib.redirect_stderr(err_buf):
                    rc = run_coverage_check(load_config(root), build_dir)
                self.assertEqual(rc, 1)
                self.assertIn(expected, err_buf.getvalue())
            (root / "vanguard.toml").write_text(base_cfg + "min_file_line_pct = 50.0\nmin_file_branch_pct = 50.0\n", encoding="utf-8")
            self.assertEqual(run_coverage_check(load_config(root), build_dir), 0)


if __name__ == "__main__":
    unittest.main()
