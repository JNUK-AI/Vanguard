"""Run one symbolic obligation in the pinned Z3 environment."""

import json
from pathlib import Path
import runpy
import sys

import z3


def check(path):
    """Solve three independent queries and retain the two concrete models.

    @satisfies REQ-VG-005-02
    """
    spec = runpy.run_path(str(path))
    domain, claim, witness, mutant = (spec[k] for k in ("domain", "claim", "witness", "mutant"))
    if not all(z3.is_bool(expr) for expr in (domain, claim, witness, mutant)):
        raise ValueError("Expected symbolic Boolean expressions")
    result = {"scope": spec["__doc__"], "smt2": {}}
    for key, query, expected in (
        ("counterexample", z3.Not(claim), z3.unsat),
        ("witness", z3.And(claim, witness), z3.sat),
        ("mutant", z3.And(claim, z3.Not(mutant)), z3.sat),
    ):
        solver = z3.Solver()
        solver.set(timeout=10000)
        solver.add(domain, query)
        result["smt2"][key] = solver.to_smt2()
        actual = solver.check()
        if actual != expected:
            detail = solver.model() if actual == z3.sat else solver.reason_unknown()
            raise RuntimeError(f"{path}: {key}: expected {expected}, got {actual} {detail}")
        result[key] = str(actual)
        if actual == z3.sat:
            model = solver.model()
            result[key + "_model"] = {str(var): str(model[var]) for var in model}
    return result


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]))))
