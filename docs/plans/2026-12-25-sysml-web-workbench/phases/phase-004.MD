# Phase 004: Offline Zero-Build Engineering Web `UI`

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: [Phase 005](./phase-005.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `004` |
| Title | `Offline Zero-Build Engineering Web UI` |
| Covered Regions | `R4` |
| Prerequisite Phases | `003` |
| Assigned Requirement Deltas | `REQ-VG-015-13`, `REQ-VG-015-14`, `REQ-VG-015-15`, `REQ-VG-015-16`, `REQ-VG-015-17`, `REQ-VG-015-18` |
| Status | `PLANNED` |

## Objective

Author six zero-build, offline static assets under `vanguard/workbench_assets/`. Deliver four views: Overview Dashboard, `SVG` Graph Canvas, Traceability Matrix with Read-Only Source Inspector, and Structured plus Raw `.sysml` Editor. Default to a dark engineering theme with a light toggle, `WCAG` `AA` contrast, keyboard shortcuts, and `localStorage` canvas positions.

## Entry Criteria

- Phase `003` exit criteria verified green.
- `vanguard/workbench_server.py` serves assets from `vanguard/workbench_assets/` with strict offline `CSP` headers.
- Zero external Node.js, npm, `CDN`, font, or bundler dependencies.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-015-13` | `REQ-VG-015` | `R4` | The workbench HTML shell shall render semantic landmarks, offline local script modules, keyboard skip controls, and zero external network references. | `vanguard/workbench_assets/index.html (new)` | `unit`, `security`, `usability`, `accessibility` |
| `REQ-VG-015-14` | `REQ-VG-015` | `R4` | The workbench stylesheet shall provide high-contrast dark and light engineering themes, accessible focus rings, and responsive split-pane layouts using local fonts. | `vanguard/workbench_assets/styles.css (new)` | `unit`, `usability`, `accessibility` |
| `REQ-VG-015-15` | `REQ-VG-015` | `R4` | The workbench application controller shall coordinate workspace polling, global search, undo state, read-only indicators, and keyboard navigation across all views. | `vanguard/workbench_assets/app.js (new)` | `unit`, `integration`, `usability`, `accessibility` |
| `REQ-VG-015-16` | `REQ-VG-015` | `R4` | The workbench diagram renderer shall draw interactive SVG architecture, dependency, requirement hierarchy, and traceability graphs with pan, zoom, filtering, and export. | `vanguard/workbench_assets/graph.js (new)` | `unit`, `usability`, `accessibility`, `performance` |
| `REQ-VG-015-17` | `REQ-VG-015` | `R4` | The workbench traceability view shall display searchable requirement matrices, verification coverage badges, orphan diagnostics, and a read-only source satisfies inspector. | `vanguard/workbench_assets/matrix.js (new)` | `unit`, `usability`, `accessibility` |
| `REQ-VG-015-18` | `REQ-VG-015` | `R4` | The workbench editor view shall edit SysML v2 definitions, requirements, and traces using structured forms or raw text with live diff previews. | `vanguard/workbench_assets/editor.js (new)` | `unit`, `integration`, `usability` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_architecture.sysml`: Add `part def WorkbenchFrontendUi` with `port reportOut : VerificationReportPort` and wire `part workbenchFrontendUi : WorkbenchFrontendUi` into `VanguardSuite`.
- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-015-13`..`18` with direct `doc /* ... */` text matching the table above and complete `@NormativeRef` metadata.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-015-13`..`18`, binding each leaf to its exact asset path under `vanguard/workbench_assets/` and `tests/test_workbench_ui.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Frontend files are non-Python assets outside `traceability.python_symbol_roots`, so Python `@satisfies` docstrings do not apply inside `.html`, `.css`, or `.js`. Keep every file concise (`<= 800` lines) and avoid unsafe `DOM` sinks (`innerHTML` with untrusted text). Verify asset integrity, offline isolation, and accessibility through `tests/test_workbench_ui.py` and `vanguard/workbench_server.py`.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Components (`<= 10` top-level units) | Verification Binding |
| :--- | :--- | :--- | :--- | :--- |
| `WP-004-01` | `ADD REQ-VG-015-13` | `vanguard/workbench_assets/index.html (new)` | Skip link, `<header>`, `<nav>`, `<main>` four-view container, `<aside>` inspector drawer, modal diff preview dialogue, live `ARIA` status region, local `<script type="module">` tags | Verified by `tests/test_workbench_ui.py` (landmarks, skip link, zero external `URL` references). |
| `WP-004-02` | `ADD REQ-VG-015-14` | `vanguard/workbench_assets/styles.css (new)` | Dark engineering default tokens, light theme tokens, focus rings, split-pane grid, table styles, `SVG` graph styles, badge colours, diff line styles | Verified by `tests/test_workbench_ui.py` (`WCAG` `AA` contrast ratio calculation, zero remote `@import`/`url()`). |
| `WP-004-03` | `ADD REQ-VG-015-15` | `vanguard/workbench_assets/app.js (new)` | `apiFetch`, `pollRevision`, `renderOverview`, `switchView`, `applyGlobalSearch`, `toggleTheme`, `handleKeyboardShortcuts`, `updateReadOnlyBanner` (`8` units) | Verified by `tests/test_workbench_ui.py` (token header, `/api/revision`, `/`, `Ctrl+S`, `Ctrl+Z`, `Esc`, read-only state). |
| `WP-004-04` | `ADD REQ-VG-015-16` | `vanguard/workbench_assets/graph.js (new)` | `computeLayeredLayout`, `loadPositions`, `savePositions`, `renderGraphSvg`, `bindPanZoom`, `filterGraph`, `exportGraphSvg` (`7` units) | Verified by `tests/test_workbench_ui.py` (`SVG` export, `localStorage` positions, filter controls). |
| `WP-004-05` | `ADD REQ-VG-015-17` | `vanguard/workbench_assets/matrix.js (new)` | `filterMatrixRows`, `renderMatrixTable`, `renderCoverageBadges`, `renderDiagnosticsList`, `openSourceInspector`, `exportTraceReport` (`6` units) | Verified by `tests/test_workbench_ui.py` (matrix columns, read-only source badge, orphan/dangling filters). |
| `WP-004-06` | `ADD REQ-VG-015-18` | `vanguard/workbench_assets/editor.js (new)` | `openStructuredEditor`, `openRawEditor`, `buildEditPayload`, `requestPreview`, `renderDiffPreview`, `submitSave`, `submitDraftOverride`, `syncUndoControls` (`8` units) | Verified by `tests/test_workbench_ui.py` (structured/raw modes, diff preview, `allow_draft` confirmation gate). |

Design notes:

- Construct dynamic `DOM` nodes safely with `document.createElement`, `document.createElementNS`, and `textContent` so malformed `.sysml` content never executes script markup.
- Store dragged node coordinates exclusively in browser `localStorage` keyed by workspace project name so `.sysml` files remain free of `UI` noise.
- Provide four views: **Overview Dashboard**, **Interactive `SVG` Graph Canvas**, **Requirements and Traceability Matrix + Read-Only Source Inspector**, and **Structured + Raw `.sysml` Editor**.
- Support keyboard shortcuts: `/` focuses global search, `Ctrl+S` opens preview/save, `Ctrl+Z` triggers undo, and `Esc` closes drawers or dialogues.
- Use local system monospace and sans-serif font stacks only.

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_workbench_ui.py` | `REQ-VG-015-13`..`18` | Non-zero tests inspecting every asset for offline compliance, `DOM` safety, contrast ratios, landmarks, and required controls. |
| `integration` | Server asset serving + end-to-end API contract checks in `tests/test_workbench_ui.py` | `REQ-VG-015-15`, `REQ-VG-015-18` | All `JS` `fetch` endpoints match `vanguard/workbench_api.py` routes and token header contract. |
| `security` | Static scan of HTML/CSS/`JS` assets for external `URL`s, `eval`, and unsafe `innerHTML` | `REQ-VG-015-13`, `REQ-VG-015-15`..`18` | Zero external `http://` or `https://` asset URLs, zero `eval`/`new Function`, zero unescaped HTML sinks. |
| `usability` | Asset workflow assertions (4 views, keyboard shortcuts, theme toggle, export) | `REQ-VG-015-13`..`18` | All required user workflows wired and reachable with clear labels and read-only badges. |
| `accessibility` | Semantic HTML, `ARIA` labels, skip link, focus ring, and `WCAG` `AA` contrast check | `REQ-VG-015-13`..`17` | Text/background contrast `>= 4.5:1` in both dark and light themes; keyboard-focusable graph nodes and controls. |
| `performance` | Graph rendering bounds and `<= 150 kB` total static asset budget check | `REQ-VG-015-16` | Total offline assets stay lightweight with viewport culling or layer filtering for large graphs. |
| `regression` | `python3 -m unittest discover -s tests -v` | Baseline `REQ-VG-001`..`014` | Zero regressions. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, tests, docs | Zero violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New Python test files | Zero violations. |
| Formal Proof (`Z3` / `TLA+` / `ESBMC`) | Covered by Phase `002` and `003` `SMT` proof | N/A for static assets | Backend enforces security and persistence invariants regardless of client behaviour. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Green report with zero orphan symbols. |

Phase `004` waivers (closed in Phase `005`): `smoke` and `system` `CLI` probes run once `vanguard/cli.py` registers the `workbench` subcommand in Phase `005`.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Accidental external font or icon `URL` breaks offline use | High | Automated test in `tests/test_workbench_ui.py` fails on any external URL inside `vanguard/workbench_assets/` alongside strict `CSP`. |
| `XSS` from raw `.sysml` doc blocks or source comments | High | Render all dynamic strings through `textContent` and `createTextNode` only. |
| Large `SVG` graphs lag on repositories with `500`+ nodes | Medium | Provide subsystem/view filtering, lazy edge rendering, and debounced pan/zoom transforms. |

- **Rollback Strategy:** Revert Phase `004` model edits and delete `vanguard/workbench_assets/` and `tests/test_workbench_ui.py`.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated with `syster`.
- [ ] All six static assets exist under `vanguard/workbench_assets/` with zero external network references.
- [ ] Dark default theme and light toggle both meet `WCAG` `AA` contrast (`>= 4.5:1`).
- [ ] `tests/test_workbench_ui.py` passes all offline, security, usability, and accessibility checks.
- [ ] `ste100`, `code-standards`, `test-matrix`, and `sysml-verify` pass with exit code `0`.
