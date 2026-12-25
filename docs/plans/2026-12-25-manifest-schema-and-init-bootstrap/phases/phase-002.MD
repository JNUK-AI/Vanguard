# Phase 002: Project Bootstrap Model, Templates, and Proof

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `002` |
| Title | Project Bootstrap Model, Templates, and Proof |
| Covered Regions | `R2`, `R3` |
| Prerequisite Phases | `001` |
| Assigned Requirement Deltas | `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, `REQ-VG-014-03` |
| Status | `COMPLETED` |

## Objective

Split `init-project` starter template rendering into `vanguard/project_init_templates.py` and upgrade both `cpp23` and `python` scaffolds to satisfy full Vanguard verification gates out of the box. Prove bootstrap soundness with `Z3` `SMT` and promote `REQ-VG-014`, `REQ-VG-014-01`, and `REQ-VG-014-02` to `verified`.

## Entry Criteria

- Phase 001 exit criteria pass, including fail-closed manifest schema validation in `vanguard/config.py`.
- Baseline `python3 vanguard.py ste100 .`, `python3 vanguard.py dag .`, and `python3 vanguard.py code-standards .` pass.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-014-03` | `REQ-VG-014` | `R2` | Vanguard shall render C++23 and Python starter manifests, models, sources, and test suites satisfying Vanguard gates. | `vanguard/project_init_templates.py (new)` | `unit`, `integration`, `system`, `coverage`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-014` | Vanguard shall bootstrap new C++23 and Python repositories with uniform development standards and verification gates. | Vanguard shall bootstrap new C++23 and Python repositories with uniform development standards, test matrices, and verification gates. | Existing `init-project` `CLI` flags stay unchanged; generated starter repos gain complete gate configurations. |
| `REQ-VG-014-01` | Vanguard shall render starter manifests, build scripts, agent guides, and style configs for new repositories. | Vanguard shall assemble complete project file maps with schema-valid manifests, starter models, and TCB records. | Generated `vanguard.toml` passes Phase 001 schema validation; template strings move to `project_init_templates.py`. |
| `REQ-VG-014-02` | Vanguard shall scaffold repository directories, starter models, and Git hooks without overwriting existing files unless forced. | Vanguard shall scaffold repository directories, atomic starter models, and Git hooks without overwriting existing files unless forced. | Retains overwrite guard (`--force` required) and atomic starter models with parent and leaf decomposition. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-014`, `REQ-VG-014-01`, and `REQ-VG-014-02` `doc` blocks. Add `REQ-VG-014-03` under `REQ-VG-014` with direct `doc /* ... */` text and `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `attribute project_init_templatesDeps : String = "config";` and update `attribute project_initDeps : String = "config, config_schema, hooks, project_init_templates";` in `ModuleDagSpec`. Keep the module graph strictly acyclic.
- `models/sysml/vanguard_verification.sysml`: Promote `REQ-VG-014`, `REQ-VG-014-01`, and `REQ-VG-014-02` to `status = "verified"`. Add `@VerificationTrace` for `REQ-VG-014-03` at `status = "verified"` linked to `verification/smt/project_init_soundness.py`.
- `verification/TCB.md`: No change to Vanguard's own `TCB`. Generated consumer `verification/TCB.md` templates list `TCB_FILE:` for starter package markers such as `src/<slug>/__init__.py`.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines per function, `<= 5` parameters, `<= 4` nesting levels, and `<= 12` cyclomatic complexity). Keep each file at `<= 800` lines (`CC-009`) and each leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-002-01` | `ADD REQ-VG-014-03` | `vanguard/project_init_templates.py (new)` | `render_agents_md`, `render_cpp23_manifest_and_cmake`, `render_cpp23_sources`, `render_python_files`, `render_sysml_models`, `render_tcb_md` (`<= 8` symbols) | Add `@satisfies REQ-VG-014-03` to every top-level symbol. Render schema-valid `cpp23` and `python` `vanguard.toml` manifests (`[toolchain]`, `[sysml]`, `[traceability]`, `[granularity]`, `[dag]`, `[ste100]`, `[code_standards]`, `[commit_report]`, `[testing]` `library` profile, `[hooks]`, plus `[format]`, `[doxygen]`, `[coverage]` for `cpp23`), parent plus two-leaf `SysML` models (`REQ-<SLUG>-001`, `REQ-<SLUG>-001-01`, `REQ-<SLUG>-001-02`), `ModuleDagSpec` for both profiles, `TCB.md` entries, WebKit-formatted C++23 files, and Python starter module, tests, and fuzz harness. |
| `WP-002-02` | `MODIFY REQ-VG-014-01`, `MODIFY REQ-VG-014-02` | `vanguard/project_init.py (modified)` | `REQ-VG-014-01`: `_normalise_project_slug`, `build_project_files` (`<= 6` symbols); `REQ-VG-014-02`: `InitOptions`, `_write_scaffold_files`, `init_project`, `format_init_summary` (`<= 5` symbols) | Delegate rendering to `project_init_templates.py`. Preserve overwrite refusal without `--force` and Git hook installation. |
| `WP-002-03` | Proof (`R3`) | `verification/smt/project_init_soundness.py (new)` | `main` and guard builders (not in `impl_roots`) | Prove soundness (`unsat`), reachable valid `cpp23` and `python` models (`sat`), and single-guard mutants (`sat`) for overwrite protection, `TCB` coverage, leaf decomposition bounds (`<= 1` component, `<= 10` symbols, `>= 2` children), and `11`-discipline taxonomy closure (`8` executed plus `3` waived in `python`; `5` executed plus `6` waived in `cpp23`). |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | Existing tests in `tests/test_code_standards.py` | `REQ-VG-014-01`, `REQ-VG-014-02`, `REQ-VG-014-03` | Both `cpp23` and `python` bootstrap tests pass. |
| `integration` | Schema validation of rendered `vanguard.toml` via `load_config()` | `REQ-VG-014-01`, `REQ-VG-014-03` | Both profiles pass Phase 001 schema validation. |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | Acyclic `project_init -> project_init_templates -> config` edges. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, templates, docs | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New and modified Python files | Zero Clean Code or `CC-009` violations; both files `<= 800` lines. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/project_init_soundness.py` | `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, `REQ-VG-014-03` | Soundness `unsat`, `cpp23` and `python` models `sat`, all mutants `sat` within `<= 2 s` and `<= 128 MB` `RSS`. |
| Performance Budget | Timed `init-project` run for both profiles | `REQ-VG-014-02` | Wall time `<= 250 ms` and peak `RSS` `<= 32 MB`. |

Record phase-scoped deferral: full end-to-end bootstrapped `test-matrix` and `sysml-verify` execution runs in Phase 003.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Starter `vanguard.toml` drifts from Phase 001 schema definitions | High | Validate both rendered starter manifests directly through `validate_manifest_schema()` inside unit tests. |
| Starter C++23 files fail strict `clang-format` WebKit or `MISRA` checks | Medium | Run `format`, `code-standards`, and `clang++ -std=c++23 -Werror` on the generated `cpp23` workspace. |
| Starter `python` project omits `src/` on `sys.path` during test discovery | Medium | Add explicit `src/` import path handling inside generated `tests/test_core.py` and verify `unittest discover`. |

- **Rollback Strategy:** Revert `vanguard/project_init_templates.py`, `verification/smt/project_init_soundness.py`, the `vanguard/project_init.py` changes, and the Phase 002 `models/sysml/*.sysml` deltas together.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas for `REQ-VG-014`, `REQ-VG-014-01`, `REQ-VG-014-02`, and `REQ-VG-014-03` validate with zero errors.
- [x] `vanguard/project_init_templates.py` and `vanguard/project_init.py` stay `<= 800` lines with `<= 10` symbols per leaf.
- [x] Both rendered `cpp23` and `python` manifests pass Phase 001 schema validation.
- [x] `verification/smt/project_init_soundness.py` passes soundness (`unsat`), valid models (`sat`), and mutants (`sat`) within `SI` budgets.
- [x] `dag`, `ste100`, `code-standards`, and existing `unittest` suites pass with zero regressions.
