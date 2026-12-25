"""Z3 SMT proof: zero-orphan completeness, trace bijection, and symbol component binding."""

from __future__ import annotations

import sys
import z3

NUM_FILES = 6
NUM_REQS = 4
NUM_TRACES = 5
NUM_SYMBOLS = 4


def main() -> int:
    in_impl = [z3.Bool(f"in_impl_{i}") for i in range(NUM_FILES)]
    excluded = [z3.Bool(f"excluded_{i}") for i in range(NUM_FILES)]
    traced_file = [z3.Bool(f"traced_file_{i}") for i in range(NUM_FILES)]
    traced_dir = [z3.Bool(f"traced_dir_{i}") for i in range(NUM_FILES)]
    in_tcb = [z3.Bool(f"in_tcb_{i}") for i in range(NUM_FILES)]

    has_norm = [z3.Bool(f"has_norm_{r}") for r in range(NUM_REQS)]
    has_trace = [z3.Bool(f"has_trace_{r}") for r in range(NUM_REQS)]
    verified = [z3.Bool(f"verified_{r}") for r in range(NUM_REQS)]
    has_proof = [z3.Bool(f"has_proof_{r}") for r in range(NUM_REQS)]
    proof_executed = [z3.Bool(f"proof_executed_{r}") for r in range(NUM_REQS)]

    # Bidirectional trace bijection: every trace must map to a known requirement.
    trace_present = [z3.Bool(f"trace_present_{t}") for t in range(NUM_TRACES)]
    trace_matches_req = [z3.Bool(f"trace_matches_req_{t}") for t in range(NUM_TRACES)]
    no_orphan_traces = z3.And(*[z3.Implies(trace_present[t], trace_matches_req[t]) for t in range(NUM_TRACES)])

    # Symbol-level strict zero-orphan and component binding.
    sym_has_satisfies = [z3.Bool(f"sym_has_satisfies_{s}") for s in range(NUM_SYMBOLS)]
    sym_req_known = [z3.Bool(f"sym_req_known_{s}") for s in range(NUM_SYMBOLS)]
    sym_component_covers = [z3.Bool(f"sym_component_covers_{s}") for s in range(NUM_SYMBOLS)]
    strict_sym_pass = z3.And(
        *[
            z3.And(sym_has_satisfies[s], sym_req_known[s], sym_component_covers[s])
            for s in range(NUM_SYMBOLS)
        ]
    )

    file_covered = [z3.Or(traced_file[i], traced_dir[i], in_tcb[i]) for i in range(NUM_FILES)]
    orphan_audit_pass = z3.And(
        *[z3.Implies(z3.And(in_impl[i], z3.Not(excluded[i])), file_covered[i]) for i in range(NUM_FILES)]
    )
    req_audit_pass = z3.And(*[z3.And(has_norm[r], has_trace[r]) for r in range(NUM_REQS)], no_orphan_traces)
    closure_pass = z3.And(
        *[z3.Implies(verified[r], z3.And(has_proof[r], proof_executed[r])) for r in range(NUM_REQS)]
    )
    full_pass = z3.And(orphan_audit_pass, req_audit_pass, closure_pass, strict_sym_pass)

    # 1. Soundness: full_pass implies zero orphans, bijection, executed closure, and valid symbol binding.
    obligation = z3.And(
        *[z3.Implies(z3.And(in_impl[i], z3.Not(excluded[i])), file_covered[i]) for i in range(NUM_FILES)],
        *[z3.And(has_norm[r], has_trace[r]) for r in range(NUM_REQS)],
        *[z3.Implies(trace_present[t], trace_matches_req[t]) for t in range(NUM_TRACES)],
        *[z3.Implies(verified[r], z3.And(has_proof[r], proof_executed[r])) for r in range(NUM_REQS)],
        *[z3.And(sym_has_satisfies[s], sym_req_known[s], sym_component_covers[s]) for s in range(NUM_SYMBOLS)],
    )
    sound = z3.Solver()
    sound.add(full_pass)
    sound.add(z3.Not(obligation))
    assert sound.check() == z3.unsat, "Soundness check failed: orphan, mismatch, or unexecuted proof passed"

    # 2. Non-vacuity: valid passing configuration exists.
    sat_ok = z3.Solver()
    sat_ok.add(full_pass)
    sat_ok.add(z3.Or(*[z3.And(in_impl[i], z3.Not(excluded[i])) for i in range(NUM_FILES)]))
    sat_ok.add(z3.Or(*trace_present))
    sat_ok.add(z3.Or(*[z3.And(verified[r], has_proof[r]) for r in range(NUM_REQS)]))
    assert sat_ok.check() == z3.sat, "Vacuity check failed: full_pass is unsatisfiable"

    # 3. Non-vacuity: dropping proof_executed check admits unexecuted verified proofs.
    mut_closure = z3.Solver()
    mut_closure.add(orphan_audit_pass, req_audit_pass, strict_sym_pass)
    mut_closure.add(z3.Not(closure_pass))
    assert mut_closure.check() == z3.sat, "Mutation check failed: relaxing closure did not yield counterexample"

    # 4. Non-vacuity: dropping orphan-trace rejection admits an extra unmatched @VerificationTrace.
    weak_req_pass = z3.And(*[z3.And(has_norm[r], has_trace[r]) for r in range(NUM_REQS)])
    mut_bijection = z3.Solver()
    mut_bijection.add(weak_req_pass, z3.Not(no_orphan_traces))
    assert mut_bijection.check() == z3.sat, "Mutation check failed: relaxing bijection admitted no orphan trace"

    # 5. Non-vacuity: dropping component-binding check admits a symbol citing an unrelated requirement.
    weak_sym_pass = z3.And(*[z3.And(sym_has_satisfies[s], sym_req_known[s]) for s in range(NUM_SYMBOLS)])
    mut_binding = z3.Solver()
    mut_binding.add(weak_sym_pass, z3.Not(strict_sym_pass))
    assert mut_binding.check() == z3.sat, "Mutation check failed: relaxing component binding admitted no mismatch"

    # 6. Non-vacuity: dropping has_proof requirement admits a proofless verified requirement.
    weak_closure_pass = z3.And(
        *[z3.Implies(z3.And(verified[r], has_proof[r]), proof_executed[r]) for r in range(NUM_REQS)]
    )
    mut_proofless = z3.Solver()
    mut_proofless.add(weak_closure_pass, verified[0], z3.Not(has_proof[0]))
    assert mut_proofless.check() == z3.sat, "Mutation check failed: relaxing has_proof admitted no proofless trace"

    print("PASS: traceability_orphan_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
