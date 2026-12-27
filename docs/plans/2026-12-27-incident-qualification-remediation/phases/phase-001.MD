# Phase 001: Reproduce and Record

[Back to Plan Index](../PLAN.md) | Next: [Phase 002](./phase-002.MD)

## Objective

Reproduce the fail-open `incident-eval` defects on baseline `98c9ff6c6f735e151d7a24b2df65bcc60a413071`. Add failing subprocess regressions before editing production code. Record confirmed escape `ESC-2026-002` and reconcile findings in an investigation manifest.

## Entry Criteria

- Baseline working tree clean at `98c9ff6`.
- Existing escape `ESC-2026-001` inspected before allocating `ESC-2026-002`.

## Exit Criteria Checklist

- [ ] Reproducer outputs saved in `build/verification/incident-regression/before_repro.json`.
- [ ] Failing subprocess regressions added to `tests/test_incident_eval.py` before production edits.
- [ ] `verification/escapes/ESC-2026-002.json` created and validated with `escape-check`.
- [ ] Investigation manifest reconciles `F-01` through `F-05` with provisional hypotheses outside `verification/escapes/`.
