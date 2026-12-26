---
name: toolchain-upgrade-assessment
description: >-
  Compares old and candidate compiler, solver, or container image versions on
  identical inputs and holds promotion on any inconclusive or regressed proof.
---

# Toolchain Upgrade Assessment

## Trigger

Use this skill before promoting a compiler, solver, or container image digest update.

## Exclusions

Do not edit consumer defaults or delete the prior rollback image digest.

## Input Checklist

- Retain the prior pinned digest and the candidate pinned digest.
- Confirm identical source, verifier revision, and corpus inputs for both runs.

## Stages

1. Run baseline and candidate environments offline against identical inputs.
2. Call `compare_environment_runs` to diff rules, proofs, coverage counts, duration, and peak `RSS`.
3. Inspect every changed proof outcome (`PASS`, `FAIL`, `INCONCLUSIVE`, `TIMEOUT`).
4. Verify rollback readiness against the retained prior digest.
5. Record `HOLD` or `REVIEW_FOR_PROMOTION` with exact measurement tables.

## Stop Conditions

Hold promotion whenever any proof transitions to `FAIL`, `INCONCLUSIVE`, `TIMEOUT`, or `MISSING`.

## Output Schema

Emit the filled `templates/toolchain_upgrade_report.md` summary with `rollback_digest` and `recommendation`.

## Examples

- **Positive example:** Zero proof regressions, identical rule verdicts, and tested rollback digest allow maintainer review.
- **Failure example:** One `Z3` obligation becomes `INCONCLUSIVE`, so upgrade assessment returns `HOLD`.
