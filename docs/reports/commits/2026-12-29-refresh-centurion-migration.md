# Engineering Report: Refresh Centurion Migration

- **Date:** `2026-12-29`
- **Scope:** `3` non-report file(s), `+10` / `-10` lines (`Delta = +0` LOC)

## 1. Executive Summary

The migration fixture used earlier Centurion dashboard results. This refresh aligns the input records, expected totals and reference table.
The dashboard records 254 additional passes and zero crashes. Both migration tests passed against the sibling projects.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Dashboard[Centurion dashboard] --> Reference[Reference totals]
    Inputs[Migration inputs] --> Runner[Warspite]
    Runner --> Compare[Compare totals]
    Reference --> Compare
    Expected[Expected totals] --> Compare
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

The total number of cases stays constant. The failure count includes crashes.

$$
4798+11658=5052+11404=16456
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 10 - 10 = 0
$$

$$
\mu_L = 6.67\ \text{LOC/file}, \qquad \sigma_L = 4.11\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for refresh-centurion-migration](figures/2026-12-29-refresh-centurion-migration-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["data"]
    y-axis "Changed Lines" 0 --> 20
    bar [20]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `data` | 3 | +10 | -10 | 20 |

## 5. Verification Evidence

Run `python3 -m unittest tests.test_migration`.
Both tests passed in 13.264 s with exit code 0. The migration check matched the reference totals and rejected the mutant.

## 6. Risks, Limitations, and Trade-Offs

These totals describe the saved dashboard. A new compiler run can produce different results.
Refresh or revert the inputs, expected output and reference table together.
