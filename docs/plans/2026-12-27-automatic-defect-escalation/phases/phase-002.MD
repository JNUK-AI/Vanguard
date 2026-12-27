# Phase 002: Implement the Orchestration Skill

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `002` |
| Title | `Implement the Orchestration Skill` |
| Covered Regions | `R2` |
| Prerequisite Phases | `001` |
| Assigned Requirement Deltas | `None` (orchestration workflow supporting `REQ-VG-021-02`) |
| Status | `PLANNED` |

## Objective

Create the single `engineering-incident-response` coordinator skill and concise reference checklists under `.agents/skills/`. Reconcile the documented skill count from `15` to `16` and verify zero recursive handoffs back into the coordinator.

## Entry Criteria

- Phase 001 routing predicates and `Z3` proof pass.
- Baseline skill test suite passes for the `15` existing skills.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

None (implemented within `REQ-VG-021-02` governance).

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: No change.
- `models/sysml/vanguard_architecture.sysml`: No change.
- `models/sysml/vanguard_verification.sysml`: No change.
- `verification/TCB.md`: No change.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-002-01` | Skill Definition (`R2`) | `.agents/skills/engineering-incident-response/SKILL.md (new)` | Markdown skill | Follow exact front-matter and seven-heading contract. |
| `WP-002-02` | Reference Docs (`R2`) | `.agents/skills/engineering-incident-response/references/triage.md`, `finding-register.md`, `closure-checklist.md (new)` | Markdown references | Keep prose concise and `ASD-STE100` compliant. |
| `WP-002-03` | Count Reconciliation | `AGENTS.md`, `ARCHITECTURE.md`, `README.md (modified)` | Documentation | Update skill count from `15` to `16`. |
| `WP-002-04` | Discovery Tests | `tests/test_agent_skills.py (modified)` | Existing test class | Validate `16` skills, references, and non-recursive specialist skills. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `python3 -m unittest tests.test_agent_skills -v` | `R2` | All `16` skills and references pass structural checks. |
| `ste100` | `python3 vanguard.py ste100 .` | New skill and docs | Zero style, British English, or `SI` violations. |
| Formal Proof | Not applicable | Documentation workflow | Routing predicates remain proven in Phase 001. |

Waivers: Runtime matrix categories outside `unit` and `ste100` are verified by Phase 005 behavioural trials and Phase 006 `sysml-verify`.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Recursive delegation between specialists and coordinator | High | Enforce one-shot stage handoff rules and assert specialist files do not re-enter coordinator. |
| Duplicate prose across skills | Low | Place shared tables in concise `references/` files. |

- **Rollback Strategy:** Remove `.agents/skills/engineering-incident-response/` and restore skill count `15` in docs and `tests/test_agent_skills.py`.

## Exit Criteria Checklist

- [ ] `engineering-incident-response/SKILL.md` contains all required headings and paired examples.
- [ ] All three reference files exist and pass `ste100`.
- [ ] Skill count `16` matches across `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, and `tests/test_agent_skills.py`.
- [ ] Direct specialist invocation remains intact without recursive coordinator links.
