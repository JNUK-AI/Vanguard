# Prevention Evidence Record

- **Escape ID:** `ESC-2027-004`
- **Prevention mechanism:** `FUZZ_UNUSED_PROJECT_INCLUDE` (`forbid_unused_fuzz_includes`)
- **Positive fixture:** `tests/rule_corpus/fuzz_unused_inc_ok.json`
- **Negative fixture:** `tests/rule_corpus/fuzz_unused_inc_bad.json`
- **Verification command:** `python3 vanguard.py rule-test . --rule FUZZ_UNUSED_PROJECT_INCLUDE`
- **Result:** `PASS`
