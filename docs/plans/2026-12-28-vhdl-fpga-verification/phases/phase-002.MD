# Phase 002: `VHDL` Parser and Symbol Traceability

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `002` |
| Title | `VHDL` Parser and Symbol Traceability |
| Covered Regions | `R2` |
| Prerequisite Phases | `001` |
| Assigned Requirement Deltas | `ADD REQ-VG-040-02` |
| Status | `DONE` |

## Objective

Implement the deterministic `VHDL` declaration parser, comment/string masker, process complexity extractor, and `-- @satisfies` symbol auditor. Wire opt-in `vhdl_symbol_roots` auditing into `traceability_audit.py` with zero added functions in that file. Tolerate blank lines inserted by `VSG` between comment headers and `VHDL` declarations.

## Entry Criteria

- Phase 001 exit criteria verified (`SysML` models and `config_schema_tables.py` pass).
- `REQ-VG-040-02` exists in `models/sysml/vanguard_requirements.sysml`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-040-02` | `REQ-VG-040` | `R2` | The parser shall extract `VHDL` declarations and audit satisfies citations against requirement components fail closed. | `vanguard/vhdl_parser.py` (new) | `unit`, `integration`, `resilience` |

### Modified Requirements (`MODIFY`)

None in this phase.

### Deprecated Requirements (`DEPRECATE`)

None in this phase.

## Model-First `SysML` v2 and `TCB` Deltas

- `models/sysml/vanguard_requirements.sysml`: `REQ-VG-040-02` finalised in Phase 001. Cites `IEEE` Std 1076-2008 clauses, `DO-254` §§5.3, 6.2, Table A-1, Appendix B, and `VSG` 3.36.0 (`entity_003`, `architecture_002`).
- `models/sysml/vanguard_architecture.sysml`: `vhdl_parserDeps = ""` and `traceability_auditDeps` includes `vhdl_parser`.
- `verification/TCB.md`: No change in Phase 002.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-002-01` | `ADD REQ-VG-040-02` | `vanguard/vhdl_parser.py` (new) | `VhdlSymbol`, `strip_vhdl_comments_and_strings`, `_extract_preceding_doc`, `_count_entity_ports`, `_find_block_end`, `extract_vhdl_symbols`, `extract_vhdl_processes`, `audit_vhdl_symbols` (`8 <= 10`) | Add `@satisfies REQ-VG-040-02` to every symbol. |
| `WP-002-02` | `REQ-VG-003-02` wire-in | `vanguard/traceability_audit.py` (modified) | `0` new functions; loop inside `_run_symbol_audits` | Retain existing tags. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests.test_vhdl_support` (parser cases) | `REQ-VG-040-02` | Covers masking, symbols, ports, blank lines, orphans, dangling IDs, and mismatches. |
| `regression` | `tests.test_integration_granularity`, `tests.test_self_verification` | `REQ-VG-003-02`, `REQ-VG-003-05` | Zero regressions in existing `Python` and Doxygen audits. |
| `ste100` | `python3 vanguard.py ste100 .` | `vhdl_parser.py` | Zero style or `SI` violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | `vhdl_parser.py`, `traceability_audit.py` | Zero Clean Code findings (`<= 50` lines, `CC <= 12`). |
| Formal Proof (`Z3`) | `verification/smt/vhdl_verification_soundness.py` (Phase 005) | `REQ-VG-040-02` | Soundness `unsat`, witness `sat`, mutants `sat`. |

Unexecuted categories receive closure in Phase 005.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Blank line from `VSG` disconnects `-- @satisfies` header | High | Skip empty lines before collecting the contiguous `--` block in `_extract_preceding_doc`. |
| Regex matches keywords inside comments or strings | Medium | Run single-pass `_MASK_RE` masking first while preserving newlines. |
| `_run_symbol_audits` exceeds `50`-line limit | Medium | Share one loop over `python_symbol_roots` and `vhdl_symbol_roots`. |

- **Rollback Strategy:** Remove `vhdl_symbol_roots` dispatch from `traceability_audit.py` and revert `vanguard/vhdl_parser.py`.

## Exit Criteria Checklist

- [x] `vanguard/vhdl_parser.py` holds `<= 10` symbols, each tagged `@satisfies REQ-VG-040-02`.
- [x] `traceability_audit.py` stays within `<= 50` lines per function with `0` added functions.
- [x] `dag`, `ste100`, `code-standards`, and parser regression tests exit `0`.
