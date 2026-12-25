# Engineering Report: Workbench Http Server And Ui

- **Date:** `2026-12-25`
- **Scope:** `14` non-report file(s), `+2802` / `-7` lines (`Delta = +2795` LOC)

## 1. Executive Summary

This commit delivers Phases `003` and `004` of Vanguard's offline `SysML` v2 engineering workbench. `vanguard/workbench_api.py` and `vanguard/workbench_server.py` (`REQ-VG-015-09`..`12`) add a Python standard library `ThreadingHTTPServer` bound to loopback addresses by default, serving read-only and mutating `JSON` endpoints, `--read-only` audit mode (`HTTP` `403`), constant-time `X-Vanguard-Token` checks, `Host` and `Origin` validation, strict offline `CSP` headers, and a 4 megabytes (MB) request body limit proven by `verification/smt/workbench_safety_soundness.py`. Six zero-build offline static assets under `vanguard/workbench_assets/` (`REQ-VG-015-13`..`18`, totalling `54.9 kB`) deliver a dark-default and light-toggle `WCAG` `AA` engineering interface with four views: Overview, interactive `SVG` diagrams with `localStorage`-only layout, searchable Traceability Matrix with a read-only source `@satisfies` inspector, and structured plus raw `.sysml` editor with live diff previews. All `159` unit, integration, system, security, resilience, and `UI` tests, `105` requirements (`100%` cited), `46` files / `628` symbols (`0` orphans), `11/11` `Z3` `SMT` proofs, `TLA+`, `11/11` `test-matrix` gates (`0` waivers), `ste100`, `code-standards` (`0` findings), and `sysml-verify` pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (8 files, +2049/-0)"]
    Commit --> S0
    S1["tests (2 files, +439/-0)"]
    Commit --> S1
    S2["models (3 files, +308/-3)"]
    Commit --> S2
    S3["(root) (1 files, +6/-4)"]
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

The `HTTP` mutation boundary enforces loopback host predicate $l$, valid origin predicate $o$, constant-time session token match $t$, read-only flag $r$, and body length $b$ capped at $4\ \text{MB} = 4{,}000{,}000\ \text{B}$:

$$
\mathrm{PostPermitted} \equiv l \land o \land t \land \lnot r \land (0 \le b \le 4{,}000{,}000)
$$

Every dark and light theme text/background colour pair satisfies the W3C relative luminance contrast bound:

$$
C = \frac{L_{\max} + 0.05}{L_{\min} + 0.05} \ge 4.5
$$

The combined offline asset payload satisfies $S_{\text{assets}} = 54.9\ \text{kB} \le 150.0\ \text{kB}$.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 2802 - 7 = 2795
$$

$$
\mu_L = 200.64\ \text{LOC/file}, \qquad \sigma_L = 107.02\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for workbench-http-server-and-ui](figures/2026-12-25-workbench-http-server-and-ui-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 2050
    bar [2049, 439, 311, 10]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 8 | +2049 | -0 | 2049 |
| `tests` | 2 | +439 | -0 | 439 |
| `models` | 3 | +308 | -3 | 311 |
| `(root)` | 1 | +6 | -4 | 10 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | :--- |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`96` files, `670` sentences) | `< 3 s` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`74` Python files, `0` findings) | `< 2 s` |
| Import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `ModuleDagSpec`) | `< 1 s` |
| Unit test suite | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests -v` | `PASS` (`159` tests, `0` failures) | `35.253 s` |
| Offline `UI` tests | `python3 -m unittest tests.test_workbench_ui -v` | `PASS` (`5/5`, `54.9 kB` total) | `0.064 s` |
| Full self-verification | `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `PASS` (`105` reqs, `628` symbols, `0` orphans) | `121 s` |
| Formal proofs | `sysml-verify` (`Z3` + `TLC`) | `PASS` (`11/11` `SMT`, `1` `TLA+`) | `TLC 0.469 s` |
| Testing matrix | `sysml-verify` (`test-matrix`) | `PASS` (`11/11` categories, `0` waivers) | `coverage 74.958 s`, `302601 kB` |

Phase `003` module line coverage: `workbench_api.py` `95.3%`, `workbench_server.py` `69.8%` (aggregate `84.0%` L, `86.9%` F, `70.9%` B).

## 6. Risks, Limitations, and Trade-Offs

- **Pending phase:** Phase `005` (`CLI` `workbench` subcommand in `vanguard/cli.py`, `pyproject.toml` asset packaging, fuzz harness wiring, and docs) remains next.
- **Per-thread tracing:** Python `sys.settrace()` traces only the calling thread, so `tests/test_workbench_server.py` pairs live `ThreadingHTTPServer` integration tests with an in-process helper test.
- **`TCB` unchanged:** `verification/TCB.md`, `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, and `vanguard/config.py` remain untouched.
- **Rollback strategy:** Reverting this commit restores `d65f32d` cleanly without altering existing `CLI` gates.
