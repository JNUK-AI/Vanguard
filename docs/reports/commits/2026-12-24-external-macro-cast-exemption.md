# Engineering Report: External Macro Cast Exemption

- **Date:** `2026-12-24`
- **Scope:** `2` non-report file(s), `+63` / `-1` lines (`Delta = +62` LOC)

## 1. Executive Summary

This change fixes a false positive in `MISRA-M23-001` inside `vanguard/code_standards.py` where C-style casts expanded from external or system header macros (such as `MAP_FAILED` in `<sys/mman.h>`) were flagged against the calling project translation unit. A new helper `_is_external_macro_spelling()` (`@satisfies REQ-VG-013-02`, keeping `REQ-VG-013-02` at `10/10` bound symbols) inspects `range.begin.spellingLoc.file` against the cached project file set, suppressing only external macro expansions while continuing to flag C-style casts written directly in project code or inside project-defined macros. Two unit tests in `tests/test_code_standards.py` verify both system-macro suppression and project-macro enforcement; `ste100`, `code-standards` (`23` Python files, `0` findings), and all `20` tests in `tests.test_code_standards` pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["tests (1 files, +47/-0)"]
    Commit --> S0
    S1["vanguard (1 files, +16/-1)"]
    Commit --> S1
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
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

Let $P$ denote the set of canonical project C++ file paths and let $\sigma(n)$ denote the resolved `range.begin.spellingLoc.file` path of a Clang AST `CStyleCastExpr` node $n$ (or $\bot$ when $n$ is not macro-expanded). Rule `MISRA-M23-001` emits a finding on $n$ if and only if:

$$
\text{Flag}_{001}(n) \iff \text{castKind}(n) \neq \text{ToVoid} \land \bigl(\sigma(n) = \bot \lor \sigma(n) \in P\bigr)
$$

Path resolution reuses `ctx["path_cache"]`, keeping per-node lookup complexity at $O(1)$ amortised time and adding zero extra Clang invocations.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 63 - 1 = 62
$$

$$
\mu_L = 32.00\ \text{LOC/file}, \qquad \sigma_L = 15.00\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for external-macro-cast-exemption](figures/2026-12-24-external-macro-cast-exemption-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["tests", "vanguard"]
    y-axis "Changed Lines" 0 --> 50
    bar [47, 17]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `tests` | 1 | +47 | -0 | 47 |
| `vanguard` | 1 | +16 | -1 | 17 |

## 5. Verification Evidence

- `python3 vanguard.py ste100 .`: exit `0` (`57` files, `281` sentences checked).
- `python3 vanguard.py code-standards .`: exit `0` (`23` Python files, `0` findings).
- `python3 -m unittest tests.test_code_standards -v`: exit `0` (`20` tests in `3.025 s`, including `test_system_macro_c_style_cast_not_flagged` and `test_project_macro_c_style_cast_still_flagged`).
- `pre-commit` and `commit-msg` hooks execute `format`, `ste100`, `code-standards`, `sysml-verify`, and `commit-report` prior to accepting the commit.

## 6. Risks, Limitations, and Trade-Offs

- **Scope of suppression**: Suppression applies strictly to `CStyleCastExpr` nodes whose `spellingLoc.file` resolves outside `project_files`; direct casts and project-macro casts remain enforced.
- **Nested macro chains**: Only the immediate `spellingLoc` reported by Clang's JSON AST is inspected, which matches standard POSIX/libc constant macros such as `MAP_FAILED`.
- **Rollback**: Reverting this single commit restores the prior behaviour cleanly with no schema or model migration.
