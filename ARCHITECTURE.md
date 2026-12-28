# Vanguard Architecture

Vanguard is a config-driven formal verification and quality-gate suite for `SysML` v2 projects. It uses only Python 3.11+ standard library modules and orchestrates external tools with fail-closed exit semantics.

## Design Goals

- **Config-Driven:** Projects configure roots, strictness flags, proof directories, test profiles, Git hook gates, and style rules in `vanguard.toml`.
- **Fail-Closed:** Every verification error aborts the pipeline with a non-zero exit code. No partial failure transitions to `PASS`.
- **Self-Hosting:** Vanguard checks its `SysML` models, traceability, AST symbols, `Z3` proofs, `TLA+` model, eleven test disciplines, British English, and SI units.
- **Portable Tooling:** `verification/toolchain.lock` resolves pinned binaries and digests relative to `${VANGUARD_TOOLS_DIR}` (default `.cache/verify-tools`).

## Fail-Closed `sysml-verify` Pipeline

`vanguard/cli.py` executes these stages in strict sequence (modelled in `verification/tla/VanguardGatePipeline.tla`):

```text
INIT
  -> toolchain.lock SHA-256 & version pin check
  -> SysML v2 validation (syster or syside, optional LSP)
  -> Declarative ABI refinement check (C++ enums, constexpr, sizeof, offsetof, optional extra_abi_checks hook)
  -> @NormativeRef / @VerificationTrace bijection + granularity + direct docs + wired defs + hygiene
  -> Strict zero-orphan-code audit (files, TCB paths, AST symbols, leaf fan-out, component binding, post-trace hooks)
  -> Proof hygiene & semantic header-linkage audit (BMC assumptions/inputs/waivers/includes, TLA+ tautologies/liveness)
  -> Z3 SMT proofs (+ optional per-requirement obligation coverage)
  -> TLA+ / TLC model checks
  -> ESBMC bounded model checks + mandatory vacuity probes
  -> Executed-proof closure check
  -> Full-spectrum test matrix (11 disciplines, budgets, timeouts, waivers) + executed-test closure
  -> Optional code-standards & HEAD commit-report enforcement gates
  -> Report & traceability matrix emission (PASS)
```

Any stage failure transitions immediately to `FAIL` and returns exit status `1`.

## Repository and Module Map

| Layer | Files | Responsibility |
| :--- | :--- | :--- |
| Entry & Config | `vanguard.py`, `vanguard/__init__.py`, `vanguard/cli.py`, `vanguard/config.py`, `vanguard/config_schema.py`, `vanguard/config_schema_tables.py`, `vanguard/hooks.py` | CLI dispatch, fail-closed `vanguard.toml` schema tables and validation, optional project hooks, manifest-driven Git hook dispatch, and hook installation. |
| Formal Gates | `vanguard/toolchain.py`, `vanguard/sysml.py`, `vanguard/traceability.py`, `vanguard/traceability_audit.py`, `vanguard/traceability_granularity.py`, `vanguard/vhdl_parser.py`, `vanguard/abi.py`, `vanguard/proofs.py`, `vanguard/proof_hygiene.py`, `vanguard/smt_hygiene.py`, `verification/check_obligation.py` | Tool pinning, comment-safe `SysML` v2 checks, traceability, `VHDL` symbol audits, granularity and orphan checks, ABI equivalence, proof hygiene, and bounded proof runners. |
| Testing Matrix | `vanguard/test_matrix.py`, `vanguard/test_matrix_drivers.py`, `vanguard/test_matrix_audit.py`, `vanguard/test_matrix_runtime.py`, `vanguard/assurance_drivers.py`, `vanguard/mutation_control.py`, `vanguard/svg_accessibility.py`, `vanguard/python_coverage.py`, `vanguard/vhdl_drivers.py` | Eleven-discipline taxonomy, domain profiles including `fpga`, waivers, isolated `wait4` budgets, `GHDL` simulation, `FPGA` benchmarks, coverage, provenance, and closure. |
| Evidence & Environments | `vanguard/release_assurance.py`, `vanguard/evidence_schema.py`, `vanguard/evidence_identity.py`, `vanguard/environment_identity.py`, `vanguard/environment_workspace.py`, `vanguard/environment_runner.py`, `vanguard/environment_compare.py`, `containers/` | Typed release bundles, multi-provider coverage adapters, canonical reproducibility splits, offline disposable `OCI` runners, and toolchain upgrade comparators. |
| Assurance & Portfolio | `vanguard/escape_registry.py`, `vanguard/rule_registry.py`, `vanguard/adjudication.py`, `vanguard/rule_corpus.py`, `vanguard/assurance_history.py`, `vanguard/rule_promotion.py`, `vanguard/consumer_portfolio.py`, `vanguard/change_impact.py`, `vanguard/assurance_debt.py` | Defect escape validation, rule ownership audits, corpus fixtures, adjudication buckets, immutable metrics, promotions, overlays, impact fallback, and debt expiry checks. |
| Quality Gates | `vanguard/format_check.py`, `vanguard/doxygen_check.py`, `vanguard/ste100_check.py`, `vanguard/ste100_prose.py`, `vanguard/ste100_uk_si.py`, `vanguard/coverage_check.py`, `vanguard/sanitisers_check.py`, `vanguard/dag_check.py`, `vanguard/commit_report.py`, `vanguard/commit_report_validate.py`, `vanguard/commit_report_scaffold.py`, `vanguard/code_standards.py`, `vanguard/code_standards_misra.py`, `vanguard/code_standards_const.py`, `vanguard/cpp_parser.py`, `vanguard/clang_ast.py`, `vanguard/misra_extra.py`, `vanguard/libclang_abi.py`, `vanguard/libclang_ast.py`, `vanguard/libclang_rules.py`, `vanguard/vhdl_standards.py`, `vanguard/vhdl_standards_extra.py`, `vanguard/vhdl_external.py` | WebKit formatting, Doxygen AST coverage, `ASD-STE100`, British English, SI units, `gcov`, `ASan`/`UBSan`/`libFuzzer`, `DAG` isolation, commit reports, Clean Code, `libclang`, `MISRA` C++:2023, and `VHDL` standards. |
| Consumer Assets | `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, `data/acronym-allowlist.json`, `templates/`, `rules/VERIFICATION_RULES.md`, `rules/CODING_STANDARDS.md`, `.agents/skills/`, `vanguard/project_init.py`, `vanguard/project_init_templates.py`, `vanguard/project_init_vhdl.py` | Shared metadata definitions, CTest registration, base allowlist, formatter/tidy/doc/hook/report templates, baseline rules, 16 agent skills, and C++23, Python, and `VHDL` bootstrappers. |
| Offline Workbench | `vanguard/workbench_model.py`, `vanguard/workbench_trace.py`, `vanguard/workbench_editor.py`, `vanguard/workbench_validate.py`, `vanguard/workbench_api.py`, `vanguard/workbench_server.py`, `vanguard/workbench_assets/` | Offline `SysML` v2 graph indexing, read-only source `@satisfies` inspection, atomic edits, live overlay validation, loopback `HTTP` server, and zero-build web interface. |
| Self-Verification | `models/sysml/`, `verification/TCB.md`, `verification/toolchain.lock`, `verification/escapes/`, `verification/rules/`, `verification/smt/`, `verification/tla/`, `scripts/provision_tools.py`, `tests/`, `docs/plans/`, `docs/reports/commits/` | Level 1 self-hosting models, TCB boundary, pinned tool lock, escape and rule registries, 20 `Z3` proofs, `TLA+` spec, provisioner, tests, plans, and commit reports. |

## Strict Zero-Orphan-Code Traceability

Vanguard enforces five traceability layers when configured in `vanguard.toml`:

1. **Bidirectional Bijection:** Every requirement carries `@NormativeRef` and `@VerificationTrace`. Every `@VerificationTrace` maps to a known requirement ID.
2. **File-Level Coverage:** Every file under `impl_roots` matches a requirement `component` or an entry in `verification/TCB.md`. With `strict_tcb_paths = true`, every listed `TCB` path must exist.
3. **AST Symbol-Level Audit:** Every top-level function, class, and method under `python_symbol_roots` carries `@satisfies <REQ-ID>`. C++ consumers use Doxygen XML. `VHDL` consumers configure `vhdl_symbol_roots` for entity, architecture, package, function, and procedure comments.
4. **Component Binding:** With `strict_symbol_component_match = true`, every cited requirement must own the file containing that symbol or inline citation.
5. **Requirement Granularity:** With `[granularity] enabled = true`, Vanguard checks single-`shall` atomicity, acyclic decomposition, leaf-only symbol binding, and leaf fan-out caps.

## Full-Spectrum Testing Matrix

`vanguard/test_matrix.py` enforces eleven canonical categories: `unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, and `accessibility`. Standard-library drivers cover `command`, `ctest`, `cpp_coverage`, `cpp_sanitisers`, `python_unittest`, `python_coverage`, `python_fuzz`, `static_security`, `structured_report`, `cli_ux_a11y`, `vhdl_ghdl`, and `fpga_benchmark`. Profiles include `fpga`. Every subprocess runs with a mandatory timeout, wall-time and `RSS` budget checks, and zero-test rejection.

## Scoped Model Checks

The `per_requirement` option selects [the symbolic driver](verification/check_obligation.py) for each project proof module.
The pinned interpreter runs the driver outside the standard library package.
The driver checks the following conditions under the same assumptions.

| Query | Required result |
| :--- | :--- |
| `domain AND NOT claim` | `unsat` |
| `domain AND claim AND witness` | `sat` |
| `domain AND claim AND NOT mutant` | `sat` |

The runner checks the module name and docstring against the requirement ID and `proofScope`.
Each trace needs a distinct module. The runner rejects extra modules.
The report contains replayable queries and both concrete models.
Review each abstraction against the source code and runtime tests.

## Formal Proofs and TCB Boundary

Twenty `Z3` `SMT` scripts verify core gate invariants with both soundness (`unsat`) and non-vacuity (`sat` valid model and `sat` mutant) checks:

- `toolchain_pin_soundness.py`: Rejects missing, tampered, or wrong-version tools.
- `traceability_orphan_soundness.py`: Enforces file coverage, trace bijection, executed-proof closure, and symbol component binding.
- `requirement_granularity_soundness.py`: Enforces single-`shall` atomicity, acyclic decomposition, leaf-only symbol binding, and leaf fan-out caps.
- `abi_refinement_soundness.py`: Proves bidirectional key-set and value equality plus derived `add`/`sub` constants.
- `proof_vacuity_soundness.py`: Rejects vacuous `BMC` harnesses and crashes lacking `VERIFICATION FAILED`.
- `proof_hygiene_soundness.py`: Rejects unsound `BMC` assumption macros, unwaived unwinding flags, unlinked headers, and weak `TLA+` specs.
- `dag_isolation_soundness.py`: Proves per-edge `DAG` compliance eliminates 2-cycles and 3-cycles and blocks forbidden single or array library includes.
- `test_taxonomy_soundness.py`: Rejects unwaived omissions, vacuous zero-test gates, unjustified waivers, and unexecuted requirement test bindings.
- `commit_report_soundness.py`: Rejects substantive commits lacking valid scientific reports, substantive triggers disguised as chores, and incomplete report structures.
- `code_standards_soundness.py`: Rejects unexempted MISRA C++:2023 violations, unregistered C++23 exemptions, unjustified rationales, and unsuppressed Clean Code breaches.
- `manifest_schema_soundness.py`: Rejects unknown manifest tables, non-table sections, unrecognised keys outside `[custom]`, alias conflicts, and value-type mismatches.
- `project_init_soundness.py`: Enforces valid `cpp23`, `python`, and `vhdl` bootstrap profiles, schema-valid manifests, `TCB` coverage, leaf fan-out caps, 11-discipline taxonomy closure, and overwrite guards.
- `vhdl_verification_soundness.py`: Enforces fail-closed `VHDL` schema validity, zero-orphan symbols, `RTL` and linter checks, non-vacuous `GHDL` simulation, timing closure, `LUT` caps, and `Fmax` floors.
- `workbench_safety_soundness.py`: Rejects unsafe `.sysml` writes, symlink escapes, stale `SHA256` digests, read-only mutations, invalid tokens, and bodies over 4 megabytes (MB).
- `evidence_integrity_soundness.py`: Rejects missing mandatory gates, untyped counters, stale provenance, mismatched run manifests, and misclassified mutation outcomes.
- `environment_policy_soundness.py`: Rejects unpinned images, mismatched platforms, recursive container launches, silent native fallbacks, and proof regressions.
- `escape_rule_lifecycle_soundness.py`: Rejects premature escape closures, `ESC-UNKNOWN` closures, colliding rule namespaces, unknown owners, and unverified rule promotions.
- `effectiveness_history_soundness.py`: Rejects unrelated corpus diagnostics, missing legitimate controls, conflicting duplicate observations, zero-denominator availability, and ungated enforcement promotions.
- `portfolio_debt_soundness.py`: Rejects mutated gitlinks, unsegregated synthetic metrics, skipped fallback gates on unresolved edges, and expired mandatory exceptions.

`verification/tla/VanguardGatePipeline.tla` proves `TypeOK`, `SoundPassInvariant`, `FailClosedInvariant`, and `Termination` across all twelve pipeline stages. See [verification/TCB.md](verification/TCB.md) for the exact Trusted Computing Base (`TCB`) boundary and Level 1 soundness limits.
