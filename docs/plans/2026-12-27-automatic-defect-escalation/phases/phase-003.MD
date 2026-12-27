# Phase 003: Activate in Vanguard and Downstream Repositories

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `003` |
| Title | `Activate in Vanguard and Downstream Repositories` |
| Covered Regions | `R3` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | `MODIFY REQ-VG-014-03`, `ADD REQ-VG-006-17`, `ADD REQ-VG-021-03`, `ADD REQ-VG-021-04` |
| Status | `PLANNED` |

## Objective

Embed the managed incident escalation block in root `AGENTS.md` and `templates/AGENTS.md.in`. Harden `render_agents_md` against unresolved placeholders. Add the opt-in `incident-policy` command with `--check`, `--diff`, and atomic `--apply` modes.

## Entry Criteria

- Phase 002 coordinator skill and `16`-skill tests pass.
- Baseline `init-project` tests pass for both `python` and `cpp23` profiles.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-17` | `REQ-VG-006` | `R3`–`R5` | The CLI shall dispatch incident-policy, investigation reconciliation, and incident-eval subcommands fail closed within `500 ms` and `64 MB` memory for local checks. | `vanguard/cli.py` (modified) | `unit`, `smoke`, `integration`, `performance`, `usability`, `accessibility` |
| `REQ-VG-021-03` | `REQ-VG-021` | `R3` | The adoption checker shall detect missing, stale, locally modified, duplicate, or malformed managed escalation blocks and missing coordinator skill files. | `vanguard/incident_policy.py` (new) | `unit`, `integration`, `resilience` |
| `REQ-VG-021-04` | `REQ-VG-021` | `R3` | The policy installer shall preview diffs and apply managed escalation blocks atomically while preserving surrounding text, line endings, and root containment. | `vanguard/incident_policy.py` (new) | `unit`, `integration`, `security`, `resilience` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-014-03` | Vanguard shall render C++23 and Python starter manifests, models, sources, skill paths, and tests satisfying Vanguard gates. | Vanguard shall render starter manifests, models, sources, tests, and resolved incident escalation skill paths without unresolved template placeholders. | Backwards-compatible; rejects unresolved `@...@` placeholders. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-014-03` and add `REQ-VG-006-17`, `REQ-VG-021-03`, and `REQ-VG-021-04`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def IncidentPolicyManager`, `incident_policyDeps = "config"`, and add `incident_policy` to `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Update `REQ-VG-021` component list and add traces for `REQ-VG-006-17`, `REQ-VG-021-03`, and `REQ-VG-021-04`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-003-01` | Guides | `AGENTS.md`, `templates/AGENTS.md.in (modified)` | Managed block | Insert managed v1 markers before the skills catalogue. |
| `WP-003-02` | `MODIFY REQ-VG-014-03` | `vanguard/project_init_templates.py (modified)` | `7/10` existing | Keep file `<= 798` lines; reject unresolved placeholders. |
| `WP-003-03` | `ADD REQ-VG-021-03` | `vanguard/incident_policy.py (new)` | `render_managed_incident_block`, `inspect_incident_policy` plus helpers (`<= 8/10`) | Add `@satisfies REQ-VG-021-03`. |
| `WP-003-04` | `ADD REQ-VG-021-04` | `vanguard/incident_policy.py (new)` | `plan_incident_policy_update`, `apply_incident_policy`, `register_incident_policy_parser`, `run_incident_policy_cli` (`<= 8/10`) | Add `@satisfies REQ-VG-021-04`. |
| `WP-003-05` | `ADD REQ-VG-006-17` | `vanguard/cli.py (modified)`, `vanguard.toml (modified)` | `_register_incident_parsers`, `_cmd_incident_policy` (`<= 6/10`) | Keep `cli.py <= 795` lines; add `incident-policy` to `usability_cli`. |
| `WP-003-06` | Tests | `tests/test_incident_policy.py (new)` | `IncidentPolicyTests` | Test drift states, spaces in path, line endings, containment, and rollback. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit`, `integration`, `resilience` | `tests/test_incident_policy.py` | `REQ-VG-014-03`, `REQ-VG-021-03`, `REQ-VG-021-04` | Detects all drift states and preserves surrounding text. |
| `security` | Symlink and path-escape fixtures | `REQ-VG-021-04` | Rejects targets outside the selected root. |
| `regression` | `tests/test_code_standards.py`, `tests/test_system_workflow.py` | `REQ-VG-014-03` | Both generated profiles pass existing gates. |
| `smoke` | `python3 vanguard.py incident-policy . --check` | `REQ-VG-006-17` | Exits `0` on root checkout. |

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `CC-009` line ceiling on `cli.py` or `project_init_templates.py` | Medium | Keep heavy logic in `incident_policy.py` and add minimal lines to existing files. |
| Overwriting local consumer rules | High | Refuse malformed, duplicate, or locally modified blocks during `--apply`. |

- **Rollback Strategy:** Apply the inverse patch recorded by `--diff` after checking for intervening edits.

## Exit Criteria Checklist

- [ ] Root `AGENTS.md` and `templates/AGENTS.md.in` carry valid v1 managed markers.
- [ ] `render_agents_md` rejects unresolved `@...@` placeholders and handles nested paths with spaces.
- [ ] `incident-policy --check`, `--diff`, and `--apply` preserve unrelated text and line endings.
- [ ] Repeat `--apply` produces an empty diff and existing tests stay green.
