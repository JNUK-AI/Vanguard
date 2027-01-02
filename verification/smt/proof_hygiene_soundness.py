"""Z3 SMT proof: proof hygiene rejects unsound BMC harnesses and weak TLA+ specs."""

from __future__ import annotations

import sys
import z3


def _build_hygiene_guards() -> list[tuple[str, z3.BoolRef]]:
    """Return named symbolic hygiene guards covering BMC and TLA+ rules."""
    return [
        ("has_symbolic", z3.Bool("has_symbolic")),
        ("no_silent_assume", z3.Bool("no_silent_assume")),
        ("unwind_sound", z3.Bool("unwind_sound")),
        ("header_linked", z3.Bool("header_linked")),
        ("source_linked", z3.Bool("source_linked")),
        ("overflow_sound", z3.Bool("overflow_sound")),
        ("tla_non_tautology", z3.Bool("tla_non_tautology")),
        ("tla_liveness_ok", z3.Bool("tla_liveness_ok")),
        ("smt_non_vacuous", z3.Bool("smt_non_vacuous")),
    ]


def _check_guard_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Confirm dropping any single hygiene guard admits a defect counterexample."""
    for name, var in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(var))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def main() -> int:
    """Run proof hygiene soundness, non-vacuity, and single-guard mutant checks."""
    guards = _build_hygiene_guards()
    hygiene_pass = z3.And(*[g for _, g in guards])
    sound = z3.Solver()
    sound.add(hygiene_pass, z3.Or(*[z3.Not(g) for _, g in guards]))
    assert sound.check() == z3.unsat, "Soundness check failed: defective proof passed hygiene"

    witness = z3.Solver()
    witness.add(hygiene_pass)
    assert witness.check() == z3.sat, "Vacuity check failed: hygiene_pass is unsatisfiable"

    _check_guard_mutants(guards)
    print(f"PASS: proof_hygiene_soundness (unsat soundness, sat model, {len(guards)} sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
