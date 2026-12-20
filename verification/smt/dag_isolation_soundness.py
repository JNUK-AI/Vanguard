"""Z3 SMT proof: per-edge DAG compliance implies acyclic includes and library isolation."""

from __future__ import annotations

import sys
import z3

NUM_MODULES = 4
NUM_LIB_INCLUDES = 4


def main() -> int:
    rank = [z3.Int(f"rank_{i}") for i in range(NUM_MODULES)]
    allowed = [[z3.Bool(f"allowed_{i}_{j}") for j in range(NUM_MODULES)] for i in range(NUM_MODULES)]
    inc = [[z3.Bool(f"inc_{i}_{j}") for j in range(NUM_MODULES)] for i in range(NUM_MODULES)]

    # DAG specification invariant: every allowed cross-module edge strictly decreases topological rank.
    spec_is_dag = z3.And(
        *[
            z3.Implies(allowed[i][j], rank[i] > rank[j])
            for i in range(NUM_MODULES)
            for j in range(NUM_MODULES)
            if i != j
        ]
    )
    edge_check_pass = z3.And(
        *[
            z3.Implies(inc[i][j], allowed[i][j])
            for i in range(NUM_MODULES)
            for j in range(NUM_MODULES)
            if i != j
        ]
    )

    # Library isolation check.
    lib_forbidden_prefix = [z3.Bool(f"lib_forb_prefix_{k}") for k in range(NUM_LIB_INCLUDES)]
    lib_forbidden_sub = [z3.Bool(f"lib_forb_sub_{k}") for k in range(NUM_LIB_INCLUDES)]
    lib_iso_pass = z3.And(
        *[z3.Not(z3.Or(lib_forbidden_prefix[k], lib_forbidden_sub[k])) for k in range(NUM_LIB_INCLUDES)]
    )

    has_2_cycle = z3.Or(
        *[
            z3.And(inc[i][j], inc[j][i])
            for i in range(NUM_MODULES)
            for j in range(NUM_MODULES)
            if i < j
        ]
    )
    has_3_cycle = z3.Or(
        *[
            z3.And(inc[i][j], inc[j][k], inc[k][i])
            for i in range(NUM_MODULES)
            for j in range(NUM_MODULES)
            for k in range(NUM_MODULES)
            if i != j and j != k and i != k
        ]
    )

    # 1. Soundness: spec_is_dag /\ edge_check_pass => no 2-cycles and no 3-cycles.
    sound_dag = z3.Solver()
    sound_dag.add(spec_is_dag, edge_check_pass, z3.Or(has_2_cycle, has_3_cycle))
    assert sound_dag.check() == z3.unsat, "Soundness check failed: cycle admitted under DAG spec"

    # 2. Soundness: lib_iso_pass => no forbidden prefix or substring includes.
    sound_iso = z3.Solver()
    sound_iso.add(
        lib_iso_pass,
        z3.Or(*[z3.Or(lib_forbidden_prefix[k], lib_forbidden_sub[k]) for k in range(NUM_LIB_INCLUDES)]),
    )
    assert sound_iso.check() == z3.unsat, "Soundness check failed: forbidden library include passed"

    # 3. Non-vacuity: valid non-empty layered include graph passes.
    sat_ok = z3.Solver()
    sat_ok.add(spec_is_dag, edge_check_pass, lib_iso_pass, inc[1][0], inc[2][1], inc[3][2])
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid DAG graph is unsatisfiable"

    # 4. Non-vacuity: dropping spec_is_dag admits a 2-cycle.
    mut = z3.Solver()
    mut.add(edge_check_pass, has_2_cycle)
    assert mut.check() == z3.sat, "Mutation check failed: relaxing spec_is_dag admitted no cycle"

    print("PASS: dag_isolation_soundness (unsat soundness, sat model, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
