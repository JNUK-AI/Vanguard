# Prevention Evidence Record

- **Escape ID:** `ESC-2026-007`
- **Prevention mechanism:** `MISRA-M23-044` (`forbid_maybe_unused_call_discard`)
- **Positive fixture:** `tests/rule_corpus/maybe_unused_call_ok.cpp`
- **Negative fixture:** `tests/rule_corpus/maybe_unused_call_bad.cpp`
- **Verification command:** `python3 vanguard.py rule-test . --rule MISRA-M23-044`
- **Result:** `PASS`
