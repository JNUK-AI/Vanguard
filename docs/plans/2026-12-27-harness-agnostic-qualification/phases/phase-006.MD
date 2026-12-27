# Phase 006 — Verification, Pilots, Docs, and Report

## Objective

Run all Vanguard verification gates, execute disposable consumer pilots, update user documentation, and stage the engineering report.

## Tasks

1. Run unit tests, `dag`, `ste100`, `code-standards`, `escape-check`, `assurance-debt`, `rule-audit`, `rule-test`, `incident-policy`, `incident-eval`, and `sysml-verify`.
2. Preserve historical `v1` `FAIL` records and verify `--legacy-v2` reports `UNQUALIFIED`.
3. Generate a synthetic sample `v3` campaign manifest outside the staged workspaces.
4. Run disposable `../IronDuke` and `../victorios` pilots and confirm live repositories stay unchanged.
5. Update `README.md`, `ARCHITECTURE.md` where needed, and `docs/guides/incident-escalation-migration.md`.
6. Stage changes and validate `docs/reports/commits/2026-12-27-harness-agnostic-qualification.md`.

## Exit Criteria

- All repository verification checks exit `0`.
- Evaluator verification, live qualification, custom harness exercise, and consumer adoption appear separately.
