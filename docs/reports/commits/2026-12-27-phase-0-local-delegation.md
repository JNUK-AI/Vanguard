# Engineering Report: Phase 0 Local Delegation

- **Date:** `2026-12-27`
- **Scope:** `138` non-report file(s), `+10699` / `-3` lines (`Delta = +10696` LOC)

## 1. Executive Summary

Vanguard needs measurable evidence before it delegates engineering tasks to local models.
Phase 0 adds bounded dispatch, isolated review, cost accounting and qualification for five fixtures and two parameterised contracts.
Independent checks accepted all 12 local deliveries in the paired history experiment.
The assisted arm reduced cloud token use by 49.88%.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["docs (93 files, +5613/-0)"]
    Commit --> S0
    S1["tests (17 files, +2076/-1)"]
    Commit --> S1
    S2["models (2 files, +1268/-0)"]
    Commit --> S2
    S3["scripts (9 files, +1104/-0)"]
    Commit --> S3
    S4["data (14 files, +574/-0)"]
    Commit --> S4
    S5["(root) (2 files, +42/-2)"]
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
    participant C as Codex
    participant R as Router
    participant M as Mac Studio
    participant H as Host checks
    C->>R: Submit a bounded task
    R->>R: Check contract and qualification
    R->>M: Send permitted inputs
    M-->>R: Return a proposal
    R->>H: Validate scope and behaviour
    H-->>R: Return evidence
    R->>C: Request independent review
    C-->>R: Approve or reject
    opt Local failure
        R->>C: Request one fresh answer and repeat checks
    end
```

## 3. Mathematical and Scientific Formulation

For each arm, divide all cloud tokens by the number of accepted deliveries.
Include failed attempts, reviews and fallback. Require matching accepted tasks and complete accounting.

$$
S = 100\left(1-\frac{153021/12}{305317/12}\right) = 49.88\%
$$

The router requires three first passes per measured condition and three successful fresh trials.
The review limit is 60 s. A failed check returns control to Codex.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 10699 - 3 = 10696
$$

$$
\mu_L = 77.55\ \text{LOC/file}, \qquad \sigma_L = 117.30\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for phase-0-local-delegation](figures/2026-12-27-phase-0-local-delegation-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["docs", "tests", "models", "scripts", "data", "(root)"]
    y-axis "Changed Lines" 0 --> 5620
    bar [5613, 2077, 1268, 1104, 574, 44]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `docs` | 93 | +5613 | -0 | 5613 |
| `tests` | 17 | +2076 | -1 | 2077 |
| `models` | 2 | +1268 | -0 | 1268 |
| `scripts` | 9 | +1104 | -0 | 1104 |
| `data` | 14 | +574 | -0 | 574 |
| `(root)` | 2 | +42 | -2 | 44 |
| `verification` | 1 | +22 | -0 | 22 |

## 5. Verification Evidence

The [paired ledger](../phase1-fixtures-27b/deliveries.jsonl) records both arms and independent review.
The [offline evidence](../phase1-fixtures-27b/offline.json) records exit code zero with only loopback available.
The [qualification report](../phase1-fixtures-27b/README.md) covers the two Phase 1 fixture tasks.

Run the following checks from the Vanguard root.

```sh
python3 -m unittest discover -s tests
python3 vanguard.py escape-check .
python3 vanguard.py code-standards .
python3 vanguard.py dag .
python3 vanguard.py ste100 .
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --rev HEAD
```

The archive regression checks both earlier runner versions in temporary directories.

| Finding | Severity | Evidence | Obligation | First failed layer | Owner | Correction | Prevention | Next check | Record |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | Low | Reproduced before release | REQ-VG-027-01 | Runner provenance | Vanguard | Restore both patches | Compare archived hashes | Run the savings tests | [ESC-2026-004](../../../verification/escapes/ESC-2026-004.json) |

## 6. Risks, Limitations, and Trade-Offs

The history comparison took 121.4 s for cloud delivery and 137.6 s with assistance.
The token counts include fresh session context. They cannot predict monetary savings in longer sessions.
The local endpoint uses plain HTTP. Send only public contract data.
A rebuild can change executable hashes. Repeat qualification before routing with changed tools.
Set `VANGUARD_LOCAL_AGENT=off` to return tasks to the orchestrator. Ordinary verification requires no inference service.
