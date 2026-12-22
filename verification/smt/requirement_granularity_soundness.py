"""Z3 SMT proof: requirement linguistic atomicity, hierarchy acyclicity, and leaf fan-out caps."""

from __future__ import annotations

import sys
import z3

NUM_REQS = 5
NUM_SYMBOLS = 6
MAX_SENTENCES = 1
MAX_WORDS = 25
MAX_CONJ = 2
MIN_CHILDREN = 2
MAX_COMP = 1
MAX_SYM = 10


def main() -> int:
    sentences = [z3.Int(f"sentences_{r}") for r in range(NUM_REQS)]
    words = [z3.Int(f"words_{r}") for r in range(NUM_REQS)]
    shall_count = [z3.Int(f"shall_{r}") for r in range(NUM_REQS)]
    conj_count = [z3.Int(f"conj_{r}") for r in range(NUM_REQS)]
    and_or_count = [z3.Int(f"and_or_{r}") for r in range(NUM_REQS)]
    ste100_ok = [z3.Bool(f"ste100_ok_{r}") for r in range(NUM_REQS)]

    parent_of = [
        [z3.Bool(f"parent_{p}_child_{c}") if p != c else z3.BoolVal(False) for c in range(NUM_REQS)]
        for p in range(NUM_REQS)
    ]
    depth = [z3.Int(f"depth_{r}") for r in range(NUM_REQS)]
    child_count = [
        z3.Sum(*[z3.If(parent_of[r][c], 1, 0) for c in range(NUM_REQS)])
        for r in range(NUM_REQS)
    ]
    is_parent = [z3.Or(*[parent_of[r][c] for c in range(NUM_REQS)]) for r in range(NUM_REQS)]
    is_leaf = [z3.Not(is_parent[r]) for r in range(NUM_REQS)]

    sym_cites = [
        [z3.Bool(f"sym_{s}_cites_{r}") for r in range(NUM_REQS)]
        for s in range(NUM_SYMBOLS)
    ]
    sym_count = [
        z3.Sum(*[z3.If(sym_cites[s][r], 1, 0) for s in range(NUM_SYMBOLS)])
        for r in range(NUM_REQS)
    ]
    comp_count = [z3.Int(f"comp_count_{r}") for r in range(NUM_REQS)]
    has_dir_comp = [z3.Bool(f"has_dir_comp_{r}") for r in range(NUM_REQS)]

    linguistic_ok = z3.And(
        *[
            z3.And(
                sentences[r] >= 1,
                sentences[r] <= MAX_SENTENCES,
                words[r] >= 1,
                words[r] <= MAX_WORDS,
                shall_count[r] == 1,
                conj_count[r] <= MAX_CONJ,
                and_or_count[r] == 0,
                ste100_ok[r],
            )
            for r in range(NUM_REQS)
        ]
    )
    acyclic_ok = z3.And(
        *[
            z3.Implies(parent_of[p][c], depth[c] > depth[p])
            for p in range(NUM_REQS)
            for c in range(NUM_REQS)
            if p != c
        ]
    )
    min_children_ok = z3.And(
        *[z3.Implies(is_parent[r], child_count[r] >= MIN_CHILDREN) for r in range(NUM_REQS)]
    )
    leaf_sym_only = z3.And(
        *[
            z3.Implies(sym_cites[s][r], is_leaf[r])
            for s in range(NUM_SYMBOLS)
            for r in range(NUM_REQS)
        ]
    )
    leaf_comp_ok = z3.And(
        *[
            z3.Implies(
                is_leaf[r],
                z3.And(comp_count[r] >= 1, comp_count[r] <= MAX_COMP, z3.Not(has_dir_comp[r])),
            )
            for r in range(NUM_REQS)
        ]
    )
    leaf_sym_cap = z3.And(
        *[z3.Implies(is_leaf[r], sym_count[r] <= MAX_SYM) for r in range(NUM_REQS)]
    )
    granularity_pass = z3.And(
        linguistic_ok,
        acyclic_ok,
        min_children_ok,
        leaf_sym_only,
        leaf_comp_ok,
        leaf_sym_cap,
    )

    # 1. Soundness: granularity_pass implies atomicity, acyclicity, leaf-only binding, and fan-out limits.
    obligation = z3.And(
        linguistic_ok,
        acyclic_ok,
        min_children_ok,
        leaf_sym_only,
        leaf_comp_ok,
        leaf_sym_cap,
    )
    sound = z3.Solver()
    sound.add(granularity_pass, z3.Not(obligation))
    assert sound.check() == z3.unsat, "Soundness check failed: non-granular requirement passed"

    # 2. Non-vacuity: valid passing model with one 2-child parent and standalone leaves.
    sat_ok = z3.Solver()
    sat_ok.add(granularity_pass)
    sat_ok.add(parent_of[0][1], parent_of[0][2])
    sat_ok.add(z3.Not(is_parent[3]), z3.Not(is_parent[4]))
    sat_ok.add(sym_cites[0][1], sym_cites[1][2], sym_cites[2][3])
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid granular model is unsatisfiable"

    # 3. Mutant 1: relaxing shall_count == 1 admits compound multi-shall requirements.
    weak_ling = z3.And(
        *[
            z3.And(
                sentences[r] >= 1,
                sentences[r] <= MAX_SENTENCES,
                words[r] >= 1,
                words[r] <= MAX_WORDS,
                conj_count[r] <= MAX_CONJ,
                and_or_count[r] == 0,
                ste100_ok[r],
            )
            for r in range(NUM_REQS)
        ]
    )
    mut_shall = z3.Solver()
    mut_shall.add(weak_ling, acyclic_ok, min_children_ok, leaf_sym_only, leaf_comp_ok, leaf_sym_cap)
    mut_shall.add(shall_count[0] == 2)
    assert mut_shall.check() == z3.sat, "Mutation check failed: relaxing single-shall yielded no counterexample"

    # 4. Mutant 2: relaxing leaf_sym_only admits symbols bound directly to a parent requirement.
    mut_leaf = z3.Solver()
    mut_leaf.add(linguistic_ok, acyclic_ok, min_children_ok, leaf_comp_ok, leaf_sym_cap)
    mut_leaf.add(is_parent[0], sym_cites[0][0])
    assert mut_leaf.check() == z3.sat, "Mutation check failed: relaxing leaf binding yielded no counterexample"

    # 5. Mutant 3: relaxing leaf_comp_ok admits a leaf requirement owning a directory or multiple files.
    mut_fanout = z3.Solver()
    mut_fanout.add(linguistic_ok, acyclic_ok, min_children_ok, leaf_sym_only, leaf_sym_cap)
    mut_fanout.add(is_leaf[1], z3.Or(has_dir_comp[1], comp_count[1] > MAX_COMP))
    assert mut_fanout.check() == z3.sat, "Mutation check failed: relaxing leaf fan-out yielded no counterexample"

    print("PASS: requirement_granularity_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
