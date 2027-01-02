# Prevention Evidence Record

- **Escape ID:** `ESC-2027-002`
- **Prevention mechanism:** `MISRA-M23-045` (`forbid_sentinel_only_enum_check`)
- **Positive fixture:** `tests/rule_corpus/sentinel_enum_ok.cpp`
- **Negative fixture:** `tests/rule_corpus/sentinel_enum_bad.cpp`
- **Verification command:** `python3 vanguard.py rule-test . --rule MISRA-M23-045`
- **Result:** `PASS`
