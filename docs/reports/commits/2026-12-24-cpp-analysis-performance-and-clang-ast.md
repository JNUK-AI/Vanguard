# Engineering Report: Deterministic C++23 Analysis and Streaming Clang AST

- **Date:** `2026-12-24`
- **Baseline Revision:** `6e66e35`
- **Requirements Impacted:** `REQ-VG-013`, `REQ-VG-013-01`..`REQ-VG-013-09`
- **Scope:** `vanguard/cpp_parser.py`, `vanguard/clang_ast.py`, `vanguard/code_standards.py`, `models/sysml/`, `verification/smt/code_standards_soundness.py`, `tests/test_cpp_performance.py`, `tests/test_code_standards.py`, `tests/fuzz_harnesses.py`, `rules/CODING_STANDARDS.md`, `vanguard.toml`, `AGENTS.md`

## 1. Executive Summary

This change permanently eliminates the catastrophic regular-expression backtracking stall in Vanguard's C++23 analysis engine, resolves structural parsing inaccuracies, adds compilation-database-aware streaming Clang JSON-AST analysis, and closes fail-open gaps on empty inventories and missing tools. On a synthetic Orion-scale corpus of 180 C++ files and 340 Python files, total evaluation time drops from `69.241 s` (with `90` C++ files exceeding `500 ms`) to `0.906 s` (`76.4x` faster, `0` files exceeding `500 ms`). Adversarial 147-byte trailing-return inputs that previously timed out past `2000 ms` now complete in `0.742 ms`. For Clang C++23 AST analysis over STL-heavy files, streaming top-level project filtering cuts peak resident memory from `1912.8 MB` to `28.8 MB` (`66.4x` lower, parsing only `0.19%` of streamed JSON bytes) while adding `compile_commands.json` support, umbrella header batching, parallel workers, and explicit timeout and size-cap diagnostics. Five atomic `SysML` v2 leaf requirements (`REQ-VG-013-05`..`REQ-VG-013-09`) were introduced model-first alongside extended `Z3` `SMT` completeness proofs, and every new module meets Vanguard's Clean Code caps with zero `# clean-allow:` suppressions.

## 2. Root Cause and Architectural Redesign

Profiling `HEAD` (`6e66e35`) confirmed three distinct backtracking mechanisms in `_CPP_FUNC_RE` inside `vanguard/code_standards.py`:

1. **Cubic prefix backtracking** across Doxygen comment blocks converted into spaces and newlines by `_strip_cpp_comments_and_strings()`, triggered by `[\w:~<>&*,\s]+?` overlapping `\s+` under `re.MULTILINE`.
2. **Quadratic suffix backtracking** from `\s*` preceding `(?:\s)*\{` across multiline comments between `)` and `;`.
3. **Exponential suffix backtracking** from `->\s*[^;{]+` nested inside `(...)*`, where a 147-byte declaration with 20 `->` tokens exceeded `2000 ms`.

Secondary inefficiencies included repeated `text.count("\n", 0, offset)` scans and up to three redundant reads/masking passes per C++ file.

```mermaid
flowchart LR
    Src["C++23 Source or Header"] --> Lex["parse_cpp_source (O(N) Lexer, REQ-VG-013-05)"]
    Lex --> Mask["Masked Text and Lines"]
    Lex --> Tok["Token Stream and Bracket Map"]
    Tok --> Sig["Signature Parser (REQ-VG-013-06)"]
    Sig --> Scope["Scope, Body Metric, and Namespace Extractor (REQ-VG-013-09)"]
    Mask --> LexMisra["MISRA Lexical Rules (REQ-VG-013-02)"]
    Mask --> Dead["CC-006 Dead Code Check (REQ-VG-013-01)"]
    Src --> Ctx["Compilation Context Resolver (REQ-VG-013-07)"]
    Ctx --> Ast["Streaming Bounded Clang AST Engine (REQ-VG-013-08)"]
    Scope --> Report["Fail-Closed Report with Timings and Coverage"]
    LexMisra --> Report
    Dead --> Report
    Ast --> Report
```

```mermaid
sequenceDiagram
    autonumber
    participant Runner as evaluate_code_standards
    participant DB as load_compile_commands
    participant Pool as ThreadPoolExecutor
    participant Clang as clang++ -ast-dump=json
    participant Filter as _stream_project_ast_nodes
    Runner->>DB: Load build_dir/compile_commands.json
    DB-->>Runner: Safe per-TU flags and header fallback
    Runner->>Pool: Dispatch source translation units
    Pool->>Clang: Run syntax-only AST dump with timer
    Clang-->>Filter: Stream JSON stdout line by line
    Filter-->>Pool: Decode only project-file top-level nodes
    Pool-->>Runner: Deduplicated findings and visited headers
    Runner->>Pool: Batch unvisited headers into umbrella TUs
    Runner->>Pool: Fallback per-header for failed umbrella entries
```

## 3. Mathematical and Scientific Formulation

### 3.1 Backtracking Elimination

For a masked file of length $N$ containing $L$ comment-line starts and $M$ trailing tokens before a terminator, the legacy regular expression incurred worst-case runtime:

$$
T_{\text{regex}}(N, M, k) = \Omega\!\left(L \cdot M^2 + 2^k\right)
$$

where $k$ is the number of repeated `->` sequences inside the suffix quantifier. The replacement tokeniser scans each character exactly once and builds a matching delimiter map $\pi$ with one stack pass, bounding lexical and structural extraction to:

$$
T_{\text{lexer}}(N) = O(N), \qquad T_{\text{struct}}(T) = O(T) \quad (T \le N)
$$

Single-pass reuse across Clean Code, namespace alignment, and MISRA lexical rules eliminates the factor-of-three redundant file reads and removes all $O(K \cdot N)$ newline-counting loops.

### 3.2 Streaming Clang JSON-AST Memory Bound

Let $B_{\text{stream}}$ be the raw Clang JSON-AST output size and $B_{\text{proj}}$ be the subset of bytes belonging to top-level declarations whose active file lies in the project inventory $P$. Previously, Python materialised the full document tree in memory with peak allocation proportional to $B_{\text{stream}}$. Streaming top-level filtering retains only project subtrees:

$$
\rho = \frac{B_{\text{parsed}}}{B_{\text{stream}}} = \frac{1{,}466{,}767\ \text{B}}{776{,}788{,}828\ \text{B}} \approx 0.00189 = 0.19\%
$$

yielding a measured resident memory reduction ratio of:

$$
R_{\text{RSS}} = \frac{1{,}912{,}812\ \text{kB}}{28{,}788\ \text{kB}} \approx 66.44\times \quad (98.49\%\text{ reduction})
$$

## 4. Quantitative Benchmarks and Visualisations

![Before and after C++ analysis performance and peak memory](figures/2026-12-24-cpp-analysis-performance-and-clang-ast.svg)

```mermaid
xychart-beta
    title "Adversarial Micro-Benchmark Latency (ms, capped at 2000 ms)"
    x-axis ["100 Decls+Docs", "Enum 200", "50 Decls x 10 Docs", "20 Arrows"]
    y-axis "Latency (ms)" 0 --> 2100
    bar [684.1, 241.4, 2000.0, 2000.0]
    bar [49.9, 10.3, 38.2, 0.7]
```

### 4.1 Pathological Micro-Benchmarks

| Case | Size (`B`) | Baseline (`ms`) | After (`ms`) | Speedup |
| :--- | ---: | ---: | ---: | ---: |
| `class_100_decls_with_docs` | 18,605 | 684.08 | 49.89 | `13.7x` |
| `enum_200_items` | 2,709 | 241.38 | 10.31 | `23.4x` |
| `50_decls_10_doc_lines` | 37,389 | `> 2000.00` (timeout) | 38.15 | `> 52.4x` |
| `trailing_ret_20_arrows` | 147 | `> 2000.00` (timeout) | 0.74 | `> 2695x` |

### 4.2 Synthetic Orion-Scale Corpus (`180` C++ + `340` Python, Clang AST Disabled)

| Metric | Baseline (`6e66e35`) | After | Improvement |
| :--- | ---: | ---: | ---: |
| Total `evaluate_code_standards()` time (`s`) | 69.241 | 0.906 | `76.4x` faster |
| C++ clean-code loop total (`ms`, `tracemalloc` on) | 69,101.97 | 2,008.81 | `34.4x` faster |
| Per-file p50 latency (`ms`, `tracemalloc` on) | 375.19 | 10.37 | `36.2x` faster |
| Per-file p95 latency (`ms`, `tracemalloc` on) | 780.05 | 23.00 | `33.9x` faster |
| Per-file max latency (`ms`, `tracemalloc` on) | 795.97 | 37.52 | `21.2x` faster |
| C++ files exceeding `500 ms` | 90 | 0 | Eliminated |

### 4.3 STL-Heavy Clang AST Benchmark (`1` TU + `4` Headers with STL Includes)

| Metric | Baseline (`6e66e35`) | After | Notes |
| :--- | ---: | ---: | :--- |
| Peak RSS memory (`kB`) | 1,912,812 | 28,788 | `66.4x` lower (`98.5%` reduction) |
| JSON bytes streamed (`B`) | N/A | 776,788,828 | Streamed line by line |
| JSON bytes parsed (`B`) | full tree | 1,466,767 | `0.19%` of streamed bytes |
| Header coverage | TU + individual | 1 TU + 3 umbrella | `0` standalone fallback needed |
| Wall time (`s`) | 10.821 | 14.630 | Python line-streaming CPU trade-off on 1-TU fixture |
| Findings detected | 4 | 4 | Identical MISRA accuracy |

## 5. Verification Evidence and Coverage

- `verification/smt/code_standards_soundness.py`: Z3 proof extended with `inventory_non_empty`, `clang_available`, `ast_timeout_free`, and `ast_parse_ok` soundness (`unsat`), non-vacuity (`sat`), and mutant (`sat`) checks.
- `tests/test_cpp_performance.py`: 13 new regression tests covering linear scaling, backtracking shapes, peak memory, multiline constructors with member initialiser lists, destructors, templates, `requires` constraints, nested defaults, lambdas, overloaded operators, trailing return types, raw strings, digit separators, preprocessor continuations, namespace aliases, malformed declarations, `compile_commands.json` flag extraction, umbrella fallback, streaming byte ratio, missing `clang++`, timeouts, and empty inventories.
- `tests/fuzz_harnesses.py`: Expanded seed corpus with adversarial C++23 constructs (raw strings, digit separators, nested templates, arrow chains, `operator()`, malformed braces).
- `vanguard/code_standards.py`: Self-compliance passes across all 23 Python source files with zero findings and zero suppressions.
- `rules/CODING_STANDARDS.md`: Documents all new `[code_standards]` keys under `ASD-STE100`, British English, and SI units.

## 6. Remaining Limitations and Consumer Rollout

- **Live Orion and Resolution validation:** Both consumer repositories reside on a separate host not mounted in this workspace. After pulling this revision on that host, run `python3 vanguard.py code-standards <orion_root> <orion_build>` to confirm real-world timings and inspect Orion's actionable findings report.
- **Line-streaming CPU overhead:** On small single-TU fixtures with heavy STL includes, Python's line-by-line byte iteration adds ~`3.8 s` CPU time relative to C `json.loads`, though it eliminates multi-gigabyte RSS spikes (`66.4x` lower memory). Larger multi-TU projects amortise this cost through umbrella header batching and parallel `ThreadPoolExecutor` workers.
- **Namespace-reopening fallback:** If a project file reopens a system namespace (such as `namespace std`) after more than 40 lines of system declarations, the stream filter flags `dropped_hit` and falls back to full JSON parsing for that single TU to guarantee zero missed findings.
