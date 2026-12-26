# Engineering Report: Assurance Integrity Environments And Defect Prevention

- **Date:** `2026-12-26`
- **Scope:** `95` non-report file(s), `+9685` / `-861` lines (`Delta = +8824` LOC)

## 1. Executive Summary

This change implements Releases A through E of Vanguard's assurance integrity, reproducible verification environment, and defect-prevention programme (`REQ-VG-016` through `REQ-VG-020`).
It hardens release readiness with matrix plan reconciliation, typed counter validation, multi-provider coverage normalisation (`meets_thresholds`), provenance verification, canonical reproducibility splits, and `7`-outcome mutation control classification.
It adds pinned `OCI` environment validation, a disposable rootless offline Podman runner verified on Fedora 44 without `KVM`, and upgrade regression comparison.
It delivers defect escape records (`ESC-2026-001`), a machine-readable rule registry, manifest-driven corpus fixtures with paired controls, immutable assurance history with eleven operational measures, governed rule promotion, opt-in consumer portfolio comparisons, advisory change-impact fallback, assurance debt expiry blocking, and `13` new agent skills (`15` total).
Full `sysml-verify` passes both natively and inside rootless offline Podman across `165` traced requirements, `18` `Z3` `SMT` proofs, `1` `TLA+` specification, `11/11` test-matrix gates, and `124` Python modules.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (25 files, +4193/-699)"]
    Commit --> S0
    S1["models (3 files, +1424/-16)"]
    Commit --> S1
    S2["docs (15 files, +1361/-0)"]
    Commit --> S2
    S3["tests (20 files, +1208/-44)"]
    Commit --> S3
    S4["verification (9 files, +796/-85)"]
    Commit --> S4
    S5[".agents (13 files, +550/-0)"]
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

Release readiness requires the conjunction of plan completeness, typed evidence validity, provenance integrity, and manifest binding:

$$
\text{eligible} \iff G_{\text{plan}} \land E_{\text{typed}} \land P_{\text{digest}} \land M_{\text{run}} \land C_{\text{cov}}
$$

For coverage summaries with covered count $c$, total count $t > 0$, and threshold $p \in [0, 100]$, Vanguard evaluates exact integer inequality:

$$
100 \cdot c \ge p \cdot t
$$

For operational metric ratios with numerator $a$ and denominator $b$, Vanguard reports explicit unavailability when $b = 0$:

$$
r(a, b) = \begin{cases} a / b & \text{if } b > 0 \\ \text{unavailable} & \text{if } b = 0 \end{cases}
$$

Change-impact analysis forces full fallback ($S = G_{\text{all}}$) whenever any diff edge is unresolved, empty, or global.
Mandatory assurance debt exceptions expire strictly when $d_{\text{review}} < d_{\text{today}}$ without automatic renewal.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 9685 - 861 = 8824
$$

$$
\mu_L = 111.01\ \text{LOC/file}, \qquad \sigma_L = 133.96\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for assurance-integrity-environments-and-defect-prevention](figures/2026-12-26-assurance-integrity-environments-and-defect-prevention-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "models", "docs", "tests", "verification", ".agents"]
    y-axis "Changed Lines" 0 --> 4900
    bar [4892, 1440, 1361, 1252, 881, 550]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 25 | +4193 | -699 | 4892 |
| `models` | 3 | +1424 | -16 | 1440 |
| `docs` | 15 | +1361 | -0 | 1361 |
| `tests` | 20 | +1208 | -44 | 1252 |
| `verification` | 9 | +796 | -85 | 881 |
| `.agents` | 13 | +550 | -0 | 550 |
| `containers` | 2 | +64 | -0 | 64 |
| `(root)` | 3 | +43 | -17 | 60 |
| `templates` | 5 | +46 | -0 | 46 |

## 5. Verification Evidence

| Command | Exit | Key Result |
| :--- | ---: | :--- |
| `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `0` | `165` requirements, `70` files, `878` symbols, `18` `SMT`, `1` `TLA+`, `11/11` gates passed (`waivers=0`). |
| `python3 vanguard.py sysml-verify . build/podman_out --config build/verification/podman_env.toml --container` | `0` | Live rootless offline Podman (`--pull=never --network=none --read-only`, no `KVM`) passed in `100 s`. |
| `CCACHE_DISABLE=1 python3 -m unittest discover -s tests` | `0` | `261/261` tests passed in `50.937 s`. |
| `python3 vanguard.py dag .` | `0` | Module `DAG` and library isolation passed. |
| `python3 vanguard.py ste100 .` | `0` | `184` files and `1563` sentences passed. |
| `python3 vanguard.py code-standards .` | `0` | `python=124`, `cpp=0`, `findings=0`. |
| `python3 vanguard.py evidence-check . build --bundle build/verification/release_a/release_bundle.json` | `0` | Release A bundle and provenance verified. |
| `python3 vanguard.py escape-check .` | `0` | `1` escape record verified. |
| `python3 vanguard.py rule-audit .` | `0` | `15` registered rules verified. |
| `python3 vanguard.py rule-test .` | `0` | `4/4` corpus fixtures passed. |
| `python3 vanguard.py assurance-history . build` | `0` | `11` operational measures reported (no composite score). |
| `python3 vanguard.py assurance-debt .` | `0` | `4` debt items audited, `blockers=0`. |

## 6. Risks, Limitations, and Trade-Offs

- Level 1 self-hosting proofs check abstract symbolic invariants with `Z3` and `TLC`; they do not prove Python runtime equivalence.
- `verification/rules/registry.json` currently registers `15` representative baseline and Release A/C rules; additional `CC-*` and `MISRA-M23-*` entries remain extensible without schema changes.
- Live rootless offline Podman qualification passed on Fedora 44 without `KVM` using `localhost/vanguard-full@sha256:cfdda24389296ca634a8735d16cd9f4b6927ab577be3e01a26419844e78eec22`.
- The optional `QEMU`/`KVM` VM qualification lane remains marked `INCOMPLETE` because `/dev/kvm` is absent in this environment.
- Native execution stays the default when `[environment]` is omitted from `vanguard.toml`; `verification/TCB.md`, `sysml/vanguard_normative.sysml`, and `cmake/VanguardGates.cmake` remain unchanged.
- Reverting this commit restores the baseline `978aa0b` behaviour cleanly with no external consumer repository or gitlink changes.
