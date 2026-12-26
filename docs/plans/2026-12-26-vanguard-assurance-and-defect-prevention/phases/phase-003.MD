# Phase 003: Reproducibility and Negative Fixtures

[Back to Plan Index](../PLAN.md) | Previous: [Phase 002](./phase-002.MD) | Next: [Phase 004](./phase-004.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `003` |
| Title | `Reproducibility and Negative Fixtures` |
| Covered Regions | `A` |
| Prerequisite Phases | `002` |
| Assigned Requirement Deltas | `REQ-VG-016-06` |
| Status | `COMPLETED` |

## Objective

Separate volatile execution observations from canonical decision bundles so independent clean builds produce identical canonical outputs. Complete negative-verification controls, migration notes, and the Release A milestone gate archive.

## Entry Criteria

- Phase 001 and Phase 002 exit criteria pass.
- Both Python and C++ coverage producer paths and mutation controls pass.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-016-06` | `REQ-VG-016` | `A` | The bundle exporter shall separate volatile execution metadata from canonical decision content across independent clean builds. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `system`, `coverage` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-016-06` under `REQ-VG-016` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: No new `DAG` edges required (`evidence_identity` already wired in Phase 001).
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` for `REQ-VG-016-06` bound to `tests/test_portability_reproducibility.py` and `tests/test_negative_verification.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-003-01` | `ADD REQ-VG-016-06` | `vanguard/evidence_identity.py (modified)` | `split_canonical_bundle`, `write_execution_record` (`<= 8/10` total on leaf) | Bind new symbols to `REQ-VG-016-06`. Move run IDs, timestamps, timings, and host fields into a linked execution record while keeping every decision input inside canonical output. |
| `WP-003-02` | Negative and Reproducibility Tests | `tests/test_negative_verification.py (modified)`, `tests/test_portability_reproducibility.py (modified)` | Test methods only (not in `impl_roots`) | Build two independent bundles in distinct roots with varied input order. Exercise prior green run followed by interruption. Pair each failure class with one positive control. |
| `WP-003-03` | Migration Note and Reason Catalogue | `docs/guides/evidence-migration.md (new)` | Markdown guide | Document old versus new bundle examples, reason-code catalogue, and self-hosting command syntax. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `integration` | `tests/test_portability_reproducibility.py` | `REQ-VG-016-06` | Two independent roots yield byte-identical canonical bundles regardless of enumeration order. |
| `resilience` | `tests/test_negative_verification.py` | `REQ-VG-016-01`..`06` | Prior green run cannot authorise an interrupted rerun; every failure class has a positive control. |
| `system` | `CLI` self-hosting `release-bundle` test | `REQ-VG-006-09`, `REQ-VG-006-10` | Archive one valid bundle, one rejected missing-gate bundle, and the reason-code catalogue under `build/verification/`. |
| Formal Proof (`Z3` `SMT`) | Existing `verification/smt/evidence_integrity_soundness.py` | `REQ-VG-016` | Unchanged lemmas stay green. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record Release A milestone completion: verify all eleven testing disciplines pass with zero waivers on Vanguard itself.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Volatile absolute paths leak into canonical decision JSON | High | Normalise relative POSIX paths and strip run-specific root prefixes before hashing and export. |
| Migration note drifts from live reason codes | Low | Test that every documented reason code matches constants exported by `vanguard/evidence_schema.py`. |

- **Rollback Strategy:** If consumers break, revert the Phase 003 exporter split. Preserve legacy inspection and withhold strict readiness rather than weakening Phase 001 checks.

## Exit Criteria Checklist

- [x] `SysML` v2 delta for `REQ-VG-016-06` updated first and validated.
- [x] Two clean roots with varied input order emit identical canonical bundles.
- [x] Interrupted rerun after a green run fails readiness with a stale-run blocker.
- [x] Release A archive contains valid bundle, rejected counterpart, and reason-code catalogue.
- [x] `dag`, `ste100`, `code-standards`, `test-matrix`, `unittest`, `commit-report`, and `sysml-verify` pass with exit `0`.
