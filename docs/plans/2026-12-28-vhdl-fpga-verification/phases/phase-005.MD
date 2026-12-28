# Phase 005: Proofs, Rule Registry, Tests, `TCB`, and Documentation

[Back to Plan Index](../PLAN.md) | Previous: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `005` |
| Title | Proofs, Rule Registry, Tests, `TCB`, and Documentation |
| Covered Regions | `R6` |
| Prerequisite Phases | `004` |
| Assigned Requirement Deltas | Closure for `REQ-VG-040-01`..`08`, `REQ-VG-013-03`, and `REQ-VG-014` |
| Status | `DONE` |

## Objective

Close formal verification, rule-registry ownership, paired test coverage, `TCB` boundaries, correspondence auditing, and all Vanguard user and contributor documentation for `VHDL` and `FPGA` support. Validate every applicable Vanguard gate and record a compliant scientific commit report.

## Entry Criteria

- Phase 001 through Phase 004 exit criteria verified.
- `vsg 3.36.0`, `ghdl 6.0.0`, `syster 0.5.1-alpha`, `Z3 4.13.4`, and `TLC 2.19` available locally.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

None (`R6` provides closure for `R1`–`R5`).

### Modified Requirements (`MODIFY`)

None (`R6` updates registry metadata, `TCB`, proofs, tests, and docs for `R1`–`R5`).

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/*.sysml`: Confirm every `@VerificationTrace` points to existing proofs and test files.
- `verification/TCB.md`: Add `GHDL 6.0.0`, `silinx-fpga 0.6.2`, and `VSG 3.36.0` under External Trusted Components.
- `verification/CORRESPONDENCE_AUDIT.md`: Add rows for `REQ-VG-040` and `REQ-VG-040-01`..`08`; refresh `REQ-VG-013-03` and `REQ-VG-014`.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols / Content | `@satisfies` / Governance |
| :--- | :--- | :--- | :--- | :--- |
| `WP-005-01` | Formal proofs | `verification/smt/vhdl_verification_soundness.py` (new), `project_init_soundness.py` (modified) | Soundness `unsat`, `sat` witnesses, relaxed-guard `sat` mutants | Covers `REQ-VG-040-01`..`08` and `REQ-VG-014`. |
| `WP-005-02` | Rule registry (`REQ-VG-018-04`..`06`) | `verification/rules/registry.json` (modified) | Register `23` `VHDL-*` rules (`status = "enforced"`, `origin = "baseline-standard"`) and update `CC-009` | Bidirectional links to `REQ-VG-040-03`..`05` and fixtures. |
| `WP-005-03` | Test suites & manifest | `tests/test_vhdl_support.py` (new), `tests/test_vhdl_drivers.py` (new), `vanguard.toml` (modified) | Paired positive and negative fixtures; wire into `unit_core`, `integration_pipeline`, `coverage_python` | Zero-test rejection and live `GHDL` runs. |
| `WP-005-04` | Vanguard docs (`ASD-STE100`) | `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `rules/CODING_STANDARDS.md`, `rules/VERIFICATION_RULES.md`, `templates/AGENTS.md.in` (modified) | Full `VHDL`/`FPGA` profile, CLI, rules, `20` `Z3` proofs, `--profile vhdl`, and `TCB` docs | Active sentences `<= 25` words, British English, `SI` units. |
| `WP-005-05` | Commit engineering report | `docs/reports/commits/2026-12-28-vhdl-fpga-verification.md` (new) | Executive Summary, Mermaid diagram, `SVG` chart, LaTeX maths | Validated by `commit-report --rev HEAD`. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | Exit `0`, zero violations. |
| `ste100` | `python3 vanguard.py ste100 .` | All docs, models, code | Exit `0`, zero violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | All `Python` modules | Exit `0`, zero findings. |
| `rule-audit` | `python3 vanguard.py rule-audit .` | `REQ-VG-018-04`..`06` | Exit `0`, all `23` `VHDL-*` rules valid. |
| `unit` & `integration` | `tests.test_vhdl_support`, `tests.test_vhdl_drivers`, `tests.test_config_schema`, `tests.test_rule_registry` | `REQ-VG-040-01`..`08` | Non-zero executed tests, zero failures. |
| Formal Proofs (`Z3` & `TLA+`) | `python3 vanguard.py sysml-verify . build` | All `20` `SMT` scripts + `TLA+` | Formal, traceability, granularity, proof-hygiene, `Z3`, and `TLA+` pass. |
| Commit Report | `python3 vanguard.py commit-report . --rev HEAD` | `REQ-VG-012-01`..`05` | Exit `0` with valid report. |

Known baseline note: record two pre-existing upstream `unit_core` failures (`test_cpp_performance` `clang-22` JSON-AST error and `ESC-2026-003.json` missing local artefact). Leave unrelated baseline files unchanged.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `rule-audit` rejects missing fixture or owner fields | Medium | Populate every required `registry.json` field matching `CC-001` baseline entries. |
| `ste100` rejects unexpanded acronyms in docs | Low | Wrap `VHDL`, `FPGA`, `RTL`, `GHDL`, `VSG`, `LUT`, `IEEE`, `DO-254`, `RMM`, `TOML`, `FIPS` in backticks. |

- **Rollback Strategy:** Revert Phase 005 commit cleanly without altering `draft/vhdl-prototype`.

## Exit Criteria Checklist

- [x] `20/20` `Z3` `SMT` proofs pass (`unsat` soundness, `sat` witness, `sat` mutants).
- [x] `verification/rules/registry.json` passes `python3 vanguard.py rule-audit .`.
- [x] `verification/TCB.md` and `verification/CORRESPONDENCE_AUDIT.md` match actual code and tools.
- [x] `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `rules/`, and `templates/AGENTS.md.in` pass `ste100 .`.
- [x] `dag`, `ste100`, `code-standards`, `rule-audit`, `VHDL` tests, and `commit-report --rev HEAD` exit `0`.
