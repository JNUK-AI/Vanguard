# Engineering Report: Requirements Explorer

- **Date:** `2026-12-28`
- **Scope:** `55` non-report file(s), `+4918` / `-13` lines (`Delta = +4905` LOC)

## 1. Executive Summary

Engineers need to follow requirements through source and evidence without losing context.
The explorer connects typed links to an interactive scene with adjustable panes.
The browser test checked five direct bindings and 22 project checks.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (13 files, +1832/-10)"]
    Commit --> S0
    S1["models (2 files, +1036/-0)"]
    Commit --> S1
    S2["scripts (14 files, +806/-0)"]
    Commit --> S2
    S3["data (12 files, +627/-0)"]
    Commit --> S3
    S4["tests (10 files, +545/-2)"]
    Commit --> S4
    S5["(root) (4 files, +72/-1)"]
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

Each requirement or referenced file has one identifier. Each typed link has a source and target.
The pinned Centurion snapshot contains the following totals.

$$
|V| = 772 + 473 = 1245, \qquad |E| = 3680
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 4918 - 13 = 4905
$$

$$
\mu_L = 89.65\ \text{LOC/file}, \qquad \sigma_L = 148.98\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for requirements-explorer](figures/2026-12-28-requirements-explorer-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "models", "scripts", "data", "tests", "(root)"]
    y-axis "Changed Lines" 0 --> 1850
    bar [1842, 1036, 806, 627, 547, 73]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 13 | +1832 | -10 | 1842 |
| `models` | 2 | +1036 | -0 | 1036 |
| `scripts` | 14 | +806 | -0 | 806 |
| `data` | 12 | +627 | -0 | 627 |
| `tests` | 10 | +545 | -2 | 547 |
| `(root)` | 4 | +72 | -1 | 73 |

## 5. Verification Evidence

Run `python3 vanguard.py sysml-verify . build`. All eleven categories passed with no waivers.
Run `python3 -m tests.accept_explorer` for browser navigation and pane controls.
The isolated replay matched eight history cases on both backends.
Four reports and the evidence decision matched independent references.

## 6. Risks, Limitations, and Trade-Offs

The project map captures one verification run. Relationships without a run show gaps.
Keep Python available for comparison and recovery. The [migration record](../../../data/migration/v1/README.md) lists remaining dependencies.
