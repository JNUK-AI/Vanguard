# Fail-Closed Manifest Schema Validation and Full-Fidelity Project Bootstrap — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | Fail-Closed Manifest Schema Validation and Full-Fidelity Project Bootstrap |
| Slug | `manifest-schema-and-init-bootstrap` |
| Change Type | `enhancement` |
| Date | `2026-12-25` |
| Baseline Commit / Tag | `0537c38 (v1.2.0)` |
| Capture Status | `LOCKED` |
| Total Regions | `4` |
| Requirement Deltas | `ADD: 3, MODIFY: 5, DEPRECATE: 0` |
| Total Phases | `4` |

## Concept Brief

Vanguard currently loads arbitrary `TOML` dictionaries in `vanguard/config.py` and silently returns empty tables for malformed sections. This lets misspelt keys and invalid value types bypass active quality and verification gates. Meanwhile, `vanguard/project_init.py` omits `[traceability]`, `[granularity]`, `[testing]`, Python `[dag]`, and `TCB_FILE:` records. This change enforces fail-closed `vanguard.toml` schema validation and upgrades `init-project` so bootstrapped repositories pass Vanguard gates immediately.

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** `vanguard/config.py`, `vanguard/project_init.py`, `models/sysml/*.sysml`, `verification/smt/`, and `tests/`.
- **Downstream Consumers:** External Git-submodule repositories, `CMake` consumers using `cmake/VanguardGates.cmake`, and project-local hook modules.
- **Compatibility Policy:** Preserve every valid `vanguard.toml` key and reserve `[custom]` for downstream metadata. Retain the legacy `[sanitizers]` (`uk-compat`) alias while rejecting duplicate British and American tables. Preserve `cmake/VanguardGates.cmake` and `sysml/vanguard_normative.sysml` unchanged.
- **`TCB` Impact:** None. Do not add or remove entries in `verification/TCB.md`.

### Constraints (`SI` Units)

- Keep manifest schema validation overhead at `<= 50 ms` wall time and `<= 16 MB` peak `RSS`.
- Keep `init-project` bootstrap execution at `<= 250 ms` wall time and `<= 32 MB` peak `RSS`.
- Keep each new `Z3` `SMT` proof at `<= 2 s` wall time and `<= 128 MB` peak `RSS`.
- Use only Python 3.11+ standard library modules inside `vanguard/`.
- Keep every source file at `<= 800` lines (`CC-009`) and every leaf requirement at `<= 1` file and `<= 10` symbols.

### Explicit Non-Goals

- Do not rename existing valid `vanguard.toml` keys or sections.
- Do not add third-party schema validation dependencies.
- Do not add `init-project` language profiles beyond `cpp23` and `python`.
- Do not download solver binaries during `init-project`.
- Do not change `TLA+` pipeline specifications or `ESBMC` harnesses.

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R1` | Fail-Closed Manifest Schema Validation | `vanguard/config_schema.py` (new), `vanguard/config.py` (modified) | `REQ-VG-006-03`, `REQ-VG-006-04` | `REQ-VG-006-06`..`REQ-VG-006-07` | `4` |
| `R2` | Full-Fidelity `init-project` Bootstrap | `vanguard/project_init_templates.py` (new), `vanguard/project_init.py` (modified) | `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02` | `REQ-VG-014-03` | `4` |
| `R3` | Formal `Z3` `SMT` Soundness Proofs | `verification/smt/manifest_schema_soundness.py` (new), `verification/smt/project_init_soundness.py` (new) | Trace updates on `REQ-VG-006*`, `REQ-VG-014*` | None | `0` |
| `R4` | Full-Spectrum Test Matrix and Docs Closure | `tests/test_config_schema.py` (new), `tests/fuzz_harnesses.py`, `tests/test_code_standards.py`, `tests/test_system_workflow.py`, `vanguard.toml`, `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `rules/VERIFICATION_RULES.md` | None | None | `0` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Manifest Schema Model, Validator, and Proof"] --> P002["Phase 002: Project Bootstrap Model, Templates, and Proof"]
    P002 --> P003["Phase 003: Full-Spectrum Test Matrix, Fuzzing, and End-to-End Closure"]
    P003 --> P004["Phase 004: Documentation Sync, Self-Verification, and Commit Report"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Manifest Schema Model, Validator, and Proof | [Phase 001: Manifest Schema Model, Validator, and Proof](./phases/phase-001.MD) | `R1`, `R3` | `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07` | None |
| `002` | Project Bootstrap Model, Templates, and Proof | [Phase 002: Project Bootstrap Model, Templates, and Proof](./phases/phase-002.MD) | `R2`, `R3` | `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, `REQ-VG-014-03` | `001` |
| `003` | Full-Spectrum Test Matrix, Fuzzing, and End-to-End Closure | [Phase 003: Full-Spectrum Test Matrix, Fuzzing, and End-to-End Closure](./phases/phase-003.MD) | `R3`, `R4` | None (verifies Phase 001 and Phase 002 leaves) | `002` |
| `004` | Documentation Sync, Self-Verification, and Commit Report | [Phase 004: Documentation Sync, Self-Verification, and Commit Report](./phases/phase-004.MD) | `R4` | None (closes documentation and release gates) | `003` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `MODIFY` | `REQ-VG-006-03` | `REQ-VG-006` | `R1` | Vanguard shall validate loaded TOML manifests against the configuration schema and expose core verification sections. | `vanguard/config.py (modified)` | `unit`, `coverage`, `resilience`, `Z3` `SMT` | `001` |
| `MODIFY` | `REQ-VG-006-04` | `REQ-VG-006` | `R1` | Vanguard shall expose validated quality, style, testing, and hook sections from loaded manifests. | `vanguard/config.py (modified)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-006-06` | `REQ-VG-006` | `R1` | Vanguard shall reject unknown top-level manifest tables, non-table sections, and unrecognised section keys outside custom tables. | `vanguard/config_schema.py (new)` | `unit`, `fuzz`, `security`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-006-07` | `REQ-VG-006` | `R1` | Vanguard shall reject manifest values and nested sub-tables that violate declared scalar, list, or mapping types. | `vanguard/config_schema.py (new)` | `unit`, `coverage`, `fuzz`, `resilience`, `Z3` `SMT` | `001` |
| `MODIFY` | `REQ-VG-014` | None | `R2` | Vanguard shall bootstrap new C++23 and Python repositories with uniform development standards, test matrices, and verification gates. | `vanguard/project_init.py (modified)`, `vanguard/project_init_templates.py (new)` | `unit`, `integration`, `system`, `coverage`, `usability`, `Z3` `SMT` | `002` |
| `MODIFY` | `REQ-VG-014-01` | `REQ-VG-014` | `R2` | Vanguard shall assemble complete project file maps with schema-valid manifests, starter models, and TCB records. | `vanguard/project_init.py (modified)` | `unit`, `integration`, `coverage`, `Z3` `SMT` | `002` |
| `MODIFY` | `REQ-VG-014-02` | `REQ-VG-014` | `R2` | Vanguard shall scaffold repository directories, atomic starter models, and Git hooks without overwriting existing files unless forced. | `vanguard/project_init.py (modified)` | `unit`, `system`, `resilience`, `usability`, `Z3` `SMT` | `002` |
| `ADD` | `REQ-VG-014-03` | `REQ-VG-014` | `R2` | Vanguard shall render C++23 and Python starter manifests, models, sources, and test suites satisfying Vanguard gates. | `vanguard/project_init_templates.py (new)` | `unit`, `integration`, `system`, `coverage`, `Z3` `SMT` | `002` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing source files. Then run:

```bash
python3 vanguard.py ste100 .
python3 vanguard.py dag .
python3 vanguard.py code-standards .
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --init --staged --slug manifest-schema-and-init-bootstrap
```
