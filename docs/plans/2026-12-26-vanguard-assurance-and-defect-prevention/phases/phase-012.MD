# Phase 012: Change Impact, Assurance Debt, and Release Rehearsal

[Back to Plan Index](../PLAN.md) | Previous: [Phase 011](./phase-011.MD) | Next: None

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `012` |
| Title | `Change Impact, Assurance Debt, and Release Rehearsal` |
| Covered Regions | `E` |
| Prerequisite Phases | `011` |
| Assigned Requirement Deltas | `REQ-VG-020-03`, `REQ-VG-020-04`, `REQ-VG-020-05`, `REQ-VG-020-06` |
| Status | `COMPLETED` |

## Objective

Implement advisory diff-to-obligation change-impact analysis (`change_impact.py`) that falls back to all applicable gates on unresolved edges. Implement an assurance-debt auditor (`assurance_debt.py`) that inventories owned exceptions and blocks readiness on expired mandatory items without auto-renewal. Deliver the final three agent skills, automated skill validation tests across all `15` skills, and the complete Release E candidate rehearsal.

## Entry Criteria

- Phase 011 consumer comparison framework passes with clean consumer trees.
- Stable records link requirements, symbols, rules, counterexamples, gates, and consumer runs.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-020-03` | `REQ-VG-020` | `E` | The impact analyser shall map repository diffs across models, code, proofs, tests, and consumers with explained dependency edges. | `vanguard/change_impact.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-020-04` | `REQ-VG-020` | `E` | The impact analyser shall keep selection advisory and fall back to all applicable gates on unresolved dependency edges. | `vanguard/change_impact.py (new)` | `unit`, `resilience`, `Z3` `SMT` |
| `REQ-VG-020-05` | `REQ-VG-020` | `E` | The debt auditor shall inventory waivers, exclusions, assumptions, open escapes, advisory findings, and stale evidence while preserving existing formats. | `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-020-06` | `REQ-VG-020` | `E` | The debt auditor shall record owners, review dates, and dispositions while blocking readiness on expired mandatory exceptions without auto-renewal. | `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-020-03`, `REQ-VG-020-04`, `REQ-VG-020-05`, and `REQ-VG-020-06` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def ChangeImpactAnalyser` and `part def AssuranceDebtAuditor` wired inside `VanguardSuite`. Add `change_impactDeps = "config, dag_check, sysml, traceability, traceability_granularity"` and `assurance_debtDeps = "config, escape_registry, evidence_identity, rule_registry, traceability"`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `tests/test_change_impact.py`, `tests/test_assurance_debt.py`, and `verification/smt/portfolio_debt_soundness.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-012-01` | `ADD REQ-VG-020-03`, `ADD REQ-VG-020-04` | `vanguard/change_impact.py (new)` | `parse_changed_paths`, `map_diff_to_obligations`, `explain_dependency_edges`, `select_advisory_gates`, `apply_full_fallback` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Handle model, toolchain, deletion, rename, waiver, and config changes. Keep selection advisory only. |
| `WP-012-02` | `ADD REQ-VG-020-05`, `ADD REQ-VG-020-06` | `vanguard/assurance_debt.py (new)` | `collect_debt_inventory`, `load_supplemental_debt_metadata`, `check_exception_expiry`, `audit_assurance_debt` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Read `verification/TCB.md` and `[[testing.waivers]]` unchanged; link optional `verification/assurance_debt.json` for owners and expiry dates. |
| `WP-012-03` | `CLI` Wiring | `vanguard/cli.py (modified)` | `_cmd_assurance_debt` (`<= 4/10` on `REQ-VG-006-16`) | Wire `assurance-debt` into `_register_portfolio_parsers`. |
| `WP-012-04` | Final Release E Skills | `.agents/skills/change-impact-analysis/SKILL.md (new)`, `.agents/skills/assurance-debt-review/SKILL.md (new)`, `.agents/skills/release-assurance-review/SKILL.md (new)` | Skill definitions | Complete all `13` new skills (`15` total with the `2` existing capture skills). |
| `WP-012-05` | Skill Discovery Tests | `tests/test_agent_skills.py (new)` | Test methods | Validate front matter, names, reference paths, required sections, and paired valid/incomplete examples across all `15` skills. |
| `WP-012-06` | Formal Proof Extension | `verification/smt/portfolio_debt_soundness.py (modified)` | Add impact-fallback and expiry lemmas | Prove unresolved edges trigger full gate selection and expired mandatory exceptions block readiness without auto-renewal. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_change_impact.py`, `tests/test_assurance_debt.py`, `tests/test_agent_skills.py` | `REQ-VG-020-03`..`06` | Unknown edges select all gates; expired mandatory exceptions block readiness without renewal; all `15` skills pass structural validation. |
| Performance Budget | Timed `change-impact` and `assurance-debt` runs | `REQ-VG-020-03`, `REQ-VG-020-05` | Wall time `<= 1 s` and peak `RSS` `<= 128 MB`. |
| Release Rehearsal | `build/verification/release_rehearsal/` (gitignored) | All programme leaves | Rehearse clean candidate, stale matrix, mismatched image, missing consumer, and expired mandatory exception. Confirm distinct blocking diagnostics. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/portfolio_debt_soundness.py` | `REQ-VG-020-04`, `REQ-VG-020-06` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations and complete worked example recorded. |

Record publication boundary: archive the candidate bundle locally under `build/verification/release_rehearsal/`; leave release tagging, image publishing, and commit pushing to the maintainer.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Incomplete impact graph skips a mandatory release gate | High | Keep selection strictly advisory and force full applicable checks on any unresolved edge. |
| Exception presence gets treated as implicit approval | High | Require explicit owner, scope, review date, and disposition in `assurance_debt.py`. |

- **Rollback Strategy:** If needed, revert optional Release E integrations independently. Keep mandatory Release A readiness checks intact.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] `change-impact` falls back to all applicable gates on every unresolved edge.
- [x] `assurance-debt` preserves existing `TCB.md` and waiver formats and blocks expired mandatory exceptions.
- [x] All `15` agent skills (`2` existing plus `13` new) pass automated structural discovery tests.
- [x] Worked missing-mandatory-gate acceptance example passes end to end across A–E.
- [x] Local candidate bundle and five rehearsal controls archived under `build/verification/release_rehearsal/`.
- [x] Mandatory Vanguard checks pass with exit `0`.
