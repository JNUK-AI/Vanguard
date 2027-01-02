# Engineering Report: Ast Cache And Parallel Gates

- **Date:** `2027-01-01`
- **Scope:** `22` non-report file(s), `+1232` / `-482` lines (`Delta = +750` LOC)

## 1. Executive Summary

This commit adds content-addressed Abstract Syntax Tree (`AST`) result caching, persistent `libclang` worker streaming, and parallel execution across Vanguard verification gates.
It introduces `vanguard/ast_cache.py` (`REQ-VG-009-08`) with memoised transitive include resolution and clean-cache write skipping.
`doxygen_check.py` pools translation units into `ProcessPoolExecutor` workers and validates XML output with `expat`.
`clang_ast.py` and `libclang_ast.py` reuse persistent `--stream` worker processes, while `code_standards.py` parallelises lexical C++ analysis.
`build_cache.py` and `sanitisers_check.py` deduplicate shared sanitiser objects across suites.
`proofs.py` adds LPT scheduling, concurrent ESBMC normal and vacuity checks, and per-JVM `-Djava.io.tmpdir` isolation for TLC.
`format_check.py`, `ste100_check.py`, and `test_matrix_drivers.py` add opt-in worker parallelism.
Warm VictoriOS `doxygen_coverage_check` drops from `285.77 s` to `10.83 s`, and warm `code_standards_check` drops from `114.99 s` to `3.39 s`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (13 files, +998/-472)"]
    Commit --> S0
    S1["tests (2 files, +193/-1)"]
    Commit --> S1
    S2["models (3 files, +33/-3)"]
    Commit --> S2
    S3["verification (2 files, +5/-4)"]
    Commit --> S3
    S4["(root) (2 files, +3/-2)"]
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

Each AST cache entry keys on a fail-closed SHA-256 digest over gate identity, flags, tool metadata, and memoised transitive local includes.

$$
K_{\text{ast}} = \mathrm{SHA\text{-}256}\bigl(v \;\Vert\; g \;\Vert\; \mathrm{JSON}(\text{flags}) \;\Vert\; \mathrm{JSON}(\text{extra}) \;\Vert\; \bigoplus_{i=1}^{n} H(f_i)\bigr)
$$

Parallel and warm-cache speedups follow $S = T_{\text{base}} / T_{\text{opt}}$:

$$
S_{\text{dox}} = \frac{285.77\ \text{s}}{10.83\ \text{s}} \approx 26.4\times, \qquad S_{\text{cs}} = \frac{114.99\ \text{s}}{3.39\ \text{s}} \approx 33.9\times
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 1232 - 482 = 750
$$

$$
\mu_L = 77.91\ \text{LOC/file}, \qquad \sigma_L = 95.45\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for ast-cache-and-parallel-gates](figures/2027-01-01-ast-cache-and-parallel-gates-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 1470
    bar [1470, 194, 36, 9, 5]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 13 | +998 | -472 | 1470 |
| `tests` | 2 | +193 | -1 | 194 |
| `models` | 3 | +33 | -3 | 36 |
| `verification` | 2 | +5 | -4 | 9 |
| `(root)` | 2 | +3 | -2 | 5 |

## 5. Verification Evidence

| Command / Gate | Result | Elapsed Time |
| :--- | :--- | ---: |
| `vanguard.py hook-run pre-commit tools/vanguard` (`7/7` gates) | PASS | — |
| `unittest discover -s tests` (`tools/vanguard`) | PASS (`417/417`, `4` skipped) | `116.14 s` |
| `vanguard.py ste100 tools/vanguard` (`265` files, `2059` sentences) | PASS | — |
| `vanguard.py code-standards tools/vanguard` (`python=179`, `findings=0`) | PASS | — |
| `vanguard.py dag tools/vanguard` | PASS | — |
| VictoriOS containerised Fedora 44 CTest (`--kvm --jobs 16`, `37/37`) | PASS | `91.84 s` |
| VictoriOS `doxygen_coverage_check` (warm) | PASS (`18314` decls) | `10.83 s` |
| VictoriOS `code_standards_check` (warm) | PASS (`findings=0`) | `3.39 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Cache invalidation:** Missing quoted local includes return `None` and bypass caching; `VANGUARD_NO_CACHE=1` or `cache = false` disables caches completely.
- **Process isolation:** `doxygen_check.py` caps worker processes at `min(workers, 8)` to avoid JSON AST GIL contention and excess memory usage.
- **TLC temporary directory:** Passing `-Djava.io.tmpdir={tmpdir}` isolates extracted standard TLA+ modules per JVM process during parallel runs.
- **Opt-in compatibility:** New config keys (`tla_workers`, `format.workers`, `cache`) default to conservative single-worker or uncached values for downstream consumers.
- **Rollback strategy:** Set `cache = false`, export `VANGUARD_NO_CACHE=1`, or revert this commit to restore prior sequential uncached execution.
