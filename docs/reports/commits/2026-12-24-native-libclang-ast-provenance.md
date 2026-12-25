# Native `libclang` AST Analysis and Unified Source Provenance

## Executive Summary

This change resolves two C++23 static analysis defects in Vanguard. First, it replaces `-ast-dump=json` as the default backend with direct native `libclang` AST traversal via Python `ctypes` inside isolated, memory-bounded worker subprocesses. Second, it unifies spelling-location and expansion-location source provenance across all AST-based `MISRA` C++:2023 rules and repairs delta-encoded `spellingLoc` tracking in the explicit JSON fallback.

On a representative dependency-heavy C++23 benchmark with four translation units and four headers, the native `libclang` backend reduces wall-clock time from `36.253 s` (with four timeouts) to `1.968 s` (`18.4` times faster) and reduces output volume from `1,237.82 MB` to `1,816` bytes (`1.82 kB`). All `20` AST rule identifiers match between both backends, and `MAP_FAILED` no longer triggers false positives.

## Architecture and Data Flow

```mermaid
flowchart LR
    CLI["vanguard/cli.py"] --> CS["vanguard/code_standards.py"]
    CS --> AST["vanguard/clang_ast.py"]
    AST -->|default: auto / libclang| W["python3 -m vanguard.libclang_ast"]
    W --> LC["libclang shared library (ctypes)"]
    W --> PROV["CursorProvenance (spelling + expansion)"]
    PROV --> RULES["vanguard/libclang_rules.py (20 AST rules)"]
    RULES --> OUT["Compact JSON findings (< 2 kB / TU)"]
    AST -->|explicit: json| JS["Streaming JSON AST fallback"]
```

## Root Causes

1. **Unbounded AST Serialisation:** `clang++ -Xclang -ast-dump=json` serialises standard library headers, third-party dependencies, and template instantiations before Vanguard can filter them. The byte counter measured the unfiltered stream against `clang_max_json_mb`, causing incomplete analysis and timeouts.
2. **Incomplete Source Provenance:** Prior checks in `dd442da` and `1dd4a50` inspected only `range.begin.spellingLoc.file` on selected rules (`MISRA-M23-001`, `023`, `024`, `029`, `033`, `035`, `036`, `038`). System-header macros leaked into `MISRA-M23-015` and `MISRA-M23-016`, and Clang JSON delta-encoding or macro-argument expansions could drop provenance metadata.

## Performance and Coverage Results

![Benchmark comparison between JSON AST dump and native libclang](figures/2026-12-24-native-libclang-ast-provenance-benchmark.svg)

| Metric | `json` Backend | `libclang` Backend | Improvement |
| :--- | ---: | ---: | :--- |
| Wall-clock time | `36.253 s` | `1.968 s` | `18.4x` faster |
| Sources completed | `0 / 4` (4 timeouts) | `4 / 4` | Full completion |
| Headers covered by TU | `0 / 4` | `4 / 4` | Full coverage |
| Serialised AST JSON | `1,237.82 MB` | `0.00 MB` | Eliminated |
| Total IPC output | `1,237,816,125` bytes | `1,816` bytes | `681,617x` smaller |
| Peak worker RSS | Not bounded | `203.6 MB` | Isolated per worker |
| Genuine `MISRA-M23-001` detected | `0 / 4` (timed out) | `4 / 4` | Complete detection |
| Repeated `MAP_FAILED` false positives | `0` | `0` | Zero false positives |

## Mathematical Analysis

Let $S_i$ be the serialised JSON size of translation unit $i$ and $R_i$ be the compact structured finding payload emitted by the `libclang` worker.

$$\rho_{\text{bytes}} = \frac{\sum_{i=1}^{4} S_i}{\sum_{i=1}^{4} R_i} = \frac{1{,}237{,}816{,}125}{1{,}816} \approx 6.82 \times 10^{5}$$

The wall-clock speedup on the four-TU parallel fixture is:

$$\sigma_{\text{time}} = \frac{T_{\text{json}}}{T_{\text{libclang}}} = \frac{36.253\ \text{s}}{1.968\ \text{s}} \approx 18.42$$

For source provenance, let $\text{spell}(n)$ denote the spelling file and $\text{exp}(n)$ denote the expansion file of AST node $n$. A finding is attributed to project code if and only if:

$$A(n) \iff \text{spell}(n) \in P \land \neg \text{sys}(\text{spell}(n))$$

where $P$ is the set of project-owned source and header paths and $\text{sys}(\cdot)$ denotes Clang's `isInSystemHeader` predicate. When $A(n)$ holds, Vanguard reports the violation at $\text{exp}(n)$ if $\text{exp}(n) \in P$, and at $\text{spell}(n)$ otherwise.

## Verification Summary

- `python3 vanguard.py ste100 .`: Passed across all documentation, models, and source files.
- `python3 vanguard.py code-standards .`: Passed with zero findings across `26` Python modules.
- `python3 vanguard.py sysml-verify . build`: Passed across `toolchain.lock`, `syster` (`79` requirements, `100%` cited), zero-orphan audit (`27` files, `484` symbols), all `9` `Z3` `SMT` proofs, `TLA+`, and all `11` testing matrix disciplines.
- Semantic parity: `test_libclang_and_json_backend_semantic_parity` verified identical findings across all `20` AST rule identifiers (`MISRA-M23-001`, `014`..`021`, `023`, `024`, `029`, `031`..`038`).
- Environment note: `../Orion` and `../Resolution` were not present on this host. Verification used representative dependency-heavy C++23 fixtures.
