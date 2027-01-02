# Rule Decision Record

- **Rule ID:** `CPP-TS-001`
- **Owner:** `vanguard-maintainers`
- **Origin escape:** `ESC-2026-008`
- **Decision:** `ACCEPT`
- **Rationale:** Lock-order checks do not verify which lock protects each shared field. The opt-in `enforce_clang_thread_safety` toggle enables Clang `-Wthread-safety` diagnostics inside the `libclang` worker and maps warnings to project lines.
- **Limitations:** The rule requires Clang capability annotations on lock types and fields. It runs only under the `libclang` AST backend.
