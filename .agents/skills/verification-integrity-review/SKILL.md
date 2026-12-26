---
name: verification-integrity-review
description: >-
  Reviews proof, test, and release-evaluator changes for vacuity, unrelated
  failure masking, weakened thresholds, and undocumented soundness limits.
---

# Verification Integrity Review

## Trigger

Use this skill when reviewing changes to proofs, tests, mutation checks, or release gates.

## Exclusions

Do not approve waivers, weaken policies, or certify a change without negative controls.

## Input Checklist

- Inspect changed `SysML` models, `Z3`/`TLA+`/`ESBMC` proofs, and test assertions.
- Collect exact command outputs and reason codes for both failing and passing cases.

## Stages

1. Verify every negative fixture checks the expected rule ID, assertion, or diagnostic.
2. Verify every `Z3` proof includes soundness (`unsat`), valid model (`sat`), and mutant (`sat`) checks.
3. Check for silent defaults, missing baseline runs, or broadened suppressions.
4. Record known soundness limits and unverified runtime behaviours explicitly.

## Stop Conditions

Block review when an unrelated error, crash, or timeout counts as a successful detection.

## Output Schema

Emit `verdict`, `vacuity_risks`, `masked_failures`, `missing_controls`, and `limitations`.

## Examples

- **Positive example:** Mutation test rejects missing executable as `INFRA_ERROR` rather than `KILLED`.
- **Failure example:** A catch-all non-zero exit check falsely counts an import error as a kill.
