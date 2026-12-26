"""Run one symbolic obligation in the pinned Z3 environment."""

import json
from pathlib import Path
import runpy
import sys

import z3


def _is_verbatim_tautology(domain: z3.BoolRef, claim: z3.BoolRef) -> bool:
    """Return True when claim repeats domain or copies conjuncts verbatim from domain.

    @satisfies REQ-VG-005-02
    """
    if domain.eq(claim):
        return True
    if not z3.is_and(domain):
        return False
    dom_children = domain.children()
    if any(child.eq(claim) for child in dom_children):
        return True
    if z3.is_and(claim):
        claim_children = claim.children()
        if claim_children and all(any(dc.eq(cc) for dc in dom_children) for cc in claim_children):
            return True
    return False


def _build_obligation_queries(
    spec: dict[str, object],
) -> list[tuple[str, z3.BoolRef, z3.BoolRef, z3.CheckSatResult]]:
    """Construct soundness, witness, and non-vacuous mutant queries for one obligation module.

    @satisfies REQ-VG-005-02
    """
    domain, claim, witness = spec["domain"], spec["claim"], spec["witness"]
    if not all(z3.is_bool(expr) for expr in (domain, claim, witness)):
        raise ValueError("Expected symbolic Boolean expressions")
    if _is_verbatim_tautology(domain, claim):
        raise ValueError("Tautological obligation: claim repeats domain conjuncts verbatim")
    queries: list[tuple[str, z3.BoolRef, z3.BoolRef, z3.CheckSatResult]] = [
        ("counterexample", domain, z3.Not(claim), z3.unsat),
        ("witness", domain, z3.And(claim, witness), z3.sat),
    ]
    if "mutant_domain" in spec:
        mutant_domain = spec["mutant_domain"]
        if not z3.is_bool(mutant_domain):
            raise ValueError("Expected symbolic Boolean mutant_domain expression")
        queries.append(("mutant", mutant_domain, z3.Not(claim), z3.sat))
        queries.append(("mutant_feasible", mutant_domain, claim, z3.sat))
        return queries
    mutant = spec["mutant"]
    if not z3.is_bool(mutant):
        raise ValueError("Expected symbolic Boolean mutant expression")
    queries.append(("mutant", domain, z3.And(claim, z3.Not(mutant)), z3.sat))
    queries.append(("mutant_feasible", domain, mutant, z3.sat))
    return queries


def check(path):
    """Solve soundness, witness, and non-vacuous mutant queries with saved models.

    @satisfies REQ-VG-005-02
    """
    spec = runpy.run_path(str(path))
    queries = _build_obligation_queries(spec)
    result = {"scope": spec["__doc__"], "smt2": {}}
    for key, base_domain, query, expected in queries:
        solver = z3.Solver()
        solver.set(timeout=10000)
        solver.add(base_domain, query)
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
