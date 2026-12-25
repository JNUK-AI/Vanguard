# Phase 001: Model Graph and Read-Only Source Traceability Engine

[Back to Plan Index](../PLAN.md) | Previous: None | Next: [Phase 002](./phase-002.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `001` |
| Title | `Model Graph and Read-Only Source Traceability Engine` |
| Covered Regions | `R1` |
| Prerequisite Phases | `None` |
| Assigned Requirement Deltas | `REQ-VG-015`, `REQ-VG-015-01`, `REQ-VG-015-02`, `REQ-VG-015-03`, `REQ-VG-015-04` |
| Status | `PLANNED` |

## Objective

Add the parent `REQ-VG-015` requirement and implement the read-only `SysML` v2 model indexer and source traceability engine. Produce a deterministic, cached workspace snapshot with parsed nodes, dependency edges, source `@satisfies` mappings, and `TCB` classifications within `2000 ms`. Record graceful diagnostics for malformed `.sysml` files.

## Entry Criteria

- Baseline commit `0537c38` verified clean with `python3 vanguard.py sysml-verify . build`.
- Capture status confirmed `LOCKED` in `../PLAN.md`.
- No existing requirement ID collisions with `REQ-VG-015` through `REQ-VG-015-04`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-015` | `—` | `R1` | Vanguard shall provide an offline browser GUI workbench for inspecting, editing, and tracing SysML v2 project models. | `vanguard (parent)` | `unit`, `integration`, `system`, `coverage`, `security`, `usability`, `accessibility` |
| `REQ-VG-015-01` | `REQ-VG-015` | `R1` | The workbench model engine shall parse SysML v2 packages, definitions, usages, connections, and source spans across configured model roots. | `vanguard/workbench_model.py (new)` | `unit`, `fuzz`, `coverage` |
| `REQ-VG-015-02` | `REQ-VG-015` | `R1` | The workbench model engine shall extract requirement hierarchies, normative references, architecture dependency attributes, and verification traces into a deterministic graph. | `vanguard/workbench_model.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-015-03` | `REQ-VG-015` | `R1` | The workbench traceability engine shall scan project source files read-only to map satisfies annotations, symbol locations, orphans, and dangling references. | `vanguard/workbench_trace.py (new)` | `unit`, `integration`, `security`, `coverage` |
| `REQ-VG-015-04` | `REQ-VG-015` | `R1` | The workbench traceability engine shall build and cache a workspace snapshot with verification status, granularity metrics, and diagnostics within 2000 ms. | `vanguard/workbench_trace.py (new)` | `unit`, `performance`, `resilience`, `coverage` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_architecture.sysml`: Add `part def WorkbenchModelEngine` with `port reportOut : VerificationReportPort`, wire `part workbenchModelEngine : WorkbenchModelEngine` into `VanguardSuite`, and add `ModuleDagSpec` attributes `workbench_modelDeps = "config, dag_check, sysml, traceability_granularity"` and `workbench_traceDeps = "config, sysml, traceability, traceability_audit, traceability_granularity, workbench_model"`.
- `models/sysml/vanguard_requirements.sysml`: Add `requirement def <'REQ-VG-015'>` parent and leaf definitions `REQ-VG-015-01`..`04` with direct `doc /* ... */` text matching the table above and complete `@NormativeRef` metadata.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-015` (parent) and `REQ-VG-015-01`..`04`, binding each leaf to its single Python file, test categories, and test targets.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) and `MISRA C++:2023` rules. Keep leaf fan-out within `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-001-01` | `ADD REQ-VG-015-01` | `vanguard/workbench_model.py (new)` | `SourceSpan`, `ModelNode`, `ModelEdge`, `SysmlFileIndex`, `_line_col_from_offset`, `_parse_declarations`, `_parse_connections`, `index_sysml_file`, `index_sysml_roots` (`9` symbols) | Add `@satisfies REQ-VG-015-01` to every top-level class and function docstring. |
| `WP-001-02` | `ADD REQ-VG-015-02` | `vanguard/workbench_model.py (new)` | `RequirementEntry`, `TraceEntry`, `ModelGraph`, `_extract_requirements`, `_extract_traces`, `_extract_dag_edges`, `_build_hierarchy_edges`, `build_model_graph` (`8` symbols) | Add `@satisfies REQ-VG-015-02` to every top-level class and function docstring. |
| `WP-001-03` | `ADD REQ-VG-015-03` | `vanguard/workbench_trace.py (new)` | `SourceBinding`, `SourceTraceIndex`, `_load_tcb_paths`, `_scan_python_source`, `_scan_cpp_source`, `_scan_doxygen_bindings`, `_classify_orphans_and_dangling`, `scan_source_traceability` (`8` symbols) | Add `@satisfies REQ-VG-015-03` to every top-level class and function docstring. |
| `WP-001-04` | `ADD REQ-VG-015-04` | `vanguard/workbench_trace.py (new)` | `SnapshotCache`, `WorkspaceSnapshot`, `_compute_revision_fingerprint`, `_compute_granularity_metrics`, `_collect_diagnostics`, `build_workspace_snapshot`, `get_cached_snapshot` (`7` symbols) | Add `@satisfies REQ-VG-015-04` to every top-level class and function docstring. |

Design notes:

- Mask `SysML` v2 comments while preserving quoted strings before matching keywords, braces, or annotations.
- Degrade gracefully on malformed `.sysml` files: record structured syntax diagnostics, keep raw file text, and return partial parsed nodes rather than aborting workspace loading.
- Scan source files strictly read-only (`open(..., "r")`). Cover Python `AST` docstrings, inline comments, C/C++ comment `@satisfies` tags (`.h`, `.hpp`, `.cpp`, `.cc`), and optional Doxygen `XML` outputs.
- Classify files listed in `verification/TCB.md` as `TCB` rather than `orphan`.
- Cache parsed file indexes by `(path, mtime_ns, size_bytes, sha256)` so warm refreshes return within `250 ms` and cold builds on larger repositories finish within `2000 ms`.

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_workbench_model.py` | `REQ-VG-015-01`..`04` | Non-zero executed tests covering parsing, spans, graph determinism, Python and C/C++ scanning, `TCB` tagging, and caching. |
| `integration` | `tests/test_workbench_model.py` (self-host fixture against Vanguard repo) | `REQ-VG-015-02`, `REQ-VG-015-03` | Exact match against existing `audit_requirements_and_traceability` counts. |
| `coverage` | `python3 -m unittest` via `coverage_python` | `REQ-VG-015-01`..`04` | `>= 80%` line/function, `>= 65%` branch, `>= 45%` file line floor. |
| `fuzz` | Parser fuzz target in `tests/test_workbench_model.py` (wired into `tests/fuzz_harnesses.py` in Phase `005`) | `REQ-VG-015-01` | Zero unhandled exceptions on malformed braces, comments, and quoted literals. |
| `performance` | Synthetic large-repo benchmark (`500`+ requirements, `200`+ source files) | `REQ-VG-015-04` | Cold snapshot `<= 2000 ms`; warm cached snapshot `<= 250 ms`. |
| `security` | Read-only file assertion test | `REQ-VG-015-03` | Source file timestamps and hashes stay unchanged across full scans. |
| `resilience` | Malformed `.sysml` fixture test | `REQ-VG-015-04` | Returns partial nodes, raw text, and structured diagnostics without raising. |
| `regression` | `python3 -m unittest discover -s tests -v` | Baseline `REQ-VG-001`..`014` | Zero regressions in existing suites. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, new modules, tests | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New modules and tests | Zero Clean Code violations. |
| Formal Proof (`Z3` / `TLA+` / `ESBMC`) | Deferred to Phase `002` (`verification/smt/workbench_safety_soundness.py`) | N/A in Phase `001` | Read-only indexer has no write or `HTTP` security boundary; proof targets Phase `002` and `003` safety invariants. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Zero orphan symbols and green verification report. |

Phase `001` waivers (closed in Phases `003`..`005`): `smoke`, `system`, `usability`, and `accessibility` apply once the `HTTP` server, frontend assets, and `CLI` subcommand exist.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Comment-masking mismatch drops source spans | High | Reuse `vanguard.sysml.mask_sysml_comments` and `extract_block`; preserve byte offsets 1:1. |
| Cold snapshot exceeds `2000 ms` on large C++ repos | Medium | Skip excluded directories (`build`, `.cache`, `__pycache__`, `.git`), cache by `mtime_ns` and size, and avoid redundant disk reads. |
| Module `DAG` cycle between `workbench_*` and `traceability` | High | Import strictly downward into `config`, `sysml`, `dag_check`, `traceability`, `traceability_audit`, and `traceability_granularity`. |

- **Rollback Strategy:** Revert Phase `001` model additions and remove `vanguard/workbench_model.py`, `vanguard/workbench_trace.py`, and `tests/test_workbench_model.py`. Zero existing runtime paths change in this phase.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated with `syster`.
- [ ] `vanguard/workbench_model.py` and `vanguard/workbench_trace.py` bind every top-level symbol to `REQ-VG-015-01`..`04` (`<= 10` symbols per leaf).
- [ ] All Phase `001` tests and existing regression suites pass with non-zero executed tests.
- [ ] Cold snapshot completes within `2000 ms` on the large-repo benchmark fixture.
- [ ] `ste100`, `code-standards`, `test-matrix`, and `sysml-verify` pass with exit code `0`.
