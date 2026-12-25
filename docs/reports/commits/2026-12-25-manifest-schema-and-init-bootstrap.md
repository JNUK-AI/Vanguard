# Engineering Report: Manifest Schema And Init Bootstrap

- **Date:** `2026-12-25`
- **Scope:** `24` non-report file(s), `+2604` / `-443` lines (`Delta = +2161` LOC)

## 1. Executive Summary

This change closes silent `vanguard.toml` configuration drift and upgrades `init-project` so newly bootstrapped `python` and `cpp23` repositories pass full Vanguard gates immediately. It adds fail-closed schema validation in `vanguard/config_schema.py` (`614` lines, reserving `[custom]` for downstream metadata and rejecting alias conflicts and boolean-as-number coercion), splits full-fidelity starter templates into `vanguard/project_init_templates.py`, and fixes WebKit `Standard: Latest` in `templates/.clang-format`. Two new `Z3` `SMT` proofs promote `REQ-VG-006-03/04` and `REQ-VG-014*` from `runtime` to `verified`, bringing Vanguard to `72` `verified` and `17` `audited_tcb` requirements (`0` `runtime`). All `12/12` `Z3` proofs, `TLA+`/`TLC` (`0.849 s`), `11/11` `test-matrix` disciplines (`84.5%` line, `84.8%` function, `69.5%` branch coverage), `code-standards` (`68` Python files, `0` findings), `ste100` (`90` files), and `sysml-verify` pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (4 files, +1434/-395)"]
    Commit --> S0
    S1["docs (5 files, +460/-0)"]
    Commit --> S1
    S2["tests (4 files, +370/-0)"]
    Commit --> S2
    S3["verification (2 files, +196/-0)"]
    Commit --> S3
    S4["models (3 files, +129/-40)"]
    Commit --> S4
    S5["(root) (4 files, +13/-7)"]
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

Two new `Z3` `SMT` soundness proofs formalise the manifest schema and project bootstrap invariants:

1. **Manifest Schema Soundness (`manifest_schema_soundness.py`):** Every top-level entry $e \in M$ is a `TOML` table in the recognised set $K \cup \{\text{custom}\}$, British and American sanitiser aliases are mutually exclusive, and every non-`custom` key and value satisfies its declared type with disjoint booleans and numbers:

$$
S_{\text{manifest}}(M) = \bigwedge_{e \in M} \bigl(\operatorname{isTable}(e) \land e \in K \cup \{\text{custom}\}\bigr) \land \neg(u_{\text{uk}} \land u_{\text{us}}) \land \bigwedge_{e \ne \text{custom}} \bigl(\operatorname{keys}(e) \subseteq \mathcal{K}_e \land \operatorname{typed}(e)\bigr)
$$

2. **Bootstrap Soundness (`project_init_soundness.py`):** Every accepted workspace selects exactly one profile $p \in \{\text{cpp23}, \text{python}\}$, produces a schema-valid manifest, traces non-requirement markers in `TCB.md`, satisfies leaf fan-out limits, closes all `11` canonical testing disciplines via executed gates and justified waivers ($8 + 3$ for `python`, $5 + 6$ for `cpp23`), and refuses unforced overwrites:

$$
B_{\text{init}}(W) = (p_{\text{cpp}} \oplus p_{\text{py}}) \land S_{\text{manifest}}(M_W) \land (c_{\text{parent}} \ge 2) \land (f_{\text{leaf}} \le 1) \land (s_{\text{leaf}} \le 10) \land (g_{\text{exec}} \ge 5) \land (g_{\text{exec}} + w_{\text{waived}} = 11) \land w_{\text{just}} \land \bigl(\operatorname{exists}(f) \implies \operatorname{force}\bigr)
$$

Across the `24` non-report files, net line delta and per-file dispersion are:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 2604 - 443 = 2161
$$

$$
\mu_L = 126.96\ \text{LOC/file}, \qquad \sigma_L = 198.59\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for manifest-schema-and-init-bootstrap](figures/2026-12-25-manifest-schema-and-init-bootstrap-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "docs", "tests", "verification", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 1830
    bar [1829, 460, 370, 196, 169, 20]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +1434 | -395 | 1829 |
| `docs` | 5 | +460 | -0 | 460 |
| `tests` | 4 | +370 | -0 | 370 |
| `verification` | 2 | +196 | -0 | 196 |
| `models` | 3 | +129 | -40 | 169 |
| `(root)` | 4 | +13 | -7 | 20 |
| `templates` | 1 | +1 | -1 | 2 |
| `rules` | 1 | +1 | -0 | 1 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | ---: |
| Module import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `38`-module `ModuleDagSpec`) | `< 1 s` |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`90` files, `679` sentences) | `1.433 s`, `28247 kB` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`68` Python files, `0` findings) | `< 2 s` |
| Plan style audit | Vanguard `_check_markdown_file` on `docs/plans/` | `PASS` (`5` files, `0` violations) | `< 1 s` |
| `Z3` `SMT` proofs | `.cache/verify-tools/z3-venv/bin/python verification/smt/*.py` | `PASS` (`12/12` proofs, soundness + models + mutants) | `0.081 s`–`0.130 s` each |
| `TLA+` / `TLC` model | `VanguardGatePipeline.tla` via `sysml-verify` | `PASS` | `0.849 s` |
| Test matrix | `sysml-verify` `test_matrix` (`profile=cli_tool`) | `PASS` (`11/11` categories, `0` waivers) | `115.88 s` total |
| Python coverage | `coverage_python` (`136` checks, `0` skipped) | `PASS` (`84.5%` L, `84.8%` F, `69.5%` B) | `64.981 s`, `277439 kB` |
| Fuzzing | `fuzz_parsers` (includes `validate_manifest_schema`) | `PASS` (`400` checks, `0` crashes) | `0.386 s`, `25428 kB` |
| Self-hosting `sysml-verify` | `python3 vanguard.py sysml-verify . build --config build/_local_verify/vanguard.toml` | `PASS` (`89` reqs: `72` `verified`, `17` `audited_tcb`, `0` `runtime`; `42` files, `556` symbols, `0` orphans) | `120 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Downstream compatibility:** Existing valid `vanguard.toml` files remain valid without edits. Consumer metadata and project-local hook parameters fit inside the unrestricted `[custom]` top-level table. Legacy `[sanitizers]` (`uk-compat`) remains accepted when `[sanitisers]` is absent.
- **Formatting and `Doxygen` catches resolved:** `templates/.clang-format` now declares `Standard: Latest` (fixing rejection by `clang-format` 19.1.7), and `cpp23` starter projects configure `Doxyfile.in` through `CMake` `configure_file` without duplicate `@param` sections.
- **Toolchain lock preserved:** `verification/toolchain.lock` stays unmodified to preserve upstream host tool hashes. Self-hosting `sysml-verify` ran against a temporary local lock under `build/_local_verify/`, removed immediately after execution.
- **Python decorator coverage note:** `python_coverage` matches `co_firstlineno` against `ast.FunctionDef.lineno`, so starter `SampleValue.value()` uses a plain method matching the C++23 `API` instead of `@property` to report `4/4` functions covered.
- **Rollback strategy:** Reverting the working tree restores `0537c38` cleanly without altering `verification/toolchain.lock`, `cmake/VanguardGates.cmake`, or `sysml/vanguard_normative.sysml`.
