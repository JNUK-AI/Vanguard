"""`Z3` `SMT` proof: `VHDL` traceability, `RTL` standards, `GHDL` simulation, and `FPGA` benchmark gates fail closed."""

from __future__ import annotations

import sys
import z3


def _build_vhdl_vars() -> dict[str, z3.ArithRef | z3.BoolRef]:
    """Allocate symbolic variables modelling `VHDL` verification gate outcomes."""
    return {
        "schema_valid": z3.Bool("schema_valid"),
        "orphan_symbols": z3.Int("orphan_symbols"),
        "component_mismatches": z3.Int("component_mismatches"),
        "unexempted_rtl_violations": z3.Int("unexempted_rtl_violations"),
        "safety_and_target_violations": z3.Int("safety_and_target_violations"),
        "external_linter_violations": z3.Int("external_linter_violations"),
        "ghdl_exit_ok": z3.Bool("ghdl_exit_ok"),
        "ghdl_tests_run": z3.Int("ghdl_tests_run"),
        "ghdl_min_tests": z3.Int("ghdl_min_tests"),
        "bitstream_bytes": z3.Int("bitstream_bytes"),
        "setup_met": z3.Bool("setup_met"),
        "hold_met": z3.Bool("hold_met"),
        "luts_used": z3.Int("luts_used"),
        "luts_max": z3.Int("luts_max"),
        "fmax_mhz": z3.Int("fmax_mhz"),
        "fmax_min_mhz": z3.Int("fmax_min_mhz"),
    }


def _vhdl_guards(v: dict[str, z3.ArithRef | z3.BoolRef]) -> list[tuple[str, z3.BoolRef]]:
    """Construct named fail-closed guards for `REQ-VG-040` `VHDL` verification stages."""
    return [
        ("schema_valid", v["schema_valid"]),
        ("no_orphan_symbols", v["orphan_symbols"] == 0),
        ("no_component_mismatch", v["component_mismatches"] == 0),
        ("no_rtl_violations", v["unexempted_rtl_violations"] == 0),
        ("no_safety_or_target_violations", v["safety_and_target_violations"] == 0),
        ("no_external_linter_violations", v["external_linter_violations"] == 0),
        ("ghdl_exit_ok", v["ghdl_exit_ok"]),
        ("ghdl_non_vacuous", z3.And(v["ghdl_min_tests"] >= 1, v["ghdl_tests_run"] >= v["ghdl_min_tests"])),
        ("bitstream_non_empty", v["bitstream_bytes"] > 0),
        ("timing_closure", z3.And(v["setup_met"], v["hold_met"])),
        ("lut_budget", v["luts_used"] <= v["luts_max"]),
        ("fmax_budget", v["fmax_mhz"] >= v["fmax_min_mhz"]),
    ]


def main() -> int:
    """Verify soundness (`unsat`), witness reachability (`sat`), and per-guard mutants (`sat`)."""
    v = _build_vhdl_vars()
    guards = _vhdl_guards(v)
    gate_pass = z3.And(*[g for _, g in guards])

    defect = z3.Or(
        z3.Not(v["schema_valid"]),
        v["orphan_symbols"] > 0,
        v["component_mismatches"] > 0,
        v["unexempted_rtl_violations"] > 0,
        v["safety_and_target_violations"] > 0,
        v["external_linter_violations"] > 0,
        z3.Not(v["ghdl_exit_ok"]),
        v["ghdl_tests_run"] < 1,
        v["ghdl_tests_run"] < v["ghdl_min_tests"],
        v["bitstream_bytes"] <= 0,
        z3.Not(v["setup_met"]),
        z3.Not(v["hold_met"]),
        v["luts_used"] > v["luts_max"],
        v["fmax_mhz"] < v["fmax_min_mhz"],
    )
    sound = z3.Solver()
    sound.add(gate_pass, defect)
    assert sound.check() == z3.unsat, "Soundness check failed: defective VHDL run passed gate"

    witness = z3.Solver()
    witness.add(gate_pass, v["bitstream_bytes"] == 283861, v["fmax_mhz"] >= 50, v["luts_max"] == 1000)
    assert witness.check() == z3.sat, "Vacuity check failed: valid VHDL run is unsatisfiable"

    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"

    print(f"PASS: vhdl_verification_soundness (unsat soundness, sat witness, {len(guards)} sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
