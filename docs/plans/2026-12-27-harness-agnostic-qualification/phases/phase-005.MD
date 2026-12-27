# Phase 005 — Regression, Privacy, and Formal Proofs

## Objective

Verify all `15` contract and privacy cases (`H01`–`H15`), extend the `Z3` `SMT` proof, and validate `ESC-2026-003`.

## Tasks

1. Update `tests/test_incident_eval.py` and add `tests/test_incident_eval_privacy.py` covering `H01`–`H15`.
2. Assert zero reflection of synthetic markers across stdout, stderr, `JSON`, and syntax errors.
3. Verify zero reads from an unreadable sentinel inside a simulated harness home directory.
4. Extend `verification/smt/incident_escalation_soundness.py` with profile invariance and mandatory identity checks.
5. Update `verification/escapes/ESC-2026-003.json` to `validated` and `prevented` after checks pass.

## Exit Criteria

- Every reproduced defect fails before remediation and passes after remediation.
- All `Z3` soundness, valid-model, and single-guard mutant checks pass.
