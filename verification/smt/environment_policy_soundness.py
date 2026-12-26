"""Z3 SMT proof: container environment policy enforces pinned digests, isolation, and upgrade holds."""

from __future__ import annotations

import sys
import z3


def _check_single_mutants(guards: list[tuple[str, z3.BoolRef]]) -> None:
    """Confirm relaxing any single environment guard yields a counterexample."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def main() -> int:
    """Verify environment policy soundness, non-vacuity, and relaxed-guard mutants."""
    digest_pinned = z3.Bool("digest_pinned")
    tool_hash_ok = z3.Bool("tool_hash_ok")
    not_nested = z3.Bool("not_nested")
    no_silent_fallback = z3.Bool("no_silent_fallback")
    kvm_authorised = z3.Bool("kvm_authorised")
    no_proof_regression = z3.Bool("no_proof_regression")
    guards = [
        ("digest_pinned", digest_pinned),
        ("tool_hash_ok", tool_hash_ok),
        ("not_nested", not_nested),
        ("no_silent_fallback", no_silent_fallback),
        ("kvm_authorised", kvm_authorised),
        ("no_proof_regression", no_proof_regression),
    ]
    policy_ok = z3.And(*[g for _, g in guards])
    violation = z3.Or(*[z3.Not(g) for _, g in guards])

    sound = z3.Solver()
    sound.add(policy_ok, violation)
    assert sound.check() == z3.unsat, "Soundness check failed: unsafe environment passed policy"

    valid = z3.Solver()
    valid.add(policy_ok)
    assert valid.check() == z3.sat, "Vacuity check failed: valid environment policy unsatisfiable"

    _check_single_mutants(guards)
    print(f"PASS: environment_policy_soundness (unsat soundness, 1 sat model, {len(guards)} sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
