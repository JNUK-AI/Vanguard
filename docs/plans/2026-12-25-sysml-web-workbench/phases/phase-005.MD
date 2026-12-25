# Phase 005: CLI Integration, Packaging, Full Matrix Closure, and Commit Report

[Back to Plan Index](../PLAN.md) | Previous: [Phase 004](./phase-004.MD) | Next: None

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `005` |
| Title | `CLI Integration, Packaging, Full Matrix Closure, and Commit Report` |
| Covered Regions | `R5` |
| Prerequisite Phases | `004` |
| Assigned Requirement Deltas | `REQ-VG-006-08` |
| Status | `PLANNED` |

## Objective

Wire the opt-in `workbench` subcommand into `vanguard/cli.py` under `REQ-VG-006-08` and keep `REQ-VG-006-01` at `10` symbols. Package `vanguard/workbench_assets/*` in `pyproject.toml`, register tests and fuzz targets in `vanguard.toml`, update docs, close `11/11` testing disciplines, and prepare the commit report.

## Entry Criteria

- Phase `004` exit criteria verified green.
- All `REQ-VG-015-01`..`18` implementations and Phase `001`..`004` test suites pass.
- `vanguard/cli.py` keeps `REQ-VG-006-01` at exactly `10` symbols.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-08` | `REQ-VG-006` | `R5` | The CLI shall dispatch an opt-in workbench subcommand with host, port, browser, and read-only options while preserving existing subcommands. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `system`, `coverage`, `usability`, `accessibility` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_architecture.sysml`: Add `workbench_server` to `ModuleDagSpec.cliDeps` (keep strictly acyclic).
- `models/sysml/vanguard_requirements.sysml`: Add `requirement def <'REQ-VG-006-08'> WorkbenchCliDispatch :> FailClosedCliAndConfig` with direct `doc /* ... */` text matching the table above and `@NormativeRef`.
- `models/sysml/vanguard_verification.sysml`: Add `verification def VerifyWorkbenchCliDispatch` with `@VerificationTrace` linking `REQ-VG-006-08` to `vanguard/cli.py`, `tests/test_workbench_integration.py`, and test categories `unit, smoke, system, coverage, usability, accessibility`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) and `MISRA C++:2023` rules. Keep leaf fan-out within `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-005-01` | `ADD REQ-VG-006-08` | `vanguard/cli.py (modified)` | `_cmd_workbench`, `_register_workbench_subparser` (`2` symbols bound to `REQ-VG-006-08`; existing `10` symbols on `REQ-VG-006-01` stay untouched) | Bind both new helpers to `@satisfies REQ-VG-006-08`. Call `_register_workbench_subparser(sub)` from `_build_parser` without adding a new symbol to `REQ-VG-006-01`. |
| `WP-005-02` | Packaging | `pyproject.toml (modified)` | Package data rule `[tool.setuptools.package-data]` for `vanguard = ["workbench_assets/*"]` | N/A (TOML manifest). |
| `WP-005-03` | Testing matrix registration | `vanguard.toml (modified)`, `tests/fuzz_harnesses.py (modified)` | Register `test_workbench_model`, `test_workbench_editor`, `test_workbench_server`, `test_workbench_ui`, `test_workbench_integration`, add `workbench` to `usability_cli.subcommands`, and add parser/edit/API fuzz calls to `run_fuzz_suite` | Preserve existing gates and `min_tests` floors; add new test targets. |
| `WP-005-04` | Documentation and report | `AGENTS.md (modified)`, `ARCHITECTURE.md (modified)`, `README.md (modified)`, `docs/reports/commits/2026-12-25-sysml-web-workbench.md (new)` | Update requirement ownership table, architecture diagram, user workbench guide, and scaffold commit report | Maintain `ASD-STE100`, British English, metric `SI` units, Mermaid diagrams, `SVG` charts, and LaTeX maths. |

Exact `CLI` contract:

```text
python3 vanguard.py workbench <source-root> [--config PATH] [--build-dir PATH] [--host 127.0.0.1] [--port 8765] [--no-browser] [--read-only]
```

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `unit_core` including all `tests.test_workbench_*` modules | `REQ-VG-006-08`, `REQ-VG-015-01`..`18` | Non-zero executed tests, zero failures. |
| `smoke` | `smoke_cli` (`python3 vanguard.py --help` and `workbench --help`) | `REQ-VG-006-08` | Lists `workbench` subcommand and options cleanly. |
| `integration` | `tests/test_workbench_integration.py` + `integration_pipeline` | `REQ-VG-006-08`, `REQ-VG-015` | Full end-to-end model inspect, edit preview, strict save, draft save, undo, and external-change detection over loopback `HTTP`. |
| `system` | `system_e2e` including `workbench --port 0 --no-browser` subprocess test | `REQ-VG-006-08`, `REQ-VG-015-11` | Clean launch, live `/api/snapshot`, and clean interrupt exit. |
| `coverage` | `coverage_python` | All `vanguard/workbench_*.py` and `vanguard/cli.py` | Meets `80%` line/function, `65%` branch, and `45%` file line floors. |
| `fuzz` | `fuzz_parsers` (`tests/fuzz_harnesses.py`) | `REQ-VG-015-01`, `REQ-VG-015-05`, `REQ-VG-015-12` | `>= 400` iterations, zero crashes or unhandled exceptions. |
| `performance` | `performance_budget` + snapshot (`<= 2000 ms`) and validation (`<= 1500 ms`) assertions | `REQ-VG-015-04`, `REQ-VG-015-08`, `REQ-VG-015-16` | Meets all `SI` latency and `200 MB` `RSS` ceilings. |
| `security` | `security_static` + workbench traversal, `SHA256`, `CSRF`, `Host`, `CSP`, `4 MB`, and read-only `403` tests | `REQ-VG-015-03`, `REQ-VG-015-06`, `REQ-VG-015-12`, `REQ-VG-015-13` | Zero static findings and zero bypasses. |
| `resilience` | `resilience_faults` + rollback, conflict `409`, malformed `.sysml`, and shutdown tests | `REQ-VG-015-04`, `REQ-VG-015-06`, `REQ-VG-015-10`, `REQ-VG-015-11` | Clean recovery and zero partial writes. |
| `usability` | `usability_cli` (including `workbench`) + `tests/test_workbench_ui.py` | `REQ-VG-006-08`, `REQ-VG-015-13`..`18` | Clear help text, four views, keyboard shortcuts, and theme toggle. |
| `accessibility` | `accessibility_cli` + `tests/test_workbench_ui.py` | `REQ-VG-006-08`, `REQ-VG-015-13`..`17` | Accessible `CLI` output, semantic landmarks, `ARIA`, and `WCAG` `AA` contrast. |
| Formal Proof (`Z3` `SMT`) | `verification/smt/workbench_safety_soundness.py` | `REQ-VG-015-06`, `REQ-VG-015-12` | Soundness `unsat`, valid model `sat`, relaxed-guard mutant `sat`. |
| `ste100` | `python3 vanguard.py ste100 .` | Docs, models, code | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | All new and modified files | Zero Clean Code or `MISRA C++:2023` violations. |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | All 11 disciplines | `11/11` PASS with zero waivers. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Zero orphan code, green `SMT` proof closure, green report. |
| Commit Report | `python3 vanguard.py commit-report . --init --staged --slug sysml-web-workbench` | Commit `HEAD` | Executive Summary, Mermaid diagrams, `SVG` charts, and LaTeX maths pass `commit-report`. |

Zero testing-discipline waivers remain at the end of Phase `005`.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Adding symbols in `vanguard/cli.py` breaches `REQ-VG-006-01` cap | High | Attach `_cmd_workbench` and `_register_workbench_subparser` exclusively to `REQ-VG-006-08`. |
| Editable/wheel installs omit `vanguard/workbench_assets/` | Medium | Declare `[tool.setuptools.package-data]` explicitly and verify asset loading in `tests/test_workbench_integration.py`. |
| Existing `usability_cli` or `ste100` checks flag new docs or flags | Low | Run `ste100` and `test-matrix` immediately after doc and `vanguard.toml` updates. |

- **Rollback Strategy:** Revert Phase `005` edits to `vanguard/cli.py`, `vanguard.toml`, `pyproject.toml`, `tests/fuzz_harnesses.py`, `models/sysml/*.sysml`, and docs, leaving Phases `001`..`004` dormant without breaking any existing `CLI` subcommand.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated with `syster`.
- [ ] `vanguard/cli.py` preserves `REQ-VG-006-01` at `10` symbols and binds new workbench dispatch symbols to `REQ-VG-006-08`.
- [ ] `pyproject.toml` packages `vanguard/workbench_assets/*` cleanly.
- [ ] All `11/11` testing matrix disciplines pass with zero waivers.
- [ ] `ste100`, `code-standards`, `test-matrix`, `sysml-verify`, and `commit-report` pass with exit code `0`.
- [ ] `verification/TCB.md`, `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, and `vanguard/config.py` remain unchanged.
