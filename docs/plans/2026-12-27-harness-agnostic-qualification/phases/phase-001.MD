# Phase 001 — Baseline, Triage, and Traceability

## Objective

Confirm the starting revision, reproduce five baseline qualification gaps with synthetic inputs, and persist `ESC-2026-003`.

## Tasks

1. Record `HEAD` (`24842536d10e050001cec81f131767f2df3391c6`), worktree state, and existing `incident_eval` call sites.
2. Read `AGENTS.md`, `engineering-incident-response`, `ESC-2026-002`, and the prior engineering report.
3. Reproduce `H1`–`H5` with disposable synthetic `JSON` payloads and store outputs in `before_repro.json`.
4. Persist `verification/escapes/ESC-2026-003.json` and `investigation-2026-12-27.json`.
5. Keep provisional sibling findings `F-06` and `F-07` outside `verification/escapes/`.

## Exit Criteria

- All five baseline hypotheses have reproducible synthetic evidence.
- No live conversation or private workspace enters any fixture.
- Each planned change maps to a `SysML` requirement leaf.
