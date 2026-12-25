"""Z3 SMT proof: per-edge include/import DAG compliance, cycle rejection, and library isolation."""

from __future__ import annotations

import sys
import z3

NUM_MODULES = 4
NUM_LIBS = 2
NUM_LIB_INCLUDES = 3


def _build_dag_terms() -> dict[str, z3.BoolRef]:
    """Build symbolic include/import DAG, cycle, and library-isolation terms."""
    rank = [z3.Int(f"rank_{i}") for i in range(NUM_MODULES)]
    allowed = [[z3.Bool(f"allowed_{i}_{j}") for j in range(NUM_MODULES)] for i in range(NUM_MODULES)]
    inc = [[z3.Bool(f"inc_{i}_{j}") for j in range(NUM_MODULES)] for i in range(NUM_MODULES)]
    py_imp = [[z3.Bool(f"py_imp_{i}_{j}") for j in range(NUM_MODULES)] for i in range(NUM_MODULES)]
    spec_is_dag = z3.And(
        *[z3.Implies(allowed[i][j], rank[i] > rank[j]) for i in range(NUM_MODULES) for j in range(NUM_MODULES) if i != j]
    )
    edge_check_pass = z3.And(
        *[z3.Implies(inc[i][j], allowed[i][j]) for i in range(NUM_MODULES) for j in range(NUM_MODULES) if i != j]
    )
    py_edge_pass = z3.And(
        *[z3.Implies(py_imp[i][j], allowed[i][j]) for i in range(NUM_MODULES) for j in range(NUM_MODULES) if i != j]
    )
    has_2_cycle = z3.Or(*[z3.And(inc[i][j], inc[j][i]) for i in range(NUM_MODULES) for j in range(NUM_MODULES) if i < j])
    has_3_cycle = z3.Or(
        *[
            z3.And(inc[i][j], inc[j][k], inc[k][i])
            for i in range(NUM_MODULES)
            for j in range(NUM_MODULES)
            for k in range(NUM_MODULES)
            if i != j and j != k and i != k
        ]
    )
    py_2_cycle = z3.Or(
        *[z3.And(py_imp[i][j], py_imp[j][i]) for i in range(NUM_MODULES) for j in range(NUM_MODULES) if i < j]
    )
    return {
        "spec_is_dag": spec_is_dag,
        "edge_check_pass": edge_check_pass,
        "py_edge_pass": py_edge_pass,
        "has_cycle": z3.Or(has_2_cycle, has_3_cycle),
        "has_2_cycle": has_2_cycle,
        "py_2_cycle": py_2_cycle,
        "sample_dag": z3.And(inc[1][0], inc[2][1], inc[3][2], py_imp[2][1], py_imp[1][0]),
    }


def _check_library_isolation() -> z3.BoolRef:
    """Prove single and multi-entry library isolation rejects forbidden includes."""
    per_lib_pass: list[z3.BoolRef] = []
    per_lib_bad: list[z3.BoolRef] = []
    for lib_idx in range(NUM_LIBS):
        lib_prefix = [z3.Bool(f"lib_{lib_idx}_prefix_{k}") for k in range(NUM_LIB_INCLUDES)]
        lib_sub = [z3.Bool(f"lib_{lib_idx}_sub_{k}") for k in range(NUM_LIB_INCLUDES)]
        per_lib_pass.append(z3.And(*[z3.Not(z3.Or(lib_prefix[k], lib_sub[k])) for k in range(NUM_LIB_INCLUDES)]))
        per_lib_bad.append(z3.Or(*[z3.Or(lib_prefix[k], lib_sub[k]) for k in range(NUM_LIB_INCLUDES)]))
    lib_iso_pass = z3.And(*per_lib_pass)
    sound_iso = z3.Solver()
    sound_iso.add(lib_iso_pass, z3.Or(*per_lib_bad))
    assert sound_iso.check() == z3.unsat, "Soundness check failed: forbidden library include passed"
    mut_array = z3.Solver()
    mut_array.add(per_lib_pass[0], per_lib_bad[1])
    assert mut_array.check() == z3.sat, "Mutation check failed: skipping array entry admitted no counterexample"
    return lib_iso_pass


def _check_python_dag(terms: dict[str, z3.BoolRef]) -> None:
    """Verify Python intra-package import DAG soundness and cycle mutant."""
    sound_py = z3.Solver()
    sound_py.add(terms["spec_is_dag"], terms["py_edge_pass"], terms["py_2_cycle"])
    assert sound_py.check() == z3.unsat, "Soundness check failed: Python import cycle admitted under DAG spec"

    mut_py = z3.Solver()
    mut_py.add(terms["py_edge_pass"], terms["py_2_cycle"])
    assert mut_py.check() == z3.sat, "Mutation check failed: relaxing spec_is_dag admitted no Python import cycle"


def main() -> int:
    """Run DAG, Python import-DAG, library isolation, and mutant checks."""
    terms = _build_dag_terms()
    lib_iso_pass = _check_library_isolation()

    sound_dag = z3.Solver()
    sound_dag.add(terms["spec_is_dag"], terms["edge_check_pass"], terms["has_cycle"])
    assert sound_dag.check() == z3.unsat, "Soundness check failed: cycle admitted under DAG spec"
    _check_python_dag(terms)

    sat_ok = z3.Solver()
    sat_ok.add(terms["spec_is_dag"], terms["edge_check_pass"], terms["py_edge_pass"], lib_iso_pass, terms["sample_dag"])
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid DAG graph is unsatisfiable"

    mut = z3.Solver()
    mut.add(terms["edge_check_pass"], terms["has_2_cycle"])
    assert mut.check() == z3.sat, "Mutation check failed: relaxing spec_is_dag admitted no cycle"

    print("PASS: dag_isolation_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
