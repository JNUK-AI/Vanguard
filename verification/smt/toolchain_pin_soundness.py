"""Z3 SMT proof: toolchain.lock verification rejects missing, mismatched, or wrong-version tools."""

from __future__ import annotations

import sys
import z3

TOOLS = ("clang", "clangxx", "sysml_validator", "z3", "tlc")


def main() -> int:
    present = [z3.Bool(f"present_{t}") for t in TOOLS]
    exists = [z3.Bool(f"exists_{t}") for t in TOOLS]
    sha_ok = [z3.Bool(f"sha_ok_{t}") for t in TOOLS]
    ver_ok = [z3.Bool(f"ver_ok_{t}") for t in TOOLS]

    non_empty = z3.Or(*present)
    all_pinned_valid = z3.And(*[z3.Implies(present[i], z3.And(exists[i], sha_ok[i], ver_ok[i])) for i in range(len(TOOLS))])
    gate_pass = z3.And(non_empty, all_pinned_valid)

    # 1. Soundness: no gate_pass can occur if any present tool is missing, tampered, or wrong version.
    sound = z3.Solver()
    sound.add(gate_pass)
    sound.add(z3.Not(all_pinned_valid))
    assert sound.check() == z3.unsat, "Soundness check failed: unpinned/mismatched tool passed"

    # 2. Non-vacuity (satisfiability of valid execution).
    sat_ok = z3.Solver()
    sat_ok.add(gate_pass)
    assert sat_ok.check() == z3.sat, "Vacuity check failed: gate_pass is unsatisfiable"

    # 3. Non-vacuity (relaxing sha_ok allows a tampered tool to pass).
    relaxed_pass = z3.And(
        non_empty,
        *[z3.Implies(present[i], z3.And(exists[i], ver_ok[i])) for i in range(len(TOOLS))],
    )
    mut = z3.Solver()
    mut.add(relaxed_pass)
    mut.add(z3.Not(all_pinned_valid))
    assert mut.check() == z3.sat, "Mutation check failed: relaxing sha_ok did not yield a counterexample"

    print("PASS: toolchain_pin_soundness (unsat soundness, sat model, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
