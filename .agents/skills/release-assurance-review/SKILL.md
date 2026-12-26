---
name: release-assurance-review
description: >-
  Coordinates end-to-end release candidate rehearsal checks across evidence
  integrity, environment identity, escape records, corpus controls, and debt
  audits.
---

# Release Assurance Review

## Trigger

Use this skill before approving a Vanguard release candidate bundle for maintainer publication.

## Exclusions

Do not tag releases, publish container images, push commits, or mark unrun container lanes as passing.

## Input Checklist

- Collect the fresh candidate tree, `vanguard.toml`, `verification/toolchain.lock`, and local build artefacts.
- Identify all configured container, corpus, escape, consumer, and debt inputs.

## Stages

1. Run `python3 vanguard.py sysml-verify . build` to produce fresh matrix and proof evidence.
2. Run `python3 vanguard.py evidence-check . build` to confirm provenance digests match the workspace.
3. Run `python3 vanguard.py environment-check .` and record any incomplete container qualification lanes.
4. Run `escape-check`, `rule-audit`, `rule-test`, `assurance-history`, and `assurance-debt` on the candidate.
5. Rehearse clean, stale-matrix, mismatched-image, missing-consumer, and expired-exception controls locally.
6. Archive candidate and rehearsal outputs locally under `build/verification/release_rehearsal/` for the maintainer.

## Stop Conditions

Hold release approval on any blocking diagnostic, stale provenance digest, expired mandatory exception, or unverified control rehearsal. Mark absent runtime lanes `INCOMPLETE`.

## Output Schema

Archive `candidate_bundle.json` and `rehearsal_summary.json` locally with distinct blocking diagnostics for all five rehearsal controls.

## Examples

- **Positive example:** A rehearsed candidate archive verifies all five controls with distinct blocking diagnostics and zero silent skips.
- **Failure example:** Claiming container qualification passed when the host runtime is absent fails release review.
