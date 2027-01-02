# Rule Decision Record

- **Rule ID:** `MISRA-M23-044`
- **Owner:** `vanguard-maintainers`
- **Origin escape:** `ESC-2026-007`
- **Decision:** `ACCEPT`
- **Rationale:** `forbid_void_cast_calls` (`MISRA-M23-039`) checks void casts only. It ignores `[[maybe_unused]]` local variables initialised from fallible calls. The new opt-in `forbid_maybe_unused_call_discard` toggle closes this gap while preserving downstream defaults.
- **Limitations:** The lexical check matches single-line and trailing-equals declarations only. It does not perform full dataflow tracking for later reads.
