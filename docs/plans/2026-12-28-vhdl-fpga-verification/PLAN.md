# First-Class `VHDL` and `FPGA` Verification Support — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | First-Class `VHDL` and `FPGA` Verification Support |
| Slug | `vhdl-fpga-verification` |
| Change Type | `feature` |
| Date | `2026-12-28` |
| Baseline Commit / Tag | `c5b245d` |
| Capture Status | `LOCKED` |
| Total Regions | `6` |
| Requirement Deltas | `ADD: 9, MODIFY: 2, DEPRECATE: 0` |
| Total Phases | `5` |

## Concept Brief

Vanguard currently supports `Python` and `C++23` projects but lacks `VHDL` traceability, `RTL` coding standards, `GHDL` simulation, and `FPGA` benchmarking. This feature adds opt-in, fail-closed `VHDL` and `FPGA` verification across traceability, standards, simulation, benchmarking, project scaffolding, rule registry, and documentation. It also repairs the pre-existing upstream `ModuleDagSpec` omission for `workbench_evidence` and `workbench_export`.

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** `config_schema_tables.py`, `traceability_audit.py`, `code_standards_const.py`, `code_standards.py`, `test_matrix.py`, `project_init.py`, `project_init_templates.py`, and `cli.py`.
- **Downstream Consumers:** Existing `Python` and `C++23` Git-submodule consumers, `sysml/vanguard_normative.sysml`, and `cmake/VanguardGates.cmake`.
- **Compatibility Policy:** Strictly opt-in through new manifest keys (`vhdl_symbol_roots`, `vhdl_roots`, `vhdl_ghdl`, `fpga_benchmark`, `profile = "fpga"`, `--profile vhdl`). Zero breaking changes to existing manifests.
- **`TCB` Impact:** Add `GHDL` `6.0.0`, `silinx-fpga` `0.6.2`, and `VSG` `3.36.0` under External Trusted Components in `verification/TCB.md`.

### Constraints (`SI` Units)

- Bound subprocess timeouts in `s` (`external_timeout_s`, `default_timeout_s`) and peak `RSS` budgets in `kB`.
- Express routed clock period and slack in `ns`, frequency in `MHz`, and bitstream sizes in `B`.
- Keep each leaf requirement to `<= 1` implementation file and `<= 10` symbols.
- Fail closed on missing required tools, zero-test runs, empty bitstreams, unmet setup or hold timing, and out-of-budget resources.

### Explicit Non-Goals

- Proprietary Xilinx `ISE` 14.7, Vivado, or Quartus tool flows.
- Physical `USB` `JTAG` board flashing inside headless `CI` runs.
- Machine-checked proofs of external `GHDL`, `silinx-fpga`, or `VSG` binaries.
- Changes to unrelated baseline tests (`tests/test_cpp_performance.py`, `verification/escapes/ESC-2026-003.json`).

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R1` | `SysML` `DAG` Repair and Manifest Schema | `models/sysml/vanguard_architecture.sysml`, `vanguard/config_schema_tables.py` | None (`REQ-VG-007` repaired) | `REQ-VG-040`, `REQ-VG-040-01` | `2` |
| `R2` | `VHDL` Parser and Symbol Traceability | `vanguard/vhdl_parser.py`, `vanguard/traceability_audit.py` | None (`REQ-VG-003-02` preserved) | `REQ-VG-040-02` | `1` |
| `R3` | `VHDL` Industry Standards and External Linters | `vanguard/vhdl_standards.py`, `vanguard/vhdl_standards_extra.py`, `vanguard/vhdl_external.py`, `vanguard/code_standards_const.py`, `vanguard/code_standards.py` | `MODIFY REQ-VG-013-03` | `REQ-VG-040-03`..`05` | `4` |
| `R4` | `GHDL` Simulation and `FPGA` Benchmark Drivers | `vanguard/vhdl_drivers.py`, `vanguard/test_matrix.py` | None (`REQ-VG-011-01` preserved) | `REQ-VG-040-06`..`07` | `2` |
| `R5` | `VHDL` Project Bootstrap | `vanguard/project_init_vhdl.py`, `vanguard/project_init.py`, `vanguard/project_init_templates.py`, `vanguard/cli.py`, `templates/AGENTS.md.in` | `MODIFY REQ-VG-014` | `REQ-VG-040-08` | `2` |
| `R6` | Proofs, Rule Registry, Tests, `TCB`, and Docs | `verification/smt/`, `verification/rules/registry.json`, `verification/TCB.md`, `verification/CORRESPONDENCE_AUDIT.md`, `tests/`, `README.md`, `ARCHITECTURE.md`, `AGENTS.md`, `rules/` | None (`REQ-VG-018-04`..`06` satisfied) | Closure for `R1`–`R5` | `0` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Model-First SysML, DAG & Schema"] --> P002["Phase 002: VHDL Parser & Traceability"]
    P002 --> P003["Phase 003: VHDL Standards & External Linters"]
    P003 --> P004["Phase 004: GHDL, FPGA Benchmark & Bootstrap"]
    P004 --> P005["Phase 005: Proofs, Registry, Tests & Docs"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Model-First `SysML`, `DAG` Repair, and Manifest Schema | [Phase 001](./phases/phase-001.MD) | `R1` | `ADD REQ-VG-040`, `ADD REQ-VG-040-01` | None |
| `002` | `VHDL` Parser and Symbol Traceability | [Phase 002](./phases/phase-002.MD) | `R2` | `ADD REQ-VG-040-02` | `001` |
| `003` | `VHDL` Industry Coding Standards and External Linters | [Phase 003](./phases/phase-003.MD) | `R3` | `MODIFY REQ-VG-013-03`, `ADD REQ-VG-040-03`..`05` | `002` |
| `004` | `GHDL` Simulation, `FPGA` Benchmark, and `VHDL` Bootstrap | [Phase 004](./phases/phase-004.MD) | `R4`, `R5` | `ADD REQ-VG-040-06`..`08`, `MODIFY REQ-VG-014` | `003` |
| `005` | Proofs, Rule Registry, Tests, `TCB`, and Documentation | [Phase 005](./phases/phase-005.MD) | `R6` | Closure for `R1`–`R5` | `004` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Specification Citation | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ADD` | `REQ-VG-040` | `standalone` | `R1` | Vanguard shall verify `VHDL` designs across traceability, coding standards, simulation, synthesis benchmarks, and project scaffolding. | All `R1`–`R5` modules | `IEEE` Std 1076-2008 Cl. 3, 11, 16; `IEEE` Std 1076.6-2004 Cl. 6, 8; `RTCA` `DO-254` §§5, 6, Table A-1 | `001` |
| `ADD` | `REQ-VG-040-01` | `REQ-VG-040` | `R1` | The schema table module shall accept typed `VHDL` traceability, coding-standard, simulation, and `FPGA` benchmark manifest keys fail closed. | `vanguard/config_schema_tables.py` (modified) | `TOML` v1.0.0; `OMG` `SysML` v2 (`ptc/2025`); `RTCA` `DO-254` §6.1, Table A-1 | `001` |
| `ADD` | `REQ-VG-040-02` | `REQ-VG-040` | `R2` | The parser shall extract `VHDL` declarations and audit satisfies citations against requirement components fail closed. | `vanguard/vhdl_parser.py` (new) | `IEEE` Std 1076-2008 Cl. 3.2, 3.3, 4.2, 4.7–4.8, 11.3, 15.7–15.9; `DO-254` §§5.3, 6.2, Table A-1, Appendix B; `VSG` 3.36.0 (`entity_003`, `architecture_002`) | `002` |
| `MODIFY` | `REQ-VG-013-03` | `REQ-VG-013` | `R3` | Vanguard shall orchestrate Python, C++23, and `VHDL` coding standards gates with fail-closed diagnostics and JSON reports. | `vanguard/code_standards.py` (modified) | `MISRA` C++:2023; `IEEE` Std 1076.6-2004 Cl. 6, 8; `DO-254` §6.2, Table A-1 | `003` |
| `ADD` | `REQ-VG-040-03` | `REQ-VG-040` | `R3` | The `VHDL` checker shall enforce Clean Code metrics and core synthesisable `RTL` rules with inline suppressions. | `vanguard/vhdl_standards.py` (new) | `IEEE` Std 1076-2008 Cl. 16 (`numeric_std`); `IEEE` Std 1076.6-2004 Cl. 6.1, 6.4, 8; `RMM` 3rd Ed. §§5.2–5.5; `DO-254` §5.3, Appendix B | `003` |
| `ADD` | `REQ-VG-040-04` | `REQ-VG-040` | `R3` | The `VHDL` checker shall enforce synthesis safety, reuse, Spartan-3E reset, clock discipline, and built-in style rules. | `vanguard/vhdl_standards_extra.py` (new) | `IEEE` Std 1076-2008 Cl. 11.3; `IEEE` Std 1076.6-2004 Cl. 6.1–6.4, 8; `DO-254` §5.3, Appendix B; `RMM` §§5.2–5.6; Xilinx `WP231`, `WP272`, `UG331`, `DS312`; `VSG` 3.36.0 | `003` |
| `ADD` | `REQ-VG-040-05` | `REQ-VG-040` | `R3` | The external linter runner shall execute dependency-ordered `GHDL` warnings and `VSG` style checks fail closed. | `vanguard/vhdl_external.py` (new) | `IEEE` Std 1076-2008 Cl. 13.2; `GHDL` 6.0.0 (`-Wall -Werror`); `VSG` 3.36.0 (`syntastic`); `DO-254` §6.2, Table A-1 | `003` |
| `ADD` | `REQ-VG-040-06` | `REQ-VG-040` | `R4` | The `GHDL` driver shall simulate `VHDL` testbenches in isolated work directories and reject assertion failures or zero-test runs. | `vanguard/vhdl_drivers.py` (new) | `IEEE` Std 1076-2008 Cl. 10.3, 10.4, 13.2, 14; `DO-254` §6.2, Table A-1; `GHDL` 6.0.0 | `004` |
| `ADD` | `REQ-VG-040-07` | `REQ-VG-040` | `R4` | The benchmark driver shall synthesise `VHDL` bitstreams and enforce static timing closure, resource budgets, and `SHA-256` provenance. | `vanguard/vhdl_drivers.py` (new) | `IEEE` Std 1076.6-2004 Cl. 6; Xilinx `DS312` Module 1 Table 1 & `UG331`; `DO-254` §§5.4, 6.2, Table A-1; `FIPS` 180-4; `silinx-fpga` 0.6.2 | `004` |
| `MODIFY` | `REQ-VG-014` | `standalone` | `R5` | Vanguard shall bootstrap C++23, Python, and `VHDL` repositories with uniform development standards, test matrices, and verification gates. | `vanguard/project_init.py` (modified) | `DO-254` §4.1; `IEEE` Std 1076-2008 Cl. 3.2–3.3; `ISO/IEC` 14882:2024; Python 3.11+ | `004` |
| `ADD` | `REQ-VG-040-08` | `REQ-VG-040` | `R5` | The `VHDL` bootstrapper shall scaffold schema-valid `FPGA` repositories with `SysML` models, starter `RTL`, testbenches, constraints, and proofs. | `vanguard/project_init_vhdl.py` (new) | `IEEE` Std 1076-2008 Cl. 3.2, 3.3, 16; `IEEE` Std 1076.6-2004 Cl. 6.1; `RMM` §5.2; Xilinx `UG331`, `DS312`; `VSG` 3.36.0; `DO-254` §§5.1–5.3, Table A-1 | `004` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing source files. Then run:

```bash
python3 vanguard.py dag .
python3 vanguard.py ste100 .
python3 vanguard.py code-standards .
python3 vanguard.py rule-audit .
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --init --staged --slug vhdl-fpga-verification
```
