# Engineering Report: Per-Commit Scientific Engineering Report Gate (`REQ-VG-012`)

- **Date:** `2026-12-23`
- **Subsystem:** `vanguard/commit_report.py`, `models/sysml/`, `verification/smt/`, `templates/`, `cmake/`
- **Requirements Impacted:** `REQ-VG-012`, `REQ-VG-012-01`, `REQ-VG-012-02`, `REQ-VG-012-03`, `REQ-VG-006-01`, `REQ-VG-006-04`, `REQ-VG-010-01`
- **Status:** Verified (`test-matrix` 11/11 gates green, `ste100` 0 violations, self-hosting traceability 41/41 requirements and 159/159 symbols)

## 1. Executive Summary

This change introduces a fail-closed, configuration-driven **Commit Engineering Report** subsystem (`REQ-VG-012`) across Vanguard and every downstream repository that consumes it. Substantive commits must now include a versioned Markdown report under `docs/reports/commits/` that opens with an Executive Summary, provides architectural and sequence diagrams alongside quantitative visualisations (`SVG` figures and Mermaid `xychart-beta` plots), and expresses technical findings with formal LaTeX mathematics. A hybrid classifier exempts report-only edits, repository chore paths, conventional chore prefixes without substantive triggers, small trivial fixes (`<= 15` changed lines across `<= 2` files), and explicit `Report-Exempt:` trailers carrying at least three rationale words. Across 18 changed files (`+2215` / `-16` lines, net `+2199` `LOC`), the implementation adds zero external runtime dependencies, stays inside Vanguard's 10-symbol leaf granularity cap, and achieves `81.8%` line, `84.0%` function, and `68.7%` branch coverage across all eleven testing disciplines.

## 2. Architectural and Behavioural Analysis

The new `CommitReportGate` assembly integrates cleanly with Vanguard's existing configuration, `CLI`, Git hook, CMake/CTest, and optional `sysml-verify` orchestration layers without breaking downstream consumers.

```mermaid
flowchart LR
    Diff["Git Index or Commit Range"] --> Cls["Commit Classifier (REQ-VG-012-01)"]
    Cfg["vanguard.toml [commit_report]"] --> Cls
    Cfg --> Val["Report Validator (REQ-VG-012-02)"]
    Cfg --> Scaf["Report & SVG Scaffolder (REQ-VG-012-03)"]
    Cls -->|"report_only / chore / trivial / trailer"| Exempt["EXEMPT (exit 0)"]
    Cls -->|"substantive"| Check{"Report in Diff?"}
    Check -->|"No"| Fail["FAIL (exit 1 + --init hint)"]
    Check -->|"Yes"| Val
    Val -->|"All predicates hold"| Pass["PASS (exit 0)"]
    Val -->|"Any violation"| Fail
    Scaf --> Md["YYYY-MM-DD-slug.md"]
    Scaf --> Svg["figures/*-diff-profile.svg"]
```

During commit creation or `CI` verification, the `commit-msg` hook or CTest gate evaluates the staged diff and commit message in a strict fail-closed sequence:

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Developer or Agent
    participant Hook as Git commit-msg Hook or CTest
    participant CLI as vanguard.py commit-report
    participant Git as Git Subprocess (bounded 15 s)
    participant Val as Report Validator and Style Checks
    Dev->>Hook: Commit staged changes with message file
    Hook->>CLI: Invoke --staged --commit-msg-file
    CLI->>Git: Run numstat and unified=0 symbol diff
    Git-->>CLI: FileDiffStat list and patch hunks
    CLI->>CLI: Evaluate hybrid exemption predicate E(c)
    alt E(c) is true
        CLI-->>Hook: Return EXEMPT (exit 0)
    else E(c) is false and report present
        CLI->>Val: Check summary, sections, Mermaid, SVG, LaTeX, UK/SI
        Val-->>CLI: ReportValidationResult
        CLI-->>Hook: Return PASS (0) or FAIL (1)
    else E(c) is false and report absent
        CLI-->>Hook: Return FAIL (exit 1 with --init hint)
    end
```

## 3. Mathematical and Scientific Formulation

Let a commit $c = (F, m)$ consist of a finite set of file diff records $F = \{f_1, \dots, f_k\}$ and a commit message $m$. Partition $F$ into report artefacts $F_R \subseteq F$ (Markdown files under `report_dir`) and non-report files $F_N = F \setminus F_R$. Define total non-report line churn and the substantive trigger predicate as:

$$
L(c) = \sum_{f \in F_N} \left(a_f + d_f\right), \qquad \tau(c) \iff \exists f \in F_N : \bigl(\text{path}(f) \in P_{\text{sub}} \lor S_{\Delta}(f) \neq \emptyset\bigr)
$$

where $a_f, d_f \in \mathbb{N}$ denote added and deleted lines, $P_{\text{sub}}$ is the configured set of substantive path patterns (`*.sysml`, `cmake/*`, `vanguard.toml`, `models/*`, `verification/*`), and $S_{\Delta}(f)$ is the set of added or removed top-level code symbols (`def`, `class`, `struct`, `enum`, `namespace`).

Let $t(m) \in \{\bot\} \cup \Sigma^*$ denote the parsed `Report-Exempt:` trailer value and let $w(s)$ count alphanumeric rationale tokens. The fail-closed trailer invalidity predicate and hybrid exemption predicate are:

$$
\text{bad}(c) \iff \bigl(t(m) \neq \bot\bigr) \land \bigl(w(t(m)) < W_{\min}\bigr)
$$

$$
E(c) \iff \neg \text{bad}(c) \land \Bigl(
    |F_N| = 0
    \lor \bigl(t(m) \neq \bot \land w(t(m)) \ge W_{\min}\bigr)
    \lor \bigl(\forall f \in F_N : \text{path}(f) \in P_{\text{chore}}\bigr)
    \lor \bigl(\text{prefix}(m) \in \Pi_{\text{chore}} \land \neg\tau(c) \land L(c) \le L_{\text{chore}}\bigr)
    \lor \bigl(\neg\tau(c) \land |F_N| \le N_{\text{triv}} \land L(c) \le L_{\text{triv}}\bigr)
\Bigr)
$$

with default thresholds $W_{\min} = 3$, $N_{\text{triv}} = 2$, $L_{\text{triv}} = 15$, and $L_{\text{chore}} = 40$. The overall gate acceptance predicate $G(c)$ satisfies strict soundness:

$$
G(c) \iff \neg \text{bad}(c) \land \Bigl(E(c) \lor \exists r \in F_R : V(r)\Bigr)
$$

where report validity $V(r)$ is the conjunction of ordered Executive Summary placement ($w_{\text{exec}}(r) \ge 25$), required thematic sections, visual count $v(r) \ge 2$, architectural or sequence diagram presence, quantitative chart presence, LaTeX mathematical expression count $\mu_{\text{math}}(r) \ge 1$, zero placeholder tokens, and British English plus metric SI unit compliance on non-math prose.

All validation stages execute in linear time $T(|r|, |F|) = O(|r| + |F| \log |F|)$ (dominated by sorting subsystem buckets by churn), with peak auxiliary space $S(|r|, |F|) = O(|r| + |F|)$. Across the 18 modified and added files of this commit:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 2215 - 16 = +2199\ \text{LOC}
$$

$$
\mu_{\text{sub}} = \frac{2231}{8} = 278.9\ \text{LOC/subsystem}, \qquad \sigma_{\text{sub}} = 423.8\ \text{LOC/subsystem}
$$

## 4. Quantitative Findings and Visualisations

The vector `SVG` chart below compares added versus deleted lines across all eight impacted top-level subsystems, highlighting that `60%` of total churn sits inside `vanguard/` (`1326` of `2231` changed lines) and `21%` sits inside automated tests (`458` lines).

![Subsystem diff profile for commit engineering report gate](figures/2026-12-23-commit-engineering-report-gate-diff-profile.svg)

```mermaid
xychart-beta
    title "Verification Gate Execution Time (ms)"
    x-axis ["unit", "smoke", "integ", "sys", "cov", "fuzz", "perf", "sec", "resil", "ux", "a11y"]
    y-axis "Duration (ms)" 0 --> 22000
    bar [316, 72, 10326, 437, 21151, 176, 640, 106, 1195, 507, 145]
```

| Gate ID | Category | Driver | Checks | Duration (`s`) | Peak `RSS` (`kB`) | Result |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `unit_core` | `unit` | `python_unittest` | 19 | `0.316` | `28963` | `PASS` |
| `smoke_cli` | `smoke` | `command` | 1 | `0.072` | `28963` | `PASS` |
| `integration_pipeline` | `integration` | `python_unittest` | 17 | `10.326` | `276829` | `PASS` |
| `system_e2e` | `system` | `python_unittest` | 3 | `0.437` | `276829` | `PASS` |
| `coverage_python` | `coverage` | `python_coverage` | 59 | `21.151` | `276829` | `PASS` |
| `fuzz_parsers` | `fuzz` | `python_fuzz` | 400 | `0.176` | `276829` | `PASS` |
| `performance_budget` | `performance` | `command` | 1 | `0.640` | `276829` | `PASS` |
| `security_static` | `security` | `static_security` | 19 | `0.106` | `276829` | `PASS` |
| `resilience_faults` | `resilience` | `python_unittest` | 20 | `1.195` | `276829` | `PASS` |
| `usability_cli` | `usability` | `cli_ux_a11y` | 7 | `0.507` | `276829` | `PASS` |
| `accessibility_cli` | `accessibility` | `cli_ux_a11y` | 2 | `0.145` | `276829` | `PASS` |

| Subsystem | Files | Added (`LOC`) | Deleted (`LOC`) | Total Churn (`LOC`) |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +1320 | -6 | 1326 |
| `tests` | 2 | +458 | -0 | 458 |
| `verification` | 1 | +171 | -0 | 171 |
| `models` | 3 | +121 | -0 | 121 |
| `templates` | 2 | +88 | -0 | 88 |
| `(root)` | 4 | +48 | -9 | 57 |
| `cmake` | 1 | +8 | -1 | 9 |
| `rules` | 1 | +1 | -0 | 1 |

## 5. Verification Evidence

- **`ASD-STE100`, British English, and metric SI check:** `python3 vanguard.py ste100 .` exited `0` (`48` files, `183` sentences checked, `0` violations).
- **Full-spectrum 11-discipline test matrix:** `python3 vanguard.py test-matrix . /tmp/vanguard-verify-build` exited `0` (`profile=cli_tool`, `gates=11`, `categories=11/11`, `waivers=0`). Coverage reached `81.8%` lines (floor `71.0%`), `84.0%` functions (floor `79.0%`), and `68.7%` branches (floor `63.0%`).
- **Mutation fuzzing:** `fuzz_parsers` ran `400` deterministic mutations over `validate_report_text` alongside existing `SysML` and style parsers in `0.176 s` with `0` crashes.
- **Static security gate:** Initial run flagged three `http://` string literals in `vanguard/commit_report.py` (two URL scheme prefix checks and the W3C `SVG` XML namespace URI). Explicit `# sec-allow` annotations resolved all findings (`19` files scanned, `0` issues).
- **Self-hosting traceability and granularity audit:** Verified `41` requirements (`10` parents, `31` leaves), `20` implementation files, `159` AST symbols, `0` orphans, `0` dangling citations, `0` component mismatches, and maximum leaf fan-out `10`.
- **`Z3` `SMT` proof syntax:** `python3 -m py_compile verification/smt/commit_report_soundness.py` exited `0`. Execution of `sysml-verify` and `Z3` queries remains pending local tool provisioning (`syster`, `z3`, and `TLC` are absent from `.cache/verify-tools` in this offline environment).

## 6. Risks, Limitations, and Trade-Offs

- **Structural versus semantic validation:** The validator enforces structural presence (Executive Summary ordering, Mermaid syntax headers, linked local figures, LaTeX math, placeholder rejection, British English, and SI units), not peer-review correctness of mathematical derivations. Human and agent reviewers retain responsibility for verifying equation soundness.
- **Heuristic exemption boundary:** Top-level symbol regexes detect Python `def`/`class` and C/C++ `class`/`struct`/`enum`/`namespace` deltas in unified diffs. Deep behavioural edits inside an existing function body remain governed by the `15`-line / `2`-file trivial cap and `substantive_path_globs`.
- **Offline solver execution limit:** Full `sysml-verify` execution against `syster`, `Z3`, and `TLC` requires running `python3 scripts/provision_tools.py --write-lock` in a networked environment.
- **Downstream opt-in compatibility:** Enabling `commit-report` inside `sysml-verify` (`enforce_in_sysml_verify = true`) and CTest (`ENABLE_COMMIT_REPORT`) stays opt-in so existing downstream Git-submodule consumers do not break unexpectedly during upgrades.
- **Rollback path:** Projects disable automated blocking in one step by removing `ENABLE_COMMIT_REPORT`, unsetting `enforce_in_sysml_verify`, or removing `.git/hooks/commit-msg`.
