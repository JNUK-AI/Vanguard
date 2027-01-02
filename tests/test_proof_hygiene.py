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
from vanguard.misra_extra import check_discarded_void_calls, check_overflow_prone_ceil_div
from vanguard.proof_hygiene import audit_proof_hygiene
from vanguard.proofs import _build_bmc_base_cmd, run_bmc_proofs, run_tla_checks
from vanguard.sanitisers_check import (
    _check_no_ndebug_flags,
    _check_stateful_differential_policy,
    _check_unsigned_overflow_sanitiser,
)
from vanguard.test_matrix import resolve_test_matrix_plan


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
            self.assertEqual(audit_proof_hygiene(cfg, rows), {"smt_scripts_audited": 0, "bmc_harnesses_audited": 1, "tla_specs_audited": 1})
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

    def test_smt_hygiene_tautology_and_vacuous_mutant(self) -> None:
        from vanguard.smt_hygiene import audit_smt_hygiene

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            smt_dir = root / "smt"
            smt_dir.mkdir()
            (root / "vanguard.toml").write_text('[proofs]\nsmt_dirs = ["smt"]\n', encoding="utf-8")
            rows: list[dict[str, object]] = [{"id": "R1", "status": "verified", "is_parent": False, "component": "x.hpp", "proofs": ["smt/p.py"]}]
            cfg = load_config(root)
            for bad_smt, needle in (
                ("print('ok')\n", "Solver check"),
                ("from z3 import *\nx = Int('x')\ndomain = x >= 0\nclaim = x >= 0\ns = Solver(); s.add(domain, Not(claim)); s.check()\n# sat unsat\n", "Tautological SMT"),
                ("from z3 import *\nx = Int('x')\ndomain = x >= 0\nclaim = x + 1 > 0\nmutant = x > 0\ns = Solver(); s.add(domain, And(claim, Not(mutant))); s.check()\n# sat unsat\n", "vacuous mutant"),
            ):
                (smt_dir / "p.py").write_text(bad_smt, encoding="utf-8")
                self.assertTrue(any(needle in item for item in audit_smt_hygiene(cfg, rows)[1]))
            (smt_dir / "p.py").write_text(
                "from z3 import *\nx = Int('x')\ndomain = x >= 0\nclaim = x + 1 > 0\nmutant_domain = x >= -2\n"
                "s = Solver(); s.add(domain, Not(claim)); assert s.check() == unsat\n"
                "m = Solver(); m.add(mutant_domain, Not(claim)); assert m.check() == sat\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_smt_hygiene(cfg, rows), (1, []))
            (smt_dir / "orphan.py").write_text("from z3 import *\ns = Solver(); assert s.check() == sat\n# unsat\n", encoding="utf-8")
            self.assertTrue(any("Unreferenced SMT" in item for item in audit_smt_hygiene(cfg, rows)[1]))
            (smt_dir / "orphan.py").unlink()
            (root / "vanguard.toml").write_text('[proofs]\nsmt_dirs = ["smt"]\nper_requirement = true\n', encoding="utf-8")
            (smt_dir / "p.py").write_text("from z3 import Int\nx = Int('x')\ndomain = x >= 0\n", encoding="utf-8")
            self.assertTrue(any("required bindings" in e for e in audit_smt_hygiene(load_config(root), rows)[1]))
            (root / "vanguard.toml").write_text('[proofs]\nsmt_dirs = ["smt"]\n', encoding="utf-8")
            (smt_dir / "p.py").write_text("from z3 import *\na = Bool('a')\nprove('bad', And(a, Not(a)), a, a)\ns = Solver()\n# sat unsat\n", encoding="utf-8")
            self.assertTrue(any("SMT_TAUTOLOGICAL_PROVE_CALL" in e for e in audit_smt_hygiene(load_config(root), rows)[1]))
            (smt_dir / "p.py").write_text("from z3 import *\na = Bool('a')\nprove('bad', a, a, And(a, Bool('fresh_m')))\ns = Solver()\n# sat unsat\n", encoding="utf-8")
            self.assertTrue(any("SMT_TAUTOLOGICAL_PROVE_CALL" in e for e in audit_smt_hygiene(load_config(root), rows)[1]))
            for bad_expr in ("Implies(a, a)", "And(a, False)", "And(a, BoolVal(False))"):
                (smt_dir / "p.py").write_text(f"from z3 import *\na = Bool('a')\nprove('bad', {bad_expr}, a, a)\ns = Solver()\n# sat unsat\n", encoding="utf-8")
                self.assertTrue(any("SMT_TAUTOLOGICAL_PROVE_CALL" in e for e in audit_smt_hygiene(load_config(root), rows)[1]), bad_expr)
            (smt_dir / "p.py").write_text("from z3 import *\nx = Int('x')\nprove('ok', And(x >= 0, x < 0), x == 1, And(x == -1, Not(x >= 0)))\ns = Solver()\nassert s.check() == sat\nassert s.check() == unsat\n", encoding="utf-8")
            self.assertEqual(audit_smt_hygiene(load_config(root), rows), (1, []))

    def test_typeok_duplicate_bmc_symbol_and_tlc_state_floor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tla_dir, bmc_dir, inc_dir = root / "tla", root / "bmc", root / "include" / "core"
            for d in (tla_dir, bmc_dir, inc_dir):
                d.mkdir(parents=True)
            (inc_dir / "widget.hpp").write_text("struct Widget { int x; };\n", encoding="utf-8")
            (bmc_dir / "w_bmc.cpp").write_text(
                '#include "core/widget.hpp"\nextern unsigned nondet_uint(void);\nint main() { return (int)nondet_uint(); }\n',
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\ntla_dirs = ["tla"]\nbmc_include_dirs = ["include"]\n',
                encoding="utf-8",
            )
            (tla_dir / "Demo.tla").write_text(
                "---- MODULE Demo ----\nVARIABLE x\nTypeOK ==\n  /\\ x \\in {0, 1}\nDup == x \\in {0, 1}\n====\n",
                encoding="utf-8",
            )
            (tla_dir / "Demo.cfg").write_text("SPECIFICATION Spec\nINVARIANTS\n  TypeOK\n  Dup\n", encoding="utf-8")
            rows: list[dict[str, object]] = [{"id": "R1", "status": "verified", "is_parent": False, "component": "include/core/widget.hpp", "proofs": ["bmc/w_bmc.cpp"]}]
            cfg = load_config(root)
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            (bmc_dir / "w_bmc.cpp").write_text(
                '#include "core/widget.hpp"\nextern unsigned nondet_uint(void);\nint main() { Widget w{}; return (int)nondet_uint() + w.x; }\n',
                encoding="utf-8",
            )
            (tla_dir / "Demo.tla").write_text(
                "---- MODULE Demo ----\nVARIABLE x\nTypeOK ==\n  /\\ x \\in {0, 1}\nDup == x >= 0\n====\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_proof_hygiene(cfg, rows)["tla_specs_audited"], 1)
            mock_tlc = _write_mock_script(root, "mock_tlc.py", "print('No error has been found.\\n1 distinct states found')")
            with self.assertRaisesRegex(RuntimeError, "degenerate state space"):
                run_tla_checks(cfg, {"tlc": {"java": str(mock_tlc), "jar": str(mock_tlc)}})

    def test_bmc_mutator_coverage_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc, bmc = root / "include" / "core", root / "bmc"
            inc.mkdir(parents=True)
            bmc.mkdir(parents=True)
            (inc / "store.hpp").write_text(
                "struct Store { int x; };\n"
                "inline bool isValid(const Store& s) { return s.x >= 0; }\n"
                "inline void mutate(Store& s) { s.x = 1; }\n",
                encoding="utf-8",
            )
            (bmc / "s_bmc.cpp").write_text(
                '#include "core/store.hpp"\nextern int nondet_int(void);\n'
                "int main() { Store s{nondet_int()}; return isValid(s) ? 0 : 1; }\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\nbmc_include_dirs = ["include"]\nrequire_bmc_mutator_coverage = true\n',
                encoding="utf-8",
            )
            rows: list[dict[str, object]] = [
                {"id": "R1", "status": "verified", "is_parent": False, "component": "include/core/store.hpp", "proofs": ["bmc/s_bmc.cpp"]}
            ]
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(load_config(root), rows)

    def test_integer_overflow_assurance_policies(self) -> None:
        hits = check_overflow_prone_ceil_div([
            "const uint64_t k = (newByteLength + blkSz - 1ULL) / blkSz;",
            "const uint64_t ok = (newByteLength / blkSz) + (((newByteLength % blkSz) != 0ULL) ? 1ULL : 0ULL);",
        ])
        self.assertEqual([h[1] for h in hits], ["MISRA-M23-040"])
        cfg = {"require_unsigned_overflow_sanitiser": True}
        self.assertFalse(_check_unsigned_overflow_sanitiser(cfg, [{"name": "f", "flags": ["-fsanitize=address,undefined"]}], []))
        self.assertTrue(
            _check_unsigned_overflow_sanitiser(
                cfg, [{"name": "f", "flags": ["-fsanitize=address,undefined,unsigned-integer-overflow"]}], []
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc = root / "bmc"
            bmc.mkdir()
            harness = bmc / "h.cpp"
            harness.write_text("int main() { return 0; }\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[proofs]\nbmc_overflow_check = true\nbmc_unsigned_overflow_check = true\n",
                encoding="utf-8",
            )
            cmd, _ = _build_bmc_base_cmd(pathlib.Path("esbmc"), harness, load_config(root), 0, 0)
            self.assertIn("--overflow-check", cmd)
            self.assertIn("--unsigned-overflow-check", cmd)
            (bmc / "s_bmc.cpp").write_text(
                '#include "core/store.hpp"\nextern int nondet_int(void);\n'
                "int main() { Store s{nondet_int()}; mutate(s); return isValid(s) ? 0 : 1; }\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_proof_hygiene(load_config(root), rows)["bmc_harnesses_audited"], 1)
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\nbmc_include_dirs = ["include"]\n'
                'require_bmc_mutator_coverage = true\nbmc_mutator_waivers = ["include/core/store.hpp"]\n',
                encoding="utf-8",
            )
            (bmc / "s_bmc.cpp").write_text(
                '#include "core/store.hpp"\nextern int nondet_int(void);\n'
                "int main() { Store s{nondet_int()}; return isValid(s) ? 0 : 1; }\n",
                encoding="utf-8",
            )
            self.assertEqual(audit_proof_hygiene(load_config(root), rows)["bmc_harnesses_audited"], 1)

    def test_stateful_differential_fuzz_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "fuzz_seq.cpp"
            cfg = {"require_stateful_differential_fuzz": True, "min_stateful_fuzz_runs": 1000}
            self.assertFalse(_check_stateful_differential_policy(root, cfg, [{"name": "c", "source": "fuzz_seq.cpp"}]))
            src.write_text("int LLVMFuzzerTestOneInput() { return 0; }\n", encoding="utf-8")
            targets = [{"name": "seq", "kind": "stateful_differential", "source": "fuzz_seq.cpp", "run_args": ["-runs=1000"]}]
            self.assertFalse(_check_stateful_differential_policy(root, cfg, targets))
            src.write_text("void f(int n){ for (int i = 0; i < n; ++i) { if (i) { assert(i == i); } } }\n", encoding="utf-8")
            low_targets = [{"name": "seq", "kind": "stateful_differential", "source": "fuzz_seq.cpp", "run_args": ["-runs=10"]}]
            self.assertFalse(_check_stateful_differential_policy(root, cfg, low_targets))
            self.assertTrue(_check_stateful_differential_policy(root, cfg, targets))

    def test_resilience_rollback_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[testing]\nprofile = "library"\nrequire_explicit_waivers = false\n'
                'require_resilience_rollback_gates = true\nmin_resilience_fault_gates = 1\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 1\n'
                '[[testing.gates]]\nid = "s"\ncategory = "smoke"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 1\n'
                '[[testing.gates]]\nid = "i"\ncategory = "integration"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 1\n'
                '[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "cpp_coverage"\n'
                '[[testing.gates]]\nid = "f"\ncategory = "fuzz"\ndriver = "cpp_sanitisers"\n'
                '[[testing.gates]]\nid = "p"\ncategory = "performance"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 1\n'
                '[[testing.gates]]\nid = "sec"\ncategory = "security"\ndriver = "static_security"\n'
                '[[testing.gates]]\nid = "r"\ncategory = "resilience"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\nmin_tests = 1\n',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "fault_injection"):
                resolve_test_matrix_plan(load_config(root))
            text = (root / "vanguard.toml").read_text(encoding="utf-8")
            (root / "vanguard.toml").write_text(
                text.replace("min_tests = 1\n", "fault_injection = true\n", 8),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "executed-test count"):
                resolve_test_matrix_plan(load_config(root))
            (root / "vanguard.toml").write_text(text + "fault_injection = true\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "measured executed-test count"):
                resolve_test_matrix_plan(load_config(root))
            (root / "vanguard.toml").write_text(
                text + 'fault_injection = true\ntests_run_regex = "PASSED=(\\\\d+)"\n',
                encoding="utf-8",
            )
            _, gates, _ = resolve_test_matrix_plan(load_config(root))
            self.assertEqual(len(gates), 8)

    def test_void_cast_ndebug_and_waiver_cap_policies(self) -> None:
        hits = check_discarded_void_calls(["(void)releaseExtent(a, r);", "static_cast<void>(foo(x));", "ok(x);"])
        self.assertEqual([h[1] for h in hits], ["MISRA-M23-039", "MISRA-M23-039"])
        cfg = {"forbid_ndebug_in_sanitisers": True}
        self.assertFalse(_check_no_ndebug_flags(cfg, [{"name": "f", "flags": ["-O1", "-DNDEBUG"]}], []))
        self.assertTrue(_check_no_ndebug_flags(cfg, [{"name": "f", "flags": ["-O1"]}], []))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc, bmc = root / "include" / "core", root / "bmc"
            inc.mkdir(parents=True)
            bmc.mkdir(parents=True)
            (inc / "a.hpp").write_text("inline void mut(int& x) { x = 1; }\n", encoding="utf-8")
            (bmc / "b.cpp").write_text('#include "core/a.hpp"\nextern int nondet_int(void);\nint main(){return nondet_int();}\n', encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\nbmc_include_dirs = ["include"]\n'
                'require_bmc_mutator_coverage = true\nbmc_mutator_waivers = ["include/core/a.hpp", "include/core/b.hpp"]\n'
                "max_bmc_mutator_waivers = 1\n",
                encoding="utf-8",
            )
            rows: list[dict[str, object]] = [{"id": "R1", "status": "verified", "is_parent": False, "component": "include/core/a.hpp", "proofs": ["bmc/b.cpp"]}]
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(load_config(root), rows)

    def test_integer_overflow_assurance_policies(self) -> None:
        hits = check_overflow_prone_ceil_div([
            "const uint64_t k = (newByteLength + blkSz - 1ULL) / blkSz;",
            "const uint64_t ok = (newByteLength / blkSz) + (((newByteLength % blkSz) != 0ULL) ? 1ULL : 0ULL);",
        ])
        self.assertEqual([h[1] for h in hits], ["MISRA-M23-040"])
        cfg = {"require_unsigned_overflow_sanitiser": True}
        self.assertFalse(_check_unsigned_overflow_sanitiser(cfg, [{"name": "f", "flags": ["-fsanitize=address,undefined"]}], []))
        self.assertTrue(
            _check_unsigned_overflow_sanitiser(
                cfg, [{"name": "f", "flags": ["-fsanitize=address,undefined,unsigned-integer-overflow"]}], []
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc = root / "bmc"
            bmc.mkdir()
            harness = bmc / "h.cpp"
            harness.write_text("int main() { return 0; }\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[proofs]\nbmc_overflow_check = true\nbmc_unsigned_overflow_check = true\n",
                encoding="utf-8",
            )
            cmd, _ = _build_bmc_base_cmd(pathlib.Path("esbmc"), harness, load_config(root), 0, 0)
            self.assertIn("--overflow-check", cmd)
            self.assertIn("--unsigned-overflow-check", cmd)

    def test_shared_leaf_smt_and_formal_enum_coverage(self) -> None:
        """Reject unattributed shared leaf SMT scripts and incomplete formal enum coverage."""
        from vanguard.proof_hygiene import _audit_formal_enum_coverage, _audit_shared_leaf_smt_proofs

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "smt").mkdir()
            (root / "inc").mkdir()
            shared_py = root / "smt" / "shared.py"
            shared_py.write_text('"""Covers REQ-DM-001-01 only."""\nreq_rank = 1\n', encoding="utf-8")
            hdr = root / "inc" / "lock.hpp"
            hdr.write_text(
                "enum class LockRank : uint8_t {\n"
                "    None = 0U,\n"
                "    ReadShared = 1U,\n"
                "    CommitExclusive = 2U,\n"
                "    CheckpointFlush = 3U,\n"
                "};\n",
                encoding="utf-8",
            )
            enum_py = root / "smt" / "locks.py"
            enum_py.write_text("ok = (req_rank <= 3) and (req_rank == 1) and (req_rank == 2)\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[proofs]\nforbid_shared_leaf_smt_proof = true\nrequire_formal_enum_coverage = true\n",
                encoding="utf-8",
            )
            cfg = load_config(root)
            rows_bad = [
                {"id": "REQ-DM-001-01", "status": "verified", "is_parent": False, "component": "", "proofs": ["smt/shared.py"]},
                {"id": "REQ-DM-001-02", "status": "verified", "is_parent": False, "component": "", "proofs": ["smt/shared.py"]},
                {"id": "REQ-DM-002-01", "status": "verified", "is_parent": False, "component": "inc/lock.hpp", "proofs": ["smt/locks.py"]},
            ]
            shared_errs = _audit_shared_leaf_smt_proofs(cfg, rows_bad)
            self.assertEqual(len(shared_errs), 1)
            self.assertIn("REQ-DM-001-02", shared_errs[0])
            enum_errs = _audit_formal_enum_coverage(cfg, rows_bad)
            self.assertEqual(len(enum_errs), 1)
            self.assertIn("CheckpointFlush", enum_errs[0])

            shared_py.write_text('"""Covers REQ-DM-001-01 and REQ-DM-001-02."""\n', encoding="utf-8")
            enum_py.write_text("ok = (req_rank == 1) and (req_rank == 2) and (req_rank == 3)\n", encoding="utf-8")
            self.assertEqual(_audit_shared_leaf_smt_proofs(cfg, rows_bad), [])
            self.assertEqual(_audit_formal_enum_coverage(cfg, rows_bad), [])

    def _stage_component_bmc_fixture(self, root: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, str, list[dict[str, object]]]:
        """Stage a component-local BMC harness, C++ implementation, and TLA+ spec."""
        comp = root / "userspace" / "drivers" / "smbus" / "demo"
        inc, src, bmc, tla = comp / "include", comp / "src", comp / "verification" / "bmc", comp / "verification" / "tla"
        for folder in (inc, src, bmc, tla):
            folder.mkdir(parents=True)
        (inc / "Demo.hpp").write_text("int demoFn(int x);\n", encoding="utf-8")
        (src / "Demo.cpp").write_text('#include "Demo.hpp"\nint demoFn(int x) { return x; }\n', encoding="utf-8")
        base_bmc = '#include "Demo.hpp"\nextern int nondet_int(void);\nint main() { return demoFn(nondet_int()); }\n'
        harness = bmc / "demo_bmc.cpp"
        harness.write_text(base_bmc, encoding="utf-8")
        tla_file = tla / "Demo.tla"
        (tla / "Demo.cfg").write_text("SPECIFICATION Spec\nINVARIANTS\n  BadInv\n", encoding="utf-8")
        (root / "vanguard.toml").write_text(
            '[proofs]\nbmc_globs = ["userspace/**/verification/bmc/*.cpp"]\n'
            'tla_globs = ["userspace/**/verification/tla/*.tla"]\n',
            encoding="utf-8",
        )
        rows: list[dict[str, object]] = [
            {"id": "REQ-D-1", "status": "verified", "is_parent": False, "component": "userspace/drivers/smbus/demo/src/Demo.cpp", "proofs": ["userspace/drivers/smbus/demo/verification/bmc/demo_bmc.cpp"]},
            {"id": "REQ-D-2", "status": "verified", "is_parent": False, "component": "userspace/drivers/smbus/demo/include/Demo.hpp", "proofs": ["userspace/drivers/smbus/demo/verification/bmc/demo_bmc.cpp"]},
        ]
        return harness, tla_file, base_bmc, rows

    def test_bmc_component_source_linkage_enforcement(self) -> None:
        """Reject unlinked component BMC sources and accept directive or include linkage."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            harness, tla_file, base_bmc, rows = self._stage_component_bmc_fixture(root)
            tla_file.write_text(
                '---- MODULE Demo ----\nVARIABLE state, ready\nBadInv == state \\in {"Busy"} => ready = TRUE\n====\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                audit_proof_hygiene(cfg, rows)
            harness.write_text("// @esbmc-sources: userspace/drivers/smbus/demo/src/Demo.cpp\n" + base_bmc, encoding="utf-8")
            self.assertEqual(audit_proof_hygiene(cfg, rows)["bmc_harnesses_audited"], 1)
            harness.write_text('#include "src/Demo.cpp"\n' + base_bmc, encoding="utf-8")
            self.assertEqual(audit_proof_hygiene(cfg, rows)["bmc_harnesses_audited"], 1)

    def test_tla_implication_tautology_detection(self) -> None:
        """Reject syntactic TLA+ implication tautologies and accept cross-variable invariants."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            harness, tla_file, base_bmc, rows = self._stage_component_bmc_fixture(root)
            harness.write_text("// @esbmc-sources: userspace/drivers/smbus/demo/src/Demo.cpp\n" + base_bmc, encoding="utf-8")
            cfg = load_config(root)
            for bad_inv in (
                'state \\in {"Busy", "Killing", "Done"} => state # "Uninitialized"',
                'state = "A" => state # "B"',
                "state = 1 => state = 1",
            ):
                tla_file.write_text(f"---- MODULE Demo ----\nVARIABLE state\nBadInv == {bad_inv}\n====\n", encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "Proof hygiene audit failed"):
                    audit_proof_hygiene(cfg, rows)
            tla_file.write_text(
                '---- MODULE Demo ----\nVARIABLE state, ready\nBadInv == state \\in {"Busy", "Killing", "Done"} => ready = TRUE\n====\n',
                encoding="utf-8",
            )
            self.assertEqual(audit_proof_hygiene(cfg, rows)["tla_specs_audited"], 1)

    def test_formal_enum_coverage_ignores_dead_tuples_and_tla_comments(self) -> None:
        """Reject dead unreferenced Python enum tuples and TLA+ comments/unused sets."""
        from vanguard.proof_hygiene import _audit_formal_enum_coverage

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "smt").mkdir()
            (root / "tla").mkdir()
            (root / "inc").mkdir()
            hdr = root / "inc" / "rank.hpp"
            hdr.write_text(
                "enum class LockRank : uint8_t {\n"
                "    None = 0U,\n"
                "    ReadShared = 1U,\n"
                "    CommitExclusive = 2U,\n"
                "    CheckpointFlush = 3U,\n"
                "};\n",
                encoding="utf-8",
            )
            dead_py = root / "smt" / "dead.py"
            dead_py.write_text(
                '"""LockRank doc mentions CheckpointFlush."""\n'
                'DEAD_RANKS = ("ReadShared", "CommitExclusive", "CheckpointFlush")\n'
                "req_rank = 1\n"
                "ok = (req_rank == 1) or (req_rank == 2)\n",
                encoding="utf-8",
            )
            comment_tla = root / "tla" / "dead.tla"
            comment_tla.write_text(
                "---- MODULE dead ----\n"
                "\\* LockRank: ReadShared, CommitExclusive, CheckpointFlush\n"
                'UnusedSet == {"CheckpointFlush"}\n'
                "Init == req_rank = 1\n"
                "Next == req_rank' = 2\n"
                "====\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text("[proofs]\nrequire_formal_enum_coverage = true\n", encoding="utf-8")
            cfg = load_config(root)
            rows = [
                {"id": "REQ-DM-002-01", "status": "verified", "is_parent": False, "component": "inc/rank.hpp", "proofs": ["smt/dead.py", "tla/dead.tla"]},
            ]
            errs = _audit_formal_enum_coverage(cfg, rows)
            self.assertEqual(len(errs), 1)
            self.assertIn("CheckpointFlush", errs[0])

            dead_py.write_text(
                "READ_SHARED = 1\nCOMMIT_EXCLUSIVE = 2\nCHECKPOINT_FLUSH = 3\n"
                "ok = (req_rank == READ_SHARED) or (req_rank == COMMIT_EXCLUSIVE) or (req_rank == CHECKPOINT_FLUSH)\n",
                encoding="utf-8",
            )
            self.assertEqual(_audit_formal_enum_coverage(cfg, rows), [])

    def test_require_bmc_overflow_checks_policy(self) -> None:
        """Enforce --overflow-check or explicit waiver when require_bmc_overflow_checks is enabled."""
        from vanguard.proof_hygiene import _audit_bmc_harnesses

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bmc = root / "bmc"
            bmc.mkdir()
            harness = bmc / "probe_bmc.cpp"
            harness.write_text(
                "// @esbmc-extra-flags: --unwind 4\n"
                "extern unsigned nondet_uint(void);\nint main() { return (int)nondet_uint(); }\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["bmc"]\n', encoding="utf-8")
            self.assertEqual(_audit_bmc_harnesses(load_config(root), [harness], []), [])

            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["bmc"]\nrequire_bmc_overflow_checks = true\n', encoding="utf-8")
            errs = _audit_bmc_harnesses(load_config(root), [harness], [])
            self.assertEqual(len(errs), 1)
            self.assertIn("--overflow-check", errs[0])

            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\nrequire_bmc_overflow_checks = true\nbmc_overflow_check = true\n',
                encoding="utf-8",
            )
            self.assertEqual(_audit_bmc_harnesses(load_config(root), [harness], []), [])

            (root / "vanguard.toml").write_text(
                '[proofs]\nbmc_dirs = ["bmc"]\nrequire_bmc_overflow_checks = true\nbmc_overflow_waivers = ["bmc/probe_bmc.cpp"]\n',
                encoding="utf-8",
            )
            self.assertEqual(_audit_bmc_harnesses(load_config(root), [harness], []), [])

            harness.write_text(
                "// @esbmc-extra-flags: --unwind 4 --overflow-check\n"
                "extern unsigned nondet_uint(void);\nint main() { return (int)nondet_uint(); }\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[proofs]\nbmc_dirs = ["bmc"]\nrequire_bmc_overflow_checks = true\n', encoding="utf-8")
            self.assertEqual(_audit_bmc_harnesses(load_config(root), [harness], []), [])


if __name__ == "__main__":
    unittest.main()
