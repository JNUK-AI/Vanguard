# Phase 003: Repair the Evaluator and Verdict

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Objective

Create `vanguard/incident_eval_policy.py` and repair `vanguard/incident_eval.py`. Results mode exits `0` only on `QUALIFIED` exact policy coverage with strict types, affirmative evidence, observed required skill reads, and one verdict.

## Exit Criteria Checklist

- [ ] Strict payload, type, key, duplicate, guide, and provenance validation enforced.
- [ ] Permissive defaults removed from `score_trial_outcome`.
- [ ] All eleven regression matrix rows and per-key deletion loop pass via subprocess `CLI`.
- [ ] Shuffled rows produce identical verdict and sorted diagnostics.
