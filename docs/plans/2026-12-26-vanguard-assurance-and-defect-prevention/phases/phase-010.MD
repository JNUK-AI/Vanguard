# Phase 010: Operational Metrics, History, and Rule Promotion

[Back to Plan Index](../PLAN.md) | Previous: [Phase 009](./phase-009.MD) | Next: [Phase 011](./phase-011.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `010` |
| Title | `Operational Metrics, History, and Rule Promotion` |
| Covered Regions | `D` |
| Prerequisite Phases | `009` |
| Assigned Requirement Deltas | `REQ-VG-019-04`, `REQ-VG-019-05`, `REQ-VG-019-06` |
| Status | `COMPLETED` |

## Objective

Implement immutable local observation storage under `build/verification/history/` (or `--history-dir`) with order-independent deduplication and conflict rejection. Compute all eleven operational measures with explicit numerators, denominators, `SI` units, and unavailable ratios. Enforce governed rule promotion prerequisites and deliver the `post-release-assessment` skill.

## Entry Criteria

- Phase 009 corpus outcomes and adjudications carry stable identifiers.
- Historical observation storage remains strictly optional for ordinary verification runs.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-019-04` | `REQ-VG-019` | `D` | The history store shall keep run observations immutable, deduplicate identical imports, and reject conflicting records order independently. | `vanguard/assurance_history.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-019-05` | `REQ-VG-019` | `D` | The metrics engine shall compute eleven operational measures with numerators, denominators, SI units, and explicit unavailable ratios. | `vanguard/assurance_history.py (new)` | `unit`, `coverage`, `Z3` `SMT` |
| `REQ-VG-019-06` | `REQ-VG-019` | `D` | The promotion evaluator shall gate rule enforcement on applicability, paired controls, measured cost, resolved false positives, and consumer evidence. | `vanguard/rule_promotion.py (new)` | `unit`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-019-04`, `REQ-VG-019-05`, and `REQ-VG-019-06` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def AssuranceHistoryEngine` wired inside `VanguardSuite`. Add `assurance_historyDeps = "adjudication, config, escape_registry, evidence_identity, rule_registry"` and `rule_promotionDeps = "assurance_history, config, rule_corpus, rule_registry"`. Update `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `tests/test_assurance_history.py` and `verification/smt/effectiveness_history_soundness.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-010-01` | `ADD REQ-VG-019-04`, `ADD REQ-VG-019-05` | `vanguard/assurance_history.py (new)` | `import_observations`, `deduplicate_records`, `compute_operational_metrics`, `format_ratio_metric`, `summarise_history` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Compute escapes, automated prevention, recurrence, rule effectiveness, false-positive proportion, mutation score, time to prevention (`s`), execution cost (`s`, `kB`), cross-project yield, assurance debt, and completeness. Report undefined ratios as unavailable. |
| `WP-010-02` | `ADD REQ-VG-019-06` | `vanguard/rule_promotion.py (new)` | `PROMOTION_STAGES`, `evaluate_promotion_eligibility`, `validate_demotion_record`, `check_enforcement_prerequisites` (`<= 6/10`) | Bind every symbol to `REQ-VG-019-06`. Enforce `proposed -> experimental -> advisory -> enforced -> deprecated -> retired` and documented demotion. |
| `WP-010-03` | `CLI` Wiring | `vanguard/cli.py (modified)` | `_cmd_assurance_history` (`<= 4/10` on `REQ-VG-006-15`) | Wire `assurance-history` with optional `--history-dir` defaulting to `build/verification/history/`. |
| `WP-010-04` | Agent Skill | `.agents/skills/post-release-assessment/SKILL.md (new)` | Skill definition | Record regressions, keep unreviewed reports outside confirmed totals, and route new findings to Phase 007. |
| `WP-010-05` | Formal Proof Extension | `verification/smt/effectiveness_history_soundness.py (modified)` | Add dedup, ratio, and promotion lemmas | Prove order-independent dedup, conflicting-duplicate rejection, unavailable zero denominators, and gated `enforced` promotion. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_assurance_history.py` | `REQ-VG-019-04`..`06` | Replay fixed events in two orders for identical summaries; test zero denominators, duplicates, conflicts, open items, recurrences, and invalid promotions. |
| Performance Budget | Timed replay on fixture event stream | `REQ-VG-019-04`, `REQ-VG-019-05` | Wall time `<= 500 ms` and peak `RSS` `<= 64 MB`. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/effectiveness_history_soundness.py` | `REQ-VG-019-04`..`06` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record Release D exit: verify zero composite scores, separate review records from immutable run observations, and keep existing enforced checks active during migration.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Suite runtime attributed evenly to every rule | Medium | Store execution cost strictly per measured rule or gate; mark unmeasured rules unavailable. |
| Small sample misread as general detection probability | Medium | Display numerator, denominator, corpus revision, and profile alongside every ratio. |

- **Rollback Strategy:** Revert display and reporting changes without deleting immutable observation records under `history/`.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Replaying fixed events in two orders produces identical metric summaries.
- [x] Conflicting duplicate records fail import; zero denominators report unavailable.
- [x] Missing enforcement prerequisites block promotion to `enforced`.
- [x] `post-release-assessment` skill and mandatory Vanguard checks pass with exit `0`.
