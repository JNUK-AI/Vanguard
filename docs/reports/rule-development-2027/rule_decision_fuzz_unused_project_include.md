# Rule Decision Record

- **Rule ID:** `FUZZ_UNUSED_PROJECT_INCLUDE`
- **Owner:** `vanguard-maintainers`
- **Origin escape:** `ESC-2027-004` (from Dreadnought `ESC-2027-005`)
- **Decision:** `ACCEPT`
- **Rationale:** Previously, `_check_target_module_calls` checked unused project includes only on `stateful_differential` fuzz targets. The opt-in `forbid_unused_fuzz_includes` toggle extends unused-include enforcement to every configured fuzz target.
- **Limitations:** The check validates direct header symbol references rather than call-graph depth.
