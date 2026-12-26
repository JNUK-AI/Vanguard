---
name: verification-rule-development
description: >-
  Guides designing, owning, and testing a reusable verification rule linked to
  a confirmed escape or requirement while preferring existing detectors first.
---

# Verification Rule Development

## Trigger

Use this skill when a reusable prevention proposal requires a new or updated detector.

## Exclusions

Do not introduce a duplicate detector when an existing rule, gate repair, or config fix suffices.

## Input Checklist

- Confirm the linked `ESC-*` record and owning `REQ-*` leaf.
- Search `verification/rules/registry.json` for overlapping rules first.

## Stages

1. Verify whether an existing detector, disabled gate, or config fix solves the issue.
2. Specify rule ID, owner, severity, applicability, and known limitations.
3. Build paired positive (legitimate) and negative (defective) fixtures.
4. Register the rule in `verification/rules/registry.json` as `proposed` or `experimental`.
5. Run `python3 vanguard.py rule-audit .` and `python3 vanguard.py test-matrix . build`.

## Stop Conditions

Stop if the proposed rule collides with `REQ-*` or `ESC-*` identifiers or lacks legitimate controls.

## Output Schema

Emit the filled `templates/rule_decision.md` and `templates/prevention_evidence.md` records.

## Examples

- **Positive example:** `MISSING_MANDATORY_GATE` links `ESC-2026-001` to `REQ-VG-016-01` with paired controls.
- **Failure example:** Rejecting an over-broad detector records `templates/detector_rejection.md` and keeps the escape open.
