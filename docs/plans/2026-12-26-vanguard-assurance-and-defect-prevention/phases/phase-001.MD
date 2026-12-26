# Phase 001: Evidence Schema, Provenance, and Modular Schema Tables

[Back to Plan Index](../PLAN.md) | Previous: None | Next: [Phase 002](./phase-002.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `001` |
| Title | `Evidence Schema, Provenance, and Modular Schema Tables` |
| Covered Regions | `A` |
| Prerequisite Phases | None |
| Assigned Requirement Deltas | `REQ-VG-006-06`, `REQ-VG-006-09`, `REQ-VG-006-10`, `REQ-VG-006-11`, `REQ-VG-011-01`, `REQ-VG-016`, `REQ-VG-016-01`, `REQ-VG-016-02`, `REQ-VG-016-04`, `REQ-VG-016-05` |
| Status | `COMPLETED` |

## Objective

Replace untyped release checks with a fail-closed, plan-reconciled evidence validator and provenance verifier. Extract manifest schema tables out of `vanguard/config_schema.py` to create line headroom under `CC-009`. Fix baseline traceability and `CLI` drift on `release-bundle` and sync stale `AGENTS.md` ownership rows.

## Entry Criteria

- Capture status in `PLAN.md` reads `LOCKED`.
- Baseline `dag`, `ste100`, `code-standards`, `commit-report --rev HEAD`, and `unittest` (`CCACHE_DISABLE=1`) pass on `978aa0b`.
- Re-confirm the live missing-mandatory-gate defect in `tests/test_release_assurance.py` against real `build/verification/test_matrix_report.json`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-10` | `REQ-VG-006` | `A` | The CLI shall dispatch release-bundle and evidence-check subcommands and return non-zero status for ineligible bundles. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` |
| `REQ-VG-006-11` | `REQ-VG-006` | `A` | The schema table module shall declare typed manifest sections, nested tables, and mutation expectation keys. | `vanguard/config_schema_tables.py (new)` | `unit`, `fuzz`, `coverage`, `Z3` `SMT` |
| `REQ-VG-016` | None | `A` | Vanguard shall validate typed release evidence, normalise multi-provider coverage, bind run provenance, and emit reproducible canonical bundles. | `vanguard/evidence_schema.py (new)`, `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `coverage`, `resilience`, `Z3` `SMT` |
| `REQ-VG-016-01` | `REQ-VG-016` | `A` | The evidence validator shall reconcile executed matrix gates against the resolved plan and reject missing, duplicate, or unexpected gates. | `vanguard/evidence_schema.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-016-02` | `REQ-VG-016` | `A` | The evidence validator shall enforce typed counters, finite metrics, explicit non-applicability policies, and stable diagnostic reason codes. | `vanguard/evidence_schema.py (new)` | `unit`, `fuzz`, `resilience`, `Z3` `SMT` |
| `REQ-VG-016-04` | `REQ-VG-016` | `A` | The provenance verifier shall match matrix context digests against fresh workspace, configuration, toolchain, and Vanguard revision identities. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-016-05` | `REQ-VG-016` | `A` | The run manifest checker shall bind gate artefacts to one run identifier and reject stale or interrupted outputs. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-006-06` | Vanguard shall reject unknown top-level manifest tables, non-table sections, and unrecognised section keys outside custom tables. | Vanguard shall validate manifest tables, keys, and semantic constraints against modular schema definitions fail closed. | Preserves all existing valid `vanguard.toml` keys and `[custom]`. |
| `REQ-VG-006-09` | Vanguard shall assemble reproducible release assurance bundles and block release readiness when mandatory gates, evidence, or traceability fail. | The release evaluator shall assemble canonical release bundles and block readiness on missing gates, mismatched provenance, or invalid evidence. | Legacy reports remain readable; incomplete legacy bundles report `eligible = false` with `LEGACY_EVIDENCE_INCOMPLETE`. |
| `REQ-VG-011-01` | Vanguard shall enforce domain profiles, justified waivers, resource budgets, and executed-test closure. | The matrix runner shall enforce profiles, waivers, budgets, executed-test closure, and pre-run to post-run source identity. | Additive run manifest and source-stability check; existing matrix syntax unchanged. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-006-06`, `REQ-VG-006-09`, and `REQ-VG-011-01` `doc` blocks. Add `REQ-VG-006-10`, `REQ-VG-006-11`, `REQ-VG-016`, `REQ-VG-016-01`, `REQ-VG-016-02`, `REQ-VG-016-04`, and `REQ-VG-016-05` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def ReleaseAssuranceEvaluator` wired inside `VanguardSuite`. Add `config_schema_tablesDeps = ""`, `evidence_identityDeps = "config, test_matrix_runtime"`, and `evidence_schemaDeps = "config, coverage_check"`. Update `config_schemaDeps`, `test_matrixDeps`, `release_assuranceDeps`, and `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for every added leaf linked to `verification/smt/evidence_integrity_soundness.py` (or runtime `CLI` tests for `REQ-VG-006-10`). Update traces for modified leaves.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-001-01` | `ADD REQ-VG-006-11`, `MODIFY REQ-VG-006-06` | `vanguard/config_schema_tables.py (new)`, `vanguard/config_schema.py (modified)` | Table constants plus `4` table-lookup helpers; retain `<= 8/10` symbols in `config_schema.py` | Bind `config_schema_tables.py` symbols to `REQ-VG-006-11` and preserve `REQ-VG-006-06` tags in `config_schema.py`. Add mutation expectation schema keys. |
| `WP-001-02` | `ADD REQ-VG-016-01`, `ADD REQ-VG-016-02` | `vanguard/evidence_schema.py (new)` | `EvidenceIssue`, `reconcile_matrix_plan`, `validate_typed_counts`, `validate_finite_metric`, `validate_section_evidence`, `validate_non_applicability` (`<= 8/10` per leaf) | Bind every top-level symbol to its owning leaf. Reject missing, duplicate, or unexpected gates, Booleans, negative counts, fractional counts, and non-finite metrics. |
| `WP-001-03` | `ADD REQ-VG-016-04`, `ADD REQ-VG-016-05` | `vanguard/evidence_identity.py (new)` | `resolve_vanguard_revision`, `verify_build_context`, `create_run_manifest`, `verify_run_manifest`, `detect_source_drift` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Separate Vanguard revision from consumer revision and detect interrupted or stale outputs. |
| `WP-001-04` | `MODIFY REQ-VG-011-01` | `vanguard/test_matrix.py (modified)` | Existing `8` symbols plus `1` run-manifest helper (`<= 9/10`) | Retain `REQ-VG-011-01`. Record pre-run and post-run source digests and bind outputs to one run identifier. |
| `WP-001-05` | `MODIFY REQ-VG-006-09` | `vanguard/release_assurance.py (modified)` | Existing `7` symbols refined plus `2` helpers (`<= 9/10`) | Retain `REQ-VG-006-09`. Reconcile via `resolve_test_matrix_plan`, verify `build_context` and run manifest, and emit stable reason codes with field paths. |
| `WP-001-06` | `ADD REQ-VG-006-10` + hygiene | `vanguard/cli.py (modified)`, `vanguard.toml (modified)`, `AGENTS.md (modified)` | Rebind `_cmd_release_bundle`; add `_cmd_evidence_check`, `_register_evidence_parsers` (`<= 4/10`) | Move `_cmd_release_bundle` off `REQ-VG-006-08` to `REQ-VG-006-10`. Add `release-bundle` and `evidence-check` to `usability_cli`. Sync `REQ-VG-005`/`009`/`013` rows in `AGENTS.md`. |
| `WP-001-07` | Formal Proof | `verification/smt/evidence_integrity_soundness.py (new)` | `main` and guard builders | Prove soundness (`unsat`), valid bundle (`sat`), and relaxed-guard mutants (`sat`) for missing gate, untyped counter, stale provenance, and mismatched run identifier. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_release_assurance.py`, `tests/test_config_schema.py` | `REQ-VG-006-06`, `REQ-VG-006-09`, `REQ-VG-006-10`, `REQ-VG-006-11`, `REQ-VG-016-01`..`05` | Complete control passes; each single-fault fixture fails with its exact reason code and field path; zero unrelated failing waivers. |
| `regression` | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests` | All baseline `REQ-VG-*` | Zero regressions across existing `229` tests. |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | Acyclic `ModuleDagSpec` with zero forbidden imports. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, docs, new modules | Zero `ASD-STE100`, British English, or `SI` violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New and modified Python files | Zero Clean Code or `CC-009` violations. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/evidence_integrity_soundness.py` | `REQ-VG-006-09`, `REQ-VG-016-01`, `REQ-VG-016-02`, `REQ-VG-016-04`, `REQ-VG-016-05` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Exit `0`, zero orphans, green report. |
| Commit Report | `docs/reports/commits/YYYY-MM-DD-evidence-schema-provenance.md` | Phase commit | Validated report with Executive Summary, diagrams, `SVG` charts, and LaTeX maths. |

Record phase-scoped deferral: `REQ-VG-016-03` coverage normalisation executes in Phase 002, and canonical cross-root reproducibility executes in Phase 003.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Existing legacy bundles fail strict readiness checks | Medium | Keep legacy reports readable; report `LEGACY_EVIDENCE_INCOMPLETE` with clear regeneration guidance. |
| `config_schema.py` hits `CC-009` `800`-line limit | High | Extract schema dictionaries into `vanguard/config_schema_tables.py` first. |
| Single-fault fixtures mask the target blocker | Medium | Assert the exact reason code and remove unrelated failing waivers from every fixture. |

- **Rollback Strategy:** Revert Phase 001 commits together. Preserve legacy read-only inspection; do not restore the missing-mandatory-gate readiness bypass.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated with zero errors.
- [x] A complete bundle with matching real matrix gates passes readiness.
- [x] Removing any required gate, typed field, provenance digest, or run binding blocks readiness and exits `1` from the `CLI`.
- [x] `_cmd_release_bundle` binds to `REQ-VG-006-10`, and `AGENTS.md` ownership rows match live models.
- [x] `verification/smt/evidence_integrity_soundness.py` passes soundness (`unsat`), model (`sat`), and mutant (`sat`) checks.
- [x] `dag`, `ste100`, `code-standards`, `test-matrix`, `unittest`, `commit-report`, and `sysml-verify` pass with exit `0`.
