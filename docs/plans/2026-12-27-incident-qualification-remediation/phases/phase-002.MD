# Phase 002: Specify the Qualification Contract

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Objective

Define the reviewed `36`-key qualification policy alongside `tests/incident_scenarios/`. Update `models/sysml/*.sysml` first to modify `REQ-VG-021-08` and add `REQ-VG-021-09` before implementing the evaluator repair.

## Deltas

- `MODIFY REQ-VG-021-08`: Require affirmative evidence, observed skill access, exact policy coverage, and fail-closed verdicts while rejecting incomplete or invalid trials.
- `ADD REQ-VG-021-09`: Validate expected trial matrices, strict field types, and candidate provenance digests independently from results files.

## Exit Criteria Checklist

- [ ] `tests/incident_scenarios/qualification_policy.json` specifies `18` keys per profile (`36` total).
- [ ] `rubrics.json` declares `allow_not_applicable_skill` explicitly for every scenario.
- [ ] `SysML` models, `AGENTS.md`, and `CORRESPONDENCE_AUDIT.md` reflect `176` requirements.
