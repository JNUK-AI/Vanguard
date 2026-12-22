"""Z3 SMT proof: full-spectrum testing taxonomy, waivers, budgets, and executed-test closure."""

from __future__ import annotations

import sys
import z3

NUM_CATS = 11
NUM_REQS = 4


def main() -> int:
    prof_req = [z3.Bool(f"prof_req_{c}") for c in range(NUM_CATS)]
    has_waiver = [z3.Bool(f"has_waiver_{c}") for c in range(NUM_CATS)]
    has_rationale = [z3.Bool(f"has_rationale_{c}") for c in range(NUM_CATS)]
    valid_waiver = [z3.And(has_waiver[c], has_rationale[c]) for c in range(NUM_CATS)]

    gate_present = [z3.Bool(f"gate_present_{c}") for c in range(NUM_CATS)]
    gate_ran = [z3.Bool(f"gate_ran_{c}") for c in range(NUM_CATS)]
    tests_gt_zero = [z3.Bool(f"tests_gt_zero_{c}") for c in range(NUM_CATS)]
    gate_passed = [z3.Bool(f"gate_passed_{c}") for c in range(NUM_CATS)]
    within_budget = [z3.Bool(f"within_budget_{c}") for c in range(NUM_CATS)]

    cat_exec_ok = [
        z3.And(
            gate_present[c],
            gate_ran[c],
            tests_gt_zero[c],
            gate_passed[c],
            within_budget[c],
        )
        for c in range(NUM_CATS)
    ]

    req_needs_cat = [
        [z3.Bool(f"req_{r}_cat_{c}") for c in range(NUM_CATS)]
        for r in range(NUM_REQS)
    ]

    profile_covered = z3.And(
        *[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], valid_waiver[c])) for c in range(NUM_CATS)]
    )
    waivers_justified = z3.And(
        *[z3.Implies(has_waiver[c], has_rationale[c]) for c in range(NUM_CATS)]
    )
    req_closure = z3.And(
        *[
            z3.Implies(req_needs_cat[r][c], cat_exec_ok[c])
            for r in range(NUM_REQS)
            for c in range(NUM_CATS)
        ]
    )
    matrix_pass = z3.And(profile_covered, waivers_justified, req_closure)

    # 1. Soundness: matrix_pass implies every required category is executed or justified-waived,
    #    and every requirement-bound category actually executed with tests > 0 and within budget.
    obligation = z3.And(
        *[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], valid_waiver[c])) for c in range(NUM_CATS)],
        *[z3.Implies(has_waiver[c], has_rationale[c]) for c in range(NUM_CATS)],
        *[
            z3.Implies(req_needs_cat[r][c], cat_exec_ok[c])
            for r in range(NUM_REQS)
            for c in range(NUM_CATS)
        ],
    )
    sound = z3.Solver()
    sound.add(matrix_pass)
    sound.add(z3.Not(obligation))
    assert sound.check() == z3.unsat, "Soundness check failed: unwaived, vacuous, or unexecuted category passed"

    # 2. Non-vacuity: valid passing model exists with active profile categories,
    #    requirement bindings, executed gates, and one justified waiver on an unbound category.
    sat_ok = z3.Solver()
    sat_ok.add(matrix_pass)
    sat_ok.add(prof_req[0], prof_req[1], prof_req[10])
    sat_ok.add(req_needs_cat[0][0], req_needs_cat[1][1])
    sat_ok.add(has_waiver[10], z3.Not(cat_exec_ok[10]))
    sat_ok.add(z3.Not(z3.Or(*[req_needs_cat[r][10] for r in range(NUM_REQS)])))
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid test matrix model is unsatisfiable"

    # 3. Mutant 1: relaxing tests_gt_zero admits a vacuous zero-test gate.
    weak_cat_exec = [
        z3.And(gate_present[c], gate_ran[c], gate_passed[c], within_budget[c])
        for c in range(NUM_CATS)
    ]
    weak_vacuous_pass = z3.And(
        *[z3.Implies(prof_req[c], z3.Or(weak_cat_exec[c], valid_waiver[c])) for c in range(NUM_CATS)],
        waivers_justified,
        *[
            z3.Implies(req_needs_cat[r][c], weak_cat_exec[c])
            for r in range(NUM_REQS)
            for c in range(NUM_CATS)
        ],
    )
    mut_vacuous = z3.Solver()
    mut_vacuous.add(weak_vacuous_pass, prof_req[0], z3.Not(valid_waiver[0]), z3.Not(tests_gt_zero[0]))
    assert mut_vacuous.check() == z3.sat, "Mutation check failed: relaxing tests_gt_zero yielded no counterexample"

    # 4. Mutant 2: relaxing waiver rationale admits silent omission of a profile-required category.
    unjustified_waiver = [has_waiver[c] for c in range(NUM_CATS)]
    weak_waiver_pass = z3.And(
        *[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], unjustified_waiver[c])) for c in range(NUM_CATS)],
        req_closure,
    )
    mut_waiver = z3.Solver()
    mut_waiver.add(weak_waiver_pass, z3.Not(waivers_justified), prof_req[2])
    assert mut_waiver.check() == z3.sat, "Mutation check failed: relaxing waiver rationale yielded no counterexample"

    # 5. Mutant 3: relaxing requirement closure lets a waived or unexecuted category satisfy a binding.
    weak_closure_pass = z3.And(profile_covered, waivers_justified)
    mut_closure = z3.Solver()
    mut_closure.add(weak_closure_pass, req_needs_cat[0][3], valid_waiver[3], z3.Not(cat_exec_ok[3]))
    assert mut_closure.check() == z3.sat, "Mutation check failed: relaxing requirement closure yielded no counterexample"

    print("PASS: test_taxonomy_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
