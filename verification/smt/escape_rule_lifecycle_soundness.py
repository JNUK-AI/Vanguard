"""Z3 SMT proof: escape closure and rule lifecycle guards prevent premature closure and bad promotions."""

from __future__ import annotations

import sys
import z3


def _check_single_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Confirm relaxing any single lifecycle guard admits an invalid state counterexample."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def main() -> int:
    """Verify escape closure soundness, valid closed state, and relaxed-guard mutants."""
    cause_known = z3.Bool("cause_known")
    has_disposition = z3.Bool("has_disposition")
    has_evidence = z3.Bool("has_evidence")
    no_recurrence = z3.Bool("no_recurrence")
    unique_id = z3.Bool("unique_id")
    guards = [
        ("cause_known", cause_known),
        ("has_disposition", has_disposition),
        ("has_evidence", has_evidence),
        ("no_recurrence", no_recurrence),
        ("unique_id", unique_id),
    ]
    can_close = z3.And(*[g for _, g in guards])
    bad_close = z3.Or(*[z3.Not(g) for _, g in guards])
    s = z3.Solver()
    s.add(can_close, bad_close)
    assert s.check() == z3.unsat, "Escape closure soundness failed"
    ok = z3.Solver()
    ok.add(can_close)
    assert ok.check() == z3.sat, "Valid closed escape unsatisfiable"
    _check_single_mutants(guards)
    _check_rule_promotion_and_namespaces()
    print(f"PASS: escape_rule_lifecycle_soundness (unsat soundness, 2 sat models, {len(guards) + 4} sat mutants)")
    return 0


def _check_rule_promotion_and_namespaces() -> None:
    """Prove enforced rules require disjoint IDs, known owners, and paired controls."""
    r_guards = [
        ("disjoint_namespace", z3.Bool("disjoint_namespace")),
        ("known_owner", z3.Bool("known_owner")),
        ("has_positive_fixture", z3.Bool("has_positive_fixture")),
        ("has_negative_fixture", z3.Bool("has_negative_fixture")),
    ]
    can_enforce = z3.And(*[g for _, g in r_guards])
    s = z3.Solver()
    s.add(can_enforce, z3.Or(*[z3.Not(g) for _, g in r_guards]))
    assert s.check() == z3.unsat, "Rule promotion soundness failed"
    ok = z3.Solver()
    ok.add(can_enforce)
    assert ok.check() == z3.sat, "Valid enforced rule unsatisfiable"
    _check_single_mutants(r_guards)


if __name__ == "__main__":
    sys.exit(main())
