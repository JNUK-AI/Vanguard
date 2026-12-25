# Engineering Report: Workbench Cli And Packaging

- **Date:** `2026-12-25`
- **Scope:** `11` non-report file(s), `+233` / `-7` lines (`Delta = +226` LOC)

## 1. Executive Summary

This commit completes Phase `005` and closes all five phases of Vanguard's offline `SysML` v2 engineering workbench (`sysml-web-workbench`). It adds `REQ-VG-006-08` (`WorkbenchCliDispatch`) to `models/sysml/*.sysml`, updates `ModuleDagSpec.cliDeps` with `workbench_server`, registers the optional `[workbench]` manifest schema in `vanguard/config_schema.py`, and registers the opt-in `vanguard.py workbench <source-root> [--config PATH] [--build-dir PATH] [--host 127.0.0.1] [--port 8765] [--no-browser] [--read-only]` subcommand in `vanguard/cli.py` while keeping `REQ-VG-006-01` untouched at `10` symbols. `pyproject.toml` now packages `vanguard/workbench_assets/*`, `tests/fuzz_harnesses.py` exercises workbench parser, path-containment, and `HTTP` guards across `400` iterations, and `tests/test_workbench_integration.py` verifies `--help`, fail-closed non-loopback rejection, manifest schema validation, live subprocess `HTTP` round trips, and clean `SIGINT` exit `0`. `vanguard.toml` registers the integration suite and `workbench` `CLI` usability checks, and `AGENTS.md`, `ARCHITECTURE.md`, and `README.md` document the completed feature. All verification gates pass across the rebased `v1.3.0` baseline.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["tests (2 files, +147/-0)"]
    Commit --> S0
    S1["vanguard (1 files, +41/-0)"]
    Commit --> S1
    S2["models (3 files, +30/-1)"]
    Commit --> S2
    S3["(root) (5 files, +15/-6)"]
    Commit --> S3
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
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

Vanguard enforces a strict per-leaf symbol fan-out ceiling of `10` symbols per leaf requirement. Binding `_cmd_workbench` and `_register_workbench_subparser` to `REQ-VG-006-08` preserves both leaves inside the bound:

$$
S(\text{REQ-VG-006-01}) = 10 \le 10, \qquad S(\text{REQ-VG-006-08}) = 2 \le 10
$$

Aggregate Python line coverage clears the `80.0%` floor with margin:

$$
C_L = \frac{9102}{10824} = 84.1\% \ge 80.0\%
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 233 - 7 = 226
$$

$$
\mu_L = 21.82\ \text{LOC/file}, \qquad \sigma_L = 34.55\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for workbench-cli-and-packaging](figures/2026-12-25-workbench-cli-and-packaging-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["tests", "vanguard", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 150
    bar [147, 41, 31, 21]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `tests` | 2 | +147 | -0 | 147 |
| `vanguard` | 1 | +41 | -0 | 41 |
| `models` | 3 | +30 | -1 | 31 |
| `(root)` | 5 | +15 | -6 | 21 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | :--- |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`97` files, `674` sentences) | `< 3 s` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`75` Python files, `0` findings) | `< 2 s` |
| Import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `ModuleDagSpec`) | `< 1 s` |
| Unit test suite | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests -v` | `PASS` (`163` tests, `0` failures) | `38.713 s` |
| Full self-verification | `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `PASS` (`106` reqs, `630` symbols, `0` orphans) | `129 s` |
| Formal proofs | `sysml-verify` (`Z3` + `TLC`) | `PASS` (`11/11` `SMT`, `1` `TLA+`) | `TLC 0.487 s` |
| Testing matrix | `sysml-verify` (`test-matrix`) | `PASS` (`11/11` categories, `0` waivers) | `fuzz 0.372 s`, `usability 1.884 s` |
| Python coverage | `coverage_python` (`163` checks) | `PASS` (`84.1%` L, `86.9%` F, `71.0%` B) | min file `52.2%`, `79.047 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Downstream compatibility:** The `workbench` subcommand is purely opt-in. Existing `CLI` subcommands, `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, `vanguard/config.py`, and `verification/TCB.md` stay unchanged.
- **Asset packaging:** Wheel and editable builds include `vanguard/workbench_assets/*` through `[tool.setuptools.package-data]`; `tests/test_workbench_integration.py` verifies both manifest declaration and file presence.
- **Rollback strategy:** Reverting this commit restores `f5f990c` cleanly without disabling any existing Vanguard verification gate.
