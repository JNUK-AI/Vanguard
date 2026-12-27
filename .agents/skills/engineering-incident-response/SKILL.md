---
name: engineering-incident-response
description: >-
  Start when a review, audit, test, or user report indicates a defect,
  near-miss, or verification omission that escaped Vanguard checks.
  Coordinate triage, evidence, prevention, and closure without a second prompt.
---

# Engineering Incident Response

## Trigger

Start this coordinator on the first turn when any observation below occurs. Do not wait for the maintainer to ask why verification missed the issue.

- An audit finds credible incorrect behaviour after a green gate.
- A user reports a plausible defect without reproduction.
- A proof omits a state or a waiver conceals an obligation.
- A required check skips work silently or reports false success.
- A previously closed defect recurs with matching identity.
- A failing test exposes a separate missing verification check.

See [triage.md](./references/triage.md) for the complete nine-row decision matrix.

## Exclusions

- Do not escalate an ordinary failing test that catches a defect as intended.
- Do not escalate planned features, style preferences, or hypothetical examples.
- Do not modify files during a read-only review or third-party report.
- Do not restart this coordinator recursively for the same incident event.
- Do not interrupt urgent containment actions or discard the requested deliverable.

## Input Checklist

- Capture source revision, Vanguard revision, configuration, environment, and command outputs.
- Collect the observed symptom, expected behaviour, and verification history.
- Inspect existing records under `verification/escapes/` before allocating new identifiers.
- Confirm read-only versus authorised-write scope before changing any repository file.

## Stages

The coordinator owns the investigation and runs each applicable stage once per incident. Read and follow specialist `SKILL.md` steps directly in the active turn rather than spawning background subagents.

1. Preserve revision, verifier, configuration, environment, symptom, and history; invoke `verification-environment-diagnosis` for conflicting runs.
2. Assign temporary finding IDs using [finding-register.md](./references/finding-register.md); separate priority, confirmation, and exposure.
3. Inspect specification, model, trace, proof, test, execution, waiver, and decision; invoke `defect-escape-analysis` for applicable misses.
4. Identify the first failed obligation and contradictions; invoke `verification-integrity-review` for weak checks.
5. Audit relevant waivers, exclusions, suppression limits, and assumptions; invoke `assurance-debt-review` when exceptions contribute.
6. Separate project corrections from reusable prevention; invoke `verification-rule-development` only for generalisable rules.
7. Validate the detector with failing and legitimate controls using `regression-corpus-maintenance` or `cross-project-validation`.
8. Reconcile every original finding with [closure-checklist.md](./references/closure-checklist.md); when eligibility changes, invoke `release-assurance-review`.

## Stop Conditions

- Keep unresolved causes open under `ESC-UNKNOWN`.
- Report missing evidence or unavailable tools explicitly.
- Do not claim reproduction, execution, or publication without supporting output.
- If the skill or a write path is unavailable, continue analysis inline and report the gap.
- Treat any new Vanguard feature as a separate brownfield change requiring approval.

## Output Schema

Emit one coordinated finding register with one row per source finding identifier. Record `finding_id`, `severity`, `evidence_status`, `violated_obligation`, `first_failed_layer`, `owner`, `project_action`, `prevention_action`, `next_check`, and `record_ref`.

For authorised writes, persist confirmed escapes in `verification/escapes/<ESC-ID>.json` and keep provisional findings outside that directory. For read-only reviews, emit provisional records inline.

## Examples

- **Positive example:** An audit discovers a missing mandatory gate after a green run, starts triage immediately, assigns finding IDs, and invokes `defect-escape-analysis` before summarising.
- **Failure example:** A read-only review edits `verification/escapes/` without authority, merges unrelated findings, or closes an `ESC-UNKNOWN` record without reproduction.
