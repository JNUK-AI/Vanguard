# Engineering Report: <Title>

- **Date:** `YYYY-MM-DD`
- **Commit / Branch:** `<short-sha>` / `<branch>`
- **Requirements Impacted:** `REQ-XXX-YYY`
- **Author / Reviewer:** `<name>`

## 1. Executive Summary

<!-- FILL: Replace with a concise technical summary (>= 25 words) covering problem statement, architectural change, quantitative impact, and verification outcome in active British English sentences. -->

## 2. Architectural and Behavioural Analysis

Present structural boundaries with a block diagram or flowchart, and trace runtime or protocol interactions with a sequence diagram.

```mermaid
flowchart LR
    Input["Input State or Request"] --> Core["Changed Subsystem"]
    Core --> Output["Verified Output State"]
```

```mermaid
sequenceDiagram
    autonumber
    participant Caller as Caller or Client
    participant System as Changed Subsystem
    participant Check as Verification Gate
    Caller->>System: Invoke updated interface
    System->>Check: Emit state or telemetry
    Check-->>Caller: Return validated verdict
```

## 3. Mathematical and Scientific Formulation

<!-- FILL: Define formal invariants, governing equations, asymptotic time and space complexity bounds, and statistical estimators in metric SI units. -->

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}}
$$

$$
T(n) = O(n \log n), \qquad S(n) = O(n)
$$

## 4. Quantitative Findings and Visualisations

Include at least one quantitative chart (`xychart-beta`, `pie`, or linked vector `SVG` plot) alongside summary statistics.

![Subsystem diff profile](figures/YYYY-MM-DD-slug-diff-profile.svg)

```mermaid
xychart-beta
    title "Measured Performance or Churn Distribution"
    x-axis ["Before", "After"]
    y-axis "Metric Value" 0 --> 100
    bar [42, 68]
```

| Metric | Baseline | Current | Delta | Unit |
| :--- | ---: | ---: | ---: | :--- |
| Latency | `0.00` | `0.00` | `0.00` | `ms` |
| Memory (`RSS`) | `0` | `0` | `0` | `kB` |

## 5. Verification Evidence

<!-- FILL: Record exact commands, exit codes, proof queries, durations (s), RSS (kB), and coverage figures. -->

- Formal proofs (`SMT` / `TLA+` / `BMC`): command and result.
- Test matrix disciplines: executed gates, checks, durations (`s`), and `RSS` (`kB`).
- Coverage deltas: line, function, and branch percentages.

## 6. Risks, Limitations, and Trade-Offs

<!-- FILL: Document remaining soundness limits, failure modes, sensitivity to input scale, and rollback strategy. -->
