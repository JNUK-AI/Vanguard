# Engineering Report: R5 1 Assurance Gates

- **Date:** `2026-12-26`
- **Scope:** `13` non-report file(s), `+902` / `-40` lines (`Delta = +862` LOC)

## 1. Executive Summary

This change adds opt-in correctness assurance gates to Vanguard for downstream `C++23` repositories. It introduces `MISRA-M23-041` lossy status collapse detection, `MISRA-M23-042` inclusive span overflow detection, `MISRA-M23-043` cross-module field mutation checks, and per-rule suppression caps.

It also adds stateful fuzz observer readback checks, unconditional error-acceptance guards, coverage floors, corpus paths, scoped unsigned-overflow ignorelists, per-mutator `BMC` coverage mode, a `cpp_stack_budget` driver, and an isolated `source_mutation` driver. All new policies default to disabled for backwards compatibility.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (8 files, +561/-37)"]
    Commit --> S0
    S1["tests (1 files, +249/-0)"]
    Commit --> S1
    S2["models (3 files, +90/-2)"]
    Commit --> S2
    S3["(root) (1 files, +2/-1)"]
    Commit --> S3
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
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

For each configured mutant $m \in M$, the isolated driver validates compilation success and requires a non-zero verification exit code $e_m \neq 0$:

$$
\forall m \in M,\ \text{build}(m) = 0 \land \text{check}(m) \neq 0
$$

Stack budget checks enforce $s_f \leq B_f$ across every static frame $f$ parsed from `-fstack-usage` output.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 902 - 40 = 862
$$

$$
\mu_L = 72.46\ \text{LOC/file}, \qquad \sigma_L = 75.44\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for r5-1-assurance-gates](figures/2026-12-26-r5-1-assurance-gates-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 600
    bar [598, 249, 92, 3]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 8 | +561 | -37 | 598 |
| `tests` | 1 | +249 | -0 | 249 |
| `models` | 3 | +90 | -2 | 92 |
| `(root)` | 1 | +2 | -1 | 3 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `unittest` | `tests.test_assurance_gates`, `misra`, `self_verification` | `0` | `42/42` tests passed (`5.1 s`) |
| `dag` | `vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `vanguard.py ste100 .` | `0` | `PASS` (`117` files, `1005` sentences) |
| `code-standards` | `vanguard.py code-standards .` | `0` | `PASS` (`python=83, findings=0`) |
| `test-matrix` | `vanguard.py test-matrix . build` | `0` | `PASS` (`11/11` categories, `11` gates) |
| `syster` & `trace` | `syster --no-stdlib` + zero-orphan audit | `0` | `2519` symbols, `114` requirements, `690` symbols traced |
| `Z3` `SMT` | `manifest_schema`, `code_standards`, `test_taxonomy` | `0` | `3/3` `PASS` |

## 6. Risks, Limitations, and Trade-Offs

Lexical `MISRA-M23-041` through `MISRA-M23-043` checks run rapidly without requiring `libclang` AST dumps on every rule, though complex macro expansions can evade regex matching. The `source_mutation` driver copies sources to temporary storage per mutant and scales linearly with mutant count. Every new check defaults to off so existing consumer manifests remain unaffected.
