# Engineering Report: Misra Rules And Assignment Alignment

- **Date:** `2026-12-24`
- **Scope:** `8` non-report file(s), `+808` / `-5` lines (`Delta = +803` LOC)

## 1. Executive Summary

This change resolves a `MISRA-M23-001` false positive on C-style casts spelled inside external macros such as `MAP_FAILED` in `<sys/mman.h>`. It also adds vertical assignment alignment (`CC-008`), unsafe implicit cast detection (`MISRA-M23-023`), logical operand parenthesisation (`MISRA-M23-024`), and extended `MISRA C++:2023` rules (`MISRA-M23-025` to `MISRA-M23-038`) in `vanguard/misra_extra.py`. Commented or advisory `else` endings and `[[fallthrough]]` annotations remain allowed. `SysML` models, documentation, and 109 automated tests pass `code-standards`, `ste100`, and `sysml-verify` with exit code `0`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (2 files, +489/-0)"]
    Commit --> S0
    S1["tests (1 files, +237/-0)"]
    Commit --> S1
    S2["models (2 files, +61/-3)"]
    Commit --> S2
    S3["rules (1 files, +19/-0)"]
    Commit --> S3
    S4["(root) (2 files, +2/-2)"]
    Commit --> S4
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
    S4 --> Gate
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

Every lexical check scans $N$ lines once in $O(N)$ time and $O(R)$ memory for the active assignment run length $R \le N$. Every `Clang` AST rule evaluates each visited node in $O(1)$ amortised time for local predicates or bounded subtree depth $D$ for `sizeof`, shadowing, and direct recursion checks.

For an assignment run $S = \{(l_k, c_k, w_k)\}_{k=1}^{m}$ at shared indentation depth with $m \ge m_{\min}$ (default $m_{\min} = 3$), the expected `=` column is:

$$
c^{*} = \max_{1 \le k \le m} (w_k + 1)
$$

A violation emits on line $l_k$ when $|\{c_1, \dots, c_m\}| > 1$ and $c_k \ne c^{*}$.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 808 - 5 = 803
$$

$$
\mu_L = 101.62\ \text{LOC/file}, \qquad \sigma_L = 113.83\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for misra-rules-and-assignment-alignment](figures/2026-12-24-misra-rules-and-assignment-alignment-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "rules", "(root)"]
    y-axis "Changed Lines" 0 --> 490
    bar [489, 237, 64, 19, 4]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 2 | +489 | -0 | 489 |
| `tests` | 1 | +237 | -0 | 237 |
| `models` | 2 | +61 | -3 | 64 |
| `rules` | 1 | +19 | -0 | 19 |
| `(root)` | 2 | +2 | -2 | 4 |

## 5. Verification Evidence

- `python3 -m unittest discover -s tests -v`: exit code `0` (`109` tests passed in `132 s`).
- `python3 vanguard.py code-standards .`: exit code `0` (`python=24`, `cpp=0`, `findings=0`).
- `python3 vanguard.py ste100 .`: exit code `0`.
- `python3 vanguard.py sysml-verify . build`: exit code `0` (`sysml_verify passed.`).

## 6. Risks, Limitations, and Trade-Offs

`MISRA-M23-023` skips non-negative `IntegerLiteral` initialisers to avoid noise on idioms like `size_t n = 0`. `MISRA-M23-034` checks `noexcept(false)` on destructors because C++11+ destructors are implicitly `noexcept`. Lexical checks for `if-else-if` chains and `switch` fallthrough operate line-by-line on masked text and honour `misra-cpp23-exempt` directives. Rollback requires reverting this single commit.
