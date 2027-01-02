# Engineering Report: Escape Triage Rules

- **Date:** `2027-01-02`
- **Scope:** `36` non-report file(s), `+674` / `-7` lines (`Delta = +667` LOC)

## 1. Executive Summary

This change adds three opt-in verification rules driven by Dreadnought escape records `ESC-2027-001` to `ESC-2027-005`.
`MISRA-M23-045` (`forbid_sentinel_only_enum_check`) flags parameter-rooted `::Invalid` comparisons on scoped enumerations lacking range, switch, validator, or enumerator guards.
`BMC_MISSING_OVERFLOW_CHECK` (`require_bmc_overflow_checks`, `bmc_overflow_waivers`) rejects unwaived `BMC` harnesses without `--overflow-check` when `bmc_overflow_check` is `false`.
`FUZZ_UNUSED_PROJECT_INCLUDE` (`forbid_unused_fuzz_includes`) rejects unused quoted project header includes across all configured fuzz targets.
The change updates `SysML` v2 requirements (`REQ-VG-005-11`, `REQ-VG-009-10`, `REQ-VG-013-28`, `298` total), escape records (`ESC-2027-002` to `ESC-2027-004`, `12` total), rule registry (`32` rules), corpus (`24/24` fixtures), rejection records, and unit tests.
All static, rule, escape, debt, and `433` unit tests pass (`11` skipped), and all new toggles default to `false`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (8 files, +195/-2)"]
    Commit --> S0
    S1["verification (7 files, +188/-1)"]
    Commit --> S1
    S2["tests (10 files, +145/-0)"]
    Commit --> S2
    S3["models (3 files, +88/-1)"]
    Commit --> S3
    S4["docs (7 files, +55/-0)"]
    Commit --> S4
    S5["(root) (1 files, +3/-3)"]
    Commit --> S5
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
    S4 --> Gate
    S5 --> Gate
```

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Developer or Agent
    participant Git as Git Hook or CI
    participant Gate as Vanguard Verification
    Dev->>Git: Stage changes and commit message
    Git->>Gate: Classify diff and validate report
    Gate-->>Git: PASS, EXEMPT, or FAIL verdict
    Git-->>Dev: Accept or block commit
```

## 3. Mathematical and Scientific Formulation

Each new opt-in rule maps to one `SysML` v2 leaf requirement and runs through Vanguard's existing validation pipeline without altering default consumer behaviour.
`assurance_debt.py` inventories `bmc_overflow_waivers` under `BMC_OVERFLOW_WAIVER:*`, and `rule_corpus.py` exercises all six new paired positive and negative fixtures inside temporary trees.

Let $F$ be the set of parsed `C++` functions, $H$ the set of `BMC` harnesses, and $T$ the set of fuzz targets.
The three opt-in predicates flag items if and only if:

$$
\text{flag}_{045}(f, e) \iff \text{param\_rooted}(e, f) \land \text{cmp\_invalid}(e) \land \neg\text{guarded}(e, f) \land \neg\text{exempt}(e)
$$

$$
\text{flag}_{\text{ovf}}(h) \iff \text{req\_ovf} \land \neg\text{global\_ovf} \land (h \notin W_{\text{ovf}}) \land (\texttt{"--overflow-check"} \notin \text{flags}(h))
$$

$$
\text{flag}_{\text{inc}}(t, u) \iff \text{forbid\_unused} \land u \in \text{project\_includes}(t) \land \text{refs}(t, u) = \emptyset
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 674 - 7 = 667
$$

$$
\mu_L = 18.92\ \text{LOC/file}, \qquad \sigma_L = 23.15\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for escape-triage-rules](figures/2027-01-02-escape-triage-rules-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "verification", "tests", "models", "docs", "(root)"]
    y-axis "Changed Lines" 0 --> 200
    bar [197, 189, 145, 89, 55, 6]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 8 | +195 | -2 | 197 |
| `verification` | 7 | +188 | -1 | 189 |
| `tests` | 10 | +145 | -0 | 145 |
| `models` | 3 | +88 | -1 | 89 |
| `docs` | 7 | +55 | -0 | 55 |
| `(root)` | 1 | +3 | -3 | 6 |

## 5. Verification Evidence

| Command | Exit Code | Result | Metric / Timing |
| :--- | ---: | :--- | :--- |
| `python3 vanguard.py dag .` | `0` | `PASS` | Acyclic DAG verified |
| `python3 vanguard.py ste100 .` | `0` | `PASS` | `267` files, `2063` sentences |
| `python3 vanguard.py code-standards .` | `0` | `PASS` | `python=181, cpp=0, findings=0` |
| `python3 vanguard.py escape-check .` | `0` | `PASS` | `12` records (`vanguard=8501c5468d19`) |
| `python3 vanguard.py rule-audit .` | `0` | `PASS` | `32` rules verified |
| `python3 vanguard.py rule-test .` | `0` | `PASS` | `24/24` paired fixtures |
| `python3 vanguard.py assurance-debt .` | `0` | `PASS` | `15` items, `blockers=0` |
| `python3 vanguard.py incident-policy . --check` | `0` | `PASS` | `status=current`, `skill_available=True` |
| `python3 -m unittest discover -s tests` | `0` | `PASS` | `433` tests (`11` skipped), `81.941 s` |
| `python3 vanguard.py test-matrix . build` | `1` | Partial | `unit_core` (`328`), `smoke_cli`, `integration_pipeline` (`104`), `system_e2e` (`16`) passed; `coverage_python` skipped `test_cpp_consumer.py` because `/usr/bin/clang-format` is absent (host provides `/usr/local/bin/clang-format`) |

## 6. Risks, Limitations, and Trade-Offs

- **`MISRA-M23-045` lexical scope:** Checks parameter-rooted `::Invalid` comparisons inside one function body without interprocedural dataflow tracking.
- **`BMC_MISSING_OVERFLOW_CHECK` flag scope:** Verifies `--overflow-check` flag configuration and waiver ownership rather than solver completion.
- **`FUZZ_UNUSED_PROJECT_INCLUDE` reference scope:** Checks lexical symbol references across directly included project headers rather than transitive call depth.
- **Rejected heuristics:** Modulo-clamped fuzz enum casts, two-valued enum branches, and domain geometry or state invariants stay covered by proofs and tests rather than syntactic rules.
- **Host test-matrix note:** `tests/test_cpp_consumer.py` checks `/usr/bin/clang-format`, causing `vanguard/doxygen_check.py` (untouched) to report `26.5%` line coverage (`min 45.0%`) in `coverage_python`.
- **Rollback strategy:** All three rule toggles default to `false`, so disabling any toggle restores prior behaviour without code changes.
