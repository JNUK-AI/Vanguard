---
name: defect-escape-analysis
description: >-
  Guides structured investigation of a defect or verification miss to identify
  the first failed obligation, primary cause code, and prevention proposal.
---

# Defect Escape Analysis

## Trigger

Use this skill after any confirmed defect, near-miss, or verification bypass is reported.

## Exclusions

Do not close an incident without reproduction or record unverified post-release exposure.

## Input Checklist

- Collect observed revision, Vanguard revision, environment record, and minimal reproduction.
- Gather relevant specification, model, trace, proof, test, waiver, and decision artefacts.

## Stages

1. Reproduce the failure offline in an isolated workspace.
2. Inspect specification, model, trace, proof, test, execution, waiver, and decision layers in order.
3. Record the first failed obligation and assign one primary `ESC-*` cause code.
4. Classify exposure strictly as `pre_release` or `post_release` (with release evidence).
5. Propose a proportionate remedy (repair gate, clarify requirement, fix config, or develop a reusable rule).

## Stop Conditions

Keep the record open under `ESC-UNKNOWN` whenever reproduction fails or the root cause remains unconfirmed.

## Output Schema

Emit one tracked JSON record under `verification/escapes/<ESC-ID>.json` validated by `escape-check`.

## Examples

- **Positive example:** `ESC-2026-001` reproduces the missing-mandatory-gate bypass and links to `REQ-VG-016-01`.
- **Failure example:** An unreproduced report with `primary_cause = ESC-UNKNOWN` cannot transition to `closed`.
