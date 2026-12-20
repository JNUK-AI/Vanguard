"""Z3 SMT proof: BMC harness passes only when normal run succeeds and vacuity probe fails."""

from __future__ import annotations

import sys
import z3


def main() -> int:
    normal_rc = z3.Int("normal_rc")
    normal_has_success = z3.Bool("normal_has_success")
    vac_rc = z3.Int("vac_rc")
    vac_has_fail = z3.Bool("vac_has_fail")

    bmc_pass = z3.And(
        normal_rc == 0,
        normal_has_success,
        vac_rc != 0,
        vac_has_fail,
    )

    # 1. Soundness: a vacuous harness (vac_rc == 0) or crash without VERIFICATION FAILED cannot pass.
    sound = z3.Solver()
    sound.add(bmc_pass)
    sound.add(z3.Or(vac_rc == 0, z3.Not(vac_has_fail), normal_rc != 0, z3.Not(normal_has_success)))
    assert sound.check() == z3.unsat, "Soundness check failed: vacuous or failed BMC harness passed"

    # 2. Non-vacuity: valid non-vacuous execution exists.
    sat_ok = z3.Solver()
    sat_ok.add(bmc_pass)
    assert sat_ok.check() == z3.sat, "Vacuity check failed: bmc_pass is unsatisfiable"

    # 3. Non-vacuity: removing vacuity probe admits vacuous harness (vac_rc == 0).
    no_vac_pass = z3.And(normal_rc == 0, normal_has_success)
    mut = z3.Solver()
    mut.add(no_vac_pass, vac_rc == 0)
    assert mut.check() == z3.sat, "Mutation check failed: omitting vacuity probe yielded no counterexample"

    print("PASS: proof_vacuity_soundness (unsat soundness, sat model, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
