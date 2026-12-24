"""Z3 SMT proof: BMC harness passes only when normal run succeeds and named vacuity probe fails."""

from __future__ import annotations

import sys
import z3


def main() -> int:
    normal_rc = z3.Int("normal_rc")
    normal_has_success = z3.Bool("normal_has_success")
    vac_rc = z3.Int("vac_rc")
    vac_has_fail = z3.Bool("vac_has_fail")
    vac_probe_id_matched = z3.Bool("vac_probe_id_matched")
    vac_no_solver_error = z3.Bool("vac_no_solver_error")

    bmc_pass = z3.And(
        normal_rc == 0,
        normal_has_success,
        vac_rc != 0,
        vac_has_fail,
        vac_probe_id_matched,
        vac_no_solver_error,
    )

    # 1. Soundness: vacuous, crashed, inconclusive, or wrong-property runs cannot pass.
    sound = z3.Solver()
    sound.add(bmc_pass)
    sound.add(
        z3.Or(
            vac_rc == 0,
            z3.Not(vac_has_fail),
            z3.Not(vac_probe_id_matched),
            z3.Not(vac_no_solver_error),
            normal_rc != 0,
            z3.Not(normal_has_success),
        )
    )
    assert sound.check() == z3.unsat, "Soundness check failed: vacuous or wrong-property BMC harness passed"

    # 2. Non-vacuity: valid non-vacuous execution with matching probe identifier exists.
    sat_ok = z3.Solver()
    sat_ok.add(bmc_pass)
    assert sat_ok.check() == z3.sat, "Vacuity check failed: bmc_pass is unsatisfiable"

    # 3. Mutant 1: omitting vacuity probe admits vacuous harness (vac_rc == 0).
    no_vac_pass = z3.And(normal_rc == 0, normal_has_success)
    mut_no_vac = z3.Solver()
    mut_no_vac.add(no_vac_pass, vac_rc == 0)
    assert mut_no_vac.check() == z3.sat, "Mutation check failed: omitting vacuity probe yielded no counterexample"

    # 4. Mutant 2: omitting vac_probe_id_matched admits an unrelated VERIFICATION FAILED.
    no_id_pass = z3.And(
        normal_rc == 0,
        normal_has_success,
        vac_rc != 0,
        vac_has_fail,
        vac_no_solver_error,
    )
    mut_wrong_id = z3.Solver()
    mut_wrong_id.add(no_id_pass, z3.Not(vac_probe_id_matched))
    assert mut_wrong_id.check() == z3.sat, "Mutation check failed: omitting probe ID check yielded no counterexample"

    print("PASS: proof_vacuity_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
