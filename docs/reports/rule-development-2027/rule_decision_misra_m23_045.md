# Rule Decision Record

- **Rule ID:** `MISRA-M23-045`
- **Owner:** `vanguard-maintainers`
- **Origin escape:** `ESC-2027-002` (from Dreadnought `ESC-2027-001`, `ESC-2027-002`, and `ESC-2027-005`)
- **Decision:** `ACCEPT`
- **Rationale:** Existing rules do not reject parameter checks that compare scoped enumerations only against `::Invalid`. The opt-in `forbid_sentinel_only_enum_check` toggle catches out-of-range bypasses while keeping downstream defaults unchanged.
- **Limitations:** The detector checks parameter-rooted comparisons inside one function body without interprocedural dataflow tracking.
