# Phase 003: Local Offline HTTP API Server and Security Boundary

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `003` |
| Title | `Local Offline HTTP API Server and Security Boundary` |
| Covered Regions | `R3` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | `REQ-VG-015-09`, `REQ-VG-015-10`, `REQ-VG-015-11`, `REQ-VG-015-12` |
| Status | `PLANNED` |

## Objective

Expose the model, read-only source traceability, editing, preview, validation, revision polling, and undo capabilities over local `JSON` `HTTP` endpoints served by Python standard library `ThreadingHTTPServer`. Enforce loopback binding by default and `--read-only` audit mode (`HTTP` `403` on mutating routes). Enforce per-session `CSRF` tokens, `Host` checks, offline `CSP` headers (`default-src 'self'`), and a 4 megabytes (MB) body cap.

## Entry Criteria

- Phase `002` exit criteria verified green.
- `verification/smt/workbench_safety_soundness.py` covers both write-containment and `HTTP` boundary invariants.
- No external Python dependencies added outside the standard library.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-015-09` | `REQ-VG-015` | `R3` | The workbench API shall serve read-only JSON endpoints for workspace snapshots, model queries, source file inspection, and traceability exports. | `vanguard/workbench_api.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-015-10` | `REQ-VG-015` | `R3` | The workbench API shall serve mutating JSON endpoints for edit previews, live validation, atomic model saves, and session undo history. | `vanguard/workbench_api.py (new)` | `unit`, `integration`, `resilience`, `coverage` |
| `REQ-VG-015-11` | `REQ-VG-015` | `R3` | The workbench HTTP server shall bind loopback addresses by default, serve offline static assets, and stop cleanly on interrupt signals. | `vanguard/workbench_server.py (new)` | `unit`, `integration`, `system`, `resilience`, `coverage` |
| `REQ-VG-015-12` | `REQ-VG-015` | `R3` | The workbench HTTP server shall enforce per-session request tokens, host validation, offline security headers, and a 4 MB body limit. | `vanguard/workbench_server.py (new)` | `unit`, `security`, `fuzz`, `coverage`, `Z3 SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_architecture.sysml`: Add `part def WorkbenchHttpServer` with `port reportIn : VerificationReportPort` and `port reportOut : VerificationReportPort`, wire `part workbenchHttpServer : WorkbenchHttpServer` into `VanguardSuite`, and add `ModuleDagSpec` attributes `workbench_apiDeps = "config, workbench_editor, workbench_model, workbench_trace, workbench_validate"` and `workbench_serverDeps = "config, workbench_api, workbench_model"`.
- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-015-09`..`12` with direct `doc /* ... */` text matching the table above and complete `@NormativeRef` metadata.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-015-09`..`12`, linking `REQ-VG-015-12` to `smtProof = "verification/smt/workbench_safety_soundness.py"`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) and `MISRA C++:2023` rules. Keep leaf fan-out within `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-003-01` | `ADD REQ-VG-015-09` | `vanguard/workbench_api.py (new)` | `ApiResponse`, `WorkbenchState`, `_route_snapshot`, `_route_revision`, `_route_model_query`, `_route_source_file`, `_route_export`, `dispatch_get_request` (`8` symbols) | Add `@satisfies REQ-VG-015-09` to every top-level class and function docstring. |
| `WP-003-02` | `ADD REQ-VG-015-10` | `vanguard/workbench_api.py (new)` | `_parse_edit_operations`, `_route_preview`, `_route_validate`, `_route_save`, `_route_undo`, `_route_redo`, `dispatch_post_request` (`7` symbols) | Add `@satisfies REQ-VG-015-10` to every top-level class and function docstring. |
| `WP-003-03` | `ADD REQ-VG-015-11` | `vanguard/workbench_server.py (new)` | `WorkbenchOptions`, `WorkbenchHttpServer`, `_resolve_static_asset`, `_serve_static_file`, `_make_request_handler`, `_open_local_browser`, `serve_workbench` (`7` symbols) | Add `@satisfies REQ-VG-015-11` to every top-level class and function docstring. |
| `WP-003-04` | `ADD REQ-VG-015-12` | `vanguard/workbench_server.py (new)` | `SecurityConfig`, `_validate_host_header`, `_validate_origin_header`, `_validate_session_token`, `_read_bounded_body`, `_apply_security_headers`, `is_loopback_host` (`7` symbols) | Add `@satisfies REQ-VG-015-12` to every top-level class and function docstring. |

Design notes:

- Read endpoints: `GET /api/snapshot`, `GET /api/revision`, `GET /api/model`, `GET /api/source?path=...`, `GET /api/file?path=...`, and `GET /api/export?format=json|csv|md`.
- Mutating endpoints: `POST /api/preview`, `POST /api/validate`, `POST /api/save` (accepting `allow_draft`), `POST /api/undo`, and `POST /api/redo`. Return `HTTP` `403` when `--read-only` is active.
- Security headers on every response: `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` on `API` routes.
- Inject the per-session token (`secrets.token_urlsafe(32)`) into the served `index.html` response header or meta tag. Local clients authenticate mutating `POST` requests without leaking tokens across origins.
- Support `--host 127.0.0.1`, `--port 8765` (including `--port 0` ephemeral binding), and clean shutdown on `SIGINT` / `SIGTERM`.
- Keep server memory (`RSS`) at or below `200 MB` by streaming static files and rejecting bodies above `4 MB` (`413 Payload Too Large`).

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_workbench_server.py` | `REQ-VG-015-09`..`12` | Non-zero tests covering every `GET`/`POST` route, static `MIME` types, host checks, and token checks. |
| `integration` | Live ephemeral `--port 0` round-trip tests in `tests/test_workbench_server.py` | `REQ-VG-015-09`..`11` | Client fetches snapshot, polls `/api/revision`, previews diff, saves valid `.sysml`, and undoes edit cleanly. |
| `system` | End-to-end server start, request, and signal stop test | `REQ-VG-015-11` | Ephemeral server binds loopback, serves responses, and exits cleanly on interrupt. |
| `coverage` | `coverage_python` | `REQ-VG-015-09`..`12` | Meets `80%` line/function, `65%` branch, and `45%` file line floors. |
| `fuzz` | Malformed `JSON`, bad `Host`, oversized body, and invalid route fuzz tests | `REQ-VG-015-12` | Clean `4xx` responses with zero tracebacks or server crashes. |
| `security` | `CSRF`, DNS-rebinding, `CSP`, `--read-only` `403`, and `4 MB` cap tests | `REQ-VG-015-12` | Missing/invalid tokens rejected (`403`), bad `Host` rejected (`403`), oversized bodies rejected (`413`), and `CSP` matches strict offline policy. |
| `resilience` | Concurrent edit conflict (`409`) and clean shutdown under in-flight requests | `REQ-VG-015-10`, `REQ-VG-015-11` | Returns `409 Conflict` on stale `SHA256` without overwriting disk. |
| Formal Proof (`Z3` `SMT`) | `verification/smt/workbench_safety_soundness.py` | `REQ-VG-015-12` | Soundness `unsat`, valid model `sat`, relaxed-guard mutant `sat`. |
| `regression` | `python3 -m unittest discover -s tests -v` | Baseline `REQ-VG-001`..`014` | Zero regressions. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, modules, tests | Zero violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New modules and tests | Zero violations. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Green report with zero orphan symbols. |

Phase `003` waivers (closed in Phases `004` and `005`): `smoke`, `usability`, and `accessibility` apply once frontend assets and the `CLI` subcommand ship.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| DNS-rebinding or cross-origin `POST` hits loopback server | High | Validate `Host` against bound loopback host/port, verify `Origin` when present, and require per-session `X-Vanguard-Token` using `hmac.compare_digest`. |
| Request handler deadlocks during `SIGINT` shutdown | Medium | Set socket timeout, keep worker threads daemonic, and coordinate shutdown from outside the request loop. |
| Large response serialisation spikes memory above `200 MB` | Medium | Reject oversized requests above `4 MB`, cache snapshot `JSON` bytes keyed by revision fingerprint, and exclude generated build folders from source scans. |

- **Rollback Strategy:** Revert Phase `003` model edits and delete `vanguard/workbench_api.py`, `vanguard/workbench_server.py`, and `tests/test_workbench_server.py`.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated with `syster`.
- [ ] `vanguard/workbench_api.py` and `vanguard/workbench_server.py` bind every top-level symbol to `REQ-VG-015-09`..`12` (`<= 10` symbols per leaf).
- [ ] Security tests confirm `CSP`, `Host`, `Origin`, token, `4 MB` limit, and `--read-only` `HTTP` `403` enforcement.
- [ ] `verification/smt/workbench_safety_soundness.py` covers `REQ-VG-015-12` and passes `sysml-verify`.
- [ ] `ste100`, `code-standards`, `test-matrix`, and `sysml-verify` pass with exit code `0`.
