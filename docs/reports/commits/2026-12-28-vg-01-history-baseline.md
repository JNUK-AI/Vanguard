# Engineering Report: VG-01 History Baseline

- **Date:** `2026-12-28`
- **Scope:** `10` non-report file(s), `+1044` / `-1` lines (`Delta = +1043` LOC)

## 1. Executive Summary

The Warspite pilot needs a repeatable comparison with the Python assurance history command.
This change captures eight reference cases and checks process output, file effects and report measures.
All four regression tests passed.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["data (3 files, +762/-0)"]
    Commit --> S0
    S1["models (2 files, +144/-0)"]
    Commit --> S1
    S2["scripts (1 file, +68/-0)"]
    Commit --> S2
    S3["tests (1 file, +65/-0)"]
    Commit --> S3
    S4["(root) (3 files, +5/-1)"]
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

Five cases succeed and three return errors.
The replay compares each result with the complete reference, including the directory state and file contents.

$$
N_{cases}=5+3=8
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 1044 - 1 = 1043
$$

$$
\mu_L = 104.50\ \text{LOC/file}, \qquad \sigma_L = 191.90\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for vg-01-history-baseline](figures/2026-12-28-vg-01-history-baseline-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["data", "models", "scripts", "tests", "(root)"]
    y-axis "Changed Lines" 0 --> 770
    bar [762, 144, 68, 65, 6]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `data` | 3 | +762 | -0 | 762 |
| `models` | 2 | +144 | -0 | 144 |
| `scripts` | 1 | +68 | -0 | 68 |
| `tests` | 1 | +65 | -0 | 65 |
| `(root)` | 3 | +5 | -1 | 6 |

## 5. Verification Evidence

The command `python3 -B -m unittest -q tests.test_assurance_baseline` passed four tests in 0.943 s.
The command `python3 -B -m scripts.assurance_baseline` produced the exact bytes of `data/assurance-history/v1/expected.json`.

## 6. Risks, Limitations, and Trade-Offs

Python versions can change the wording of diagnostics.
Keep the reference version with the fixture data. Review each difference before replacing the reference.
The read-only host must account for the Python command writing canonical copies.
