# Engineering Report: Misra Cast Promotion And Const Method Parity

- **Date:** `2026-12-24`
- **Version:** `v1.1.1`
- **Scope:** `10` non-report file(s), `+605` / `-37` lines (`Delta = +568` LOC)

## 1. Executive Summary

This `v1.1.1` patch resolves three C++23 static analysis false positives across both the native `libclang` backend and the `JSON` `AST` backend. First, both backends skip direct conversion wrappers inside explicit casts while still inspecting nested subexpressions. Second, integral promotion checks use signed and unsigned interval containment rather than sign equality, so `uint8_t`, `uint16_t`, and `bool` promotions to `int` pass cleanly. Third, `MISRA-M23-019` detects implicit-`this` accesses, qualified base calls, non-const operator and member calls, local mutable aliases, mutable call arguments, and mutable pointer returns consistently across both backends. The suite passed all `116` tests, `11/11` matrix disciplines, `80` `SysML` requirements, `9` `Z3` `SMT` proofs, and `TLA+`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Cast["Explicit Cast Cursor (117, 124-128)"] --> Chain["in_explicit_cast Flag Chain"]
    Chain --> Skip["Skip Direct UnexposedExpr / isPartOfExplicitCast"]
    Skip --> Nested["Still Inspect Nested Call Arguments"]
    Promo["Implicit Integral Conversion"] --> Range["Interval Containment Test"]
    Range --> M023["MISRA-M23-023 Verdict"]
    Method["Non-Static Method Body"] --> LC["libclang: MemberRefExpr + clang_getArgType"]
    Method --> JS["JSON: CXXThisExpr + valueCategory"]
    LC --> M019["MISRA-M23-019 Parity Verdict"]
    JS --> M019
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

For `MISRA-M23-023`, let each integral type have bit width $b$ and signedness $s \in \{\text{true}, \text{false}\}$. Its closed representable interval is:

$$
\text{range}(b, s) =
\begin{cases}
[-2^{b-1},\ 2^{b-1} - 1] & \text{if } s = \text{true} \\
[0,\ 2^{b} - 1] & \text{if } s = \text{false}
\end{cases}
$$

An implicit conversion from source interval $[s_{\min}, s_{\max}]$ to destination interval $[d_{\min}, d_{\max}]$ outside an explicit cast emits `MISRA-M23-023` if and only if:

$$
F_{023} \iff \neg e \land (s_{\min} < d_{\min} \lor s_{\max} > d_{\max})
$$

Here $e$ holds when Clang marks the conversion as part of an explicit cast. Mandatory promotion from `uint16_t` to `int` satisfies $[0, 65535] \subseteq [-2^{31}, 2^{31}-1]$, so $F_{023}$ evaluates to false.

For `MISRA-M23-019`, a non-static, non-const, non-virtual member method triggers a diagnostic if and only if none of the mutation predicates hold:

$$
F_{019} \iff m \land \neg \text{static} \land \neg \text{const} \land \neg (M_{\text{explicit}} \lor M_{\text{implicit}} \lor M_{\text{alias\_or\_arg}})
$$

The `libclang` backend binds `clang_getNumArgTypes` and `clang_getArgType` and fixes `CXType_LValueReference` to `103` so reference parameters and aliases match the `JSON` backend.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 605 - 37 = 568
$$

$$
\mu_L = 64.20\ \text{LOC/file}, \qquad \sigma_L = 70.96\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for misra-cast-promotion-and-const-method-parity](figures/2026-12-24-misra-cast-promotion-and-const-method-parity-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 310
    bar [309, 186, 114, 29, 4]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +274 | -35 | 309 |
| `tests` | 1 | +186 | -0 | 186 |
| `verification` | 1 | +114 | -0 | 114 |
| `models` | 2 | +29 | -0 | 29 |
| `(root)` | 2 | +2 | -2 | 4 |

| Regression Fixture | `v1.1.0` False Positives | `v1.1.1` False Positives | Backend Parity |
| :--- | ---: | ---: | :--- |
| 3-line `static_cast` + `uint16_t` equality | `2` (`libclang`), `2` (`json`) | `0` (`libclang`), `0` (`json`) | Exact match |
| `casts_parity.cpp` (`MISRA-M23-023` suite) | Flagged safe casts and promotions | `0` false positives; `7` true positives | Exact match |
| `m019_parity.cpp` (`MISRA-M23-019` suite) | Missed implicit-`this` and aliases | `0` false positives; `14` true positives | Exact match |

## 5. Verification Evidence

- `python3 -m unittest discover -s tests -v`: Exited `0` (`116` tests in `36.863 s`, `OK`).
- `python3 vanguard.py ste100 .`: Exited `0` (`60` files, `285` sentences checked).
- `python3 vanguard.py code-standards .`: Exited `0` (`python=26`, `cpp=0`, `findings=0`).
- `python3 vanguard.py test-matrix . build`: Exited `0` (`11` gates, `11/11` categories, `0` waivers).
- `python3 vanguard.py sysml-verify . build`: Exited `0` (`80` requirements, `100%` cited, `27` files and `498` symbols traced, `9` `Z3` `SMT` proofs, `TLA+`).
- `code_standards_soundness.py`: Verified `unsat` soundness, `sat` valid models, and `sat` relaxed mutants in `0.124 s`.

## 6. Risks, Limitations, and Trade-Offs

- **Local Alias Flow:** Alias tracking follows direct mutable reference and pointer variable initialisers within one method body. Transitive multi-hop reassignments outside the method remain outside single-translation-unit analysis.
- **Unresolved Template Calls:** Dependent member calls treat non-const bases conservatively as mutating to prevent false positives on uninstantiated templates.
- **Rollback Strategy:** Revert the single `v1.1.1` commit and delete tag `v1.1.1` to restore `v1.1.0` cleanly.
