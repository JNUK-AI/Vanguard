# Engineering Report: Qualify Compiler Contracts V4

- **Date:** `2026-12-29`
- **Scope:** `20` non-report file(s), `+3714` / `-10` lines (`Delta = +3704` LOC)

## 1. Executive Summary

Compiler tasks need separate evidence for each model and task. Vanguard now validates five synthetic contracts and requires independent semantic review.
The qualification approved three routes. The evidence replay reproduced the routing decisions. The selected routes saved 49.90% of cloud tokens on paired inputs.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Request --> Approval
    Approval -->|Qualified| Local
    Local --> Validation
    Validation -->|Valid| Review
    Review -->|Pass| Proposal
    Approval -->|Unqualified| Orchestrator
    Validation -->|Invalid| Fallback
    Review -->|Fail| Fallback
    Fallback --> CodexChecks[Host checks and independent review]
    CodexChecks -->|Pass| Proposal
    CodexChecks -->|Fail| Orchestrator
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

Each qualified provider must pass six paired trials and three held-out trials. Each paired input must reduce cloud use after review and fallback.
For the selected routes, the measured saving was

$$
S = 1 - \frac{228448}{455996} \approx 0.4990.
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 3714 - 10 = 3704
$$

$$
\mu_L = 186.20\ \text{LOC/file}, \qquad \sigma_L = 303.25\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for qualify-compiler-contracts-v4](figures/2026-12-29-qualify-compiler-contracts-v4-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["docs", "tests", "scripts", "models", "data", "verification"]
    y-axis "Changed Lines" 0 --> 2710
    bar [2709, 316, 300, 260, 95, 34]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `docs` | 7 | +2709 | -0 | 2709 |
| `tests` | 2 | +316 | -0 | 316 |
| `scripts` | 2 | +292 | -8 | 300 |
| `models` | 2 | +260 | -0 | 260 |
| `data` | 3 | +95 | -0 | 95 |
| `verification` | 2 | +33 | -1 | 34 |
| `(root)` | 2 | +9 | -1 | 10 |

## 5. Verification Evidence

The [qualification evidence](../compiler-v4/README.md) includes a disconnected verification run.
The development checkout passed 413 tests in 95.472 s and all 11 test categories.
That checkout included separate changes to trace bindings and migration fixtures.
Use the following checks to verify the contracts and compare the replay with the saved approval.

```sh
python3 -m unittest tests.test_compiler_contracts
python3 -m tests.compiler_qualification audit docs/reports/compiler-v4 | cmp - data/local-agent/v4/approval.json
```

Both checks returned exit code 0.

## 6. Risks, Limitations, and Trade-Offs

Two fresh inputs needed Codex fallback after local validation failed. The sample cannot predict savings for general compiler work.
Keep unqualified tasks with the orchestrator. Set `VANGUARD_LOCAL_AGENT=off` to disable local dispatch.
