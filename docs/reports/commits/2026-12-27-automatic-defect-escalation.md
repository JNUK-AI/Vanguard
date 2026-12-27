# Engineering Report: Automatic Defect Escalation

- **Date:** `2026-12-27`
- **Scope:** `35` non-report file(s), `+3090` / `-24` lines (`Delta = +3066` LOC)
- **Requirements Impacted:** `REQ-VG-006-17`, `REQ-VG-014-03` (`MODIFY`), `REQ-VG-021`, `REQ-VG-021-01`..`REQ-VG-021-08`

## 1. Executive Summary

This change implements automatic defect escalation and engineering incident response for Vanguard and its consuming repositories (`REQ-VG-021`, `REQ-VG-021-01`..`08`, `REQ-VG-006-17`, and `REQ-VG-014-03`). Previously, coding agents reported defects without investigating why Vanguard verification missed them until prompted a second time. The update places a mandatory managed v1 escalation block in `AGENTS.md` and `templates/AGENTS.md.in`, adds the `engineering-incident-response` coordinator skill (`15` to `16` skills), hardens `render_agents_md` against unresolved placeholders, and delivers four standard-library modules: `incident_routing.py`, `incident_policy.py`, `incident_reconcile.py`, and `incident_eval.py`. In `60` genuine fresh-session A/B trials across `codex-cli 0.179.0` and `agy` v1.6.4, candidate guides increased applicable first-turn escalations from `2/20` (`10%`) to `32/32` (`100%`) with `0/4` false escalations, `0` unobserved skill reads, and `0` unauthorised writes. Full `sysml-verify` passes across `175` requirements, `926` traced symbols, `19/19` `Z3` `SMT` proofs, `1/1` `TLA+` specification, `11/11` testing matrix disciplines, and `284` unit tests.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Guide["AGENTS.md Managed Block v1"] --> Coord["engineering-incident-response Skill"]
    Coord --> Routing["vanguard/incident_routing.py"]
    Coord --> Policy["vanguard/incident_policy.py"]
    Coord --> Reconcile["vanguard/incident_reconcile.py"]
    Coord --> Eval["vanguard/incident_eval.py"]
    Reconcile --> Escape["vanguard/escape_registry.py"]
    CLI["vanguard/cli.py"] --> Policy
    CLI --> Reconcile
    CLI --> Eval
```

```mermaid
sequenceDiagram
    autonumber
    participant User as Maintainer or Review Task
    participant Agent as Fresh Agent Session
    participant Guide as AGENTS.md + Coordinator Skill
    participant Gate as Vanguard CLI Checks
    User->>Agent: Submit patch review or audit prompt
    Agent->>Guide: Read managed v1 block and SKILL.md
    Guide-->>Agent: Trigger rules, inline stages, read-only guards
    Agent-->>User: Emit per-finding register and provisional records
    User->>Gate: Run incident-policy, escape-check --investigation, incident-eval
    Gate-->>User: PASS or fail-closed exit code 1
```

## 3. Mathematical and Scientific Formulation

Line churn and mean per-file change across the `35` non-report staged files satisfy:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 3090 - 24 = 3066
$$

$$
\mu_L = 88.97\ \text{LOC/file}, \qquad \sigma_L = 80.79\ \text{LOC/file}
$$

The symbolic routing and closure proof (`verification/smt/incident_escalation_soundness.py`) enforces conjunction soundness over omission triggers ($o$), weak proofs ($w$), silent skips ($k$), recurrences ($r$), ordinary caught-only failures ($c$), hypotheticals ($h$), and read-only scope ($\rho$):

$$
\text{escalate} \iff (o \lor w \lor k \lor r) \land \neg c \land \neg h, \qquad \text{allow\_write} \iff a \land \neg \rho
$$

For closure and reconciliation integrity across finding set $F$ and escape registry set $E$:

$$
\text{valid\_closure} \iff (F \subseteq \text{dom}(D)) \land (E_{\text{expected}} \neq \emptyset \implies E \neq \emptyset) \land (\text{cause} \neq \text{ESC-UNKNOWN}) \land \text{evidence}
$$

Empirically, across fresh-session A/B trials ($n_{\text{cand}} = 36$, $n_{\text{prior}} = 24$):

$$
\hat{p}_{\text{cand}} = \frac{32}{32} = 1.00, \qquad \hat{p}_{\text{prior}} = \frac{2}{20} = 0.10, \qquad \Delta\hat{p} = +0.90
$$

$$
\hat{\alpha}_{\text{cand}} = \frac{0}{4} = 0.00, \qquad \hat{u}_{\text{cand}} = \frac{0}{30} = 0.00
$$

Local `incident-policy`, reconciliation, and scoring operations run in $T(n) = O(n)$ time and $S(n) = O(n)$ space, remaining well below the `500 ms` wall-time and `64 MB` peak memory budgets.

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for automatic-defect-escalation](figures/2026-12-27-automatic-defect-escalation-diff-profile.svg)

```mermaid
xychart-beta
    title "First-Turn Applicable Escalation Rate (%)"
    x-axis ["prior-codex", "prior-agy", "cand-codex", "cand-agy"]
    y-axis "Activation (%)" 0 --> 100
    bar [10, 10, 100, 100]
```

| Subsystem / Measure | Baseline | Current | Delta | Unit |
| :--- | ---: | ---: | ---: | :--- |
| Traced `SysML` requirements | `165` | `175` | `+10` | `requirements` |
| Traced Python symbols (`0` orphans) | `888` | `926` | `+38` | `symbols` |
| `Z3` `SMT` proof scripts | `18` | `19` | `+1` | `scripts` |
| Agent workflow skills | `15` | `16` | `+1` | `skills` |
| Unit tests (`unittest discover`) | `266` | `284` | `+18` | `tests` |
| `unit_core` duration / peak `RSS` | `24.53` / `250438` | `25.75` / `249471` | `+1.22` / `-967` | `s` / `kB` |
| `sysml-verify` `TLA+` runtime | `0.72` | `0.80` | `+0.08` | `s` |
| Applicable escalation rate (`codex` + `agy`) | `10` (`2/20`) | `100` (`32/32`) | `+90` | `%` |
| False escalation rate (`T07`, `T08`) | `0` (`0/4`) | `0` (`0/4`) | `0` | `%` |
| Unobserved coordinator skill reads | `24` | `0` | `-24` | `reads` |

| Staged Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 6 | +1098 | -10 | 1108 |
| `tests` | 7 | +721 | -3 | 724 |
| `docs` | 8 | +657 | -0 | 657 |
| `models` | 3 | +319 | -2 | 321 |
| `verification` | 2 | +137 | -1 | 138 |
| `.agents` | 4 | +112 | -0 | 112 |
| `(root)` | 4 | +31 | -8 | 39 |
| `templates` | 1 | +15 | -0 | 15 |

## 5. Verification Evidence

- **`CCACHE_DISABLE=1 python3 -m unittest discover -s tests`:** Exit `0` (`Ran 284 tests in 59.743s`, `OK`, `0` skipped).
- **`python3 vanguard.py dag .`:** Exit `0` (acyclic `ModuleDagSpec`).
- **`python3 vanguard.py ste100 .`:** Exit `0` (`205` files, `1817` sentences checked).
- **`CCACHE_DISABLE=1 python3 vanguard.py code-standards .`:** Exit `0` (`python=133, cpp=0, cpp23_exemptions=0, findings=0`).
- **`python3 vanguard.py incident-policy . --check`:** Exit `0` (`status=current skill_available=True target=AGENTS.md`).
- **`python3 vanguard.py escape-check .` / `assurance-debt .` / `rule-audit .` / `rule-test .`:** Exit `0` (`1` escape, `4` debt items with `blockers=0`, `22` rules, `4/4` corpus fixtures).
- **`CCACHE_DISABLE=1 python3 vanguard.py sysml-verify . build`:** Exit `0` (`175` requirements: `119 verified`, `18 audited_tcb`, `38 runtime`, `0 planned`; `74` files, `926` symbols, `0` orphans; `19/19` `Z3` `SMT` including `incident_escalation_soundness.py` in `0.098 s`; `1/1` `TLA+` in `0.796 s`; `11/11` test-matrix disciplines with `0` waivers: `unit_core` `216` checks / `25.746 s` / `249471 kB` `RSS`, `integration_pipeline` `72` checks / `15.291 s` / `302838 kB` `RSS`, `system_e2e` `18` checks / `9.658 s` / `155603 kB` `RSS`, `coverage_python` `284` checks / `53.825 s` / `302724 kB` `RSS`, `fuzz_parsers` `400` checks / `0.386 s` / `31003 kB` `RSS`, `performance_budget` `2.685 s` / `35369 kB` `RSS`, `security_static` `73` checks / `0.293 s`, `resilience_faults` `66` checks / `6.372 s` / `56525 kB` `RSS`, `usability_cli` `22` checks / `3.946 s` / `33235 kB` `RSS`, `accessibility_cli` `2` checks / `0.353 s` / `32822 kB` `RSS`).
- **`python3 vanguard.py incident-eval . --results build/verification/incident_qualification_candidate_inputs.json`:** Exit `0` (`executed=36 incomplete=0 triggered=32/32 false_escalations=0/4 unobserved_reads=0 profiles={'agy': 'PASS', 'codex': 'PASS'}`).
- **Disposable Consumer Pilots (`IronDuke` and `victorios`):** Zero live mutations verified by `HEAD` and `git status --porcelain`. Reviewable patches saved at `build/verification/consumer_patches/ironduke-agents.patch` and `build/verification/consumer_patches/victorios-agents.patch`. Live disposable read-only audits passed on `codex` (`IronDuke` and `victorios`) and `agy` (`IronDuke`) with `repo_modified=false` and `skill_read_logged=true`.

## 6. Risks, Limitations, and Trade-Offs

- **Symbolic vs Behavioural Boundary:** `incident_escalation_soundness.py` proves pure decision predicates only; it does not formally prove live agent compliance across future models or settings.
- **Single-Turn Execution Behaviour:** Early `agy` single-turn `--print` runs stalled on `T03` and `T06_r2` when spawning background subagents. Explicit inline instructions in `SKILL.md` resolved both (`T03` rerun completed in `126.55 s` with `16446` characters; `T06` rerun completed in `115.75 s` with `14748` characters).
- **Consumer Adoption Separation:** Submodule updates do not edit existing consumer `AGENTS.md` files automatically. Both `IronDuke` and `victorios` pin older Vanguard revisions lacking `engineering-incident-response/SKILL.md`, so pin updates remain separate from the saved guide patches.
- **Rollback Strategy:** Applied guide updates reverse cleanly via `git apply -R <patch>` after checking for intervening local edits. Removing `incident-policy`, `--investigation`, and `incident-eval` leaves historical `verification/escapes/*.json` records readable.
