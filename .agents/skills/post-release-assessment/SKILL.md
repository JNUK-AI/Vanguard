---
name: post-release-assessment
description: >-
  Replays immutable assurance history observations, reviews eleven operational
  measures, and routes post-release regressions to escape records.
---

# Post-Release Assessment

## Trigger

Use this skill after a release to assess rule effectiveness, operational cost, and post-release escapes.

## Exclusions

Do not combine operational measures into one composite score or overwrite immutable observation records.

## Input Checklist

- Collect immutable observation files under `build/verification/history/` or `--history-dir`.
- Gather open escape records, adjudication buckets, and measured rule execution costs.

## Stages

1. Run `python3 vanguard.py assurance-history . build` to replay immutable observations.
2. Inspect each of the eleven operational measures with its numerator, denominator, and `SI` unit.
3. Treat any ratio with zero denominator as `unavailable`, never as zero or passing.
4. Keep unreviewed or unresolved reports separate from confirmed defect and false-positive counts.
5. Route any confirmed post-release regression to a new escape record under `verification/escapes/`.
6. Gate every rule promotion to `enforced` on applicability, controls, cost, and consumer evidence.

## Stop Conditions

Stop import when two observations share an `observation_id` with different content digests. Block rule promotion whenever unresolved false positives remain or measured cost is absent.

## Output Schema

Emit deterministic `assurance-history` summaries reporting `composite_score_enabled: false` and explicit `status: measured|unavailable` fields for all eleven measures.

## Examples

- **Positive example:** A `0/0` recurrence ratio displays `status: unavailable` and `value: null`.
- **Failure example:** Treating an unreviewed report as a false positive or merging metrics into one score fails review.
