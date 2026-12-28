# Phase 003: `VHDL` Industry Coding Standards and External Linters

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `003` |
| Title | `VHDL` Industry Coding Standards and External Linters |
| Covered Regions | `R3` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | `MODIFY REQ-VG-013-03`, `ADD REQ-VG-040-03`, `ADD REQ-VG-040-04`, `ADD REQ-VG-040-05` |
| Status | `DONE` |

## Objective

Implement Clean Code and core `IEEE` Std 1076.6 rules (`VHDL-001`..`010`). Add safety, reuse, Spartan-3E, and built-in `VSG` rules (`VHDL-011`..`020`). Add external `GHDL` `-Wall -Werror` and `VSG` syntastic execution. Extend inline `-- clean-allow:` suppression parsing and wire `analyse_vhdl_inventory` into `code_standards.py`.

## Entry Criteria

- Phase 002 exit criteria verified (`vhdl_parser.py` passes all checks).
- `REQ-VG-040-03`..`05` and modified `REQ-VG-013-03` exist in `models/sysml/vanguard_requirements.sysml`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-040-03` | `REQ-VG-040` | `R3` | The `VHDL` checker shall enforce Clean Code metrics and core synthesisable `RTL` rules with inline suppressions. | `vanguard/vhdl_standards.py` (new) | `unit`, `integration`, `resilience` |
| `REQ-VG-040-04` | `REQ-VG-040` | `R3` | The `VHDL` checker shall enforce synthesis safety, reuse, Spartan-3E reset, clock discipline, and built-in style rules. | `vanguard/vhdl_standards_extra.py` (new) | `unit`, `integration`, `resilience` |
| `REQ-VG-040-05` | `REQ-VG-040` | `R3` | The external linter runner shall execute dependency-ordered `GHDL` warnings and `VSG` style checks fail closed. | `vanguard/vhdl_external.py` (new) | `unit`, `integration`, `resilience` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-013-03` | Vanguard shall orchestrate Clean Code and MISRA C++:2023 gates with fail-closed diagnostics and JSON reports. | Vanguard shall orchestrate Python, C++23, and `VHDL` coding standards gates with fail-closed diagnostics and JSON reports. | Opt-in via `vhdl_roots`; existing `Python` and `C++23` runs stay unchanged. |

### Deprecated Requirements (`DEPRECATE`)

None in this phase.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: Updated in Phase 001 with `IEEE` Std 1076-2008 Cl. 11.3, 13.2, 16; `IEEE` Std 1076.6-2004 Cl. 6.1–6.4, 8; `RTCA` `DO-254` §§5.3, 6.2, Table A-1, Appendix B; `RMM` 3rd Ed. §§5.2–5.6; Xilinx `WP231`, `WP272`, `UG331`, `DS312`; `GHDL` 6.0.0; `VSG` 3.36.0.
- `models/sysml/vanguard_architecture.sysml`: Acyclic `vhdl_standardsDeps`, `vhdl_standards_extraDeps`, `vhdl_externalDeps`, and `code_standardsDeps`.
- `verification/TCB.md`: No change until Phase 005.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-003-01` | `REQ-VG-013-21` regex | `vanguard/code_standards_const.py` (modified) | `0` new functions; add `--` to `_CLEAN_ALLOW_RE` | Retain existing tags. |
| `WP-003-02` | `ADD REQ-VG-040-03` | `vanguard/vhdl_standards.py` (new) | `8` symbols including `analyse_vhdl_inventory` (`8 <= 10`) | Tag every symbol `@satisfies REQ-VG-040-03`. |
| `WP-003-03` | `ADD REQ-VG-040-04` | `vanguard/vhdl_standards_extra.py` (new) | `8` symbols (`VHDL-011`..`020`, `8 <= 10`) | Tag every symbol `@satisfies REQ-VG-040-04`. |
| `WP-003-04` | `ADD REQ-VG-040-05` | `vanguard/vhdl_external.py` (new) | `7` symbols (`7 <= 10`) | Tag every symbol `@satisfies REQ-VG-040-05`. |
| `WP-003-05` | `MODIFY REQ-VG-013-03` | `vanguard/code_standards.py` (modified) | `0` new functions; call `analyse_vhdl_inventory` | Retain existing tags. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | Paired rule checks (`VHDL-001`..`020`) | `REQ-VG-040-03`, `REQ-VG-040-04` | Every rule fires on bad input and stays silent on clean or suppressed input. |
| `integration` | `GHDL` `-Wall -Werror` and `VSG` syntastic | `REQ-VG-040-05` | Dependency ordering passes; missing tool emits `VHDL-TOOL-MISSING`. |
| `regression` | `tests.test_code_standards`, `tests.test_code_standards_misra` | `REQ-VG-013-03` | Zero regressions in `Python` and `C++23` checks. |
| `code-standards` | `python3 vanguard.py code-standards .` | All Phase 003 files | Zero Clean Code findings (`CC <= 12`, nesting `<= 4`). |
| `ste100` | `python3 vanguard.py ste100 .` | All Phase 003 files | Zero style or `SI` violations. |

Unexecuted categories receive closure in Phase 005.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `evaluate_code_standards` exceeds `50` lines or `CC 12` | High | Delegate all `VHDL` file and external checks to `analyse_vhdl_inventory`. |
| External linters break hosts without `vsg` | Medium | Default `vhdl_run_ghdl_lint`, `vhdl_run_vsg`, and `vhdl_require_external_tools` to `false`. |

- **Rollback Strategy:** Revert Phase 003 modules and remove `vhdl_standards` call from `code_standards.py`.

## Exit Criteria Checklist

- [x] Every new module holds `<= 10` symbols tagged to its owning `REQ-VG-040-03`/`04`/`05` leaf.
- [x] `VHDL-018` auto-enables when `vhdl_target_family = "spartan3e"`.
- [x] `code_standards.py` stays within `<= 50` lines and `CC <= 12`.
- [x] `dag`, `ste100`, `code-standards`, and `R3` tests exit `0`.
