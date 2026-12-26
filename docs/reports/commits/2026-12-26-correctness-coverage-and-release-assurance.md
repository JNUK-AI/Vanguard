# Engineering Report: Correctness Coverage And Release Assurance

- **Date:** `2026-12-26`
- **Scope:** `24` non-report file(s), `+2008` / `-273` lines (`Delta = +1735` LOC)

## 1. Executive Summary

This change resolves three correctness defects and closes verification blind spots across Vanguard.
It enforces measured test counts for `command` gates and preserves exit-only `smoke` and `performance` checks.
It replaces the inline Python coverage string with `vanguard/python_coverage.py` using `sys.monitoring` and a `sys.settrace` fallback.
It adds negative verification fixtures, manual-count coverage tests, formal correspondence auditing, fail-closed schema bounds, `None`-safe `RSS` reporting, and the `release-bundle` `CLI` command.
It also fixes upstream `testTargets` closure on `REQ-VG-011-09` and `REQ-VG-011-10` and refreshes `verification/toolchain.lock`.
Full `sysml-verify` passes across all 119 requirements, 13 `Z3` `SMT` proofs, 1 `TLA+` specification, 11 test-matrix gates, and 91 Python modules.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (7 files, +919/-251)"]
    Commit --> S0
    S1["tests (8 files, +833/-9)"]
    Commit --> S1
    S2["verification (4 files, +153/-3)"]
    Commit --> S2
    S3["models (3 files, +94/-5)"]
    Commit --> S3
    S4["(root) (2 files, +9/-5)"]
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

For a coverage metric with covered count $c$, total count $t > 0$, and decimal threshold $p \in [0, 100]$, Vanguard compares integers exactly:

$$
100 \cdot c \ge p \cdot t
$$

For a `command` gate with measured output count $n_m$, declared count $n_d$, and minimum $n_{\min}$, acceptance requires:

$$
n_m \ge 1 \;\land\; n_m \ge n_d \;\land\; n_m \ge n_{\min}
$$

Exit-only `smoke` and `performance` gates omit count claims and record $n = 0$ without test credit.
With `sys.monitoring` location disabling, each line or branch edge triggers its callback at most once per run ($O(|L| + |B|)$ events).

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 2008 - 273 = 1735
$$

$$
\mu_L = 95.04\ \text{LOC/file}, \qquad \sigma_L = 119.13\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for correctness-coverage-and-release-assurance](figures/2026-12-26-correctness-coverage-and-release-assurance-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 1170
    bar [1170, 842, 156, 99, 14]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 7 | +919 | -251 | 1170 |
| `tests` | 8 | +833 | -9 | 842 |
| `verification` | 4 | +153 | -3 | 156 |
| `models` | 3 | +94 | -5 | 99 |
| `(root)` | 2 | +9 | -5 | 14 |

## 5. Verification Evidence

| Command | Exit | Key Result |
| :--- | ---: | :--- |
| `python3 vanguard.py dag .` | `0` | Module `DAG` and library isolation passed. |
| `python3 vanguard.py ste100 .` | `0` | `125` files and `1007` sentences passed. |
| `python3 vanguard.py code-standards .` | `0` | `python=91`, `cpp=0`, `findings=0`. |
| `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `0` | `119` requirements, `53` files, `742` symbols, `13` `SMT`, `1` `TLA+`, `11/11` gates passed. |
| `coverage_python` | `0` | `229` checks in `45.858 s` (`303309 kB` `RSS`); lines `89.2%`, functions `95.1%`, branches `71.7%`. |

## 6. Risks, Limitations, and Trade-Offs

- Local verification ran on Python `3.14.11` on Linux; the Python `3.11` `sys.settrace` fallback was tested directly in-process.
- `END_ASYNC_FOR` is excluded from two-way branch counts because Python `3.14` emits it solely as an exception-table handler.
- `vanguard.toml` runs aggregate `SMT` scripts rather than `per_requirement = true`, as documented in `verification/CORRESPONDENCE_AUDIT.md`.
- Seven `verified` requirements remain backed solely by `VanguardGatePipeline.tla`; see `verification/CORRESPONDENCE_AUDIT.md` for details.
- Reverting this commit restores the prior manifest and collector behaviour cleanly without schema migration.
