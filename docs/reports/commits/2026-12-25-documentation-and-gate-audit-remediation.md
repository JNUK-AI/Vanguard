# Engineering Report: Documentation and Gate Audit Remediation

- **Date:** `2026-12-25`
- **Version:** `v1.3.0`
- **Scope:** `38` non-report file(s), `+417` / `-147` lines (`Delta = +270` LOC)

## 1. Executive Summary

This change promotes Vanguard to `v1.3.0` and resolves all seventeen documentation, template, manifest-schema, `DAG`, style-scanner, `TCB`, and formal-pipeline defects identified during the full repository audit. It upgrades `VanguardGatePipeline.tla` to all twelve `sysml-verify` stages, tightens `project_init_soundness.py` to exact 11-discipline taxonomy closure ($8 + 3$ in `python`, $5 + 6$ in `cpp23`), and extends `dag_isolation_soundness.py` to multi-entry `[[dag.library_isolation]]` arrays. In `vanguard/`, it adds missing `[proofs]`, `[testing]`, and C++ overlay keys to `config_schema.py`, closes the fail-open `[[dag.library_isolation]]` list bypass and C++ cycle check in `dag_check.py`, scans uppercase `.MD` phase files and four-backtick fences in `ste100`, emits `ASD-STE100`-clean Markdown from `write_traceability_markdown`, rejects unfilled `templates/commit_report.md`, and renders `@VANGUARD_REL@` into installed Git hooks. Across all `142` unit and system tests (`0` skipped), `96` style-checked files (`818` sentences), `68` Python files (`0` findings), `12/12` `Z3` `SMT` proofs, `TLA+`/`TLC`, and `11/11` `test-matrix` disciplines (`84.8%` line, `85.2%` function, `69.9%` branch coverage), every Vanguard gate exits `0`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff (38 files)"]
    S0["verification (4 files, +109/-43)"]
    S1["tests (4 files, +130/-3)"]
    S2["vanguard (10 files, +82/-38)"]
    S3["(root) (5 files, +55/-35)"]
    S4["templates (5 files, +23/-10)"]
    S5[".agents (6 files, +13/-13)"]
    Commit --> S0
    Commit --> S1
    Commit --> S2
    Commit --> S3
    Commit --> S4
    Commit --> S5
    Gate["12-Stage sysml-verify Pipeline"]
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
    participant CLI as vanguard/cli.py
    participant Schema as config_schema.py
    participant Dag as dag_check.py
    participant Ste as ste100_check.py
    participant Tla as VanguardGatePipeline.tla
    CLI->>Schema: Validate [proofs], [testing], and C++ gate overlays
    CLI->>Dag: Verify C++ and Python DAG cycles plus [[dag.library_isolation]]
    CLI->>Ste: Scan *.md and *.MD files with length-matched code fences
    CLI->>Tla: Verify 12-stage fail-closed pipeline invariants via TLC 2.19
    Tla-->>CLI: PASS verdict and STE100-compliant traceability_matrix.md
```

## 3. Mathematical and Scientific Formulation

Three updated formal invariants align the models, proofs, and runtime gates:

1. **Multi-Entry Library Isolation (`dag_isolation_soundness.py`):** For $M$ configured `[dag.library_isolation]` or `[[dag.library_isolation]]` entries, acceptance requires the conjunction across every library $m \in \{1, \dots, M\}$ and include $k$:

$$
I_{\text{lib}} = \bigwedge_{m=1}^{M} \bigwedge_{k} \neg\bigl(\operatorname{forbPrefix}(m, k) \lor \operatorname{forbSub}(m, k)\bigr)
$$

2. **Profile-Specific 11-Discipline Bootstrap Closure (`project_init_soundness.py`):** Every scaffolded workspace partitions the `11` canonical testing disciplines into $g_{\text{exec}}$ executed gates and $w_{\text{waived}}$ justified waivers:

$$
C_{\text{tax}} = (g_{\text{exec}} \ge 5) \land (w_{\text{waived}} \ge 0) \land (g_{\text{exec}} + w_{\text{waived}} = 11) \land w_{\text{just}} \land \bigl(p_{\text{py}} \implies (g_{\text{exec}}, w_{\text{waived}}) = (8, 3)\bigr) \land \bigl(p_{\text{cpp}} \implies (g_{\text{exec}}, w_{\text{waived}}) = (5, 6)\bigr)
$$

3. **Twelve-Stage Fail-Closed Pipeline (`VanguardGatePipeline.tla`):** Reaching `stage = "PASS"` implies every stage flag holds and no prior failure occurred:

$$
\text{stage} = \text{PASS} \implies \Bigl(\bigwedge_{s \in \mathcal{S}_{12}} \operatorname{ok}(s)\Bigr) \land \neg\text{failed\_seen}
$$

Across the `38` non-report files, net line delta and per-file dispersion are:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 417 - 147 = 270
$$

$$
\mu_L = 14.84\ \text{LOC/file}, \qquad \sigma_L = 17.98\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for documentation-and-gate-audit-remediation](figures/2026-12-25-documentation-and-gate-audit-remediation-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["verification", "tests", "vanguard", "(root)", "templates", ".agents"]
    y-axis "Changed Lines" 0 --> 160
    bar [152, 133, 120, 90, 33, 26]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `verification` | 4 | +109 | -43 | 152 |
| `tests` | 4 | +130 | -3 | 133 |
| `vanguard` | 10 | +82 | -38 | 120 |
| `(root)` | 5 | +55 | -35 | 90 |
| `templates` | 5 | +23 | -10 | 33 |
| `.agents` | 6 | +13 | -13 | 26 |
| `models` | 2 | +2 | -2 | 4 |
| `docs` | 1 | +2 | -2 | 4 |
| `rules` | 1 | +1 | -1 | 2 |

## 5. Verification Evidence

| Check | Command | Result | Duration / Footprint |
| :--- | :--- | :--- | ---: |
| Module import `DAG` | `python3 vanguard.py dag .` | `PASS` (acyclic `38`-module `ModuleDagSpec`) | `< 1 s` |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`96` files, `818` sentences, includes `docs/plans/*.MD` and `templates/commit_report.md`) | `< 2 s` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`68` Python files, `0` findings) | `< 2 s` |
| Unit and system tests | `python3 -m unittest discover -s tests -v` | `PASS` (`142/142` passed, `0` skipped) | `55 s` |
| `Z3` `SMT` proofs | `sysml-verify` (`12/12` scripts) | `PASS` (soundness `unsat`, valid models `sat`, mutants `sat`) | `< 0.15 s` each |
| `TLA+` / `TLC` `2.19` | `VanguardGatePipeline.tla` (`12` stages) | `PASS` (`TypeOK`, `SoundPassInvariant`, `FailClosedInvariant`, `Termination`) | `0.92 s` |
| Test matrix | `python3 vanguard.py test-matrix . build` | `PASS` (`11/11` categories, `0` waivers) | `120 s` |
| Python coverage | `coverage_python` (`142` checks) | `PASS` (`84.8%` line, `85.2%` function, `69.9%` branch) | `91 s`, `277263 kB` |
| Self-hosting `sysml-verify` | `python3 vanguard.py sysml-verify . build` | `PASS` (`89` reqs: `72` `verified`, `17` `audited_tcb`; `42` files, `556` symbols, `0` orphans; `0` `STE100` issues in `traceability_matrix.md`) | `125 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Downstream compatibility preserved:** `sysml/vanguard_normative.sysml` and `cmake/VanguardGates.cmake` remain untouched, and all newly added `config_schema.py` keys preserve backwards compatibility with existing `vanguard.toml` manifests.
- **Git hook template rendering:** `install-hooks` and `init-project --install-hooks` render `@VANGUARD_REL@` into `.git/hooks/` while preserving fallbacks to `tools/vanguard/vanguard.py` and root `vanguard.py` if raw templates are copied manually.
- **Historical report reconciliation:** All fifteen commit engineering reports and fourteen `SVG` figures under `docs/reports/commits/` now use metric `SI` units (`kB`, `MB`) and match exact non-report Git `numstat` totals.
- **Rollback strategy:** Reverting the working tree restores `6c92c11` cleanly with zero external state or lockfile changes.
