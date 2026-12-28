# Engineering Report: Capability Delegation

- **Date:** `2026-12-28`
- **Scope:** `61` non-report file(s), `+6251` / `-127` lines (`Delta = +6124` LOC)

## 1. Executive Summary

Vanguard now selects a local model from measured task results. Independent review and bounded fallback protect the caller. Both servers passed two new contracts. The router now approves nine routes.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["docs (38 files, +4733/-0)"]
    Commit --> S0
    S1["scripts (4 files, +530/-61)"]
    Commit --> S1
    S2["tests (7 files, +461/-23)"]
    Commit --> S2
    S3["data (8 files, +279/-39)"]
    Commit --> S3
    S4["models (2 files, +234/-3)"]
    Commit --> S4
    S5["(root) (2 files, +14/-1)"]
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

For equal delivery counts, divide assisted cloud tokens by baseline cloud tokens. Include each review and fallback. The Vanguard evidence trials on Herald give the following saving.

$$
S = 1 - \frac{76667}{152845} \approx 0.4984
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 6251 - 127 = 6124
$$

$$
\mu_L = 104.56\ \text{LOC/file}, \qquad \sigma_L = 138.45\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for capability-delegation](figures/2026-12-28-capability-delegation-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["docs", "scripts", "tests", "data", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 4740
    bar [4733, 591, 484, 318, 237, 15]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `docs` | 38 | +4733 | -0 | 4733 |
| `scripts` | 4 | +530 | -61 | 591 |
| `tests` | 7 | +461 | -23 | 484 |
| `data` | 8 | +279 | -39 | 318 |
| `models` | 2 | +234 | -3 | 237 |
| `(root)` | 2 | +14 | -1 | 15 |

## 5. Verification Evidence

The command `python3 -m unittest tests.test_development tests.test_local_delegate tests.test_local_agent_corpus tests.test_local_dispatch` returned zero. All 51 tests passed in 3.895 s. The [qualification report](../development-v3/README.md) records both services and the offline checks.

## 6. Risks, Limitations, and Trade-Offs

Both services failed rectangle picking. Codex retains that task. Four existing Workbench dependency findings remain open. Set `VANGUARD_LOCAL_AGENT=off` to stop local dispatch.
