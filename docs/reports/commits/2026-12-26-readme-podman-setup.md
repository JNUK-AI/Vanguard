# Engineering Report: Readme Podman Setup

- **Date:** `2026-12-26`
- **Scope:** `2` non-report file(s), `+55` / `-0` lines (`Delta = +55` LOC)

## 1. Executive Summary

This documentation update adds actionable rootless Podman installation, pinned image build, `[environment]` configuration, and offline execution examples to `README.md` and `docs/guides/offline-environment-operator.md`.
It clarifies that Podman requires zero `KVM` (`KVM` applies only to optional `QEMU` `VM` boot lanes) and shows how to obtain the immutable `@sha256:` digest from `containers/full/Containerfile`.
Zero code, model, or configuration files change, and `ASD-STE100` passes across all `184` files and `1594` sentences.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["(root) (1 files, +40/-0)"]
    Commit --> S0
    S1["docs (1 files, +15/-0)"]
    Commit --> S1
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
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

The documented container resource defaults specify `memory_bytes = 8000000000` (`8 GB` metric `SI`), `4` `CPU` cores, and `2048` process identifiers (`PID`).
Every pinned image reference matches the exact `256`-bit digest format:

$$
\text{ref} \in \Sigma^{+} \times \{\texttt{@sha256:}\} \times [0\text{--}9a\text{--}f]^{64}
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 55 - 0 = 55
$$

$$
\mu_L = 27.50\ \text{LOC/file}, \qquad \sigma_L = 12.50\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for readme-podman-setup](figures/2026-12-26-readme-podman-setup-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["(root)", "docs"]
    y-axis "Changed Lines" 0 --> 40
    bar [40, 15]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `(root)` | 1 | +40 | -0 | 40 |
| `docs` | 1 | +15 | -0 | 15 |

## 5. Verification Evidence

| Command | Exit | Key Result |
| :--- | ---: | :--- |
| `python3 vanguard.py ste100 .` | `0` | `184` files and `1594` sentences passed. |
| `python3 vanguard.py commit-report . --staged` | `0` | Podman documentation report verified. |

## 6. Risks, Limitations, and Trade-Offs

- Examples target local builds of `containers/full/Containerfile` using pinned `syster` and `tla2tools.jar` artefacts from `.cache/verify-tools`.
- No runtime behaviour, `TCB` boundary, or native default changes; reverting restores the previous documentation cleanly.
