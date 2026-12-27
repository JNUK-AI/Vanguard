# Engineering Report: Escape Remediation Rules

- **Date:** `2026-12-27`
- **Scope:** `15` non-report file(s), `+631` / `-8` lines (`Delta = +623` LOC)

## 1. Executive Summary

This change adds seven escape-remediation rules to Vanguard and repairs `MISRA-M23-043` for chained pointer-member mutations. It extends `assurance-debt` to inventory proof waivers, suppression caps, and non-`STL` sanitiser ignorelists.

New opt-in flags add `SHARED_LEAF_SMT_PROOF`, `ENUM_COVERAGE_IN_FORMAL_MODEL`, `ABI_PART_UNBOUND`, `UNUSED_DAG_EDGE`, `UNCONNECTED_PORTS`, `UNSCANNED_SRC_ENTRYPOINTS`, and `STATEFUL_MUTATOR_DIFF_COVERAGE`. All new enforcement flags default to off for backwards compatibility. The rule registry now tracks `22` enforced rules, and all `266` unit tests pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (9 files, +335/-7)"]
    Commit --> S0
    S1["tests (5 files, +190/-0)"]
    Commit --> S1
    S2["verification (1 files, +106/-1)"]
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

For every bound `C++` enumeration $E_{\text{cpp}}$ with waiver set $W_{\text{enum}}$, formal model enumerator coverage requires:

$$
\forall e \in E_{\text{cpp}},\quad e \in E_{\text{model}} \lor e \in W_{\text{enum}}
$$

For each configured stateful module $m \in M_{\text{req}}$, the sanitiser gate requires a stateful differential fuzz target $f \in F_{\text{diff}}$ that includes module $m$.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 631 - 8 = 623
$$

$$
\mu_L = 42.60\ \text{LOC/file}, \qquad \sigma_L = 27.70\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for escape-remediation-rules](figures/2026-12-27-escape-remediation-rules-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification"]
    y-axis "Changed Lines" 0 --> 350
    bar [342, 190, 107]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 9 | +335 | -7 | 342 |
| `tests` | 5 | +190 | -0 | 190 |
| `verification` | 1 | +106 | -1 | 107 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `dag` | `python3 vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `python3 vanguard.py ste100 .` | `0` | `PASS` (`184` files, `1594` sentences) |
| `code-standards` | `CCACHE_DISABLE=1 python3 vanguard.py code-standards .` | `0` | `PASS` (`python=124`, `cpp=0`, `findings=0`) |
| `rule-audit` | `python3 vanguard.py rule-audit .` | `0` | `PASS` (`22` rules) |
| `rule-test` | `python3 vanguard.py rule-test .` | `0` | `PASS` (`4/4` fixtures) |
| `unittest` | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests` | `0` | `266` tests in `42.940 s` (`OK`, `skipped=3`) |

## 6. Risks, Limitations, and Trade-Offs

Lexical checks for `MISRA-M23-043` can miss mutations routed through aliased helper references across headers. Enumerator checks verify bounded enumerations, whereas continuous floating-point convergence still requires numeric boundary tests.

All new enforcement flags default to off so downstream manifests keep backwards compatibility. Revert this commit cleanly if an opt-in rule causes unexpected friction. Self-hosted `sysml-verify` inside `tools/vanguard/` requires local `syster` provisioning under `.cache/verify-tools/bin/syster`.
