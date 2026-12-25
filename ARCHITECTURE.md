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
  -> Declarative ABI refinement check (C++ enums, constexpr, sizeof, offsetof)
  -> @NormativeRef / @VerificationTrace bijection + granularity + direct docs + wired defs + hygiene
  -> Strict zero-orphan-code audit (files, TCB paths, AST symbols, leaf fan-out, component binding)
  -> Z3 SMT proofs
  -> TLA+ / TLC model checks
  -> ESBMC bounded model checks + mandatory vacuity probes
  -> Full-spectrum test matrix (11 disciplines, budgets, timeouts, waivers)
  -> Executed-proof & executed-test closure checks
  -> Report & traceability matrix emission (PASS)
```

Any stage failure transitions immediately to `FAIL` and returns exit status `1`.

## Repository and Module Map

| Layer | Files | Responsibility |
| :--- | :--- | :--- |
| Entry & Config | `vanguard.py`, `vanguard/__init__.py`, `vanguard/cli.py`, `vanguard/config.py`, `vanguard/config_schema.py`, `vanguard/hooks.py` | CLI dispatch, fail-closed `vanguard.toml` schema validation and loading, optional project hooks, manifest-driven Git hook dispatch, and hook installation. |
| Formal Gates | `vanguard/toolchain.py`, `vanguard/sysml.py`, `vanguard/traceability.py`, `vanguard/abi.py`, `vanguard/proofs.py` | Tool pinning, comment-safe `SysML` v2 checks, traceability/orphan audits, ABI equivalence, bounded proof runners (`RLIMIT_AS`, `-Xmx`, `--memlimit`, timeouts). |
| Testing Matrix | `vanguard/test_matrix.py` | Eleven-discipline taxonomy, domain profiles, waivers, resource budgets, 10 stdlib drivers, executed-test closure. |
| Quality Gates | `vanguard/format_check.py`, `vanguard/doxygen_check.py`, `vanguard/ste100_check.py`, `vanguard/coverage_check.py`, `vanguard/sanitisers_check.py`, `vanguard/dag_check.py`, `vanguard/commit_report.py`, `vanguard/code_standards.py`, `vanguard/misra_extra.py`, `vanguard/libclang_ast.py`, `vanguard/libclang_rules.py` | WebKit formatting, Doxygen AST coverage, `ASD-STE100`, British English, SI units, `gcov`, `ASan`/`UBSan`/`libFuzzer`, module `DAG` isolation, commit reports, Clean Code, native `libclang` AST analysis, and MISRA C++:2023. |
| Consumer Assets | `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, `data/acronym-allowlist.json`, `templates/`, `rules/VERIFICATION_RULES.md`, `rules/CODING_STANDARDS.md`, `vanguard/project_init.py`, `vanguard/project_init_templates.py` | Shared metadata definitions, CTest registration, base allowlist, formatter/tidy/doc/hook/report templates, baseline rules, and full-fidelity project bootstrapper. |
| Self-Verification | `models/sysml/`, `verification/TCB.md`, `verification/toolchain.lock`, `verification/smt/`, `verification/tla/`, `scripts/provision_tools.py`, `tests/` | Level 1 self-hosting models, TCB boundary, pinned tool lock, 12 `Z3` proofs, `TLA+` spec, provisioner, and compiled C++23 and Python tests. |

## Strict Zero-Orphan-Code Traceability

Vanguard enforces five traceability layers when configured in `vanguard.toml`:

1. **Bidirectional Bijection:** Every requirement carries `@NormativeRef` and `@VerificationTrace`. Every `@VerificationTrace` maps to a known requirement ID.
2. **File-Level Coverage:** Every file under `impl_roots` matches a requirement `component` or an entry in `verification/TCB.md`. With `strict_tcb_paths = true`, every listed `TCB` path must exist.
3. **AST Symbol-Level Audit:** Every top-level function, class, and method under `python_symbol_roots` carries `@satisfies <REQ-ID>` in its docstring. C++ consumers get equivalent checking with Doxygen XML.
4. **Component Binding:** With `strict_symbol_component_match = true`, every cited requirement must own the file containing that symbol or inline citation.
5. **Requirement Granularity:** With `[granularity] enabled = true`, Vanguard checks single-`shall` atomicity, acyclic decomposition, leaf-only symbol binding, and leaf fan-out caps.

## Full-Spectrum Testing Matrix

`vanguard/test_matrix.py` enforces eleven canonical categories: `unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, and `accessibility`. Standard-library drivers cover `command`, `ctest`, `cpp_coverage`, `cpp_sanitisers`, `python_unittest`, `python_coverage`, `python_fuzz`, `static_security`, `structured_report`, and `cli_ux_a11y`. Every subprocess runs with a mandatory timeout, wall-time and `RSS` budget checks, and zero-test rejection.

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

Twelve `Z3` `SMT` scripts verify core gate invariants with both soundness (`unsat`) and non-vacuity (`sat` valid model and `sat` mutant) checks:

- `toolchain_pin_soundness.py`: Rejects missing, tampered, or wrong-version tools.
- `traceability_orphan_soundness.py`: Enforces file coverage, trace bijection, executed-proof closure, and symbol component binding.
- `requirement_granularity_soundness.py`: Enforces single-`shall` atomicity, acyclic decomposition, leaf-only symbol binding, and leaf fan-out caps.
- `abi_refinement_soundness.py`: Proves bidirectional key-set and value equality plus derived `add`/`sub` constants.
- `proof_vacuity_soundness.py`: Rejects vacuous `BMC` harnesses and crashes lacking `VERIFICATION FAILED`.
- `proof_hygiene_soundness.py`: Rejects unsound `BMC` assumption macros, unwaived unwinding flags, unlinked headers, and weak `TLA+` specs.
- `dag_isolation_soundness.py`: Proves per-edge `DAG` compliance eliminates 2-cycles and 3-cycles and blocks forbidden library includes.
- `test_taxonomy_soundness.py`: Rejects unwaived omissions, vacuous zero-test gates, unjustified waivers, and unexecuted requirement test bindings.
- `commit_report_soundness.py`: Rejects substantive commits lacking valid scientific reports, substantive triggers disguised as chores, and incomplete report structures.
- `code_standards_soundness.py`: Rejects unexempted MISRA C++:2023 violations, unregistered C++23 exemptions, unjustified rationales, and unsuppressed Clean Code breaches.
- `manifest_schema_soundness.py`: Rejects unknown manifest tables, non-table sections, unrecognised keys outside `[custom]`, alias conflicts, and value-type mismatches.
- `project_init_soundness.py`: Enforces valid bootstrap profiles, schema-valid manifests, `TCB` coverage, leaf fan-out caps, library discipline closure, and overwrite guards.

`verification/tla/VanguardGatePipeline.tla` proves `TypeOK`, `SoundPassInvariant`, `FailClosedInvariant`, and `Termination` including `TEST_MATRIX`. See [verification/TCB.md](verification/TCB.md) for the exact Trusted Computing Base (`TCB`) boundary and Level 1 soundness limits.
