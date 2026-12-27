# Engineering Report: Harness Agnostic Qualification

- **Date:** `2026-12-27`
- **Scope:** `23` non-report file(s), `+1707` / `-476` lines (`Delta = +1231` LOC)

## 1. Executive Summary

This change implements harness-agnostic, transcript-free incident qualification on Vanguard baseline `24842536d10e050001cec81f131767f2df3391c6` and remediates escape `ESC-2026-003` (`H1`–`H5`).
It introduces `vanguard/incident_eval_evidence.py`, adds requirements `REQ-VG-021-10` through `REQ-VG-021-13`, and migrates `qualification_policy.json` to a neutral `36`-key schema `v2` policy with zero profile keys.
Closed-schema `v3` parsing, non-reflecting diagnostics, campaign manifest binding, mandatory independent identity verification, and input-preserving atomic writes replace the earlier optional checks.
All repository verification gates pass across `180` requirements, `961` traced symbols, `19` `Z3` `SMT` checks, `1` `TLA+` check, and `11/11` test-matrix gates.
This report separates four outcomes: evaluator verification (`PASS`), live `v3` qualification (`INCOMPLETE`; historical `v1` `FAIL` preserved), custom harness exercise (not exercised), and live consumer adoption (unapplied proposals).

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (3 files, +803/-269)"]
    Commit --> S0
    S1["tests (4 files, +471/-183)"]
    Commit --> S1
    S2["docs (8 files, +193/-0)"]
    Commit --> S2
    S3["models (3 files, +130/-7)"]
    Commit --> S3
    S4["verification (3 files, +89/-5)"]
    Commit --> S4
    S5["(root) (2 files, +21/-12)"]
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

Let $K_{\text{neutral}}$ denote the expected canonical trial set from `tests/incident_scenarios/qualification_policy.json` (`incident-candidate-neutral-v2`, $|K_{\text{neutral}}| = 36$), defined over `(guide_variant, scenario_id, repetition)` with no profile component.
Let $M = K_{\text{neutral}} \setminus K_{\text{obs}}$, $E = K_{\text{obs}} \setminus K_{\text{neutral}}$, $D$, $D_t$, $V$, $F$, and $I$ denote missing keys, extra keys, duplicate keys, duplicate trial IDs, invalid rows, failed rows, and incomplete rows.
Let $P$, $H$, and $B$ denote payload, independent identity, and campaign manifest error sets, and let $C \in \{0, 1\}$ denote canonical input status.

The evaluator computes one authoritative verdict $Q$ with strict precedence (`INVALID` $>$ `FAIL` $>$ `INCOMPLETE` $>$ `UNQUALIFIED` $>$ `QUALIFIED`):

$$
Q =
\begin{cases}
\text{INVALID} & \text{if } |P| + |H| + |B| + |V| + |D| + |D_t| + |E| > 0 \\
\text{FAIL} & \text{else if } |F| > 0 \\
\text{INCOMPLETE} & \text{else if } |M| + |I| > 0 \\
\text{UNQUALIFIED} & \text{else if } C = 0 \\
\text{QUALIFIED} & \text{otherwise}
\end{cases}
$$

In `--results` mode, exit status equals $0$ if and only if $Q = \text{QUALIFIED}$.
For any valid optional profile labels $p_1, p_2$ and fixed observation vector $x$, profile independence enforces $Q(x, p_1) = Q(x, p_2)$.
For diff churn across $n = 23$ non-report files:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 1707 - 476 = 1231
$$

$$
\mu_L = 94.91\ \text{LOC/file}, \qquad \sigma_L = 135.73\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for harness-agnostic-qualification](figures/2026-12-27-harness-agnostic-qualification-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "docs", "models", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 1080
    bar [1072, 654, 193, 137, 94, 33]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 3 | +803 | -269 | 1072 |
| `tests` | 4 | +471 | -183 | 654 |
| `docs` | 8 | +193 | -0 | 193 |
| `models` | 3 | +130 | -7 | 137 |
| `verification` | 3 | +89 | -5 | 94 |
| `(root)` | 2 | +21 | -12 | 33 |

## 5. Verification Evidence

Repository verification ran inside the sandbox with `CCACHE_DISABLE=1` where compilers run:

| Command | Exit | Result |
| :--- | ---: | :--- |
| `python3 -m unittest discover -s tests -p 'test_incident_eval*.py' -v` | `0` | `11` tests in `11.767 s`, `OK` |
| `python3 vanguard.py dag .` | `0` | `PASS` |
| `python3 vanguard.py ste100 .` | `0` | `PASS` (`222` files, `2011` sentences) |
| `CCACHE_DISABLE=1 python3 vanguard.py code-standards .` | `0` | `PASS` (`python=136`, `cpp=0`, `findings=0`) |
| `python3 vanguard.py escape-check .` | `0` | `PASS` (`3` records) |
| `python3 vanguard.py escape-check . --investigation build/verification/harness-agnostic/investigation-2026-12-27.json` | `0` | `PASS` (`findings=7`, `escapes=3`) |
| `python3 vanguard.py assurance-debt .` | `0` | `PASS` (`6` items, `blockers=0`) |
| `python3 vanguard.py rule-audit .` | `0` | `PASS` (`22` rules) |
| `python3 vanguard.py rule-test .` | `0` | `PASS` (`4/4` fixtures) |
| `python3 vanguard.py incident-policy . --check` | `0` | `PASS` (`status=current`, `skill_available=True`) |
| `python3 vanguard.py incident-eval .` | `0` | `[UNQUALIFIED]` (`policy=incident-candidate-neutral-v2`, `expected=36`) |
| `python3 vanguard.py incident-eval . --legacy-v2 build/verification/incident-qualification/candidate_verdict.json` | `1` | `[UNQUALIFIED]` (`total=36`, `PASS=32`, `FAIL=4`) |
| `CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build` | `0` | `PASS` (`180` reqs, `961` symbols, `19/19` `Z3` `SMT`, `1/1` `TLA+`, `11/11` gates) |

Key `sysml-verify` timings and peak resident memory (`RSS`):

- `incident_escalation_soundness.py`: `0.148 s` (`5` `unsat` soundness checks, `5` `sat` models, `32` `sat` mutants).
- `TLA+` (`VanguardGatePipeline.tla`): `0.925 s`.
- `unit_core`: `218` checks, `51.182 s`, `249906 kB`.
- `smoke_cli`: `0.263 s`, `32687 kB`.
- `integration_pipeline`: `74` checks, `34.455 s`, `303272 kB`.
- `system_e2e`: `18` checks, `12.915 s`, `155857 kB`.
- `coverage_python`: `286` checks, `69.92 s`, `302777 kB`.
- `fuzz_parsers`: `400` checks, `0.447 s`, `31269 kB`.
- `performance_budget`: `2.851 s`, `35410 kB`.
- `security_static`: `75` checks, `0.327 s`.
- `resilience_faults`: `68` checks, `17.562 s`, `55526 kB`.
- `usability_cli`: `22` checks, `4.356 s`, `33194 kB`.
- `accessibility_cli`: `2` checks, `0.45 s`, `33072 kB`.

Disposable consumer pilots ran on isolated temporary copies of `../IronDuke` (`73abe7a6e025fb76f3381608e438f50e34a59867`) and `../victorios` (`dd909af0e6f291acb19def0af07c546b418d49c1`).
Both pilots ran `incident-policy --check`, `--diff`, `--apply`, and repeat `--diff` cleanly (`apply_exit=0`, `repeat_diff_empty=true`, `live_repo_unchanged=true`).
Both live pins still lack `.agents/skills/engineering-incident-response/SKILL.md` (`skill_available=False`).

## 6. Risks, Limitations, and Trade-Offs

- **Live `v3` qualification stays `INCOMPLETE`:** No `36`-trial transcript-free live human-observed campaign ran in this automated session. Historical `v1` `FAIL` (`4` failed rows) remains preserved under `--legacy-v2` without promotion.
- **Custom harness not exercised:** Synthetic integration-free fixtures prove contract compatibility only; they do not demonstrate live execution on an external custom harness.
- **Cross-harness diversity trade-off:** The neutral `36`-key policy removes mandatory multi-profile coverage; one unchanged harness supplies all `36` trials without claiming two-environment diversity.
- **Human observer trust assumption:** Dimensions permitting `direct_observer` depend on observer integrity; local digests establish manifest consistency, not agent identity.
- **Sibling findings stay provisional:** `F-06` (`consumer_portfolio.run_overlay_comparison(runner=None)`) and `F-07` (`rule_corpus._default_detector`) remain inline provisional entries in `build/verification/harness-agnostic/investigation-2026-12-27.json`.
- **Consumer adoption stays unapplied:** Both live `../IronDuke` and `../victorios` checkouts remain unchanged (`live_repo_unchanged=true`).
- **Rollback strategy:** Revert Vanguard changes via `git restore --staged . && git checkout -- .` before commit or `git revert <commit>` after commit. Preserve historical `v1`/`v2` evidence under original schemas. Disable qualification claims if rollback weakens evidence checks.
