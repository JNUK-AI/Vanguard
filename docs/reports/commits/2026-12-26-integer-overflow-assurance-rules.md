# Engineering Report: Integer Overflow Assurance Rules

- **Date:** `2026-12-26`
- **Scope:** `6` non-report file(s), `+136` / `-14` lines (`Delta = +122` LOC)

## 1. Executive Summary

This commit adds three opt-in integer-overflow assurance checks to Vanguard: `require_unsigned_overflow_sanitiser`, `bmc_overflow_check` / `bmc_unsigned_overflow_check`, and `MISRA-M23-040` (`forbid_overflow_prone_ceil_div`).

All checks default to `false` so downstream consumers stay compatible. All `6` non-report files (`+136` / `-14` lines) pass `unittest`, `dag`, `ste100`, `code-standards`, and `test-matrix` cleanly.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (5 files, +75/-11)"]
    Commit --> S0
    S1["tests (1 files, +61/-3)"]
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

Standard `-fsanitize=undefined` skips unsigned wrap-around modulo $2^{64}$, while `(a + b - 1) / b` wraps when `a + b` exceeds the integer width. The overflow-safe identity avoids that addition:

$$
\left\lceil \frac{a}{b} \right\rceil = \left\lfloor \frac{a}{b} \right\rfloor + \begin{cases} 1 & \text{if } a \bmod b \neq 0 \\ 0 & \text{otherwise} \end{cases}
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 136 - 14 = 122
$$

$$
\mu_L = 25.00\ \text{LOC/file}, \qquad \sigma_L = 19.84\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for integer-overflow-assurance-rules](figures/2026-12-26-integer-overflow-assurance-rules-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests"]
    y-axis "Changed Lines" 0 --> 90
    bar [86, 64]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 5 | +75 | -11 | 86 |
| `tests` | 1 | +61 | -3 | 64 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `unittest` | `python3 -m unittest discover -s tests -v` | `0` | `189/189` passed (`3` skipped) |
| `dag` | `python3 vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `python3 vanguard.py ste100 .` | `0` | `PASS` (`115` files, `1005` sentences) |
| `code-standards` | `python3 vanguard.py code-standards .` | `0` | `PASS` (`python=81, cpp=0, findings=0`) |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | `0` | `PASS` (`11/11` categories, `0` waivers) |

## 6. Risks, Limitations, and Trade-Offs

Cryptographic code that intentionally wraps unsigned arithmetic opts out locally with compiler sanitiser attributes or `// clean-allow: MISRA-M23-040`. `tools/vanguard/.cache/verify-tools` is absent in this checkout, so full pinned `sysml-verify` replay was not re-run.
