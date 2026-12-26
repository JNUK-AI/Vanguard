# Phase 002: Coverage Normalisation and Mutation Controls

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `002` |
| Title | `Coverage Normalisation and Mutation Controls` |
| Covered Regions | `A` |
| Prerequisite Phases | `001` |
| Assigned Requirement Deltas | `REQ-VG-011-08`, `REQ-VG-011-13`, `REQ-VG-011-14`, `REQ-VG-016-03` |
| Status | `COMPLETED` |

## Objective

Normalise real Python and C++ coverage summaries using unrounded counts without overwriting sibling coverage gates. Require a clean passing unmodified baseline before running isolated source mutants, and classify all seven mutation outcomes distinctly.

## Entry Criteria

- Phase 001 exit criteria pass on the validated evidence envelope.
- Inspect `vanguard/python_coverage.py`, `vanguard/coverage_check.py`, `vanguard/test_matrix_drivers.py`, and `vanguard/assurance_drivers.py`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-011-13` | `REQ-VG-011` | `A` | The mutation evaluator shall classify baseline failures, expected kills, survivors, timeouts, infrastructure errors, and inconclusive outcomes distinctly. | `vanguard/mutation_control.py (new)` | `unit`, `resilience`, `coverage`, `Z3` `SMT` |
| `REQ-VG-011-14` | `REQ-VG-011` | `A` | The coverage drivers shall write per-gate raw coverage summaries to distinct configured paths without overwriting sibling gates. | `vanguard/test_matrix_drivers.py (modified)` | `unit`, `integration`, `coverage` |
| `REQ-VG-016-03` | `REQ-VG-016` | `A` | The coverage adapter shall normalise Python and C++ summaries using unrounded counts and reject missing applicable coverage providers. | `vanguard/evidence_schema.py (new)` | `unit`, `integration`, `coverage` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-011-08` | Vanguard shall execute C++ stack budget and isolated source mutation drivers with fail-closed verdicts. | The assurance drivers shall enforce C++ stack budgets and execute isolated source mutations against passing unmodified baselines. | Legacy mutant configs parse with migration guidance; failures lacking an expected matcher classify as `INCONCLUSIVE`. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-011-08` `doc` block. Add `REQ-VG-011-13`, `REQ-VG-011-14`, and `REQ-VG-016-03` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `mutation_controlDeps = "config"`. Update `assurance_driversDeps` to `"config, mutation_control, test_matrix_runtime"`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `tests/test_assurance_gates.py`, `tests/test_coverage_validation.py`, and `verification/smt/evidence_integrity_soundness.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-002-01` | `ADD REQ-VG-016-03` | `vanguard/evidence_schema.py (modified)` | `normalise_coverage_summary`, `check_coverage_providers` (`<= 8/10` total on leaf) | Bind new symbols to `REQ-VG-016-03`. Adapt `verification/python_coverage_summary.json` and `coverage/coverage_summary.json` using unrounded integer counts. |
| `WP-002-02` | `ADD REQ-VG-011-14` | `vanguard/test_matrix_drivers.py (modified)` | `_resolve_coverage_output_path`, `_write_raw_coverage_summary` (`<= 4/10` on new leaf) | Bind new helpers to `REQ-VG-011-14`. Leave `REQ-VG-011-02` at `10/10` symbols. Prevent sibling coverage gates overwriting one another. |
| `WP-002-03` | `ADD REQ-VG-011-13` | `vanguard/mutation_control.py (new)` | `MutationOutcome`, `evaluate_baseline_result`, `match_expected_failure`, `classify_mutant_outcome` (`<= 8/10`) | Bind every symbol to `REQ-VG-011-13`. Distinguish `KILLED`, `SURVIVED`, `INVALID`, `BUILD_FAILED`, `INFRA_ERROR`, `TIMEOUT`, and `INCONCLUSIVE`. |
| `WP-002-04` | `MODIFY REQ-VG-011-08` | `vanguard/assurance_drivers.py (modified)` | Existing `6` symbols plus `_run_mutation_baseline` (`<= 7/10`) | Retain `REQ-VG-011-08`. Execute unmodified baseline in one isolated copy and single-change mutant in a second copy. |
| `WP-002-05` | Formal Proof Extension | `verification/smt/evidence_integrity_soundness.py (modified)` | Add mutation classification lemmas | Prove `KILLED` requires a passing baseline, zero timeout or infrastructure error, and matched expected failure. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_assurance_gates.py`, `tests/test_coverage_validation.py` | `REQ-VG-011-08`, `REQ-VG-011-13`, `REQ-VG-011-14`, `REQ-VG-016-03` | Exercise all seven mutation outcomes, failed baseline, unrelated exception, missing binary, timeout, and valid kill. |
| `integration` | Producer-to-bundle tests for Python and C++ (`CCACHE_DISABLE=1`) | `REQ-VG-011-14`, `REQ-VG-016-03` | Real Python and C++ summaries normalise cleanly and retain raw artefacts without overwriting. |
| `coverage` | `python3 vanguard.py test-matrix . build` | All phase leaves | Meets line, function, and branch floors with unrounded comparisons. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/evidence_integrity_soundness.py` | `REQ-VG-011-13`, `REQ-VG-011-08` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record explicit deferral: cross-root canonical determinism tests execute in Phase 003.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Legacy mutant definitions lack expected-failure matchers | Medium | Keep parsing legacy tables; emit migration guidance and report `INCONCLUSIVE`. |
| Floating-point percentage rounding passes failing counts | High | Compare raw integer numerators and denominators using exact decimal threshold logic. |
| Unmodified baseline build is slow for large C++ repos | Low | Cache baseline build only inside the same run directory with matching digest. |

- **Rollback Strategy:** Revert Phase 002 changes together and preserve Phase 001 evidence schema validation.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Real Python and C++ coverage producer outputs normalise into release bundles without clobbering.
- [x] All seven mutation outcomes have explicit passing tests in `tests/test_assurance_gates.py`.
- [x] `verification/smt/evidence_integrity_soundness.py` passes with mutation classification lemmas.
- [x] `dag`, `ste100`, `code-standards`, `test-matrix`, `unittest`, `commit-report`, and `sysml-verify` pass with exit `0`.
