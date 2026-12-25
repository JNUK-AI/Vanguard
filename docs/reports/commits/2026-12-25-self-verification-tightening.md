# Engineering Report: Self Verification Tightening

- **Date:** `2026-12-25`
- **Scope:** `59` non-report file(s), `+9224` / `-9561` lines (`Delta = -337` LOC)

## 1. Executive Summary

This commit tightens Vanguard's self-verification to match and exceed its consumer rules. It adds the `CC-009` maximum file-length rule (`<= 800` lines), closes the `CC-004` `all((...))` and `any((...))` tuple/list loophole (`116` calls reduced to `0`), splits five monolithic modules into `15` cohesive acyclic modules plus `libclang_abi.py` (largest `vanguard/*.py` is now `736` lines), and enforces a Python import `DAG` from `ModuleDagSpec` in `SysML`. It also expands `code-standards` to `63` Python files including `verification/` and `tests/`, expands `ste100` to `85` files including `.agents/skills/` and `templates/AGENTS.md.in`, and enforces `80% / 80% / 65%` aggregate and `45.0%` per-file Python coverage floors. All `10/10` `Z3` `SMT` proofs, local `sysml-verify` stages, `code-standards` (`0` findings), `ste100`, `dag`, and `11/11` `test-matrix` disciplines pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff (59 files)"]
    S0["vanguard (24 files, +6928/-6116)"]
    Commit --> S0
    S1["tests (13 files, +1528/-2361)"]
    Commit --> S1
    S2["verification (9 files, +533/-1024)"]
    Commit --> S2
    S3["models (3 files, +185/-28)"]
    Commit --> S3
    S4["(root) (2 files, +28/-13)"]
    Commit --> S4
    S5[".agents (5 files, +17/-17)"]
    Commit --> S5
    S6["rules & templates (3 files, +5/-2)"]
    Commit --> S6
    Gate["Self-Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
    S4 --> Gate
    S5 --> Gate
    S6 --> Gate
```

```mermaid
sequenceDiagram
    autonumber
    participant Model as SysML Models (ModuleDagSpec)
    participant Dag as dag_check.py
    participant Std as code_standards.py
    participant Cov as test_matrix_drivers.py
    Model->>Dag: Provide allowed acyclic module edges
    Dag-->>Dag: Reject undeclared edges and cycles
    Std-->>Std: Enforce CC-009 (<= 800 lines) and strict CC-004 (<= 12)
    Cov-->>Cov: Verify aggregate 80/80/65% and per-file >= 45.0%
```

## 3. Mathematical and Scientific Formulation

Four tightened invariants are formalised in `models/sysml/*.sysml` and `verification/smt/*.py`:

1. **File-length bound (`CC-009`):** Every unexempted Python or C++23 file satisfies

$$
L_{\text{file}} \le L_{\max} = 800
$$

2. **Strict cyclomatic complexity (`CC-004`):** Counting single tuple/list literal arguments to `all(...)` and `any(...)` closes the boolean-combinator bypass:

$$
M = 1 + B_{\text{ctrl}} + B_{\text{bool}} + B_{\text{tuple}} \le 12
$$

3. **Python import `DAG`:** Every internal import edge in `vanguard/` must belong to `ModuleDagSpec` and remain cycle-free:

$$
E_{\text{actual}} \subseteq E_{\text{spec}} \land \operatorname{acyclic}(V, E_{\text{actual}})
$$

4. **Per-file Python coverage floor:** Every non-empty file $f \in S$ must clear the line-coverage threshold:

$$
\forall f \in S.\ L_f > 0 \implies \frac{c_f}{L_f} \ge 0.45
$$

Across the `59` staged non-report files, net line delta and per-file dispersion are:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 9224 - 9561 = -337
$$

$$
\mu_L = 318.39\ \text{LOC/file}, \qquad \sigma_L = 362.08\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for self-verification-tightening](figures/2026-12-25-self-verification-tightening-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification", "models", "(root)", ".agents"]
    y-axis "Changed Lines" 0 --> 13050
    bar [13044, 3889, 1557, 213, 41, 34]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 24 | +6928 | -6116 | 13044 |
| `tests` | 13 | +1528 | -2361 | 3889 |
| `verification` | 9 | +533 | -1024 | 1557 |
| `models` | 3 | +185 | -28 | 213 |
| `(root)` | 2 | +28 | -13 | 41 |
| `.agents` | 5 | +17 | -17 | 34 |
| `rules` | 2 | +4 | -1 | 5 |
| `templates` | 1 | +1 | -1 | 2 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | ---: |
| Import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `ModuleDagSpec`) | `< 1 s` |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`85` files, `662` sentences) | `2.327 s`, `28165 kB` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`63` Python files, `0` findings) | `< 2 s` |
| `Z3` `SMT` proofs | `.cache/verify-tools/z3-venv/bin/python verification/smt/*.py` | `PASS` (`10/10` soundness, model, mutants) | `0.074 s`–`0.102 s` each |
| Local `sysml-verify` | `syster`, `traceability`, `proof_hygiene`, `TLC` | `PASS` (`4` `SysML`, `86` reqs, `540` symbols, `0` orphans) | `TLC 0.755 s` |
| Test matrix | `python3 vanguard.py test-matrix . build` | `PASS` (`11/11` categories, `0` waivers) | `144 s` total |
| Python coverage | `coverage_python` (`127` checks, in-process `code_standards_const.py`) | `PASS` (`83.7%` L, `84.3%` F, `69.0%` B; min file `47.5%`) | `87.451 s`, `277472 kB` |

Adding in-process tests raised `vanguard/code_standards_const.py` coverage from `23.2%` line / `5.9%` function / `4.7%` branch to `92.4%` (`207/224`) line / `100.0%` (`17/17`) function / `77.4%` (`82/106`) branch. The lowest covered file is now `vanguard/misra_extra.py` at `47.5%` (`105/221`).

## 6. Risks, Limitations, and Trade-Offs

- **Downstream compatibility:** Existing module paths keep backwards-compatible re-exports. `CC-009` (`py_max_file_lines`, `cpp_max_file_lines`) and per-file coverage floors default cleanly and support explicit suppression or opt-out (`0` disables `CC-009`).
- **Traced coverage budget:** Running all `12` suites under `sys.settrace` takes `87.451 s`, so `coverage_python` sets `timeout_s = 120.0` while `default_timeout_s` stays `60.0 s`.
- **Toolchain lock preserved:** `verification/toolchain.lock` remains untouched to avoid overwriting the upstream host's tool hashes from commit `abfc0a1`. Because this host has different local tool hashes, `sysml-verify` stages were verified directly against `.cache/verify-tools`.
- **Rollback strategy:** Reverting this commit restores `843a009` cleanly without altering `verification/toolchain.lock` or downstream consumer APIs.
