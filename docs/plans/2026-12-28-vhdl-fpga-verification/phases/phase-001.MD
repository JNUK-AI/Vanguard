# Phase 001: Model-First `SysML`, `DAG` Repair, and Manifest Schema

[Back to Plan Index](../PLAN.md) | Next: [Phase 002](./phase-002.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `001` |
| Title | Model-First `SysML`, `DAG` Repair, and Manifest Schema |
| Covered Regions | `R1` |
| Prerequisite Phases | None |
| Assigned Requirement Deltas | `ADD REQ-VG-040`, `ADD REQ-VG-040-01` |
| Status | `DONE` |

## Objective

Establish all `SysML` v2 requirements, architecture components, and verification traces for `REQ-VG-040`. Repair the upstream `ModuleDagSpec` omission for `workbench_evidence` and `workbench_export` so `dag` passes cleanly. Extend the fail-closed `TOML` schema tables with opt-in `VHDL` and `FPGA` manifest keys.

## Entry Criteria

- `tools/vanguard` sits cleanly on baseline commit `c5b245d` (`feat/vhdl-fpga-support`).
- `syster`, `Z3`, and `TLC` tools match `verification/toolchain.lock`.
- `PLAN.md` capture status reads `LOCKED`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-040` | `standalone` | `R1` | Vanguard shall verify `VHDL` designs across traceability, coding standards, simulation, synthesis benchmarks, and project scaffolding. | All `R1`–`R5` modules | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-040-01` | `REQ-VG-040` | `R1` | The schema table module shall accept typed `VHDL` traceability, coding-standard, simulation, and `FPGA` benchmark manifest keys fail closed. | `vanguard/config_schema_tables.py` (modified) | `unit`, `integration`, `resilience` |

### Modified Requirements (`MODIFY`)

None in this phase.

### Deprecated Requirements (`DEPRECATE`)

None in this phase.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-040` and leaves `REQ-VG-040-01`..`08` with direct `doc /* ... */` blocks and exact `@NormativeRef` citations (`IEEE` Std 1076-2008, `IEEE` Std 1076.6-2004, `RTCA` `DO-254`, `RMM`, Xilinx `WP231`/`WP272`/`UG331`/`DS312`, `VSG` 3.36.0, `GHDL` 6.0.0, `TOML` v1.0.0, `OMG` `SysML` v2, `FIPS` 180-4). Update `REQ-VG-013-03` and `REQ-VG-014` wording and citations.
- `models/sysml/vanguard_architecture.sysml`: Add `VhdlVerificationEngine` wired into `VanguardSuite`. Repair `workbench_evidenceDeps`, `workbench_exportDeps`, and `workbench_apiDeps` under `REQ-VG-007`. Add `ModuleDagSpec` entries for all six new `VHDL` modules.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-040` and `REQ-VG-040-01`..`08`.
- `verification/TCB.md`: No change in Phase 001 (external tool entries land in Phase 005).

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-001-01` | `REQ-VG-007` (`DAG` repair) | `models/sysml/vanguard_architecture.sysml` (modified) | `ModuleDagSpec` attributes | None (`SysML` model). |
| `WP-001-02` | `ADD REQ-VG-040-01` | `vanguard/config_schema_tables.py` (modified) | `3` existing + `get_vhdl_schema_keys` (`4 <= 10`) | Tag `get_vhdl_schema_keys` with `@satisfies REQ-VG-040-01`. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | Zero `DAG` or unknown-module errors. |
| `unit` | `tests.test_config_schema` | `REQ-VG-006-11`, `REQ-VG-040-01` | Zero failures and schema validation meets budget. |
| `ste100` | `python3 vanguard.py ste100 .` | Models and docs | Zero style, British English, or `SI` violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | `config_schema_tables.py` | Zero Clean Code findings. |
| Formal Proof (`Z3`) | `verification/smt/manifest_schema_soundness.py` | `REQ-VG-040-01` | Soundness `unsat`, valid model `sat`, mutants `sat`. |

Unexecuted categories (`smoke`, `system`, `coverage`, `fuzz`, `performance`, `security`, `usability`, `accessibility`) receive full closure in Phase 005.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Manifest key typo breaks schema strictness | Medium | Validate every new key inside `SECTION_SCHEMAS` and `GATE_SCHEMA`, not `SANITISER_SECTION_SCHEMA`. |
| `DAG` attribute mismatch blocks Phase 002–004 | High | Declare exact planned acyclic edges up front and verify with `dag`. |

- **Rollback Strategy:** Revert Phase 001 commits on `feat/vhdl-fpga-support` to restore baseline `c5b245d`.

## Exit Criteria Checklist

- [x] `SysML` v2 model deltas updated first and validated with `syster`.
- [x] `python3 vanguard.py dag .` exits `0`.
- [x] `get_vhdl_schema_keys()` carries `@satisfies REQ-VG-040-01` (`4 <= 10` symbols).
- [x] `tests.test_config_schema`, `ste100`, and `code-standards` exit `0`.
