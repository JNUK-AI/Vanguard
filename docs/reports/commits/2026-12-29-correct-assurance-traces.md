# Engineering Report: Correct Assurance Traces

- **Date:** `2026-12-29`
- **Scope:** `6` non-report file(s), `+67` / `-7` lines (`Delta = +60` LOC)

## 1. Executive Summary

Two requirements exceeded the limit of ten symbols per leaf. Vanguard now traces port connections and source coverage separately.
Six functions have new bindings. The assurance and proof hygiene tests passed. The detector logic stays unchanged.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Ports[Port checks] --> A[REQ-VG-041]
    Sources[Source coverage] --> B[REQ-VG-042]
    A --> Tests[Assurance tests]
    B --> Tests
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

Each original leaf transfers three functions to a dedicated requirement. The largest remaining binding count satisfies the limit.

$$
\max(12-3,11-3,3,3)=9\leq 10
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 67 - 7 = 60
$$

$$
\mu_L = 12.33\ \text{LOC/file}, \qquad \sigma_L = 11.69\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for correct-assurance-traces](figures/2026-12-29-correct-assurance-traces-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["models", "vanguard", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 60
    bar [56, 12, 4, 2]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `models` | 2 | +56 | -0 | 56 |
| `vanguard` | 2 | +6 | -6 | 12 |
| `verification` | 1 | +3 | -1 | 4 |
| `(root)` | 1 | +2 | -0 | 2 |

## 5. Verification Evidence

Run `python3 -m unittest tests.test_assurance_gates tests.test_proof_hygiene`.
All 33 tests passed in 1.083 s with exit code 0.
The earlier detector report now lists its verification commands.

## 6. Risks, Limitations, and Trade-Offs

The tests provide runtime evidence. They cannot prove that every composition has valid connections.
Keep the symbol bindings, verification traces and ownership table together during any revert.
