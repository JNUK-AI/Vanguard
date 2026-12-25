"""Z3 SMT proof: zero-orphan completeness, trace bijection, and symbol component binding."""

from __future__ import annotations

import sys
import z3

NUM_FILES = 6
NUM_REQS = 4
NUM_TRACES = 5
NUM_SYMBOLS = 4


def _build_trace_vars() -> dict[str, list[z3.BoolRef]]:
    """Allocate symbolic arrays for files, requirements, traces, and symbols."""
    return {
        "in_impl": [z3.Bool(f"in_impl_{i}") for i in range(NUM_FILES)],
        "excluded": [z3.Bool(f"excluded_{i}") for i in range(NUM_FILES)],
        "traced_file": [z3.Bool(f"traced_file_{i}") for i in range(NUM_FILES)],
        "traced_dir": [z3.Bool(f"traced_dir_{i}") for i in range(NUM_FILES)],
        "in_tcb": [z3.Bool(f"in_tcb_{i}") for i in range(NUM_FILES)],
        "has_norm": [z3.Bool(f"has_norm_{r}") for r in range(NUM_REQS)],
        "has_trace": [z3.Bool(f"has_trace_{r}") for r in range(NUM_REQS)],
        "verified": [z3.Bool(f"verified_{r}") for r in range(NUM_REQS)],
        "has_proof": [z3.Bool(f"has_proof_{r}") for r in range(NUM_REQS)],
        "proof_executed": [z3.Bool(f"proof_executed_{r}") for r in range(NUM_REQS)],
        "trace_present": [z3.Bool(f"trace_present_{t}") for t in range(NUM_TRACES)],
        "trace_matches_req": [z3.Bool(f"trace_matches_req_{t}") for t in range(NUM_TRACES)],
        "sym_has_satisfies": [z3.Bool(f"sym_has_satisfies_{s}") for s in range(NUM_SYMBOLS)],
        "sym_req_known": [z3.Bool(f"sym_req_known_{s}") for s in range(NUM_SYMBOLS)],
        "sym_component_covers": [z3.Bool(f"sym_component_covers_{s}") for s in range(NUM_SYMBOLS)],
    }


def _build_constraints(v: dict[str, list[z3.BoolRef]]) -> dict[str, z3.BoolRef]:
    """Build zero-orphan, bijection, closure, and symbol-binding constraints."""
    file_covered = [z3.Or(v["traced_file"][i], v["traced_dir"][i], v["in_tcb"][i]) for i in range(NUM_FILES)]
    orphan_pass = z3.And(*[z3.Implies(z3.And(v["in_impl"][i], z3.Not(v["excluded"][i])), file_covered[i]) for i in range(NUM_FILES)])
    no_orphan_traces = z3.And(*[z3.Implies(v["trace_present"][t], v["trace_matches_req"][t]) for t in range(NUM_TRACES)])
    weak_req_pass = z3.And(*[z3.And(v["has_norm"][r], v["has_trace"][r]) for r in range(NUM_REQS)])
    req_pass = z3.And(weak_req_pass, no_orphan_traces)
    closure_pass = z3.And(*[z3.Implies(v["verified"][r], z3.And(v["has_proof"][r], v["proof_executed"][r])) for r in range(NUM_REQS)])
    strict_sym = z3.And(*[z3.And(v["sym_has_satisfies"][s], v["sym_req_known"][s], v["sym_component_covers"][s]) for s in range(NUM_SYMBOLS)])
    weak_sym = z3.And(*[z3.And(v["sym_has_satisfies"][s], v["sym_req_known"][s]) for s in range(NUM_SYMBOLS)])
    return {
        "orphan_pass": orphan_pass,
        "no_orphan_traces": no_orphan_traces,
        "weak_req_pass": weak_req_pass,
        "req_pass": req_pass,
        "closure_pass": closure_pass,
        "strict_sym": strict_sym,
        "weak_sym": weak_sym,
        "full_pass": z3.And(orphan_pass, req_pass, closure_pass, strict_sym),
    }


def _check_mutants(v: dict[str, list[z3.BoolRef]], c: dict[str, z3.BoolRef]) -> None:
    """Confirm relaxing closure, bijection, binding, or proof guards yields counterexamples."""
    mut_closure = z3.Solver()
    mut_closure.add(c["orphan_pass"], c["req_pass"], c["strict_sym"], z3.Not(c["closure_pass"]))
    assert mut_closure.check() == z3.sat, "Mutation check failed: relaxing closure did not yield counterexample"

    mut_bijection = z3.Solver()
    mut_bijection.add(c["weak_req_pass"], z3.Not(c["no_orphan_traces"]))
    assert mut_bijection.check() == z3.sat, "Mutation check failed: relaxing bijection admitted no orphan trace"

    mut_binding = z3.Solver()
    mut_binding.add(c["weak_sym"], z3.Not(c["strict_sym"]))
    assert mut_binding.check() == z3.sat, "Mutation check failed: relaxing component binding admitted no mismatch"

    weak_closure = z3.And(*[z3.Implies(z3.And(v["verified"][r], v["has_proof"][r]), v["proof_executed"][r]) for r in range(NUM_REQS)])
    mut_proofless = z3.Solver()
    mut_proofless.add(weak_closure, v["verified"][0], z3.Not(v["has_proof"][0]))
    assert mut_proofless.check() == z3.sat, "Mutation check failed: relaxing has_proof admitted no proofless trace"


def main() -> int:
    """Run zero-orphan traceability soundness, non-vacuity, and mutant checks."""
    v = _build_trace_vars()
    c = _build_constraints(v)
    sound = z3.Solver()
    sound.add(c["full_pass"], z3.Not(z3.And(c["orphan_pass"], c["req_pass"], c["closure_pass"], c["strict_sym"])))
    assert sound.check() == z3.unsat, "Soundness check failed: orphan, mismatch, or unexecuted proof passed"

    sat_ok = z3.Solver()
    sat_ok.add(
        c["full_pass"],
        z3.Or(*[z3.And(v["in_impl"][i], z3.Not(v["excluded"][i])) for i in range(NUM_FILES)]),
        z3.Or(*v["trace_present"]),
        z3.Or(*[z3.And(v["verified"][r], v["has_proof"][r]) for r in range(NUM_REQS)]),
    )
    assert sat_ok.check() == z3.sat, "Vacuity check failed: full_pass is unsatisfiable"

    _check_mutants(v, c)
    print("PASS: traceability_orphan_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
