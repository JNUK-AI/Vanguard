# Prevention Evidence Record

- **Escape ID:** `ESC-2027-003`
- **Prevention mechanism:** `BMC_MISSING_OVERFLOW_CHECK` (`require_bmc_overflow_checks`)
- **Positive fixture:** `tests/rule_corpus/bmc_overflow_ok.json`
- **Negative fixture:** `tests/rule_corpus/bmc_overflow_bad.json`
- **Verification command:** `python3 vanguard.py rule-test . --rule BMC_MISSING_OVERFLOW_CHECK`
- **Result:** `PASS`
