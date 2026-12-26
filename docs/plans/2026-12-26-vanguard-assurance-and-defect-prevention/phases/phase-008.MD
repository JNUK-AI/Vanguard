# Phase 008: Rule Ownership, Templates, and Verification Skills

[Back to Plan Index](../PLAN.md) | Previous: [Phase 007](./phase-007.MD) | Next: [Phase 009](./phase-009.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `008` |
| Title | `Rule Ownership, Templates, and Verification Skills` |
| Covered Regions | `C` |
| Prerequisite Phases | `007` |
| Assigned Requirement Deltas | `REQ-VG-014-03`, `REQ-VG-018-04`, `REQ-VG-018-05`, `REQ-VG-018-06` |
| Status | `COMPLETED` |

## Objective

Create the machine-readable verification rule registry at `verification/rules/registry.json` registering all existing `CC-*`, `MISRA-M23-*`, `ARCH-*`, and gate rule identifiers without renaming them. Enforce bidirectional traceability, distinct identifier namespaces, and promoted-rule control checks via `rule-audit`. Add two verification skills, decision templates, and explicit submodule skill paths in starter templates.

## Entry Criteria

- Phase 007 `escape-check` distinguishes confirmed records from open investigations.
- Complete inventory of existing rule identifiers, owners, and diagnostics collected.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-018-04` | `REQ-VG-018` | `C` | The rule registry shall store existing rule identifiers, owners, severity, applicability, implementation links, limitations, status, and origin. | `vanguard/rule_registry.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-018-05` | `REQ-VG-018` | `C` | The rule auditor shall verify bidirectional requirement, escape, and discovered fixture links while keeping identifier namespaces distinct. | `vanguard/rule_registry.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-018-06` | `REQ-VG-018` | `C` | The rule auditor shall reject duplicate rule identifiers, unknown owners, invalid lifecycle transitions, and promoted rules lacking controls. | `vanguard/rule_registry.py (new)` | `unit`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-014-03` | Vanguard shall render C++23 and Python starter manifests, models, sources, and test suites satisfying Vanguard gates. | Vanguard shall render C++23 and Python starter manifests, models, sources, skill paths, and tests satisfying Vanguard gates. | Additive skill-path documentation in bootstrapped `AGENTS.md`. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-014-03`. Add `REQ-VG-018-04`, `REQ-VG-018-05`, and `REQ-VG-018-06` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def RuleOwnershipAuditor` wired inside `VanguardSuite`. Add `rule_registryDeps = "config, escape_registry"`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `tests/test_rule_registry.py` and `verification/smt/escape_rule_lifecycle_soundness.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-008-01` | `ADD REQ-VG-018-04`, `ADD REQ-VG-018-05`, `ADD REQ-VG-018-06` | `vanguard/rule_registry.py (new)` | `load_rule_registry`, `check_namespace_disjointness`, `verify_bidirectional_links`, `discover_fixture_counts`, `validate_rule_transitions`, `audit_rule_registry` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Derive fixture counts from discovery rather than static fields. |
| `WP-008-02` | Initial Rule Registry | `verification/rules/registry.json (new)` | JSON registry data | Register `CC-001`..`009`, `MISRA-M23-001`..`043`, `ARCH-001`, and core formal/matrix/evidence gate IDs unchanged. Add IDs only where none exist (Region A reason codes). |
| `WP-008-03` | `CLI` Wiring | `vanguard/cli.py (modified)` | `_cmd_rule_audit` (`<= 4/10` on `REQ-VG-006-14`) | Wire `rule-audit` into `_register_registry_parsers`. |
| `WP-008-04` | `MODIFY REQ-VG-014-03` | `vanguard/project_init_templates.py (modified)`, `templates/AGENTS.md.in (modified)`, `AGENTS.md (modified)` | Existing `7` symbols refined (`<= 8/10`) | Document explicit submodule skill paths for external consumers. |
| `WP-008-05` | Skills and Templates | `.agents/skills/verification-rule-development/SKILL.md (new)`, `.agents/skills/verification-integrity-review/SKILL.md (new)`, `templates/rule_decision.md (new)`, `templates/prevention_evidence.md (new)`, `templates/detector_rejection.md (new)` | Skills and templates | Support valid remedies needing no new rule (config fix, disabled gate, requirement clarification) and deliberate rejection of over-broad detectors. |
| `WP-008-06` | Formal Proof Extension | `verification/smt/escape_rule_lifecycle_soundness.py (modified)` | Add namespace and promotion lemmas | Prove distinct identifier namespaces and valid promoted-rule control prerequisites. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_rule_registry.py` | `REQ-VG-018-04`..`06` | Reject duplicate IDs, unknown owners, namespace collisions, missing controls on promoted rules, and invalid transitions. |
| `integration` | `python3 vanguard.py rule-audit .` and `init-project` smoke | `REQ-VG-014-03`, `REQ-VG-018-05` | Release A finding traces to accepted prevention mechanism and controls; rejected rule proposal leaves investigation visible. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/escape_rule_lifecycle_soundness.py` | `REQ-VG-018-05`, `REQ-VG-018-06` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record Release C exit: verify `escape-check` and `rule-audit` link the initial finding, prevention rule, and permanent controls end to end.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Existing rule ID renamed accidentally | High | Inventory live IDs mechanically from source constants and verify zero renames. |
| Registry stores stale hard-coded fixture counts | Medium | Derive fixture counts dynamically during `rule-audit`. |

- **Rollback Strategy:** Disable `rule-audit` enforcement while preserving `verification/rules/registry.json` and `verification/escapes/` records.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] All existing rule IDs registered unchanged in `verification/rules/registry.json`.
- [x] `rule-audit` passes on Vanguard and rejects duplicate IDs, unknown owners, and missing controls.
- [x] Both Release C skills and three decision templates pass `ste100` checks.
- [x] Release C end-to-end trace connects finding, rule, and permanent controls; mandatory checks exit `0`.
