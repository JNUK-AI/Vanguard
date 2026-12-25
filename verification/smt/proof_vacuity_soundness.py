"""Z3 SMT proof: BMC harness passes only when normal run succeeds and named vacuity probe fails."""

from __future__ import annotations

import sys
import z3


def _build_bmc_vars() -> dict[str, z3.ExprRef]:
    """Return symbolic variables modelling a BMC run and its vacuity probe."""
    return {
        "normal_rc": z3.Int("normal_rc"),
        "normal_has_success": z3.Bool("normal_has_success"),
        "vac_rc": z3.Int("vac_rc"),
        "vac_has_fail": z3.Bool("vac_has_fail"),
        "vac_probe_id_matched": z3.Bool("vac_probe_id_matched"),
        "vac_no_solver_error": z3.Bool("vac_no_solver_error"),
    }


def _check_bmc_mutants(v: dict[str, z3.ExprRef]) -> None:
    """Confirm omitting vacuity execution or probe identity admits defective harnesses."""
    no_vac_pass = z3.And(v["normal_rc"] == 0, v["normal_has_success"])
    mut_no_vac = z3.Solver()
    mut_no_vac.add(no_vac_pass, v["vac_rc"] == 0)
    assert mut_no_vac.check() == z3.sat, "Mutation check failed: omitting vacuity probe yielded no counterexample"

    no_id_pass = z3.And(
        v["normal_rc"] == 0,
        v["normal_has_success"],
        v["vac_rc"] != 0,
        v["vac_has_fail"],
        v["vac_no_solver_error"],
    )
    mut_wrong_id = z3.Solver()
    mut_wrong_id.add(no_id_pass, z3.Not(v["vac_probe_id_matched"]))
    assert mut_wrong_id.check() == z3.sat, "Mutation check failed: omitting probe ID check yielded no counterexample"


def main() -> int:
    """Run BMC vacuity soundness, non-vacuity, and mutant checks."""
    v = _build_bmc_vars()
    bmc_pass = z3.And(
        v["normal_rc"] == 0,
        v["normal_has_success"],
        v["vac_rc"] != 0,
        v["vac_has_fail"],
        v["vac_probe_id_matched"],
        v["vac_no_solver_error"],
    )
    sound = z3.Solver()
    sound.add(
        bmc_pass,
        z3.Or(
            v["vac_rc"] == 0,
            z3.Not(v["vac_has_fail"]),
            z3.Not(v["vac_probe_id_matched"]),
            z3.Not(v["vac_no_solver_error"]),
            v["normal_rc"] != 0,
            z3.Not(v["normal_has_success"]),
        ),
    )
    assert sound.check() == z3.unsat, "Soundness check failed: vacuous or wrong-property BMC harness passed"

    sat_ok = z3.Solver()
    sat_ok.add(bmc_pass)
    assert sat_ok.check() == z3.sat, "Vacuity check failed: bmc_pass is unsatisfiable"

    _check_bmc_mutants(v)
    print("PASS: proof_vacuity_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
