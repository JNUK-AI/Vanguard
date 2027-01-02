# Rule Decision Record

- **Rule ID:** `BMC_MISSING_OVERFLOW_CHECK`
- **Owner:** `vanguard-maintainers`
- **Origin escape:** `ESC-2027-003` (from Dreadnought `ESC-2027-003` and `ESC-2027-004`)
- **Decision:** `ACCEPT`
- **Rationale:** `bmc_overflow_check` defaults to `false` for compatibility, so harnesses silently skipped `--overflow-check`. The opt-in `require_bmc_overflow_checks` toggle enforces explicit flags or owned `bmc_overflow_waivers` tracked by `assurance-debt`.
- **Limitations:** The check verifies flag configuration and waiver ownership rather than solver completion.
