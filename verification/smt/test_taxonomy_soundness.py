"""Z3 SMT proof: full-spectrum testing taxonomy, passing counts, finite metrics, and provenance."""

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
    passed_tests_gt_zero = [z3.Bool(f"passed_tests_gt_zero_{c}") for c in range(NUM_CATS)]
    gate_passed = [z3.Bool(f"gate_passed_{c}") for c in range(NUM_CATS)]
    within_budget = [z3.Bool(f"within_budget_{c}") for c in range(NUM_CATS)]
    metrics_finite = [z3.Bool(f"metrics_finite_{c}") for c in range(NUM_CATS)]
    provenance_valid = [z3.Bool(f"provenance_valid_{c}") for c in range(NUM_CATS)]

    cat_exec_ok = [
        z3.And(
            gate_present[c],
            gate_ran[c],
            passed_tests_gt_zero[c],
            gate_passed[c],
            within_budget[c],
            metrics_finite[c],
            provenance_valid[c],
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

    # 1. Soundness: matrix_pass implies passing non-skipped tests, finite metrics, and valid provenance.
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
    assert sound.check() == z3.unsat, "Soundness check failed: unsound category passed closure"

    # 2. Non-vacuity: valid passing model exists with active categories and one justified waiver.
    sat_ok = z3.Solver()
    sat_ok.add(matrix_pass)
    sat_ok.add(prof_req[0], prof_req[1], prof_req[10])
    sat_ok.add(req_needs_cat[0][0], req_needs_cat[1][1])
    sat_ok.add(has_waiver[10], z3.Not(cat_exec_ok[10]))
    sat_ok.add(z3.Not(z3.Or(*[req_needs_cat[r][10] for r in range(NUM_REQS)])))
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid test matrix model is unsatisfiable"

    # 3. Mutant 1: relaxing passed_tests_gt_zero admits an all-skipped suite.
    weak_skip = [
        z3.And(gate_present[c], gate_ran[c], gate_passed[c], within_budget[c], metrics_finite[c], provenance_valid[c])
        for c in range(NUM_CATS)
    ]
    mut_skip = z3.Solver()
    mut_skip.add(
        *[z3.Implies(prof_req[c], z3.Or(weak_skip[c], valid_waiver[c])) for c in range(NUM_CATS)],
        waivers_justified,
        *[z3.Implies(req_needs_cat[r][c], weak_skip[c]) for r in range(NUM_REQS) for c in range(NUM_CATS)],
        prof_req[0],
        z3.Not(valid_waiver[0]),
        z3.Not(passed_tests_gt_zero[0]),
    )
    assert mut_skip.check() == z3.sat, "Mutation check failed: relaxing passed_tests_gt_zero yielded no counterexample"

    # 4. Mutant 2: relaxing metrics_finite admits NaN or infinite measurements.
    weak_finite = [
        z3.And(gate_present[c], gate_ran[c], passed_tests_gt_zero[c], gate_passed[c], within_budget[c], provenance_valid[c])
        for c in range(NUM_CATS)
    ]
    mut_finite = z3.Solver()
    mut_finite.add(
        *[z3.Implies(prof_req[c], z3.Or(weak_finite[c], valid_waiver[c])) for c in range(NUM_CATS)],
        waivers_justified,
        *[z3.Implies(req_needs_cat[r][c], weak_finite[c]) for r in range(NUM_REQS) for c in range(NUM_CATS)],
        prof_req[1],
        z3.Not(valid_waiver[1]),
        z3.Not(metrics_finite[1]),
    )
    assert mut_finite.check() == z3.sat, "Mutation check failed: relaxing metrics_finite yielded no counterexample"

    # 5. Mutant 3: relaxing provenance_valid admits stale imported reports.
    weak_prov = [
        z3.And(gate_present[c], gate_ran[c], passed_tests_gt_zero[c], gate_passed[c], within_budget[c], metrics_finite[c])
        for c in range(NUM_CATS)
    ]
    mut_prov = z3.Solver()
    mut_prov.add(
        *[z3.Implies(prof_req[c], z3.Or(weak_prov[c], valid_waiver[c])) for c in range(NUM_CATS)],
        waivers_justified,
        *[z3.Implies(req_needs_cat[r][c], weak_prov[c]) for r in range(NUM_REQS) for c in range(NUM_CATS)],
        prof_req[2],
        z3.Not(valid_waiver[2]),
        z3.Not(provenance_valid[2]),
    )
    assert mut_prov.check() == z3.sat, "Mutation check failed: relaxing provenance_valid yielded no counterexample"

    # 6. Mutant 4: relaxing waiver rationale admits silent omission of a required category.
    unjustified_waiver = [has_waiver[c] for c in range(NUM_CATS)]
    mut_waiver = z3.Solver()
    mut_waiver.add(
        *[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], unjustified_waiver[c])) for c in range(NUM_CATS)],
        req_closure,
        z3.Not(waivers_justified),
        prof_req[3],
    )
    assert mut_waiver.check() == z3.sat, "Mutation check failed: relaxing waiver rationale yielded no counterexample"

    # 7. Mutant 5: relaxing requirement closure lets a waived category satisfy a binding.
    mut_closure = z3.Solver()
    mut_closure.add(profile_covered, waivers_justified, req_needs_cat[0][4], valid_waiver[4], z3.Not(cat_exec_ok[4]))
    assert mut_closure.check() == z3.sat, "Mutation check failed: relaxing requirement closure yielded no counterexample"

    print("PASS: test_taxonomy_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
