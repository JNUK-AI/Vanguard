# Engineering Report: Void Cast Ndebug Waiver Cap

- **Date:** `2026-12-26`
- **Scope:** `6` non-report file(s), `+85` / `-6` lines (`Delta = +79` LOC)

## 1. Executive Summary

This commit adds three reusable assurance checks to Vanguard: `MISRA-M23-039` (`forbid_void_cast_calls`), `forbid_ndebug_in_sanitisers` with exact equality assertions for stateful differential fuzz targets, and `max_bmc_mutator_waivers`.

All checks stay opt-in so downstream consumers remain compatible. All `6` non-report files (`+85` / `-6` lines) pass `unittest`, `dag`, `ste100`, `code-standards`, and `test-matrix` cleanly.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (5 files, +59/-4)"]
    Commit --> S0
    S1["tests (1 files, +26/-2)"]
    Commit --> S1
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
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

Each rule enforces a deterministic gate over source text, compiler flags, or waiver counts:

- `MISRA-M23-039` flags C and C++ void-cast calls when `forbid_void_cast_calls = true`.
- `forbid_ndebug_in_sanitisers = true` rejects `-DNDEBUG` flags in sanitiser and fuzz builds.
- `max_bmc_mutator_waivers` bounds active `bmc_mutator_waivers` entries by integer comparison.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 85 - 6 = 79
$$

$$
\mu_L = 15.17\ \text{LOC/file}, \qquad \sigma_L = 10.32\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for void-cast-ndebug-waiver-cap](figures/2026-12-26-void-cast-ndebug-waiver-cap-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests"]
    y-axis "Changed Lines" 0 --> 70
    bar [63, 28]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 5 | +59 | -4 | 63 |
| `tests` | 1 | +26 | -2 | 28 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `unittest` | `python3 -m unittest discover -s tests -v` | `0` | `188/188` passed (`3` skipped) |
| `dag` | `python3 vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `python3 vanguard.py ste100 .` | `0` | `PASS` (`115` files, `1005` sentences) |
| `code-standards` | `python3 vanguard.py code-standards .` | `0` | `PASS` (`python=81, cpp=0, findings=0`) |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | `0` | `PASS` (`11/11` categories, `0` waivers) |

## 6. Risks, Limitations, and Trade-Offs

`MISRA-M23-039` operates on masked source lines and honours `// clean-allow: MISRA-M23-039` suppressions for deliberate best-effort rollback paths. `tools/vanguard/.cache/verify-tools` is absent in this checkout, so full pinned `sysml-verify` replay was not re-run.
