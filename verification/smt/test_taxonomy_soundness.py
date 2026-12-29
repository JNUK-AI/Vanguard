"""Z3 SMT proof: full-spectrum testing taxonomy, passing counts, finite metrics, and provenance."""

from __future__ import annotations

import sys
import z3

NUM_CATS = 11
NUM_REQS = 4


def _build_matrix_vars() -> dict[str, object]:
    """Allocate symbolic arrays modelling test categories, waivers, and execution flags."""
    prof_req = [z3.Bool(f"prof_req_{c}") for c in range(NUM_CATS)]
    has_waiver = [z3.Bool(f"has_waiver_{c}") for c in range(NUM_CATS)]
    has_rationale = [z3.Bool(f"has_rationale_{c}") for c in range(NUM_CATS)]
    valid_waiver = [z3.And(has_waiver[c], has_rationale[c]) for c in range(NUM_CATS)]
    flags = {
        name: [z3.Bool(f"{name}_{c}") for c in range(NUM_CATS)]
        for name in ("gate_present", "gate_ran", "passed_tests_gt_zero", "gate_passed", "within_budget", "metrics_finite", "provenance_valid", "runtime_module_executed")
    }
    cat_exec_ok = [z3.And(*[flags[n][c] for n in flags]) for c in range(NUM_CATS)]
    req_needs_cat = [[z3.Bool(f"req_{r}_cat_{c}") for c in range(NUM_CATS)] for r in range(NUM_REQS)]
    profile_covered = z3.And(*[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], valid_waiver[c])) for c in range(NUM_CATS)])
    waivers_justified = z3.And(*[z3.Implies(has_waiver[c], has_rationale[c]) for c in range(NUM_CATS)])
    req_closure = z3.And(*[z3.Implies(req_needs_cat[r][c], cat_exec_ok[c]) for r in range(NUM_REQS) for c in range(NUM_CATS)])
    return {
        "prof_req": prof_req,
        "has_waiver": has_waiver,
        "valid_waiver": valid_waiver,
        "flags": flags,
        "cat_exec_ok": cat_exec_ok,
        "req_needs_cat": req_needs_cat,
        "profile_covered": profile_covered,
        "waivers_justified": waivers_justified,
        "req_closure": req_closure,
        "matrix_pass": z3.And(profile_covered, waivers_justified, req_closure),
    }


def _check_flag_mutants(m: dict[str, object]) -> None:
    """Confirm relaxing skipped-test, finite-metric, or provenance guards admits defects."""
    flags = m["flags"]
    prof_req, valid_waiver, req_needs_cat = m["prof_req"], m["valid_waiver"], m["req_needs_cat"]
    for idx, dropped in enumerate(("passed_tests_gt_zero", "metrics_finite", "provenance_valid", "runtime_module_executed")):
        weak = [z3.And(*[flags[n][c] for n in flags if n != dropped]) for c in range(NUM_CATS)]
        mut = z3.Solver()
        mut.add(
            *[z3.Implies(prof_req[c], z3.Or(weak[c], valid_waiver[c])) for c in range(NUM_CATS)],
            m["waivers_justified"],
            *[z3.Implies(req_needs_cat[r][c], weak[c]) for r in range(NUM_REQS) for c in range(NUM_CATS)],
            prof_req[idx],
            z3.Not(valid_waiver[idx]),
            z3.Not(flags[dropped][idx]),
        )
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {dropped} yielded no counterexample"


def _check_waiver_and_closure_mutants(m: dict[str, object]) -> None:
    """Confirm relaxing waiver rationale or requirement closure admits unsound states."""
    prof_req, has_waiver, valid_waiver = m["prof_req"], m["has_waiver"], m["valid_waiver"]
    cat_exec_ok, req_needs_cat = m["cat_exec_ok"], m["req_needs_cat"]
    mut_waiver = z3.Solver()
    mut_waiver.add(
        *[z3.Implies(prof_req[c], z3.Or(cat_exec_ok[c], has_waiver[c])) for c in range(NUM_CATS)],
        m["req_closure"],
        z3.Not(m["waivers_justified"]),
        prof_req[3],
    )
    assert mut_waiver.check() == z3.sat, "Mutation check failed: relaxing waiver rationale yielded no counterexample"

    mut_closure = z3.Solver()
    mut_closure.add(m["profile_covered"], m["waivers_justified"], req_needs_cat[0][4], valid_waiver[4], z3.Not(cat_exec_ok[4]))
    assert mut_closure.check() == z3.sat, "Mutation check failed: relaxing requirement closure yielded no counterexample"


def main() -> int:
    """Run test taxonomy soundness, non-vacuity, and mutant checks."""
    m = _build_matrix_vars()
    flags = m["flags"]
    unwaived_exec = z3.And(*[
        z3.Implies(z3.And(m["prof_req"][c], z3.Not(m["valid_waiver"][c])), z3.And(*[flags[n][c] for n in flags]))
        for c in range(NUM_CATS)
    ])
    req_cannot_waive = z3.And(*[
        z3.Implies(m["req_needs_cat"][r][c], z3.And(*[flags[n][c] for n in flags]))
        for r in range(NUM_REQS)
        for c in range(NUM_CATS)
    ])
    sound = z3.Solver()
    sound.add(m["matrix_pass"], z3.Not(z3.And(unwaived_exec, req_cannot_waive)))
    assert sound.check() == z3.unsat, "Soundness check failed: unsound category passed closure"

    sat_ok = z3.Solver()
    sat_ok.add(
        m["matrix_pass"],
        m["prof_req"][0], m["prof_req"][1], m["prof_req"][10],
        m["req_needs_cat"][0][0], m["req_needs_cat"][1][1],
        m["has_waiver"][10], z3.Not(m["cat_exec_ok"][10]),
        z3.Not(z3.Or(*[m["req_needs_cat"][r][10] for r in range(NUM_REQS)])),
    )
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid test matrix model is unsatisfiable"

    _check_flag_mutants(m)
    _check_waiver_and_closure_mutants(m)
    print("PASS: test_taxonomy_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
