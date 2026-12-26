# Engineering Report: Bmc Mutator Fuzz Resilience Policies

- **Date:** `2026-12-26`
- **Scope:** `7` non-report file(s), `+278` / `-0` lines (`Delta = +278` LOC)

## 1. Executive Summary

This commit adds three opt-in verification hardening policies to Vanguard. It introduces `REQ-VG-005-08` for `BMC` mutator coverage, stateful differential fuzz target checks, and fault-injection resilience gate checks.

All three policies default to `false` so existing downstream consumers stay compatible. All `7` non-report files (`+278` lines) pass unit tests, `code-standards`, `dag`, `ste100`, and `test-matrix` cleanly.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (4 files, +160/-0)"]
    Commit --> S0
    S1["tests (1 files, +89/-0)"]
    Commit --> S1
    S2["models (2 files, +29/-0)"]
    Commit --> S2
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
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

Each policy enforces a boolean predicate over repository metadata and proof targets without weakening existing verification rules.

- `BMC` mutator coverage checks that each opted-in traced header has at least one mutating function called by its harness.
- Stateful differential fuzz checks enforce a loop, branch dispatch, invariant assertions, and `-runs=N` meeting `min_stateful_fuzz_runs`.
- Fault-injection resilience checks enforce live executed-test counting on opted-in `resilience` gates.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 278 - 0 = 278
$$

$$
\mu_L = 39.71\ \text{LOC/file}, \qquad \sigma_L = 31.00\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for bmc-mutator-fuzz-resilience-policies](figures/2026-12-26-bmc-mutator-fuzz-resilience-policies-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models"]
    y-axis "Changed Lines" 0 --> 160
    bar [160, 89, 29]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +160 | -0 | 160 |
| `tests` | 1 | +89 | -0 | 89 |
| `models` | 2 | +29 | -0 | 29 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `unittest` | `python3 -m unittest discover -s tests -v` | `0` | `187/187` passed (`3` skipped; `CCACHE_DISABLE=1` for clang AST tests) |
| `code-standards` | `python3 vanguard.py code-standards .` | `0` | `PASS` (`python=81, cpp=0, findings=0`) |
| `dag` | `python3 vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `python3 vanguard.py ste100 .` | `0` | `PASS` (`115` files, `1005` sentences) |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | `0` | `PASS` (`11/11` categories, `0` waivers) |
| `syster` / trace / hygiene | `validate_sysml_models` + `audit_zero_orphan_code` + `audit_proof_hygiene` | `0` | `PASS` (`111` requirements, `670` symbols, `0` orphans) |

## 6. Risks, Limitations, and Trade-Offs

`tools/vanguard/.cache/verify-tools` is absent in this checkout, so full pinned `sysml-verify` replay for `Z3` and `TLC` was not re-run. All three rules remain opt-in and revert cleanly as one commit on `main`.
