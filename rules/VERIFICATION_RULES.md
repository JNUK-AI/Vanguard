# Vanguard Shared Formal Verification Rules

Projects consuming Vanguard follow these baseline rules. Each repository configures exact paths, language flags, and opt-in strictness in `vanguard.toml`.

## Mandatory Rules

- **Model First:** Update `SysML` v2 models before changing implementation code. Add a `doc /* ... */` block to every `package` and `def`. Wire every `part`, `port`, and `action` definition to a usage.
- **Normative Citations:** Tag every `SysML` v2 `requirement` with `@NormativeRef` and link it to implementation, proofs, and tests with `@VerificationTrace`.
- **Zero Orphan Code:** Every implementation file traces to a requirement or a documented `TCB` assumption.
- **Formal Proofs and Vacuity Checks:** Pair state-transition logic with `Z3` `SMT`, `TLA+`/`TLC`, or `ESBMC` harnesses. Every `BMC` harness must fail under its vacuity probe macro.
- **Toolchain Pinning:** Keep `verification/toolchain.lock` current with `SHA-256` digests and exact versions.
- **WebKit Formatting:** Format all C and C++ files with `clang-format --dry-run --Werror`.
- **Doxygen Coverage:** Document every namespace, struct, class, enum, field, method, function, concept, type alias, and constant with `///` comments.
- **`ASD-STE100` Style:** Write active sentences of `<= 25` words (`<= 20` for procedural steps). Expand specialized acronyms on first use unless listed in the merged allowlist.
- **Sanitizers and Coverage:** Keep `ASan`/`UBSan`, bounded `libFuzzer`, and `gcov` thresholds green.
