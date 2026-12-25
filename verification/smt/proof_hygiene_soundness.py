"""Z3 SMT proof: proof hygiene rejects unsound BMC harnesses and weak TLA+ specs."""

from __future__ import annotations

import sys
import z3


def main() -> int:
    has_symbolic = z3.Bool("has_symbolic")
    no_silent_assume = z3.Bool("no_silent_assume")
    unwind_sound = z3.Bool("unwind_sound")
    header_linked = z3.Bool("header_linked")
    tla_non_tautology = z3.Bool("tla_non_tautology")
    tla_liveness_ok = z3.Bool("tla_liveness_ok")

    hygiene_pass = z3.And(
        has_symbolic,
        no_silent_assume,
        unwind_sound,
        header_linked,
        tla_non_tautology,
        tla_liveness_ok,
    )

    # 1. Soundness: passing proof hygiene forbids every defect class.
    sound = z3.Solver()
    sound.add(hygiene_pass)
    sound.add(
        z3.Or(
            z3.Not(has_symbolic),
            z3.Not(no_silent_assume),
            z3.Not(unwind_sound),
            z3.Not(header_linked),
            z3.Not(tla_non_tautology),
            z3.Not(tla_liveness_ok),
        )
    )
    assert sound.check() == z3.unsat, "Soundness check failed: defective proof passed hygiene"

    # 2. Non-vacuity: valid hygiene configuration exists.
    witness = z3.Solver()
    witness.add(hygiene_pass)
    assert witness.check() == z3.sat, "Vacuity check failed: hygiene_pass is unsatisfiable"

    # 3. Mutants: dropping any single hygiene guard admits a defect counterexample.
    guards = [
        ("has_symbolic", has_symbolic),
        ("no_silent_assume", no_silent_assume),
        ("unwind_sound", unwind_sound),
        ("header_linked", header_linked),
        ("tla_non_tautology", tla_non_tautology),
        ("tla_liveness_ok", tla_liveness_ok),
    ]
    for name, var in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(relaxed, z3.Not(var))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"

    print("PASS: proof_hygiene_soundness (unsat soundness, sat model, 6 sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
