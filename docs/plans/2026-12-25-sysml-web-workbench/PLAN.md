# Interactive SysML v2 Model, Requirements, and Traceability Web Workbench — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | `Interactive SysML v2 Model, Requirements, and Traceability Web Workbench` |
| Slug | `sysml-web-workbench` |
| Change Type | `feature` |
| Date | `2026-12-25` |
| Baseline Commit / Tag | `0537c38` |
| Capture Status | `LOCKED` |
| Total Regions | `5` |
| Requirement Deltas | `ADD: 20, MODIFY: 0, DEPRECATE: 0` |
| Total Phases | `5` |

## Concept Brief

Vanguard enforces strict `SysML` v2 modelling, atomic requirement granularity, and zero-orphan traceability across consuming repositories. Inspecting architecture structures, requirement hierarchies, and verification gaps across raw `.sysml` files takes excessive engineering effort. This feature adds an opt-in, offline browser `GUI` workbench that renders interactive diagrams, traceability matrices, and read-only source `@satisfies` mappings. Engineers edit `.sysml` files through structured forms or raw text with live validation, diff previews, atomic writes, and rollback guards.

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** `vanguard/cli.py` adds one opt-in subcommand (`workbench`). `models/sysml/vanguard_architecture.sysml`, `models/sysml/vanguard_requirements.sysml`, and `models/sysml/vanguard_verification.sysml` gain new definitions, requirements, and traces. `vanguard.toml`, `pyproject.toml`, and `tests/fuzz_harnesses.py` register packaging and verification targets. `vanguard/config.py` stays unchanged and supplies optional `[workbench]` settings through `VanguardConfig.section("workbench")`.
- **Downstream Consumers:** External Git-submodule consumers keep existing `CLI` commands, `sysml/vanguard_normative.sysml`, and `cmake/VanguardGates.cmake` unchanged.
- **Compatibility Policy:** The workbench runs as an opt-in `CLI` command (`python3 vanguard.py workbench <source-root> [--config PATH] [--build-dir PATH] [--host 127.0.0.1] [--port 8765] [--no-browser] [--read-only]`). Existing `REQ-VG-006-01`, `REQ-VG-006-03`, and `REQ-VG-006-04` symbol bindings stay untouched at their `10`-symbol ceiling.
- **`TCB` Impact:** None. `verification/TCB.md` keeps its exact four `TCB_FILE` entries unchanged.

### Constraints (`SI` Units)

- Cold workspace snapshot build completes within `2000 ms` with modification-time and hash caching supporting warm refreshes within `250 ms` on larger repositories.
- Candidate `SysML` v2 edit validation completes within `1500 ms` including syntax checks, hygiene checks, granularity checks, dependency acyclicity checks, and traceability bijection checks.
- The `HTTP` server caps incoming request bodies at 4 megabytes (MB) and keeps resident set size (`RSS`) at or below `200 MB`.
- Backend modules use Python 3.11+ standard library modules only (`http.server`, `ast`, `hashlib`, `json`, `pathlib`, `re`, `difflib`).
- Frontend assets stay strictly offline with zero external content-delivery networks, zero remote fonts, zero remote scripts, and zero JavaScript bundlers or Node.js toolchains.
- All `.sysml` files under configured `sysml.roots` allow read and write access; all implementation source files stay strictly read-only.
- The server binds loopback `127.0.0.1:8765` by default (`--port 0` supported) and opens a local browser unless `--no-browser` is set. Mutating routes return `HTTP` `403` in `--read-only` mode.
- Strict validation blocks saves unless the user confirms `allow_draft=true` for soft gate failures. Path containment inside `sysml.roots` and `SHA256` optimistic concurrency always apply.
- Dragged canvas node coordinates persist only inside browser `localStorage`, keeping `.sysml` files free of `UI` layout noise.

### Explicit Non-Goals

- Multi-user cloud hosting, remote authentication, or `TLS` certificate management.
- Editing non-`.sysml` implementation source files or `@satisfies` tags inside source code.
- Adding Node.js, npm, webpack, Vite, or any external JavaScript build toolchain.
- Replacing existing `CI` verification `CLI` gates (`sysml-verify`, `test-matrix`, `ste100`, `code-standards`).
- Modifying `verification/TCB.md`, `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, or `vanguard/config.py`.
- Storing `.bak` backup files inside the Git working tree.

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R1` | `SysML` v2 Model Graph and Read-Only Source Traceability Engine | `vanguard/workbench_model.py`, `vanguard/workbench_trace.py` (`WorkbenchModelEngine`) | None | `REQ-VG-015`, `REQ-VG-015-01`..`04` | `5` |
| `R2` | Round-Trip `SysML` v2 Editing, Validation, and Impact Engine | `vanguard/workbench_editor.py`, `vanguard/workbench_validate.py`, `verification/smt/workbench_safety_soundness.py` (`WorkbenchEditorEngine`) | None | `REQ-VG-015-05`..`08` | `4` |
| `R3` | Local Offline `HTTP` `API` Server and Security Boundary | `vanguard/workbench_api.py`, `vanguard/workbench_server.py` (`WorkbenchHttpServer`) | None | `REQ-VG-015-09`..`12` | `4` |
| `R4` | Offline Zero-Build Engineering Web `UI` | `vanguard/workbench_assets/index.html`, `styles.css`, `app.js`, `graph.js`, `matrix.js`, `editor.js` (`WorkbenchFrontendUi`) | None | `REQ-VG-015-13`..`18` | `6` |
| `R5` | `CLI` Integration, Packaging, Verification, and Formal Proofs | `vanguard/cli.py`, `vanguard.toml`, `pyproject.toml`, `models/sysml/*.sysml`, `tests/test_workbench_*.py`, `tests/fuzz_harnesses.py`, docs | None modified (`REQ-VG-006` gains child `08`) | `REQ-VG-006-08` | `1` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Model Graph and Traceability"] --> P002["Phase 002: Editor, Validation, and Safety Proof"]
    P002 --> P003["Phase 003: Offline HTTP API and Server"]
    P003 --> P004["Phase 004: Zero-Build Engineering Web UI"]
    P004 --> P005["Phase 005: CLI Integration, Packaging, and Closure"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Model Graph and Read-Only Source Traceability Engine | [Phase 001: Model Graph and Read-Only Source Traceability Engine](./phases/phase-001.MD) | `R1` | `REQ-VG-015`, `REQ-VG-015-01`..`04` | None |
| `002` | Round-Trip `SysML` v2 Editor, Validation, and Safety Proof | [Phase 002: Round-Trip SysML v2 Editor, Validation, and Safety Proof](./phases/phase-002.MD) | `R2` | `REQ-VG-015-05`..`08` | `001` |
| `003` | Local Offline `HTTP` `API` Server and Security Boundary | [Phase 003: Local Offline HTTP API Server and Security Boundary](./phases/phase-003.MD) | `R3` | `REQ-VG-015-09`..`12` | `002` |
| `004` | Offline Zero-Build Engineering Web `UI` | [Phase 004: Offline Zero-Build Engineering Web `UI`](./phases/phase-004.MD) | `R4` | `REQ-VG-015-13`..`18` | `003` |
| `005` | `CLI` Integration, Packaging, Full Matrix Closure, and Commit Report | [Phase 005: CLI Integration, Packaging, Full Matrix Closure, and Commit Report](./phases/phase-005.MD) | `R5` | `REQ-VG-006-08` | `004` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ADD` | `REQ-VG-015` | `—` | `R1` | Vanguard shall provide an offline browser GUI workbench for inspecting, editing, and tracing SysML v2 project models. | `vanguard (parent)` | `unit`, `integration`, `system`, `coverage`, `security`, `usability`, `accessibility` | `001` |
| `ADD` | `REQ-VG-015-01` | `REQ-VG-015` | `R1` | The workbench model engine shall parse SysML v2 packages, definitions, usages, connections, and source spans across configured model roots. | `vanguard/workbench_model.py (new)` | `unit`, `fuzz`, `coverage` | `001` |
| `ADD` | `REQ-VG-015-02` | `REQ-VG-015` | `R1` | The workbench model engine shall extract requirement hierarchies, normative references, architecture dependency attributes, and verification traces into a deterministic graph. | `vanguard/workbench_model.py (new)` | `unit`, `integration`, `coverage` | `001` |
| `ADD` | `REQ-VG-015-03` | `REQ-VG-015` | `R1` | The workbench traceability engine shall scan project source files read-only to map satisfies annotations, symbol locations, orphans, and dangling references. | `vanguard/workbench_trace.py (new)` | `unit`, `integration`, `security`, `coverage` | `001` |
| `ADD` | `REQ-VG-015-04` | `REQ-VG-015` | `R1` | The workbench traceability engine shall build and cache a workspace snapshot with verification status, granularity metrics, and diagnostics within 2000 ms. | `vanguard/workbench_trace.py (new)` | `unit`, `performance`, `resilience`, `coverage` | `001` |
| `ADD` | `REQ-VG-015-05` | `REQ-VG-015` | `R2` | The workbench editor engine shall apply structured edits to SysML v2 requirements, architecture elements, dependency edges, and verification traces while preserving formatting. | `vanguard/workbench_editor.py (new)` | `unit`, `integration`, `fuzz`, `coverage` | `002` |
| `ADD` | `REQ-VG-015-06` | `REQ-VG-015` | `R2` | The workbench editor engine shall restrict all file writes to configured SysML roots using atomic replacement and SHA256 optimistic concurrency checks. | `vanguard/workbench_editor.py (new)` | `unit`, `security`, `resilience`, `coverage`, `Z3 SMT` | `002` |
| `ADD` | `REQ-VG-015-07` | `REQ-VG-015` | `R2` | The workbench validation engine shall preview unified diffs and impact summaries on candidate SysML v2 edits before writing files to disk. | `vanguard/workbench_validate.py (new)` | `unit`, `integration`, `coverage` | `002` |
| `ADD` | `REQ-VG-015-08` | `REQ-VG-015` | `R2` | The workbench validation engine shall check candidate SysML v2 edits against syntax, hygiene, granularity, dependency acyclicity, and traceability gates within 1500 ms. | `vanguard/workbench_validate.py (new)` | `unit`, `integration`, `performance`, `resilience`, `coverage` | `002` |
| `ADD` | `REQ-VG-015-09` | `REQ-VG-015` | `R3` | The workbench API shall serve read-only JSON endpoints for workspace snapshots, model queries, source file inspection, and traceability exports. | `vanguard/workbench_api.py (new)` | `unit`, `integration`, `coverage` | `003` |
| `ADD` | `REQ-VG-015-10` | `REQ-VG-015` | `R3` | The workbench API shall serve mutating JSON endpoints for edit previews, live validation, atomic model saves, and session undo history. | `vanguard/workbench_api.py (new)` | `unit`, `integration`, `resilience`, `coverage` | `003` |
| `ADD` | `REQ-VG-015-11` | `REQ-VG-015` | `R3` | The workbench HTTP server shall bind loopback addresses by default, serve offline static assets, and stop cleanly on interrupt signals. | `vanguard/workbench_server.py (new)` | `unit`, `integration`, `system`, `resilience`, `coverage` | `003` |
| `ADD` | `REQ-VG-015-12` | `REQ-VG-015` | `R3` | The workbench HTTP server shall enforce per-session request tokens, host validation, offline security headers, and a 4 MB body limit. | `vanguard/workbench_server.py (new)` | `unit`, `security`, `fuzz`, `coverage`, `Z3 SMT` | `003` |
| `ADD` | `REQ-VG-015-13` | `REQ-VG-015` | `R4` | The workbench HTML shell shall render semantic landmarks, offline local script modules, keyboard skip controls, and zero external network references. | `vanguard/workbench_assets/index.html (new)` | `unit`, `security`, `usability`, `accessibility` | `004` |
| `ADD` | `REQ-VG-015-14` | `REQ-VG-015` | `R4` | The workbench stylesheet shall provide high-contrast dark and light engineering themes, accessible focus rings, and responsive split-pane layouts using local fonts. | `vanguard/workbench_assets/styles.css (new)` | `unit`, `usability`, `accessibility` | `004` |
| `ADD` | `REQ-VG-015-15` | `REQ-VG-015` | `R4` | The workbench application controller shall coordinate workspace polling, global search, undo state, read-only indicators, and keyboard navigation across all views. | `vanguard/workbench_assets/app.js (new)` | `unit`, `integration`, `usability`, `accessibility` | `004` |
| `ADD` | `REQ-VG-015-16` | `REQ-VG-015` | `R4` | The workbench diagram renderer shall draw interactive SVG architecture, dependency, requirement hierarchy, and traceability graphs with pan, zoom, filtering, and export. | `vanguard/workbench_assets/graph.js (new)` | `unit`, `usability`, `accessibility`, `performance` | `004` |
| `ADD` | `REQ-VG-015-17` | `REQ-VG-015` | `R4` | The workbench traceability view shall display searchable requirement matrices, verification coverage badges, orphan diagnostics, and a read-only source satisfies inspector. | `vanguard/workbench_assets/matrix.js (new)` | `unit`, `usability`, `accessibility` | `004` |
| `ADD` | `REQ-VG-015-18` | `REQ-VG-015` | `R4` | The workbench editor view shall edit SysML v2 definitions, requirements, and traces using structured forms or raw text with live diff previews. | `vanguard/workbench_assets/editor.js (new)` | `unit`, `integration`, `usability` | `004` |
| `ADD` | `REQ-VG-006-08` | `REQ-VG-006` | `R5` | The CLI shall dispatch an opt-in workbench subcommand with host, port, browser, and read-only options while preserving existing subcommands. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `system`, `coverage`, `usability`, `accessibility` | `005` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing source files. Then run:

```bash
python3 vanguard.py ste100 .
python3 vanguard.py code-standards .
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --init --staged --slug sysml-web-workbench
```
