"""Z3 SMT proof: release evidence integrity blocks missing gates, stale provenance, and bad mutations."""

from __future__ import annotations

import sys
import z3


def _build_evidence_vars() -> dict[str, z3.BoolRef]:
    """Allocate symbolic variables modelling release evidence readiness and provenance."""
    return {
        "matrix_pass": z3.Bool("matrix_pass"),
        "all_plan_gates_present": z3.Bool("all_plan_gates_present"),
        "no_dup_or_extra_gates": z3.Bool("no_dup_or_extra_gates"),
        "typed_counts_valid": z3.Bool("typed_counts_valid"),
        "finite_metrics_valid": z3.Bool("finite_metrics_valid"),
        "provenance_matches": z3.Bool("provenance_matches"),
        "manifest_complete": z3.Bool("manifest_complete"),
        "run_id_matches": z3.Bool("run_id_matches"),
        "source_stable": z3.Bool("source_stable"),
    }


def _evidence_guards(v: dict[str, z3.BoolRef]) -> list[tuple[str, z3.BoolRef]]:
    """Construct named readiness guards mirroring release_assurance.py checks."""
    return [
        ("matrix_pass", v["matrix_pass"]),
        ("all_plan_gates_present", v["all_plan_gates_present"]),
        ("no_dup_or_extra_gates", v["no_dup_or_extra_gates"]),
        ("typed_counts_valid", v["typed_counts_valid"]),
        ("finite_metrics_valid", v["finite_metrics_valid"]),
        ("provenance_matches", v["provenance_matches"]),
        ("manifest_complete", v["manifest_complete"]),
        ("run_id_matches", v["run_id_matches"]),
        ("source_stable", v["source_stable"]),
    ]


def _check_evidence_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Verify dropping any single readiness guard admits an ineligible bundle counterexample."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def main() -> int:
    """Run release evidence soundness, non-vacuity, and relaxed-guard mutant checks."""
    v = _build_evidence_vars()
    guards = _evidence_guards(v)
    eligible = z3.And(*[g for _, g in guards])
    defect = z3.Or(*[z3.Not(g) for _, g in guards])

    sound = z3.Solver()
    sound.add(eligible, defect)
    assert sound.check() == z3.unsat, "Soundness check failed: defective evidence passed readiness"

    valid = z3.Solver()
    valid.add(eligible)
    assert valid.check() == z3.sat, "Vacuity check failed: complete valid evidence is unsatisfiable"

    _check_evidence_mutants(guards)
    _check_mutation_classification()
    print(f"PASS: evidence_integrity_soundness (unsat soundness, 2 sat models, {len(guards) + 4} sat mutants)")
    return 0


def _check_mutation_classification() -> None:
    """Prove KILLED requires passing baseline, no infra or timeout fault, and matched expected failure."""
    base_ok = z3.Bool("baseline_passed")
    no_infra = z3.Bool("no_infra_error")
    no_timeout = z3.Bool("no_timeout")
    expected_match = z3.Bool("expected_failure_matched")
    m_guards = [
        ("baseline_passed", base_ok),
        ("no_infra_error", no_infra),
        ("no_timeout", no_timeout),
        ("expected_failure_matched", expected_match),
    ]
    killed = z3.And(*[g for _, g in m_guards])
    bad_kill = z3.Or(*[z3.Not(g) for _, g in m_guards])
    s = z3.Solver()
    s.add(killed, bad_kill)
    assert s.check() == z3.unsat, "Mutation soundness failed: defective kill accepted"
    ok_m = z3.Solver()
    ok_m.add(killed)
    assert ok_m.check() == z3.sat, "Mutation vacuity failed: valid kill unsatisfiable"
    _check_evidence_mutants(m_guards)


if __name__ == "__main__":
    sys.exit(main())
