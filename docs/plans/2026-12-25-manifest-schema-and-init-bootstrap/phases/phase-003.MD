# Phase 003: Full-Spectrum Test Matrix, Fuzzing, and End-to-End Closure

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `003` |
| Title | Full-Spectrum Test Matrix, Fuzzing, and End-to-End Closure |
| Covered Regions | `R3`, `R4` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | None (verifies Phase 001 and Phase 002 leaves) |
| Status | `COMPLETED` |

## Objective

Add comprehensive unit, negative fault-injection, fuzz, integration, and end-to-end tests covering manifest schema validation and bootstrapped `cpp23` and `python` workspaces. Wire the new suite into `vanguard.toml` so all `11` testing disciplines pass with zero waivers.

## Entry Criteria

- Phase 001 and Phase 002 exit criteria pass.
- Both `verification/smt/manifest_schema_soundness.py` and `verification/smt/project_init_soundness.py` pass locally.

## Regions and Requirement Deltas

This phase introduces zero new requirement deltas. It verifies `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07`, `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, and `REQ-VG-014-03` from Phases 001 and 002.

### Added Requirements (`ADD`)

None.

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

No `SysML` v2 or `TCB` edits occur in Phase 003. Confirm existing `@VerificationTrace` targets match the updated `vanguard.toml` gates.

- `verification/TCB.md`: No change.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines per function, `<= 5` parameters, `<= 4` nesting levels, and `<= 12` cyclomatic complexity). Keep all test modules at `<= 800` lines (`CC-009`).

| Work Package | Action / Bound IDs | Target File (`new`/`modified`) | Planned Content | Verification Role |
| :--- | :--- | :--- | :--- | :--- |
| `WP-003-01` | Verifies `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07` | `tests/test_config_schema.py (new)`, `vanguard.toml (modified)` | Test valid Vanguard sections, `[custom]` extension tables, `int`-to-`float` widening, `[sanitizers]` (`uk-compat`) alias, duplicate British/American rejection, unknown top-level tables (`[code-standards]`), non-table sections, misspelt keys, `bool`-for-`int`/`float`, wrong list element types, and malformed nested tables. Register `tests.test_config_schema` in `unit_core` and `coverage_python`. | `unit`, `coverage`, `resilience`, `security` |
| `WP-003-02` | Verifies `REQ-VG-006-06`, `REQ-VG-006-07` | `tests/fuzz_harnesses.py (modified)` | Extend `run_fuzz_suite()` with deterministic schema-mutation fuzzing of `validate_manifest_schema()`. Assert that unexpected shapes raise only clean `RuntimeError` diagnostics without unhandled `TypeError` or `AttributeError` crashes. | `fuzz`, `resilience` |
| `WP-003-03` | Verifies `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, `REQ-VG-014-03` | `tests/test_code_standards.py (modified)`, `tests/test_system_workflow.py (modified)` | Bootstrap temporary `python` and `cpp23` repositories with `init-project`. Run `ste100`, `code-standards`, `dag`, `format` (`cpp23`), `test-matrix`, and `sysml-verify` end-to-end without manual edits. Audit existing `TOML` fixtures across `tests/*.py`. | `smoke`, `integration`, `system`, `coverage`, `usability`, `accessibility` |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `unit_core` including `tests.test_config_schema` | `REQ-VG-006*`, `REQ-VG-014*` | Non-zero passing tests, zero failures, zero skips. |
| `smoke` | `smoke_cli` (`vanguard.py --help`) | `REQ-VG-006-01`, `REQ-VG-006-02` | Exit code `0` with expected subcommands. |
| `integration` | `integration_pipeline` | `REQ-VG-006-04`, `REQ-VG-014-01`, `REQ-VG-014-03` | Bootstrapped manifests and gates integrate cleanly. |
| `system` | `system_e2e` (`tests.test_system_workflow`) | `REQ-VG-014`, `REQ-VG-014-02`, `REQ-VG-014-03` | Full `init-project` workflows pass end-to-end. |
| `coverage` | `coverage_python` | All `vanguard/` modules | Aggregate `>= 80%` line, `>= 80%` function, `>= 65%` branch; per-file `>= 45%` line. |
| `fuzz` | `fuzz_parsers` (`>= 400` iterations) | `REQ-VG-006-06`, `REQ-VG-006-07` | Zero unhandled exceptions on mutated manifests. |
| `performance` | `performance_budget` | `REQ-VG-006-03`, `REQ-VG-008-03` | Wall time and `RSS` remain within configured limits. |
| `security` | `security_static` | `REQ-VG-006-06`, `REQ-VG-010-01` | Zero disallowed dynamic execution outside `vanguard/hooks.py`. |
| `resilience` | `resilience_faults` | `REQ-VG-006*`, `REQ-VG-014-02` | Clean fail-closed diagnostics on corrupt manifests and collisions. |
| `usability` | `usability_cli` | `REQ-VG-006-01`, `REQ-VG-014-02` | Clear `CLI` help and actionable schema error paths. |
| `accessibility` | `accessibility_cli` | `REQ-VG-006-01`, `REQ-VG-006-02` | Plain-text deterministic diagnostics without colour-only signalling. |

All `11` testing disciplines execute in Phase 003 with zero waivers required.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Adding `tests.test_config_schema` pushes `coverage_python` near its `120 s` timeout | Low | Keep schema unit tests pure in-memory without unnecessary subprocess spawns. |
| Host `toolchain.lock` hashes differ from cached local tool binaries | Medium | Reuse local `.cache/verify-tools` binaries during test execution without overwriting upstream `verification/toolchain.lock`. |

- **Rollback Strategy:** Revert `tests/test_config_schema.py`, the `tests/fuzz_harnesses.py` schema fuzzer, the `tests/test_code_standards.py` and `tests/test_system_workflow.py` additions, and the `vanguard.toml` target registration.

## Exit Criteria Checklist

- [x] `tests/test_config_schema.py` passes and covers every manifest table and negative type edge case.
- [x] `tests/fuzz_harnesses.py` fuzzes `validate_manifest_schema()` with zero unhandled crashes.
- [x] End-to-end bootstrapped `python` and `cpp23` repositories pass `ste100`, `code-standards`, `dag`, `format` (`cpp23`), `test-matrix`, and `sysml-verify`.
- [x] `python3 vanguard.py test-matrix . build` passes all `11/11` categories with `0` waivers.
- [x] `python3 vanguard.py ste100 .` and `python3 vanguard.py code-standards .` pass with `0` findings.
