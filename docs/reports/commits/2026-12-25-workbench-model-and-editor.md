# Engineering Report: Workbench Model And Editor

- **Date:** `2026-12-25`
- **Scope:** `20` non-report file(s), `+3363` / `-3` lines (`Delta = +3360` LOC)

## 1. Executive Summary

This commit locks the five-phase `sysml-web-workbench` feature plan (`docs/plans/2026-12-25-sysml-web-workbench/PLAN.md`) and delivers Phases `001` and `002` of Vanguard's offline `SysML` v2 engineering workbench. `vanguard/workbench_model.py` and `vanguard/workbench_trace.py` (`REQ-VG-015`, `REQ-VG-015-01`..`04`) index packages, definitions, relations, source spans, dependency graphs, and read-only Python, C/C++, and Doxygen `@satisfies` mappings into cached workspace snapshots (`185.3 ms` cold on `500` requirements and `200` source files). `vanguard/workbench_editor.py` and `vanguard/workbench_validate.py` (`REQ-VG-015-05`..`08`) add formatting-preserving structured edits, strict `sysml.roots` containment, `SHA256` optimistic locking, atomic file replacement with rollback, dry-run unified diffs, and isolated overlay gate validation within `1500 ms`. `verification/smt/workbench_safety_soundness.py` proves write-containment and `HTTP` boundary safety with `Z3` `SMT` (`4` megabytes (MB) cap). This commit also fixes Python `3.14` (`PEP 649`) deferred `__annotate__` counting in `vanguard/test_matrix_drivers.py` and adds direct `vanguard/misra_extra.py` unit tests. All `148` tests, `11/11` `Z3` `SMT` proofs, `TLA+`, `11/11` `test-matrix` disciplines (`84.1%` line, `87.3%` function, `71.0%` branch coverage), `ste100`, `code-standards` (`0` findings), and `sysml-verify` pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (5 files, +1592/-0)"]
    Commit --> S0
    S1["tests (4 files, +724/-0)"]
    Commit --> S1
    S2["docs (6 files, +661/-0)"]
    Commit --> S2
    S3["models (3 files, +277/-0)"]
    Commit --> S3
    S4["verification (1 files, +104/-0)"]
    Commit --> S4
    S5["(root) (1 files, +5/-3)"]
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

Let $W$ denote a candidate write operation targeting path $p$ under resolved roots $R$, with root containment $c(p, R)$, `.sysml` suffix predicate $e(p)$, symlink-safety predicate $s(p)$, digest match $h(p)$, validation verdict $v$, draft override $d$, and read-only flag $r$. The editor permits writing if and only if:

$$
\mathrm{WritePermitted} \equiv c(p, R) \land e(p) \land s(p) \land h(p) \land (v \lor d) \land \lnot r
$$

The `HTTP` mutation guard bounds payload length $b$ (in bytes) to $4\ \text{MB} = 4{,}000{,}000\ \text{B}$ and enforces loopback host $l$ plus session token $t$:

$$
\mathrm{ApiMutationPermitted} \equiv \lnot r \land l \land t \land (0 \le b \le 4{,}000{,}000)
$$

Transaction atomicity requires $\mathrm{WriteOk} \lor \mathrm{RollbackOk}$ so partial uncommitted state is unsatisfiable in `Z3`.

On the `500`-requirement and `200`-source benchmark, cold snapshot latency satisfies $T_{\text{cold}} = 185.3\ \text{ms} \ll 2000\ \text{ms}$.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 3363 - 3 = 3360
$$

$$
\mu_L = 168.30\ \text{LOC/file}, \qquad \sigma_L = 148.86\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for workbench-model-and-editor](figures/2026-12-25-workbench-model-and-editor-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "docs", "models", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 1600
    bar [1592, 724, 661, 277, 104, 8]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 5 | +1592 | -0 | 1592 |
| `tests` | 4 | +724 | -0 | 724 |
| `docs` | 6 | +661 | -0 | 661 |
| `models` | 3 | +277 | -0 | 277 |
| `verification` | 1 | +104 | -0 | 104 |
| `(root)` | 1 | +5 | -3 | 8 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | :--- |
| `Z3` safety proof | `.cache/verify-tools/z3-venv/bin/python verification/smt/workbench_safety_soundness.py` | `PASS` (`unsat`, `sat`, mutants) | `0.093 s` |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`92` files, `670` sentences) | `< 3 s` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`70` Python files, `0` findings) | `< 2 s` |
| Import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `ModuleDagSpec`) | `< 1 s` |
| Unit test suite | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests -v` | `PASS` (`148` tests, `0` failures) | `37.080 s` |
| Full self-verification | `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `PASS` (`95` reqs, `599` symbols, `0` orphans) | `122 s` |
| Formal proofs | `sysml-verify` (`Z3` + `TLC`) | `PASS` (`11/11` `SMT`, `1` `TLA+`) | `TLC 0.463 s` |
| Testing matrix | `sysml-verify` (`test-matrix`) | `PASS` (`11/11` categories, `0` waivers) | `coverage 77.097 s`, `302773 kB` |
| Python coverage | `coverage_python` (`148` checks) | `PASS` (`84.1%` L, `87.3%` F, `71.0%` B) | min file `52.2%` |

Workbench module line coverage: `workbench_model.py` `96.5%`, `workbench_trace.py` `91.9%`, `workbench_editor.py` `94.0%`, and `workbench_validate.py` `91.8%`. `vanguard/misra_extra.py` rose from `41.2%` to `71.5%`.

## 6. Risks, Limitations, and Trade-Offs

- **Pending phases:** Phases `003` (`HTTP` `API` and server), `004` (zero-build offline web assets), and `005` (`CLI` dispatch and packaging) remain planned under `docs/plans/2026-12-25-sysml-web-workbench/`.
- **Draft override guard:** `allow_draft=True` bypasses soft validation errors for work-in-progress saves; path containment and `SHA256` optimistic locking never bypass.
- **Python `3.14` coverage:** Skipping deferred `__annotate__` thunks removes `915` unexecuted annotation lines from `lines_total`, restoring accurate measurement across typed modules.
- **Rollback strategy:** Reverting this commit restores `0537c38` cleanly without altering `verification/TCB.md`, `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, or `vanguard/config.py`.
