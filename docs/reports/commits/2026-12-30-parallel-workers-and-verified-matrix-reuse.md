# Engineering Report: Parallel Workers And Verified Matrix Reuse

- **Date:** `2026-12-30`
- **Scope:** `15` non-report file(s), `+627` / `-172` lines (`Delta = +455` lines of code (`LOC`))

## 1. Executive Summary

This change adds configurable bounded parallel worker pools across Vanguard's proof, coverage, sanitiser, and Doxygen AST runners.
It adds provenance-verified matrix report reuse (`--reuse-verified-matrix`) in `sysml-verify` and isolates per-gate sanitiser build directories (`sanitisers_<gid>`).
It enforces thread-safe `RLIMIT_AS` limits via `prlimit`, fail-fast pool cancellation, locked logging, two-token link-flag stripping, and bounded AST memory.
It updates Vanguard's `SysML` v2 requirements, architecture, and verification models to reflect every new invariant.
All Vanguard checks (`dag`, `ste100`, `code-standards`, `syster`, `87/87` tests) and VictoriOS's `14/14` `CTest` gates pass, cutting wall time from `1705.56 s` to `567.50 s`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (9 files, +428/-152)"]
    Commit --> S0
    S1["tests (2 files, +170/-0)"]
    Commit --> S1
    S2["models (3 files, +20/-19)"]
    Commit --> S2
    S3["cmake (1 files, +9/-1)"]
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
    participant CTest as CTest Scheduler
    participant Matrix as test_matrix_check
    participant Verify as sysml_verify
    participant Pool as Bounded Worker Pool
    CTest->>Matrix: Run 12 testing gates (sanitisers_<gid>)
    Matrix-->>CTest: Write report and run_manifest.json
    CTest->>Verify: Invoke --reuse-verified-matrix
    Verify->>Verify: Check digests, revision, and exact gate set
    Verify->>Pool: Run Z3, TLC, and ESBMC with fail-fast
    Pool-->>Verify: Return ordered results or cancel on failure
```

Key architectural decisions:

- **Thread-safe memory caps:** Worker threads avoid `preexec_fn` and apply `RLIMIT_AS` via `prlimit` (or `/bin/sh` `ulimit -v`) so CPython uses `posix_spawn()`.
- **Fail-fast cancellation:** Proof, coverage, sanitiser, and Doxygen pools use `as_completed()` or `FIRST_COMPLETED` with `cancel_futures=True` on first failure.
- **Per-TU sanitiser compilation:** `_run_test_suites()` compiles each `.cpp` unit in parallel and strips two-token compile-only flags (`-I`, `-D`, `-isystem`) before linking.
- **Isolated matrix directories:** `_run_cpp_sanitisers_driver()` builds under `<build>/verification/sanitisers_<gid>` and each fuzz target executes in `<name>_work`.
- **Bounded AST memory:** `doxygen_check.py` streams completed Clang JSON AST futures through a sliding window of size `workers`.
- **Strict matrix reuse:** `load_verified_test_matrix_report()` verifies status, profile, Vanguard revision, `vanguard_source_digest`, build context, manifest hashes, and exact unique gate IDs.

## 3. Mathematical and Scientific Formulation

Each pool bounds concurrent workers by `W_max` and keeps Doxygen AST memory bounded by active workers rather than total translation units:

$$
W = \max\!\left(1,\ \min\!\left(W_{\text{cfg}},\ |I|\right)\right)
$$

$$
M_{\text{AST}} = O(W) \ll O(|T|)
$$

Matrix reuse succeeds only when the cached report covers the exact planned gate set and matches fresh workspace digests:

$$
G_{\text{report}} = G_{\text{plan}} \land \forall g \in G_{\text{report}} : \text{status}(g) = \text{PASS}
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 627 - 172 = 455
$$

$$
\mu_L = 53.27\ \text{LOC/file}, \qquad \sigma_L = 64.20\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for parallel-workers-and-verified-matrix-reuse](figures/2026-12-30-parallel-workers-and-verified-matrix-reuse-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "cmake"]
    y-axis "Changed Lines" 0 --> 580
    bar [580, 170, 39, 10]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 9 | +428 | -152 | 580 |
| `tests` | 2 | +170 | -0 | 170 |
| `models` | 3 | +20 | -19 | 39 |
| `cmake` | 1 | +9 | -1 | 10 |

## 5. Verification Evidence

All Vanguard self-checks and downstream VictoriOS verification gates passed with exit code `0`:

| Command / Gate | Exit | Status | Duration | Key Result |
| :--- | ---: | :--- | ---: | :--- |
| `vanguard.py dag .` | `0` | `PASS` | `n/a` | Acyclic Python import DAG |
| `vanguard.py ste100 .` | `0` | `PASS` | `n/a` | `259` files, `2059` sentences |
| `vanguard.py code-standards .` | `0` | `PASS` | `n/a` | `python=173, findings=0` |
| `syster` (container) | `0` | `PASS` | `n/a` | `4` SysML files validated |
| Targeted `unittest` | `0` | `PASS` | `19.534 s` | `87/87` tests passed |
| VictoriOS `ctest` (`14/14`) | `0` | `PASS` | `567.50 s` | `3.01×` speedup vs `1705.56 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Default auto workers:** Omitted or `workers = 0` selects `min(4, cpu_count)`, bounding ESBMC virtual memory pressure alongside `PROCESSORS 4` in CTest.
- **Dirty Vanguard provenance:** `run_manifest.json` now records `vanguard_source_digest` so local Vanguard edits invalidate cached matrix reports automatically.
- **CLI line budget:** `vanguard/cli.py` sits at `792` lines (`<= 800` limit), leaving `8` lines before helper extraction.
- **Rollback strategy:** Revert this commit to restore sequential proof, coverage, sanitiser, and Doxygen AST loops and unconditional matrix re-execution.
