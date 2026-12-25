# Phase 001: Manifest Schema Model, Validator, and Proof

[Back to Plan Index](../PLAN.md) | Previous: None | Next: [Phase 002](./phase-002.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `001` |
| Title | Manifest Schema Model, Validator, and Proof |
| Covered Regions | `R1`, `R3` |
| Prerequisite Phases | None |
| Assigned Requirement Deltas | `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07` |
| Status | `COMPLETED` |

## Objective

Model and implement fail-closed `vanguard.toml` schema validation in a dedicated zero-dependency module `vanguard/config_schema.py`. Call the validator from `load_config()` inside `vanguard/config.py`, prove soundness with `Z3` `SMT`, and promote `REQ-VG-006-03` and `REQ-VG-006-04` to `verified`.

## Entry Criteria

- Capture status in `PLAN.md` reads `LOCKED`.
- Baseline `python3 vanguard.py ste100 .`, `python3 vanguard.py dag .`, and `python3 vanguard.py code-standards .` pass.
- Baseline `python3 -m unittest discover -s tests` passes with zero failures.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-06` | `REQ-VG-006` | `R1` | Vanguard shall reject unknown top-level manifest tables, non-table sections, and unrecognised section keys outside custom tables. | `vanguard/config_schema.py (new)` | `unit`, `fuzz`, `security`, `resilience`, `Z3` `SMT` |
| `REQ-VG-006-07` | `REQ-VG-006` | `R1` | Vanguard shall reject manifest values and nested sub-tables that violate declared scalar, list, or mapping types. | `vanguard/config_schema.py (new)` | `unit`, `coverage`, `fuzz`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-006-03` | Vanguard shall load TOML manifests and expose core verification configuration sections. | Vanguard shall validate loaded TOML manifests against the configuration schema and expose core verification sections. | Rejects invalid manifests on load; accepts all valid existing sections and `[custom]`. |
| `REQ-VG-006-04` | Vanguard shall expose quality, style, testing, and hook sections from loaded manifests. | Vanguard shall expose validated quality, style, testing, and hook sections from loaded manifests. | Preserves every valid accessor name; retains `[sanitizers]` (`uk-compat`) alias. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-006-03` and `REQ-VG-006-04` `doc` blocks. Add `REQ-VG-006-06` and `REQ-VG-006-07` under `REQ-VG-006` with direct `doc /* ... */` text and `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `attribute config_schemaDeps : String = "";` and set `attribute configDeps : String = "config_schema";` in `ModuleDagSpec`. Keep the module graph strictly acyclic.
- `models/sysml/vanguard_verification.sysml`: Promote `REQ-VG-006-03` and `REQ-VG-006-04` to `status = "verified"`. Add `@VerificationTrace` blocks for `REQ-VG-006-06` and `REQ-VG-006-07` at `status = "verified"` linked to `verification/smt/manifest_schema_soundness.py`.
- `verification/TCB.md`: No change. Zero new `TCB_FILE:` entries enter the trusted boundary.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines per function, `<= 5` parameters, `<= 4` nesting levels, and `<= 12` cyclomatic complexity). Keep each file at `<= 800` lines (`CC-009`) and each leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-001-01` | `ADD REQ-VG-006-06` | `vanguard/config_schema.py (new)` | `_validate_top_level_tables`, `_validate_section_keys`, `_check_alias_conflicts` (`<= 6` symbols) | Add `@satisfies REQ-VG-006-06` to every top-level symbol. Enforce the top-level whitelist, `[custom]` bypass, non-table section rejection, and `[sanitisers]`/`[sanitizers]` (`uk-compat`) conflict rejection. |
| `WP-001-02` | `ADD REQ-VG-006-07` | `vanguard/config_schema.py (new)` | `_check_value_type`, `_validate_table_array`, `_validate_hook_tables`, `_validate_mapping_table`, `validate_manifest_schema` (`<= 6` symbols) | Add `@satisfies REQ-VG-006-07` to every top-level symbol. Reject `bool` values for `int`/`float`, widen `int` to `float`, and validate `[[testing.gates]]`, `[[testing.waivers]]`, `[[abi.enums]]`, `[[abi.constants]]`, `[[format.targets]]`, `[[ste100.comment_targets]]`, `[[doxygen.ast_profiles]]`, `[[sanitisers.test_suites]]`, `[[sanitisers.fuzz_targets]]`, `[[dag.library_isolation]]`, `[hooks.*]`, and `[traceability.exclude_under]`. |
| `WP-001-03` | `MODIFY REQ-VG-006-03`, `MODIFY REQ-VG-006-04` | `vanguard/config.py (modified)` | Existing `10` symbols on `REQ-VG-006-03` and existing `10` symbols on `REQ-VG-006-04` | Retain existing `@satisfies` tags unchanged. Invoke `validate_manifest_schema(raw)` inside `load_config()` and keep symbol count at `10` + `10`. |
| `WP-001-04` | Proof (`R3`) | `verification/smt/manifest_schema_soundness.py (new)` | `main` and guard builders (not in `impl_roots`) | Prove soundness (`unsat`), reachable valid manifest with `[custom]` (`sat`), and single-guard mutants (`sat`) for unknown tables, non-tables, unknown keys, `bool`-vs-`int` disjointness, and nested array-of-tables checks. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | Existing tests in `tests/test_vanguard.py` plus Phase 003 `tests/test_config_schema.py` | `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07` | Non-zero executed tests, zero failures. |
| `regression` | `python3 -m unittest discover -s tests` | All baseline `REQ-VG-*` IDs | Zero existing manifest fixture regressions. |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | `config -> config_schema` acyclic and declared in `ModuleDagSpec`. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, docs, `config_schema.py` | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New and modified Python files | Zero Clean Code or `CC-009` violations. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/manifest_schema_soundness.py` | `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, `REQ-VG-006-07` | Soundness `unsat`, valid model `sat`, all relaxed-guard mutants `sat` within `<= 2 s` and `<= 128 MB` `RSS`. |
| Performance Budget | Timed `load_config()` call on `vanguard.toml` | `REQ-VG-006-03` | Wall time `<= 50 ms` and peak `RSS` overhead `<= 16 MB`. |

Record phase-scoped deferral: `tests/test_config_schema.py`, schema fuzzing in `tests/fuzz_harnesses.py`, and full `11`-discipline `sysml-verify` closure execute in Phase 003 and Phase 004.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Schema omits an obscure valid key read by a Vanguard module or test | High | Cross-check the schema key map against every `.get()` call in `vanguard/*.py` and every `TOML` literal in `tests/*.py`. |
| Python treats `bool` as a subclass of `int` during type checks | Medium | Reject `isinstance(value, bool)` explicitly before checking `int` or `float`. |
| Existing downstream consumer stores custom metadata in `vanguard.toml` | Medium | Provide the free-form `[custom]` top-level table for consumer metadata and local hook parameters. |

- **Rollback Strategy:** Revert `vanguard/config_schema.py`, `verification/smt/manifest_schema_soundness.py`, the `load_config()` call in `vanguard/config.py`, and the corresponding `models/sysml/*.sysml` deltas together.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas for `REQ-VG-006-03`, `REQ-VG-006-04`, `REQ-VG-006-06`, and `REQ-VG-006-07` validate with zero errors.
- [x] `vanguard/config_schema.py` stays `<= 800` lines and binds `<= 10` symbols per leaf.
- [x] `vanguard/config.py` preserves `10` symbols on `REQ-VG-006-03` and `10` symbols on `REQ-VG-006-04`.
- [x] `verification/smt/manifest_schema_soundness.py` passes soundness (`unsat`), model (`sat`), and mutant (`sat`) checks within `SI` budgets.
- [x] `dag`, `ste100`, `code-standards`, and existing `unittest` suites pass with zero regressions.
