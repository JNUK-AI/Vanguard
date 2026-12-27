# Phase 004: Reconcile Findings and Validate Closure

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: [Phase 005](./phase-005.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `004` |
| Title | `Reconcile Findings and Validate Closure` |
| Covered Regions | `R4` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | `REQ-VG-021-05`, `REQ-VG-021-06` |
| Status | `PLANNED` |

## Objective

Reuse `vanguard/escape_registry.py` and add an optional investigation manifest validator that reconciles every source finding against dispositions, obligation catalogues, and explicit cross-project links. Enforce closure evidence, reopening history, and non-empty coverage without introducing a second escape registry.

## Entry Criteria

- Phase 002 finding register schema defined.
- Baseline `escape-check` and `assurance-debt` commands pass.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-021-05` | `REQ-VG-021` | `R4` | The investigation validator shall reconcile every source finding identifier against dispositions, obligation catalogues, and explicit cross-project links. | `vanguard/incident_reconcile.py` (new) | `unit`, `integration`, `coverage` |
| `REQ-VG-021-06` | `REQ-VG-021` | `R4` | The closure validator shall enforce reproduction, regression, approval, reopening evidence, non-empty coverage, and rejection of closed `ESC-UNKNOWN` records. | `vanguard/incident_reconcile.py` (new) | `unit`, `resilience` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-021-05` and `REQ-VG-021-06`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def IncidentReconciler`, `incident_reconcileDeps = "config, escape_registry"`, and add `incident_reconcile` to `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Update `REQ-VG-021` component list and add traces for `REQ-VG-021-05` and `REQ-VG-021-06`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-004-01` | `ADD REQ-VG-021-05` | `vanguard/incident_reconcile.py (new)` | `collect_obligation_catalogue`, `load_investigation_manifest`, `reconcile_investigation_findings` plus helpers (`<= 8/10`) | Add `@satisfies REQ-VG-021-05`. |
| `WP-004-02` | `ADD REQ-VG-021-06` | `vanguard/incident_reconcile.py (new)` | `validate_escape_closure_evidence`, `run_investigation_reconcile_cli` plus helpers (`<= 8/10`) | Add `@satisfies REQ-VG-021-06`. |
| `WP-004-03` | CLI Flag Wiring | `vanguard/cli.py (modified)` | Existing `_register_registry_parsers`, `_cmd_escape_check` | Add optional `--investigation` flag without altering default `escape-check`. |
| `WP-004-04` | Proof Extension | `verification/smt/incident_escalation_soundness.py (modified)` | Soundness helpers | Add reconciliation completeness and closure evidence proofs. |
| `WP-004-05` | Tests | `tests/test_incident_reconcile.py (new)` | `IncidentReconcileTests` | Test three-finding scenario, omissions, duplicates, empty registry, and reopening. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit`, `integration`, `resilience` | `tests/test_incident_reconcile.py` | `REQ-VG-021-05`, `REQ-VG-021-06` | Rejects missing rows, empty coverage, and invalid closures. |
| `regression` | `tests/test_escape_registry.py`, `tests/test_assurance_debt.py` | `REQ-VG-018-*`, `REQ-VG-020-*` | Zero format or behaviour regressions. |
| Formal Proof (`Z3`) | `verification/smt/incident_escalation_soundness.py` | `REQ-VG-021-05`, `REQ-VG-021-06` | Soundness `unsat`, valid model `sat`, mutants `sat`. |

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Empty escape registry gives false assurance | High | Reject empty registries when `expected_escape_ids` or persisted findings are non-empty. |
| Provisional findings pollute `verification/escapes/` | Medium | Keep provisional records in the investigation manifest outside the escape directory. |

- **Rollback Strategy:** Remove `--investigation` dispatch and `vanguard/incident_reconcile.py`; historical JSON escape records remain readable.

## Exit Criteria Checklist

- [ ] Three-finding investigation with one duplicate and one unresolved report reconciles cleanly.
- [ ] Missing rows, duplicate dispositions, empty registries, and closed `ESC-UNKNOWN` records fail closed.
- [ ] Free-text cross-project strings report as explicit unresolved links.
- [ ] Existing `escape-check` and `assurance-debt` stay green unchanged.
