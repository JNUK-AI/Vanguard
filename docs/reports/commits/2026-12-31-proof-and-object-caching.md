# Engineering Report: Proof And Object Caching

- **Date:** `2026-12-31`
- **Scope:** `16` non-report file(s), `+921` / `-106` lines (`Delta = +815` LOC)

## 1. Executive Summary

This commit adds a content-addressed formal proof cache and an incremental C++ object build cache to Vanguard.
Repeated local verification runs previously re-executed unchanged Z3, TLC, and ESBMC proofs and recompiled identical coverage and sanitiser objects.
Both caches key on deterministic SHA-256 digests and fail closed when inputs, flags, or toolchains change.
Warm VictoriOS CTest gate execution drops from `890.35 s` to `393.22 s`, while `VANGUARD_NO_CACHE=1` and `--no-cache` force full uncached CI execution.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (7 files, +592/-92)"]
    Commit --> S0
    S1["tests (2 files, +251/-0)"]
    Commit --> S1
    S2["models (3 files, +65/-5)"]
    Commit --> S2
    S3["verification (2 files, +7/-5)"]
    Commit --> S3
    S4["(root) (2 files, +6/-4)"]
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

The proof cache hashes each harness, its transitive local dependencies, the toolchain lockfile, and runner options into a canonical SHA-256 key.
The object cache validates each compiled object against its command digest, required sibling artefacts, and Make depfile prerequisites.

$$
K_{\text{proof}} = \mathrm{SHA\text{-}256}\bigl(v \;\Vert\; r \;\Vert\; \mathcal{C} \;\Vert\; \mathcal{T} \;\Vert\; \bigoplus_{i=1}^{n} H(f_i)\bigr)
$$

Here $v$ is the schema version, $r$ is the runner identity, $\mathcal{C}$ is the configuration payload, and $\mathcal{T}$ is the toolchain lockfile digest.
Each $f_i$ represents a transitive source, header, or specification dependency resolved before execution.

$$
K_{\text{obj}} = \mathrm{SHA\text{-}256}\bigl(\mathrm{JSON}(\text{argv}) \;\Vert\; \mathcal{E}\bigr), \qquad S = \frac{T_{\text{base}}}{T_{\text{warm}}} = \frac{890.35\ \text{s}}{393.22\ \text{s}} \approx 2.26\times
$$

Here $\mathcal{E}$ denotes extra input files such as sanitiser ignorelists, and $S$ measures the end-to-end VictoriOS CTest speedup.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 921 - 106 = 815
$$

$$
\mu_L = 64.19\ \text{LOC/file}, \qquad \sigma_L = 70.45\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for proof-and-object-caching](figures/2026-12-31-proof-and-object-caching-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 690
    bar [684, 251, 70, 12, 10]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 7 | +592 | -92 | 684 |
| `tests` | 2 | +251 | -0 | 251 |
| `models` | 3 | +65 | -5 | 70 |
| `verification` | 2 | +7 | -5 | 12 |
| `(root)` | 2 | +6 | -4 | 10 |

## 5. Verification Evidence

Vanguard self-checks and VictoriOS offline Podman CTest runs verified both caches:

| Command / Gate | Result | Elapsed Time (s) |
| :--- | :--- | ---: |
| `python3 vanguard.py dag .` | PASS | — |
| `python3 vanguard.py ste100 .` (`263` files, `2,059` sentences) | PASS | — |
| `python3 vanguard.py code-standards .` (`python=177`, `findings=0`) | PASS | — |
| `python3 vanguard.py test-matrix .` (`11/11` categories, `0` waivers) | PASS | — |
| `pytest tests/test_proof_cache.py tests/test_build_cache.py` (incl. ignorelist regression) | PASS (`23/23`) | — |
| VictoriOS CTest baseline (`14/14` gates) | PASS | `890.35 s` |
| VictoriOS CTest cold cache (`14/14` gates) | PASS | `611.08 s` |
| VictoriOS CTest warm cache (`14/14` gates) | PASS | `393.22 s` |
| `host_coverage_check` (baseline -> warm) | PASS | `50.72 s` -> `1.93 s` |
| `coverage_core_headers` (baseline -> warm) | PASS | `40.34 s` -> `1.79 s` |
| `sysml_verify` (`108` cached proofs, baseline -> warm) | PASS | `300.88 s` -> `96.42 s` |
| `test_matrix_check` (baseline -> warm) | PASS | `266.77 s` -> `132.90 s` |
| `host_sanitisers_and_fuzz_check` (post-fix warm run) | PASS | `6.31 s` |

The ignorelist fix preserves `mtime_ns` when `vanguard_ubsan_unsigned_ignorelist.txt` is unchanged, avoiding unnecessary recompilation of `75` object files.

## 6. Risks, Limitations, and Trade-Offs

- **External system headers:** Depfiles omit changes outside recorded paths; CI passes `--no-cache` (`VANGUARD_NO_CACHE=1`) to guarantee clean builds.
- **Unresolved dependencies:** When `proof_cache.py` cannot resolve a quoted header or extra source, it returns `None` and bypasses the cache.
- **Corrupt or stale cache:** Schema mismatch or invalid JSON in `.vanguard_cache/proof_cache.json` resets the in-memory cache cleanly.
- **Atomic writes:** Proof cache updates write to a process-scoped temporary file and replace the target atomically with `os.replace`.
- **Rollback strategy:** Set `cache = false` in `vanguard.toml`, export `VANGUARD_NO_CACHE=1`, or revert this commit to disable caching.
