# Vanguard Shared Formal Verification Rules

Projects consuming Vanguard follow these baseline rules. Each repository configures exact paths, language flags, and opt-in strictness in `vanguard.toml`.

## Mandatory Rules

- **Model First:** Update `SysML` v2 models before changing implementation code. Add a `doc /* ... */` block to every `package` and `def`. Wire every `part`, `port`, and `action` definition to a usage.
- **Normative Citations:** Tag every `SysML` v2 `requirement` with `@NormativeRef` and link it to implementation, proofs, and tests with `@VerificationTrace`.
- **Zero Orphan Code:** Every implementation file traces to a requirement or a documented `TCB` assumption.
- **Requirement Granularity:** Write each requirement as one `shall` sentence of `<= 25` words with acyclic decomposition and leaf-only symbol bindings.
- **Formal Proofs and Vacuity Checks:** Pair state-transition logic with `Z3` `SMT`, `TLA+`/`TLC`, or `ESBMC` harnesses. Every `BMC` harness must fail under its vacuity probe macro.
- **Proof Hygiene and Semantic Linkage:** Reject silent returning `BMC` assumption macros, unwaived `--no-unwinding-assertions` flags, and unlinked `BMC` headers. Reject tautological `TLA+` invariants and missing liveness properties.
- **Bounded Solver Memory and Unwinding:** Add `// @esbmc-extra-flags: --unwind <K>` when loop or recursion bounds are not compile-time constants. Avoid filling byte buffers through `reinterpret_cast` before `__builtin_bit_cast`. Run manual `ESBMC` commands with `--memlimit` and `ulimit -v` caps.
- **Full-Spectrum Testing Matrix:** Satisfy `unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, and `accessibility` gates or record explicit waivers with rationale.
- **Executed-Test Closure:** Bind requirements with `testCategories` and `testTargets`. Reject zero-test runs and unexecuted targets.
- **Toolchain Pinning:** Keep `verification/toolchain.lock` current with `SHA-256` digests and exact versions.
- **WebKit Formatting:** Format all C and C++ files with `clang-format --dry-run --Werror`.
- **Doxygen Coverage:** Document every struct, class, enum, enumerator, field, method, function, template, concept, type alias, and constant with `///` comments.
- **`ASD-STE100`, British English, and SI Units:** Use active `ASD-STE100` sentences of `<= 25` words (`<= 20` procedural) in normative docs, `SysML` models, and Doxygen comments. Use British English and SI symbols. Expand specialised acronyms on first use unless listed in the merged allowlist. Commit engineering reports enforce British English and SI units without sentence-length caps.
- **Sanitisers and Coverage:** Keep `ASan`/`UBSan`, `require_all_glob` completeness, bounded `libFuzzer`, and aggregate and per-file `gcov` thresholds green with timeouts enabled. Wire `ctest`, `cpp_coverage`, and `cpp_sanitisers` in `[testing]` for C++ projects.
- **Commit Engineering Reports:** Include a versioned Markdown engineering report at `docs/reports/commits/YYYY-MM-DD-<slug>.md` for every substantive commit. Prefix each filename with today's ISO date and exclude time. Start with an Executive Summary, add diagrams and quantitative charts, and formulate findings with LaTeX mathematics. Chore-only paths, small trivial edits without substantive triggers, and justified `Report-Exempt` trailers are exempt.
- **Clean Code, OOP, and MISRA C++:2023:** Follow `rules/CODING_STANDARDS.md` across Python, C++23, and `VHDL` projects. Apply OOP with encapsulated state, Rule of Zero or Five, `const` defaults, obvious-only `auto`, `override`, `final`, and virtual base destructors. Align C++23 module folders with the `SysML` architecture (`ARCH-001`) and mirror directory paths with namespaces (`MISRA-M23-022`). Keep functions within `<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, and `<= 12` cyclomatic complexity. Keep source files within `<= 800` lines (`CC-009`). Enforce MISRA C++:2023 rules and annotate unavoidable C++23 conflicts with `// misra-cpp23-exempt: <RULE-ID> (<feature-key>) - <rationale>`.
- **`VHDL` and `FPGA` Verification:** Configure `vhdl_symbol_roots`, `vhdl_roots`, `vhdl_run_ghdl_lint`, `vhdl_run_vsg`, and `profile = "fpga"`. Execute `vhdl_ghdl` testbenches in isolated work directories. Reject unmet setup or hold timing and empty bitstreams in `fpga_benchmark`.
- **Manifest Schema Compliance:** Keep `vanguard.toml` free of unknown sections, unrecognised keys, alias conflicts, and invalid value types. Place downstream metadata inside `[custom]`.
- **Uniform Project Onboarding:** Bootstrap new repositories with `vanguard.py init-project <dir> --profile cpp23|python|vhdl --install-hooks` so every project shares identical rules, templates, and gates.
