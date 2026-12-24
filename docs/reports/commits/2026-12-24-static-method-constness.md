# Engineering Report: Static Method Constness

- **Date:** `2026-12-24`
- **Requirements Impacted:** `REQ-VG-013`, `REQ-VG-013-04`, `REQ-VG-013-08`, `REQ-VG-013-10`
- **Scope:** `8` non-report file(s), `+377` / `-27` lines (`Delta = +350` LOC)

## 1. Executive Summary

This change fixes a false-positive defect in Vanguard's `MISRA-M23-019` constness rule where legal C++23 `static` member functions were flagged as missing `const`, and splits C++23 constness enforcement into a dedicated atomic `SysML` v2 leaf requirement (`REQ-VG-013-10`, `Cpp23ConstnessDefaults`). Clang's JSON AST omits `"storageClass": "static"` on out-of-line `static` definitions, explicit specialisations of `static` member function templates, and implicitly `static` class-specific allocation operators (`operator new`, `operator new[]`, `operator delete`, `operator delete[]`). Vanguard now tracks static `CXXMethodDecl` IDs during AST streaming with a compiled-regex filter (visiting only `0.71%` of lines in a 3,813,077-line STL AST fixture), propagates static membership across `previousDecl` links and `FunctionTemplateDecl` siblings, and skips implicitly `static` allocation operators. It also fixes the `dropped_hit` fallback in `vanguard/clang_ast.py` to retry via streaming with dropping disabled, preserving `start_file`, `max_json_mb`, and matching AST pointer IDs, and adds a fast-skip regex guard so dropped non-project declarations do not inflate `sys.settrace` coverage overhead. All 96 unit tests, all 11/11 test-matrix gates (`coverage_python` in `50.404 s`), `ste100`, `code-standards`, and `sysml-verify` (`65` requirements, `382` symbols, `9` Z3 SMT proofs, and `1` TLA+ model) pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Clang["clang++ -ast-dump=json"] --> Stream["_stream_project_ast_nodes (REQ-VG-013-08)"]
    Stream --> Guard{"Dropped non-project decl?"}
    Guard -- "No match" --> Skip["Fast-skip line"]
    Guard -- "Match or kept" --> Update["_update_stream_state"]
    Update --> Filter["_STATIC_STREAM_FILTER (0.71% of lines)"]
    Filter --> Obs["_track_static_method_line (REQ-VG-013-10)"]
    Obs --> Ids["static_method_ids"]
    Update -- "dropped_hit = True" --> Retry["Stream retry (drop_limit = 10^9)"]
    Retry --> Ids
    Ids --> Eval["_evaluate_clang_semantic_rules"]
    Eval --> Check["_check_const_method (REQ-VG-013-10, MISRA-M23-019)"]
```

```mermaid
sequenceDiagram
    autonumber
    participant TU as _analyse_single_clang_tu
    participant Stream as _stream_project_ast_nodes
    participant Obs as _track_static_method_line
    participant Eval as _check_const_method
    TU->>Stream: Stream Clang JSON AST stdout
    Stream->>Obs: Invoke on filtered declaration lines
    Obs-->>Stream: Collect static CXXMethodDecl IDs
    Stream-->>TU: Project AST nodes + static_method_ids
    TU->>Eval: Check node id, previousDecl, and implicit ops
    Eval-->>TU: Exempt static methods; flag non-static non-const
```

## 3. Mathematical and Scientific Formulation

For a member function declaration $m$, let $M(m)$ denote membership in a class, $S_{\text{inline}}(m)$ denote an explicit in-class `"storageClass": "static"` attribute, $S_{\text{decl}}(m)$ denote inheritance from a static declaration via `previousDecl` or a static `FunctionTemplateDecl` sibling, $S_{\text{alloc}}(m)$ denote an implicitly static allocation or deallocation operator, $W(m)$ denote state mutation or override exclusion, and $C(m)$ denote `const` qualification. The refined `MISRA-M23-019` violation predicate is:

$$
S(m) = S_{\text{inline}}(m) \lor S_{\text{decl}}(m) \lor S_{\text{alloc}}(m), \qquad V_{\text{M23-019}}(m) \iff M(m) \land \neg S(m) \land \neg W(m) \land \neg C(m)
$$

This guarantees zero false positives on static methods ($S(m) \implies \neg V_{\text{M23-019}}(m)$) while preserving completeness on non-static non-mutating non-`const` methods. On a 3,813,077-line STL-heavy Clang JSON AST fixture (`<vector>` and `<string>`), the compiled-regex stream filter reduces observer invocations to:

$$
\rho_{\text{obs}} = \frac{26{,}926}{3{,}813{,}077} \approx 0.00706 = 0.71\%
$$

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 377 - 27 = 350, \qquad \mu_L = 50.50\ \text{LOC/file}, \qquad \sigma_L = 52.85\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for static-method-constness](figures/2026-12-24-static-method-constness-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["tests", "vanguard", "verification", "models", "rules", "(root)"]
    y-axis "Changed Lines" 0 --> 170
    bar [169, 123, 75, 33, 2, 2]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `tests` | 1 | +169 | -0 | 169 |
| `vanguard` | 2 | +100 | -23 | 123 |
| `verification` | 1 | +75 | -0 | 75 |
| `models` | 2 | +31 | -2 | 33 |
| `rules` | 1 | +1 | -1 | 2 |
| `(root)` | 1 | +1 | -1 | 2 |

## 5. Verification Evidence

Every mandatory Vanguard verification command exited `0` when run sequentially:

| Command | Result | Observed Metrics |
| :--- | :--- | :--- |
| `python3 vanguard.py ste100 .` | `PASS` | `57` files, `259` sentences checked |
| `python3 vanguard.py code-standards .` | `PASS` | `python=23`, `cpp=0`, `findings=0` |
| `python3 -m unittest discover -s tests -v` | `PASS` | `96` tests in `28.983 s` |
| `python3 vanguard.py test-matrix . build` | `PASS` | `11/11` categories, `0` waivers, `coverage_python` in `50.404 s` |
| `python3 vanguard.py sysml-verify . build` | `PASS` | `65` requirements (`46` verified, `16` audited TCB, `3` runtime), `24` files / `382` symbols traced, `9` Z3 SMT proofs (`code_standards_soundness.py` in `0.089 s`), `1` TLA+ model (`0.709 s`), `11/11` matrix gates |

Two new real-Clang C++23 regression tests in `tests/test_code_standards.py` verify zero false positives and zero false negatives:
- `test_misra_m23_019_static_methods_allowed_and_non_static_enforced`: covers in-class and out-of-line `static` methods, `static constexpr`, `static consteval`, `static inline`, nested-class statics, C++23 `static operator()`, `static operator[]`, static lambdas, static member function templates and explicit specialisations, class template partial and explicit specialisations, implicitly static `operator new`/`operator new[]`/`operator delete`/`operator delete[]`, and negative controls (`beforeStaticField` immediately before `static int staticField;`, `nonStaticTmplAfterStatic`, `outOfLineNonStatic`, `sharedName`, and `withStaticLocal`).
- `test_misra_m23_019_static_methods_with_non_project_header`: verifies accurate static tracking and non-static enforcement across the `dropped_hit` streaming retry path when a class declaration lives in a non-project header.

## 6. Risks, Limitations, and Trade-Offs

- **Clang JSON field ordering:** `_track_static_method_line` relies on `"id"` immediately preceding `"kind": "CXXMethodDecl"`, which matched `100%` of declarations across a 3,814,133-line STL-heavy Clang AST dump. Future Clang major versions changing JSON field order would require updating `_AST_ID_RE` matching.
- **Line-scanning cost under `sys.settrace`:** `coverage_python` completes in `50.404 s` against the `60.0 s` default gate timeout; the `_DROPPED_INTEREST_RE` fast-skip guard keeps substantial headroom, and untraced execution finishes `96` tests in `28.983 s` (`unit_core` in `15.976 s`).
- **Symbol granularity headroom:** Splitting `REQ-VG-013-10` restores headroom for `REQ-VG-013-04` (`7/10` symbols) and gives `REQ-VG-013-10` `3/10` symbols; `REQ-VG-013-08` (`vanguard/clang_ast.py`) remains at `10/10` symbols, so future AST pipeline helpers require a new atomic leaf requirement.
- **Rollback strategy:** Revert the commit to restore the previous `MISRA-M23-019` check and `64`-requirement model baseline; no on-disk schema, manifest, or downstream CMake compatibility contract changed.
