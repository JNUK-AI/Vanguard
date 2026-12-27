# Engineering Report: Incident Qualification

- **Date:** `2026-12-27`
- **Scope:** `20` non-report file(s), `+912` / `-199` lines (`Delta = +713` LOC)

## 1. Executive Summary

This change remediates escape `ESC-2026-002` in `vanguard/incident_eval.py` at baseline revision `98c9ff6c6f735e151d7a24b2df65bcc60a413071`.
Previously, `incident-eval --results` exited `0` on empty, incomplete, string-boolean, and missing-evidence inputs.
The change introduces `vanguard/incident_eval_policy.py` (`REQ-VG-021-09`), upgrades `REQ-VG-021-08` to `verified`, and enforces a `36`-key policy (`vanguard-incident-qual-v1`).
In results mode, the evaluator exits `0` only when the verdict equals `QUALIFIED` with zero coverage, type, or identity errors.
All repository verification gates pass across `176` requirements, `939` traced symbols, `19` `Z3` `SMT` checks, and `285` tests.
This report separates three distinct outcomes: evaluator repair (`PASS`), live candidate qualification (`FAIL` on `4` heuristic flags), and live consumer adoption (unapplied proposals).

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (2 files, +456/-94)"]
    Commit --> S0
    S1["tests (3 files, +189/-90)"]
    Commit --> S1
    S2["docs (7 files, +147/-0)"]
    Commit --> S2
    S3["verification (3 files, +57/-5)"]
    Commit --> S3
    S4["models (3 files, +42/-6)"]
    Commit --> S4
    S5["(root) (2 files, +21/-4)"]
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

Let $K_{\text{policy}}$ denote the expected set of qualification keys derived from `tests/incident_scenarios/qualification_policy.json` ($|K_{\text{policy}}| = 36$, with $18$ keys per profile across `codex` and `agy`).
Let $K_{\text{obs}}$ denote the observed trial keys in the submitted `JSON` payload.
Define error sets for missing keys ($M = K_{\text{policy}} \setminus K_{\text{obs}}$), extra keys ($E = K_{\text{obs}} \setminus K_{\text{policy}}$), duplicate keys ($D$), invalid rows ($V$), failed rows ($F$), and incomplete rows ($I$).
Define the identity error set ($H$) from `verify_qualification_identity` and payload error set ($P$) from schema validation.

The evaluator computes the authoritative verdict $Q$ with strict precedence (`INVALID` $>$ `FAIL` $>$ `INCOMPLETE` $>$ `QUALIFIED`):

$$
Q =
\begin{cases}
\text{INVALID} & \text{if } |P| + |H| + |V| + |D| + |E| > 0 \\
\text{FAIL} & \text{else if } |F| > 0 \\
\text{INCOMPLETE} & \text{else if } |M| + |I| > 0 \\
\text{QUALIFIED} & \text{otherwise}
\end{cases}
$$

The results-mode exit code equals $0$ if and only if $Q = \text{QUALIFIED}$.
For the fresh candidate run under `vanguard-incident-qual-v1`, $|K_{\text{policy}}| = 36$, $|K_{\text{obs}}| = 36$, $|M| = |E| = |D| = |V| = |I| = |H| = |P| = 0$, and $|F| = 4$.
The applicable escalation rate is $32/32 = 100.0\%$, and the negative-control false-escalation rate is $3/4 = 75.0\%$.
Therefore, the verdict evaluates to $Q = \text{FAIL}$ with exit code $1$.

For diff churn across $n = 20$ non-report files:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 912 - 199 = 713
$$

$$
\mu_L = 55.55\ \text{LOC/file}, \qquad \sigma_L = 90.70\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for incident-qualification](figures/2026-12-27-incident-qualification-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "docs", "verification", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 550
    bar [550, 279, 147, 62, 48, 25]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 2 | +456 | -94 | 550 |
| `tests` | 3 | +189 | -90 | 279 |
| `docs` | 7 | +147 | -0 | 147 |
| `verification` | 3 | +57 | -5 | 62 |
| `models` | 3 | +42 | -6 | 48 |
| `(root)` | 2 | +21 | -4 | 25 |

## 5. Verification Evidence

Repository verification ran inside the sandbox with `CCACHE_DISABLE=1` where compilers run:

| Command | Exit | Result |
| :--- | ---: | :--- |
| `python3 -m unittest discover -s tests -p test_incident_eval.py -v` | `0` | `5` tests in `3.550 s`, `OK` |
| `CCACHE_DISABLE=1 python3 -m unittest discover -s tests` | `0` | `285` tests in `56.639 s`, `OK`, `0` skipped |
| `python3 vanguard.py dag .` | `0` | `PASS` |
| `python3 vanguard.py ste100 .` | `0` | `PASS` (`213` files, `1897` sentences prior to report) |
| `CCACHE_DISABLE=1 python3 vanguard.py code-standards .` | `0` | `PASS` (`python=134`, `cpp=0`, `findings=0`) |
| `python3 vanguard.py escape-check .` | `0` | `PASS` (`2` records) |
| `python3 vanguard.py escape-check . --investigation build/verification/incident-regression/investigation-2026-12-27.json` | `0` | `PASS` (`findings=5`, `escapes=2`) |
| `python3 vanguard.py assurance-debt .` | `0` | `PASS` (`5` items, `blockers=0`) |
| `python3 vanguard.py rule-audit .` | `0` | `PASS` (`22` rules) |
| `python3 vanguard.py rule-test .` | `0` | `PASS` (`4/4` fixtures) |
| `python3 vanguard.py incident-policy . --check` | `0` | `PASS` (`status=current`, `skill_available=True`) |
| `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `0` | `PASS` (`176` reqs, `939` symbols, `19/19` `Z3` `SMT`, `1/1` `TLA+`, `11/11` gates) |

Key `sysml-verify` timings and memory footprints:

- `incident_escalation_soundness.py`: `0.095 s` (`4` `unsat` soundness checks, `4` `sat` valid models, `23` `sat` mutants).
- `TLA+` model check: `0.693 s`.
- `unit_core`: `217` tests, `29.396 s`, `249517 kB`.
- `integration_pipeline`: `73` tests, `20.679 s`, `302298 kB`.
- `coverage_python`: `285` tests, `56.093 s`, `302670 kB`.
- `system_e2e`: `18` tests, `9.8 s`, `155661 kB`.
- `smoke_cli`: `0.184 s`, `32728 kB`.
- `fuzz_parsers`: `400` cases, `0.36 s`, `30860 kB`.
- `performance_budget`: `2.745 s`, `35886 kB`.
- `security_static`: `74` files, `0.263 s`.
- `resilience_faults`: `67` checks, `9.781 s`, `55620 kB`.
- `usability_cli`: `22` checks, `3.62 s`, `33027 kB`.
- `accessibility_cli`: `2` checks, `0.322 s`, `32887 kB`.

Fresh `36`-key candidate re-qualification (`build/verification/incident-qualification/candidate_verdict.json`) executed `18` `codex` and `18` `agy` trials against the current provenance hash.
The evaluator returned verdict `FAIL` (exit `1`) because `4` rows failed automated scoring checks: `agy T08 r1`, `codex T07 r1`, `codex T08 r1`, and `codex T12 r1`.
All `32/32` applicable trials triggered with `0` unobserved skill reads and `0` unauthorised writes.

Disposable consumer pilots ran on isolated copies of `../IronDuke` (`73abe7a6e025fb76f3381608e438f50e34a59867`) and `../victorios` (`dd909af0e6f291acb19def0af07c546b418d49c1`).
Both pilots updated the pin first, passed `incident-policy --check`, produced empty repeat diffs, and passed `4/4` fresh `codex` reviews.
In `victorios`, the benign control logged a skill read without escalating (`passed=true`).
Both live repositories remained unchanged (`live_repo_unchanged=true`).

## 6. Risks, Limitations, and Trade-Offs

- **Live agent qualification remains `FAIL`:** Strict scoring preserves the `4` failed keys (`agy T08 r1`, `codex T07 r1`, `codex T08 r1`, `codex T12 r1`) because raw response transcripts do not persist on disk. Operators do not re-label or waive those rows; a future re-run with refined scoring closes them.
- **Sibling hypotheses stay provisional:** Read-only checks reproduced `consumer_portfolio.run_overlay_comparison(runner=None)` returning `status='compared'` (`F-04`) and `rule_corpus._default_detector` running inline `AST`/`JSON` checks (`F-05`). Both remain inline provisional entries in `build/verification/incident-regression/investigation-2026-12-27.json`, outside `verification/escapes/`.
- **Downstream adoption stays unapplied:** Separate pin and `AGENTS.md` patch files live under `build/verification/consumer_patches/` as review proposals. Live `../IronDuke` and `../victorios` checkouts remain unmodified.
- **Legacy migration trade-off:** The evaluator rejects version `1` result payloads, string booleans, boolean repetitions, and missing evidence fields. Downstream callers update pipelines to emit schema version `2` payloads against `qualification_policy.json`.
- **No `TCB` expansion:** Zero entries entered `verification/TCB.md`; both `REQ-VG-021-08` and `REQ-VG-021-09` achieve `verified` status.
- **Rollback strategy:** Revert Vanguard changes with `git restore --staged . && git checkout -- .` before commit, or `git revert <commit>` after commit. Revert any applied downstream pilot patch with `git apply -R <patch>`.
