# Phase 004: `GHDL` Simulation, `FPGA` Benchmark, and `VHDL` Bootstrap

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: [Phase 005](./phase-005.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `004` |
| Title | `GHDL` Simulation, `FPGA` Benchmark, and `VHDL` Bootstrap |
| Covered Regions | `R4`, `R5` |
| Prerequisite Phases | `003` |
| Assigned Requirement Deltas | `ADD REQ-VG-040-06`, `ADD REQ-VG-040-07`, `MODIFY REQ-VG-014`, `ADD REQ-VG-040-08` |
| Status | `DONE` |

## Objective

Implement the `vhdl_ghdl` simulation driver (with isolated `cwd=work_dir` execution) and `fpga_benchmark` synthesis, timing closure, resource budget, and `SHA-256` driver. Register the `fpga` testing profile in `test_matrix.py`. Add `init-project --profile vhdl` scaffolding `.vsg.yaml` with `vhdl_run_ghdl_lint = true`, `vhdl_run_vsg = true`, and `vhdl_target_family = "spartan3e"`.

## Entry Criteria

- Phase 003 exit criteria verified (`vhdl_standards*` and `vhdl_external` pass).
- `REQ-VG-040-06`..`08` and modified `REQ-VG-014` exist in `models/sysml/vanguard_requirements.sysml`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-040-06` | `REQ-VG-040` | `R4` | The `GHDL` driver shall simulate `VHDL` testbenches in isolated work directories and reject assertion failures or zero-test runs. | `vanguard/vhdl_drivers.py` (new) | `unit`, `integration`, `resilience` |
| `REQ-VG-040-07` | `REQ-VG-040` | `R4` | The benchmark driver shall synthesise `VHDL` bitstreams and enforce static timing closure, resource budgets, and `SHA-256` provenance. | `vanguard/vhdl_drivers.py` (new) | `unit`, `integration`, `performance`, `resilience` |
| `REQ-VG-040-08` | `REQ-VG-040` | `R5` | The `VHDL` bootstrapper shall scaffold schema-valid `FPGA` repositories with `SysML` models, starter `RTL`, testbenches, constraints, and proofs. | `vanguard/project_init_vhdl.py` (new) | `unit`, `integration`, `resilience` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-014` | Vanguard shall bootstrap new C++23 and Python repositories with uniform development standards, test matrices, and verification gates. | Vanguard shall bootstrap C++23, Python, and `VHDL` repositories with uniform development standards, test matrices, and verification gates. | Preserves existing `cpp23` and `python` scaffolds verbatim. |

### Deprecated Requirements (`DEPRECATE`)

None in this phase.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: Updated in Phase 001 with `IEEE` Std 1076-2008, `IEEE` Std 1076.6-2004, `DS312` Table 1, and `UG331`. Also cites `FIPS` 180-4, `silinx-fpga` 0.6.2, `DO-254` Table A-1, `RMM` §5.2, and `VSG` 3.36.0.
- `models/sysml/vanguard_architecture.sysml`: Acyclic `vhdl_driversDeps`, `test_matrixDeps`, `project_init_vhdlDeps`, and `project_initDeps`.
- `verification/TCB.md`: External tools added in Phase 005.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-004-01` | `ADD REQ-VG-040-06` | `vanguard/vhdl_drivers.py` (new) | `4` `GHDL` symbols (`4 <= 10`) | Tag each symbol `@satisfies REQ-VG-040-06`. |
| `WP-004-02` | `ADD REQ-VG-040-07` | `vanguard/vhdl_drivers.py` (new) | `6` `FPGA` symbols (`6 <= 10`) | Tag each symbol `@satisfies REQ-VG-040-07`. |
| `WP-004-03` | `REQ-VG-011-01` dispatch | `vanguard/test_matrix.py` (modified) | `0` new functions; add `fpga` profile and drivers | Retain existing tags. |
| `WP-004-04` | `ADD REQ-VG-040-08` | `vanguard/project_init_vhdl.py` (new) | `render_vhdl_files` (`1 <= 10`; includes `.vsg.yaml`) | Tag `@satisfies REQ-VG-040-08`. |
| `WP-004-05` | `MODIFY REQ-VG-014` | `vanguard/project_init.py`, `project_init_templates.py`, `cli.py` (modified) | `0` new functions; keep `project_init_templates.py <= 800` lines | Retain existing tags. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | Driver parser and bootstrap schema tests | `REQ-VG-040-06`..`08` | Zero failures; rejects unmet setup/hold and missing bitstream. |
| `integration` | Live `ghdl` simulation in `work_dir` | `REQ-VG-040-06` | Zero stray executables in `source_root`; rejects zero-test runs. |
| `performance` | `fpga_benchmark` budget enforcement | `REQ-VG-040-07` | Enforces `ns`, `MHz`, `B`, `kB`, `s`, and `LUT` caps. |
| `regression` | `tests.test_integration_gates`, `tests.test_vanguard` | `REQ-VG-011-01`, `REQ-VG-014` | Zero regressions in `cpp23`, `python`, or matrix dispatch. |
| `code-standards` | `python3 vanguard.py code-standards .` | All Phase 004 files | Zero Clean Code findings; `project_init_templates.py <= 800` lines. |

Unexecuted categories receive closure in Phase 005.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `ghdl-llvm` writes binaries into `source_root` | High | Execute `ghdl -e` and `ghdl -r` with `cwd=work_dir`. |
| Unmet setup or hold timing ignored when no budget set | High | Fail closed on any `NOT met` line inside `parse_silinx_metrics`. |
| `project_init_templates.py` exceeds `CC-009` (`800` lines) | Medium | Keep `vhdl` template strings in `project_init_vhdl.py` and keep edits compact. |

- **Rollback Strategy:** Revert Phase 004 files and remove `vhdl` profile entries from `test_matrix.py`, `project_init.py`, and `cli.py`.

## Exit Criteria Checklist

- [x] `vhdl_drivers.py` splits symbols cleanly (`4 <= 10` and `6 <= 10`).
- [x] `init-project --profile vhdl` scaffolds `.vsg.yaml` with `vhdl_run_ghdl_lint = true` and `vhdl_run_vsg = true`.
- [x] `parse_silinx_metrics` fails closed on both setup and hold `NOT met` reports.
- [x] `dag`, `ste100`, `code-standards`, and Phase 004 unit/integration tests exit `0`.
