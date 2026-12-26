# Phase 009: Rule Corpus Fixtures and Adjudication

[Back to Plan Index](../PLAN.md) | Previous: [Phase 008](./phase-008.MD) | Next: [Phase 010](./phase-010.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `009` |
| Title | `Rule Corpus Fixtures and Adjudication` |
| Covered Regions | `D` |
| Prerequisite Phases | `008` |
| Assigned Requirement Deltas | `REQ-VG-006-15`, `REQ-VG-019`, `REQ-VG-019-01`, `REQ-VG-019-02`, `REQ-VG-019-03` |
| Status | `COMPLETED` |

## Objective

Build a manifest-driven rule corpus runner (`rule-test`) using `verification/rules/corpus_manifest.json` and isolated fixtures under `tests/rule_corpus/` while preferring existing test modules. Enforce exact diagnostic and location matching, paired legitimate controls, and structured finding adjudications alongside the `regression-corpus-maintenance` skill.

## Entry Criteria

- Phase 008 rule registry gives every rule stable ownership, defined properties, and explicit applicability.
- Existing test modules reviewed to reuse fixtures without unnecessary duplication.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-15` | `REQ-VG-006` | `D` | The CLI shall dispatch rule-test and assurance-history subcommands with rule selection, profile filtering, and fail-closed exits. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` |
| `REQ-VG-019` | None | `D` | Vanguard shall execute manifest-driven rule corpora, validate finding adjudications, recompute operational metrics, and govern rule promotions. | `vanguard/rule_corpus.py (new)`, `vanguard/adjudication.py (new)`, `vanguard/assurance_history.py (new)`, `vanguard/rule_promotion.py (new)` | `unit`, `integration`, `coverage`, `resilience`, `Z3` `SMT` |
| `REQ-VG-019-01` | `REQ-VG-019` | `D` | The corpus runner shall execute isolated manifest fixtures by rule and profile while matching expected diagnostics and locations. | `vanguard/rule_corpus.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-019-02` | `REQ-VG-019` | `D` | The corpus auditor shall verify paired negative controls alongside legitimate examples and reject missing, duplicate, undiscovered, or empty fixtures. | `vanguard/rule_corpus.py (new)` | `unit`, `integration`, `resilience` |
| `REQ-VG-019-03` | `REQ-VG-019` | `D` | The adjudication store shall classify reviewed findings with reviewer, evidence, version, and date while keeping unresolved items separate. | `vanguard/adjudication.py (new)` | `unit`, `coverage`, `resilience` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-006-15`, `REQ-VG-019`, `REQ-VG-019-01`, `REQ-VG-019-02`, and `REQ-VG-019-03` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def RuleCorpusRunner` wired inside `VanguardSuite`. Add `adjudicationDeps = "config, rule_registry"` and `rule_corpusDeps = "adjudication, config, rule_registry, test_matrix_runtime"`. Update `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `verification/smt/effectiveness_history_soundness.py` and corpus tests.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-009-01` | `ADD REQ-VG-019-03` | `vanguard/adjudication.py (new)` | `VALID_ADJUDICATIONS`, `load_adjudications`, `validate_adjudication_record`, `partition_adjudicated_findings` (`<= 8/10`) | Bind every symbol to `REQ-VG-019-03`. Keep `confirmed_defect`, `false_positive`, `duplicate`, `intended_exception`, and `unresolved` distinct. Preserve legitimate counterexamples after false-positive fixes. |
| `WP-009-02` | `ADD REQ-VG-019-01`, `ADD REQ-VG-019-02` | `vanguard/rule_corpus.py (new)` | `load_corpus_manifest`, `audit_corpus_inventory`, `run_rule_corpus`, `match_expected_diagnostic`, `check_paired_controls` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Reject unrelated diagnostics, missing controls, duplicate fixtures, undiscovered files, and empty applicable sets. |
| `WP-009-03` | Corpus Manifest and Directory | `verification/rules/corpus_manifest.json (new)`, `tests/rule_corpus/.gitkeep (new)` | Data and isolated fixture root | Keep `tests/rule_corpus/` excluded from `impl_roots` and `ste100` prose scans. Store minimal failing, generalised failing, fixed, lookalike, and boundary examples. |
| `WP-009-04` | `ADD REQ-VG-006-15` | `vanguard/cli.py (modified)` | `_cmd_rule_test`, `_register_effectiveness_parsers` (`<= 4/10`) | Bind new symbols to `REQ-VG-006-15`. Wire `rule-test --id RULE_ID`; add `assurance-history` in Phase 010. |
| `WP-009-05` | Agent Skill | `.agents/skills/regression-corpus-maintenance/SKILL.md (new)` | Skill definition | Require rationale for fixture deletions and preserve superseded fixture history. |
| `WP-009-06` | Formal Proof | `verification/smt/effectiveness_history_soundness.py (new)` | `main` and corpus guard builders | Prove an unrelated diagnostic never satisfies a negative fixture. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_rule_corpus.py` | `REQ-VG-019-01`..`03`, `REQ-VG-006-15` | Reject wrong rule ID, wrong location, empty fixture set, undiscovered fixture, and removal of the only legitimate control. |
| `resilience` | Detector-disable test in disposable copy | `REQ-VG-019-01` | Disabling detector fails its negative fixtures; restoring detector passes all controls. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/effectiveness_history_soundness.py` | `REQ-VG-019-01` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record explicit deferral: operational metrics, immutable history replay, and promotion gating execute in Phase 010.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Corpus fixtures trigger `ste100` or `code-standards` false failures | Medium | Isolate `tests/rule_corpus/` from normal source discovery and keep explicit inventory audits. |
| Unresolved findings blend into false-positive rates | High | Partition `unresolved` items in `adjudication.py` before computing any metric. |

- **Rollback Strategy:** Revert Phase 009 runner changes without deleting recorded corpus manifests or adjudication records.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] `rule-test` rejects unrelated diagnostics and checks paired controls dynamically.
- [x] Disabling a detector in a disposable test fails its negative fixtures.
- [x] `regression-corpus-maintenance` skill passes `ste100` checks.
- [x] Mandatory Vanguard checks and `Z3` proof pass with exit `0`.
