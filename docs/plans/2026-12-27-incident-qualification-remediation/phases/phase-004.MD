# Phase 004: Evidence Integrity and Prevention

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: [Phase 005](./phase-005.MD)

## Objective

Extend `verification/smt/incident_escalation_soundness.py` with qualification verdict soundness proofs and add evaluator mutation tests. Reproduce sibling aggregator hypotheses honestly and validate `ESC-2026-002`.

## Exit Criteria Checklist

- [ ] `Z3` proof verifies `unsat` soundness, `sat` witnesses, and `sat` single-guard mutants.
- [ ] Mutation checks detect fail-open exit predicates, profile skips, duplicates, and permissive defaults.
- [ ] Sibling hypotheses recorded honestly in the investigation manifest.
- [ ] `escape-check` and `assurance-debt` exit `0`.
