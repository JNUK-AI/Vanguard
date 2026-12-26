# Engineering Report: Readme Releases A E Update

- **Date:** `2026-12-26`
- **Scope:** `1` non-report file(s), `+37` / `-2` lines (`Delta = +35` LOC)

## 1. Executive Summary

This documentation update brings `README.md` into alignment with Releases A through E implemented in commit `7f18827`.
It documents the `--container` flag on `sysml-verify` and `test-matrix`, adds all nine new `CLI` subcommands (`release-bundle`, `evidence-check`, `environment-check`, `escape-check`, `rule-audit`, `rule-test`, `assurance-history`, `consumer-check`, and `assurance-debt`), summarises rootless offline Podman execution without `KVM`, and links the correspondence audit and operator guides.
Zero code, model, or configuration files change, and `ASD-STE100` passes across all `184` files and `1587` sentences.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["(root) (1 files, +37/-2)"]
    Commit --> S0
    Gate["Verification Gates"]
    S0 --> Gate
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

This documentation-only edit preserves all runtime invariants and verification equations introduced in commit `7f18827`.
The net line growth relative to the prior `283`-line `README.md` is:

$$
r = \frac{37 - 2}{283} \approx 0.1237 \quad (12.4\%)
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 37 - 2 = 35
$$

$$
\mu_L = 39.00\ \text{LOC/file}, \qquad \sigma_L = 0.00\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for readme-releases-a-e-update](figures/2026-12-26-readme-releases-a-e-update-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["(root)"]
    y-axis "Changed Lines" 0 --> 40
    bar [39]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `(root)` | 1 | +37 | -2 | 39 |

## 5. Verification Evidence

| Command | Exit | Key Result |
| :--- | ---: | :--- |
| `python3 vanguard.py ste100 .` | `0` | `184` files and `1587` sentences passed. |
| `python3 vanguard.py commit-report . --staged` | `0` | Documentation diff report verified. |

## 6. Risks, Limitations, and Trade-Offs

- Documentation links assume the repository layout matches commit `7f18827`.
- No executable behaviour, `TCB` boundary, or verification threshold changes; reverting restores the prior `README.md` cleanly.
