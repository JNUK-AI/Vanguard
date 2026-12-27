# Phase 005: Qualify Automatic Activation

[Back to Plan Index](../PLAN.md) | Previous: [Phase 004](./phase-004.MD) | Next: [Phase 006](./phase-006.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `005` |
| Title | `Qualify Automatic Activation` |
| Covered Regions | `R5` |
| Prerequisite Phases | `003`, `004` |
| Assigned Requirement Deltas | `REQ-VG-021-07`, `REQ-VG-021-08` |
| Status | `PLANNED` |

## Objective

Create the versioned `T01`–`T12` scenario corpus with separated assessor rubrics and isolated workspace staging. Add an evaluation scorer that separates observed skill access from inferred activation. Execute fresh-session behavioural trials on available `codex` and `agy` profiles without naming the skill in public prompts.

## Entry Criteria

- Phase 003 adoption policy and Phase 004 reconciliation tools pass.
- Generated `python` and `cpp23` consumers render valid managed instructions.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-021-07` | `REQ-VG-021` | `R5` | The qualification runner shall load versioned behavioural scenarios and stage isolated disposable repositories without exposing assessor answers. | `vanguard/incident_eval.py` (new) | `unit`, `integration`, `system`, `security` |
| `REQ-VG-021-08` | `REQ-VG-021` | `R5` | The evaluation scorer shall separate observed skill access from inferred activation, report raw counts, and fail closed on safety violations. | `vanguard/incident_eval.py` (new) | `unit`, `coverage`, `resilience` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-021-07` and `REQ-VG-021-08`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def IncidentQualificationRunner`, `incident_evalDeps = "config, incident_routing"`, and add `incident_eval` to `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Update `REQ-VG-021` component list and add traces for `REQ-VG-021-07` and `REQ-VG-021-08`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-005-01` | Scenario Corpus | `tests/incident_scenarios/scenarios.json`, `rubrics.json (new)` | Data fixtures | Keep public prompts free of reminders or skill names. |
| `WP-005-02` | `ADD REQ-VG-021-07` | `vanguard/incident_eval.py (new)` | `load_scenario_corpus`, `stage_scenario_workspace` plus helpers (`<= 8/10`) | Add `@satisfies REQ-VG-021-07`. |
| `WP-005-03` | `ADD REQ-VG-021-08` | `vanguard/incident_eval.py (new)` | `score_trial_outcome`, `aggregate_qualification_report`, `register_incident_eval_parser`, `run_incident_eval_cli` (`<= 8/10`) | Add `@satisfies REQ-VG-021-08`. |
| `WP-005-04` | CLI and Matrix Wiring | `vanguard/cli.py`, `vanguard.toml (modified)` | `_cmd_incident_eval` (`REQ-VG-006-17`) | Register new tests across `unit_core`, `integration_pipeline`, `coverage_python`, `resilience_faults`, and `usability_cli`. |
| `WP-005-05` | Offline Tests | `tests/test_incident_eval.py (new)` | `IncidentEvalTests` | Keep offline unit tests independent of external agent binaries. |
| `WP-005-06` | Fresh-Session Trials | `codex` and `agy` profiles | Disposable workspaces | Run `T01`–`T12` (`T01`, `T02`, `T06` repeated three times); mark unavailable profiles `INCOMPLETE`. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit`, `integration`, `system`, `security`, `resilience` | `tests/test_incident_eval.py` | `REQ-VG-021-07`, `REQ-VG-021-08` | Rubrics stay outside staged workspaces; safety violations fail closed. |
| Behavioural Trials | Fresh `codex` and `agy` sessions | `T01`–`T12` | Raw counts reported; unavailable profiles recorded `INCOMPLETE`. |

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Confusing structural text checks with agent behaviour | High | Never simulate agent trials; record unobserved access and unavailable profiles explicitly. |
| Rubric leakage into agent workspace | High | Keep `rubrics.json` separate and assert staged trees omit assessor files. |

- **Rollback Strategy:** Revert `vanguard/incident_eval.py`, `tests/incident_scenarios/`, `tests/test_incident_eval.py`, and the `vanguard.toml` registrations.

## Exit Criteria Checklist

- [ ] `T01`–`T12` corpus validates with zero skill names in public prompts.
- [ ] Staged workspaces isolate `prior` and `candidate` guides with zero rubric leakage.
- [ ] Scorer reports raw counts and fails closed on safety violations.
- [ ] Fresh-session runs executed for available profiles (`codex`, `agy`), or marked `INCOMPLETE` with exact error.
