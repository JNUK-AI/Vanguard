# Phase 007: Escape Records and Investigation

[Back to Plan Index](../PLAN.md) | Previous: [Phase 006](./phase-006.MD) | Next: [Phase 008](./phase-008.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `007` |
| Title | `Escape Records and Investigation` |
| Covered Regions | `C` |
| Prerequisite Phases | `006` |
| Assigned Requirement Deltas | `REQ-VG-006-14`, `REQ-VG-018`, `REQ-VG-018-01`, `REQ-VG-018-02`, `REQ-VG-018-03` |
| Status | `COMPLETED` |

## Objective

Define a versioned, project-local defect escape registry and `CLI` validator at `verification/escapes/`. Enforce lifecycle transitions, `ESC-*` cause taxonomy codes, disposition rationales, and pre-release versus post-release classification while adding the `defect-escape-analysis` agent skill.

## Entry Criteria

- Release B exit criteria pass with stable run identities.
- Earlier native release evidence retains explicit provenance limitations.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-14` | `REQ-VG-006` | `C` | The CLI shall dispatch escape-check and rule-audit subcommands and exit non-zero on registry validation failures. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` |
| `REQ-VG-018` | None | `C` | Vanguard shall validate project-local defect escape records and audit machine-readable verification rule registries fail closed. | `vanguard/escape_registry.py (new)`, `vanguard/rule_registry.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-018-01` | `REQ-VG-018` | `C` | The escape registry shall validate versioned escape schemas, immutable offline evidence links, and distinct pre-release or post-release classifications. | `vanguard/escape_registry.py (new)` | `unit`, `integration`, `coverage`, `Z3` `SMT` |
| `REQ-VG-018-02` | `REQ-VG-018` | `C` | The escape registry shall enforce lifecycle transitions, cause taxonomy codes, disposition rationales, and recurrence reopening without premature closure. | `vanguard/escape_registry.py (new)` | `unit`, `resilience`, `Z3` `SMT` |
| `REQ-VG-018-03` | `REQ-VG-018` | `C` | The escape registry shall reject duplicate identifiers, unknown obligation references, missing evidence, and closure under `ESC-UNKNOWN` cause. | `vanguard/escape_registry.py (new)` | `unit`, `resilience`, `fuzz`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-006-14`, `REQ-VG-018`, `REQ-VG-018-01`, `REQ-VG-018-02`, and `REQ-VG-018-03` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def EscapeRegistryAuditor` wired inside `VanguardSuite`. Add `escape_registryDeps = "config, evidence_identity"`. Update `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `verification/smt/escape_rule_lifecycle_soundness.py` and escape tests.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-007-01` | `ADD REQ-VG-018-01`, `ADD REQ-VG-018-02`, `ADD REQ-VG-018-03` | `vanguard/escape_registry.py (new)` | `VALID_ESCAPE_STATES`, `VALID_CAUSE_CODES`, `load_escape_records`, `validate_escape_schema`, `validate_escape_lifecycle`, `audit_escape_registry` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Support `reported`, `reproduced`, `classified`, `prevention-pending`, `validated`, `closed`, and `reopened` states plus all `16` `ESC-*` cause codes. |
| `WP-007-02` | `ADD REQ-VG-006-14` | `vanguard/cli.py (modified)` | `_cmd_escape_check`, `_register_registry_parsers` (`<= 4/10`) | Bind new symbols to `REQ-VG-006-14`. Add `escape-check` now and wire `rule-audit` in Phase 008. Treat absent `verification/escapes/` as opt-in for external callers unless invoked. |
| `WP-007-03` | Agent Skill | `.agents/skills/defect-escape-analysis/SKILL.md (new)` | Skill definition | Guide agents through specification, model, trace, proof, test, execution, waiver, and decision evidence. Record the first failed obligation. |
| `WP-007-04` | Formal Proof | `verification/smt/escape_rule_lifecycle_soundness.py (new)` | `main` and guard builders | Prove soundness (`unsat`), valid closed escape (`sat`), and mutants (`sat`) for `ESC-UNKNOWN` closure, missing disposition rationale, and invalid transitions. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_escape_registry.py` | `REQ-VG-018-01`..`03`, `REQ-VG-006-14` | Reject duplicate IDs, invalid references, absent evidence, premature closure, `ESC-UNKNOWN` closure, and invalid reopening. |
| `integration` | Reconstruct the Release A missing-mandatory-gate finding | `REQ-VG-018-01` | Recorded offline evidence reproduces the real finding without claiming unverified production exposure. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/escape_rule_lifecycle_soundness.py` | `REQ-VG-018-02`, `REQ-VG-018-03` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record policy: keep private consumer reproductions local; transfer only reviewed, minimal fixtures to Vanguard.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Unreproduced incident closes prematurely | High | Require reproduction and one confirmed non-`ESC-UNKNOWN` primary cause before closure. |
| Pre-release defect inflates post-release escape totals | Medium | Require explicit `exposure_class` (`pre_release` or `post_release`) with release evidence. |

- **Rollback Strategy:** Revert `escape-check` gating while keeping tracked JSON records under `verification/escapes/` intact.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] `escape-check` rejects duplicates, dangling links, missing evidence, and `ESC-UNKNOWN` closures.
- [x] Release A missing-mandatory-gate finding links cleanly as a tracked record.
- [x] `defect-escape-analysis` skill passes `ste100` checks with valid and incomplete examples.
- [x] `verification/smt/escape_rule_lifecycle_soundness.py` and mandatory Vanguard checks pass with exit `0`.
