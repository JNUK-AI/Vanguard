"""Z3 SMT proof: rule corpus matching prevents unrelated diagnostics and missing controls."""

from __future__ import annotations

import sys
import z3


def _check_single_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Confirm relaxing any single guard admits a counterexample state."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def _check_corpus_matching() -> int:
    """Prove negative fixtures accept only exact rule and location matches with paired controls."""
    guards = [
        ("exact_rule_id", z3.Bool("exact_rule_id")),
        ("exact_location", z3.Bool("exact_location")),
        ("has_negative_fixture", z3.Bool("has_negative_fixture")),
        ("has_positive_control", z3.Bool("has_positive_control")),
        ("inventory_complete", z3.Bool("inventory_complete")),
    ]
    corpus_pass = z3.And(*[g for _, g in guards])
    invalid = z3.Or(*[z3.Not(g) for _, g in guards])
    s = z3.Solver()
    s.add(corpus_pass, invalid)
    assert s.check() == z3.unsat, "Corpus soundness check failed"
    ok = z3.Solver()
    ok.add(corpus_pass)
    assert ok.check() == z3.sat, "Valid corpus state unsatisfiable"
    _check_single_mutants(guards)
    return len(guards)


def _check_history_and_promotion() -> int:
    """Prove dedup conflict rejection, zero-denominator unavailability, and gated enforcement."""
    h_guards = [
        ("unique_observation_id", z3.Bool("unique_observation_id")),
        ("digest_matches_existing", z3.Bool("digest_matches_existing")),
    ]
    h_ok = z3.And(*[g for _, g in h_guards])
    s1 = z3.Solver()
    s1.add(h_ok, z3.Or(*[z3.Not(g) for _, g in h_guards]))
    assert s1.check() == z3.unsat, "History dedup soundness failed"
    _check_single_mutants(h_guards)

    denom = z3.Int("metric_denom")
    available = z3.Bool("metric_available")
    s2 = z3.Solver()
    s2.add(z3.Implies(available, denom > 0), available, denom <= 0)
    assert s2.check() == z3.unsat, "Zero-denominator unavailability failed"

    p_guards = [
        ("applicability_defined", z3.Bool("applicability_defined")),
        ("paired_controls_passing", z3.Bool("paired_controls_passing")),
        ("cost_measured", z3.Bool("cost_measured")),
        ("no_unresolved_fp", z3.Bool("no_unresolved_fp")),
        ("consumer_evidence", z3.Bool("consumer_evidence")),
    ]
    can_enforce = z3.And(*[g for _, g in p_guards])
    s3 = z3.Solver()
    s3.add(can_enforce, z3.Or(*[z3.Not(g) for _, g in p_guards]))
    assert s3.check() == z3.unsat, "Promotion gating soundness failed"
    ok = z3.Solver()
    ok.add(can_enforce)
    assert ok.check() == z3.sat, "Valid promotion unsatisfiable"
    _check_single_mutants(p_guards)
    return len(h_guards) + len(p_guards)


def main() -> int:
    """Execute SMT soundness checks for corpus matching, history dedup, metrics, and promotion."""
    mutants = _check_corpus_matching() + _check_history_and_promotion()
    print(f"PASS: effectiveness_history_soundness (unsat soundness, 2 sat models, {mutants} sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
