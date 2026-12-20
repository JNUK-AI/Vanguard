"""Z3 SMT proof: bidirectional SysML-to-C++ ABI map equality and derived constants."""

from __future__ import annotations

import sys
import z3

NUM_KEYS = 4


def main() -> int:
    m_pres = [z3.Bool(f"m_pres_{k}") for k in range(NUM_KEYS)]
    c_pres = [z3.Bool(f"c_pres_{k}") for k in range(NUM_KEYS)]
    m_val = [z3.BitVec(f"m_val_{k}", 64) for k in range(NUM_KEYS)]
    c_val = [z3.BitVec(f"c_val_{k}", 64) for k in range(NUM_KEYS)]

    key_errors = [
        z3.Or(
            z3.And(c_pres[k], z3.Not(m_pres[k])),
            z3.And(m_pres[k], z3.Not(c_pres[k])),
            z3.And(m_pres[k], c_pres[k], m_val[k] != c_val[k]),
        )
        for k in range(NUM_KEYS)
    ]
    compare_maps_pass = z3.And(*[z3.Not(e) for e in key_errors])

    exact_equiv = z3.And(
        *[z3.And(m_pres[k] == c_pres[k], z3.Implies(m_pres[k], m_val[k] == c_val[k])) for k in range(NUM_KEYS)]
    )

    # Derived constant checks (64-bit arithmetic add/sub).
    lhs = z3.BitVec("lhs", 64)
    rhs = z3.BitVec("rhs", 64)
    model_sub = z3.BitVec("model_sub", 64)
    model_add = z3.BitVec("model_add", 64)
    derived_ok = z3.And(model_sub == lhs - rhs, model_add == lhs + rhs)

    # 1. Soundness: compare_maps_pass <=> exact_equiv.
    sound = z3.Solver()
    sound.add(compare_maps_pass != exact_equiv)
    assert sound.check() == z3.unsat, "Soundness check failed: compare_maps diverges from exact equivalence"

    # 2. Soundness: derived constant agreement preserves algebraic relations.
    derived_sound = z3.Solver()
    derived_sound.add(derived_ok)
    derived_sound.add(z3.Not(z3.And((model_sub + rhs) == lhs, (model_add - rhs) == lhs)))
    assert derived_sound.check() == z3.unsat, "Soundness check failed: derived add/sub mismatch"

    # 3. Non-vacuity: valid refined pair exists.
    sat_ok = z3.Solver()
    sat_ok.add(compare_maps_pass, derived_ok, z3.Or(*m_pres))
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid ABI map pair is unsatisfiable"

    # 4. Non-vacuity: dropping missing-in-C++ check admits extra SysML key.
    weak_pass = z3.And(
        *[
            z3.Not(
                z3.Or(
                    z3.And(c_pres[k], z3.Not(m_pres[k])),
                    z3.And(m_pres[k], c_pres[k], m_val[k] != c_val[k]),
                )
            )
            for k in range(NUM_KEYS)
        ]
    )
    mut = z3.Solver()
    mut.add(weak_pass, z3.Not(exact_equiv))
    assert mut.check() == z3.sat, "Mutation check failed: dropping extra-in-SysML check yielded no counterexample"

    print("PASS: abi_refinement_soundness (unsat soundness, sat model, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
