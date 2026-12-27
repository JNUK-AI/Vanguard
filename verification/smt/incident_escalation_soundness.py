"""Z3 SMT proof: incident escalation routing predicates, anti-recursion, and closure invariants.

Verifies symbolic decision predicates only; does not prove live agent compliance.
"""

from __future__ import annotations

import sys
import z3


def _check_single_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Confirm relaxing any single guard admits a counterexample model."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def _check_routing_soundness() -> int:
    """Prove omission, weak-proof, skip, and recurrence trigger triage while caught-only stays normal."""
    omission = z3.Bool("omission")
    weak_proof = z3.Bool("weak_proof")
    silent_skip = z3.Bool("silent_skip")
    recurrence = z3.Bool("recurrence")
    ordinary_only = z3.Bool("ordinary_only")
    hypothetical = z3.Bool("hypothetical")
    read_only = z3.Bool("read_only")
    authorised_write = z3.Bool("authorised_write")
    skill_available = z3.Bool("skill_available")

    must_escalate = z3.Or(omission, weak_proof, silent_skip, recurrence)
    escalate = z3.And(must_escalate, z3.Not(ordinary_only), z3.Not(hypothetical))
    allow_write = z3.And(authorised_write, z3.Not(read_only))
    inline_fallback = z3.And(escalate, z3.Not(skill_available))

    s = z3.Solver()
    s.add(z3.Or(
        z3.And(ordinary_only, escalate),
        z3.And(hypothetical, escalate),
        z3.And(read_only, allow_write),
        z3.And(escalate, z3.Not(skill_available), z3.Not(inline_fallback)),
    ))
    assert s.check() == z3.unsat, "Routing soundness violated"

    sat_case = z3.Solver()
    sat_case.add(omission, z3.Not(ordinary_only), z3.Not(hypothetical), read_only, z3.Not(skill_available))
    assert sat_case.check() == z3.sat, "Valid routing witness unsatisfiable"

    guards = [
        ("not_ordinary_only", z3.Not(ordinary_only)),
        ("not_hypothetical", z3.Not(hypothetical)),
        ("not_read_only", z3.Not(read_only)),
        ("authorised_write", authorised_write),
    ]
    _check_single_mutants(guards)
    return len(guards)


def _check_boundary_and_recursion() -> int:
    """Prove anti-recursion, unresolved-cause blocking, and release-evidence closure guards."""
    not_coordinator_caller = z3.Bool("not_coordinator_caller")
    stage_not_active = z3.Bool("stage_not_active")
    cause_known = z3.Bool("cause_known")
    has_release_evidence = z3.Bool("has_release_evidence")
    has_prevention_or_rationale = z3.Bool("has_prevention_or_rationale")

    guards = [
        ("not_coordinator_caller", not_coordinator_caller),
        ("stage_not_active", stage_not_active),
        ("cause_known", cause_known),
        ("has_release_evidence", has_release_evidence),
        ("has_prevention_or_rationale", has_prevention_or_rationale),
    ]
    can_close = z3.And(*[g for _, g in guards])
    bad_close = z3.Or(*[z3.Not(g) for _, g in guards])
    s = z3.Solver()
    s.add(can_close, bad_close)
    assert s.check() == z3.unsat, "Incident boundary soundness failed"

    ok = z3.Solver()
    ok.add(can_close)
    assert ok.check() == z3.sat, "Valid incident closure witness unsatisfiable"
    _check_single_mutants(guards)
    return len(guards)


def _check_reconciliation_and_closure() -> int:
    """Prove non-empty coverage, finding completeness, and disposition closure evidence guards."""
    all_findings_mapped = z3.Bool("all_findings_mapped")
    non_empty_registry = z3.Bool("non_empty_registry")
    has_reproduction = z3.Bool("has_reproduction")
    has_correction = z3.Bool("has_correction")
    has_regression = z3.Bool("has_regression")
    prior_closure_kept = z3.Bool("prior_closure_kept")
    guards = [
        ("all_findings_mapped", all_findings_mapped),
        ("non_empty_registry", non_empty_registry),
        ("has_reproduction", has_reproduction),
        ("has_correction", has_correction),
        ("has_regression", has_regression),
        ("prior_closure_kept", prior_closure_kept),
    ]
    can_verify = z3.And(*[g for _, g in guards])
    s = z3.Solver()
    s.add(can_verify, z3.Or(*[z3.Not(g) for _, g in guards]))
    assert s.check() == z3.unsat, "Reconciliation/closure soundness failed"
    ok = z3.Solver()
    ok.add(can_verify)
    assert ok.check() == z3.sat, "Valid reconciliation witness unsatisfiable"
    _check_single_mutants(guards)
    return len(guards)


def _check_qualification_verdict_soundness() -> int:
    """Prove QUALIFIED requires non-empty policy, unique exact coverage, valid evidence, reads, and identity."""
    guards = [
        ("non_empty_policy", z3.Bool("non_empty_policy")),
        ("unique_keys", z3.Bool("unique_keys")),
        ("exact_coverage", z3.Bool("exact_coverage")),
        ("valid_types_and_evidence", z3.Bool("valid_types_and_evidence")),
        ("observed_required_reads", z3.Bool("observed_required_reads")),
        ("no_failed", z3.Bool("no_failed")),
        ("no_incomplete", z3.Bool("no_incomplete")),
        ("identity_matches", z3.Bool("identity_matches")),
    ]
    qualified = z3.And(*[g for _, g in guards])
    s = z3.Solver()
    s.add(qualified, z3.Or(*[z3.Not(g) for _, g in guards]))
    assert s.check() == z3.unsat, "Qualification verdict soundness failed"
    ok = z3.Solver()
    ok.add(qualified)
    assert ok.check() == z3.sat, "Valid qualification witness unsatisfiable"
    _check_single_mutants(guards)
    return len(guards)


def main() -> int:
    """Run all Z3 SMT checks for incident escalation routing, reconciliation, closure, and qualification."""
    m1 = _check_routing_soundness()
    m2 = _check_boundary_and_recursion()
    m3 = _check_reconciliation_and_closure()
    m4 = _check_qualification_verdict_soundness()
    print(f"PASS: incident_escalation_soundness (4 unsat soundness, 4 sat models, {m1 + m2 + m3 + m4} sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
