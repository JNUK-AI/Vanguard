# Engineering Report: Header Ast And Self Standards

- **Date:** `2026-12-24`
- **Scope:** `24` non-report file(s), `+4141` / `-2702` lines (`Delta = +1439` LOC)

## 1. Executive Summary

This change closes a C++ header blind spot in Vanguard's Clang C++23 JSON-AST analyser (`vanguard/code_standards.py`) and brings Vanguard's own 21 Python source files into full Clean Code compliance (`121` findings reduced to `0`). Previously, mixed header/source projects dropped `.h`/`.hh`/`.hpp`/`.hxx` files from AST analysis and skipped `#include`d project headers during `.cpp` traversal. The analyser now resolves and caches active project files during TU traversal, honours per-file inline `misra-cpp23-exempt` directives, deduplicates findings across TUs, and analyses unvisited standalone headers directly with `-x c++-header`. Eight atomic `SysML` leaf requirements were added model-first, all 14 legacy Python modules were decomposed to meet Clean Code caps, `vanguard.toml` enables strict self-enforcement in `sysml-verify`, `TLA+`/`TLC` is pinned to immutable `v1.7.4` (`TLC 2.19`), and `README.md` documents Debian Trixie setup. Full self-hosting `sysml-verify` passes across all 57 requirements, 9 Z3 SMT proofs, TLA+, and 11/11 test matrix categories.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (15 files, +3715/-2676)"]
    Commit --> S0
    S1["models (2 files, +234/-2)"]
    Commit --> S1
    S2["tests (1 files, +133/-1)"]
    Commit --> S2
    S3["verification (2 files, +38/-5)"]
    Commit --> S3
    S4["(root) (3 files, +19/-16)"]
    Commit --> S4
    S5["scripts (1 files, +2/-2)"]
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

Let $P = S \cup H$ denote the set of collected project C++ files partitioned into source translation units $S$ and header files $H$. During Clang JSON-AST traversal of each $s \in S$, every AST node $n$ resolves to a canonical file path $\phi(n)$ cached in $O(1)$ amortised time; the node is evaluated if and only if $\phi(n) \in P$, recording $V \subseteq P$ as the visited project set. Each unvisited standalone header $h \in H \setminus V$ is then analysed with `-x c++-header`, yielding total header coverage:

$$
\text{Coverage}(H) = \frac{|(H \cap V) \cup (H \setminus V)|}{|H|} = 1
$$

Diagnostic deduplication over the tuple key $k = (\text{file}, \text{line}, \text{rule}, \text{message})$ guarantees each unique header violation is emitted at most once across $|S|$ translation units, with traversal time $O(|S| \cdot N_{\text{project}} + |H \setminus V| \cdot N_{\text{hdr}})$ while skipping system header subtrees in $O(1)$.

For Vanguard's own Clean Code refactoring, every Python function $f$ across all $21$ tracked files satisfies the bounded structural invariants $L(f) \le 50$, $p(f) \le 5$, $d(f) \le 4$, and $M(f) \le 12$, while every `SysML` leaf requirement $r$ satisfies $|\text{symbols}(r)| \le 10$ across $331$ bound symbols and $57$ requirements.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 4141 - 2702 = 1439
$$

$$
\mu_L = 285.12\ \text{LOC/file}, \qquad \sigma_L = 370.76\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for header-ast-and-self-standards](figures/2026-12-24-header-ast-and-self-standards-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "models", "tests", "verification", "(root)", "scripts"]
    y-axis "Changed Lines" 0 --> 6400
    bar [6391, 236, 134, 43, 35, 4]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 15 | +3715 | -2676 | 6391 |
| `models` | 2 | +234 | -2 | 236 |
| `tests` | 1 | +133 | -1 | 134 |
| `verification` | 2 | +38 | -5 | 43 |
| `(root)` | 3 | +19 | -16 | 35 |
| `scripts` | 1 | +2 | -2 | 4 |

## 5. Verification Evidence

- `python3 vanguard.py sysml-verify . build`: exit `0` (`47 s`), verifying `toolchain.lock` (`syster 0.5.1-alpha`, `z3 4.13.4`, `tlc 2.19`), `SysML` v2 validation (`4` files), traceability (`57` requirements, `100%` cited), zero-orphan audit (`22` files, `331` symbols), `9/9` Z3 SMT proofs (`0.071 s`–`0.100 s`, including updated `code_standards_soundness.py`), `TLA+` (`0.754 s`), `11/11` test matrix categories (`0` waivers, peak RSS `277083 kB`), and `code-standards` (`21` Python files, `0` findings).
- `python3 vanguard.py ste100 .`: exit `0` (`53` files, `251` sentences checked).
- `python3 -m unittest discover -s tests -v`: exit `0` (`75` tests, including `4` new header Clang AST regression tests in `tests/test_code_standards.py`).

## 6. Risks, Limitations, and Trade-Offs

- **Standalone header context**: Headers that rely on macros or prior includes from a specific `.cpp` file are analysed through their including `.cpp` TU whenever included; only unvisited headers fall back to standalone `-x c++-header` parsing with configured `include_dirs`.
- **Two public API parameter waivers**: `run_commit_report_check` and `scaffold_commit_report` in `vanguard/commit_report.py` retain `# clean-allow: CC-002` to preserve backward-compatible keyword-argument signatures for downstream callers and tests.
- **Rollback**: All changes are self-contained in this single commit and can be reverted cleanly via `git revert` without external state migration.
