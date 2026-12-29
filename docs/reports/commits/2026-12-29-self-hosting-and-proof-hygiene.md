# Engineering Report: Self Hosting And Proof Hygiene

- **Date:** `2026-12-29`
- **Scope:** `43` non-report file(s), `+1112` / `-95` lines (`Delta = +1017` LOC)

## 1. Executive Summary

Vanguard closed self-hosting and consumer proof-hygiene escapes found during driver verification and repository auditing. The suite now enforces component `BMC` implementation source linkage (`REQ-VG-005-09`), rejects `TLA+` implication tautologies, blocks duplicate Doxygen AST profile directories, checks Python `runtimeTest` target closure (`REQ-VG-011-15`), rejects ephemeral escape evidence paths, resolves submodule and worktree `.git` hook pointer files (`REQ-VG-010-01`), and scrubs inherited `GIT_*` hook variables inside templates and Python test drivers. All `14/14` isolated corpus fixtures, `275/275` correspondence rows, `19/19` `Z3` `SMT` proofs, and `11/11` test-matrix categories passed under `sysml-verify`.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (10 files, +418/-65)"]
    Commit --> S0
    S1["verification (9 files, +331/-8)"]
    Commit --> S1
    S2["tests (16 files, +279/-3)"]
    Commit --> S2
    S3["models (3 files, +62/-2)"]
    Commit --> S3
    S4["(root) (4 files, +19/-14)"]
    Commit --> S4
    S5["rules (1 files, +3/-3)"]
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

For every requirement $r$ in the set $R_{\text{py}}$ of Python-tested requirements, let $M(r)$ be the traced `runtimeTest` module set, $T(r)$ the declared passing Python `testTargets`, and $E(g)$ the executed module set for gate $g$. Executed-test closure requires:

$$
\forall r \in R_{\text{py}}:\quad M(r) \subseteq \bigcup_{g \in T(r)} E(g)
$$

For `TLA+` implication invariants $A \Rightarrow B$ over literal variable domains, Vanguard rejects tautologies where $A$ entails $B$ syntactically. The diff size statistics follow:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 1112 - 95 = 1017
$$

$$
\mu_L = 28.07\ \text{LOC/file}, \qquad \sigma_L = 34.12\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for self-hosting-and-proof-hygiene](figures/2026-12-29-self-hosting-and-proof-hygiene-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "verification", "tests", "models", "(root)", "rules"]
    y-axis "Changed Lines" 0 --> 490
    bar [483, 339, 282, 64, 33, 6]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 10 | +418 | -65 | 483 |
| `verification` | 9 | +331 | -8 | 339 |
| `tests` | 16 | +279 | -3 | 282 |
| `models` | 3 | +62 | -2 | 64 |
| `(root)` | 4 | +19 | -14 | 33 |
| `rules` | 1 | +3 | -3 | 6 |

## 5. Verification Evidence

- `python3 vanguard.py install-hooks .`: exit `0`; installed `pre-commit`, `commit-msg`, and `pre-push` under `.git/modules/tools/vanguard/hooks/`.
- `python3 -m unittest tests.test_self_verification tests.test_commit_report -v`: exit `0`; `27` tests passed in `7.819 s`.
- `python3 vanguard.py hook-run pre-commit . build`: exit `0`; passed `7` gates (`format`, `ste100`, `code-standards`, `dag`, `escape-check`, `rule-audit`, `rule-test`).
- `python3 vanguard.py sysml-verify . build`: exit `0`; `toolchain.lock` (`3` tools), `syster` (`4` files), `275/275` requirements (`126` verified, `18` `audited_tcb`, `131` runtime, `0` planned), `84` files and `1,058` traced symbols, `19/19` `Z3` `SMT` proofs, `VanguardGatePipeline.tla` (`0.929 s`), `code-standards` (`python=170, findings=0`), `escape-check` (`6` records), `rule-audit` (`27` rules), and `rule-test` (`14/14` fixtures).
- Test matrix (`11/11` categories, `0` waivers): `unit_core` (`289` checks, `60.16 s`, `202,847 kB` RSS), `integration_pipeline` (`92` checks, `39.877 s`, `277,025 kB` RSS), `system_e2e` (`18` checks, `15.215 s`, `146,289 kB` RSS), `coverage_python` (`306` checks, `124.579 s`, `276,591 kB` RSS), `fuzz_parsers` (`400` checks, `0.598 s`, `29,725 kB` RSS), `security_static` (`89` checks, `0.549 s`), `resilience_faults` (`77` checks, `28.607 s`, `53,318 kB` RSS), `usability_cli` (`22` checks, `5.905 s`, `31,491 kB` RSS), and `accessibility_cli` (`2` checks, `0.541 s`, `31,126 kB` RSS).

## 6. Risks, Limitations, and Trade-Offs

`BMC` source linkage verifies `@esbmc-sources` directives and `#include` closure rather than full C++ linker symbol resolution. Python `runtimeTest` closure verifies module target membership rather than individual test method coverage. Tautology checking inspects literal set-membership, equality, and identity implications without replacing `TLC` state-space exploration. `test_correspondence_audit_and_docs_stay_synchronised` blocks future drift between `SysML` requirements, `CORRESPONDENCE_AUDIT.md`, `AGENTS.md`, and `vanguard.toml`. Revert this commit cleanly if a downstream consumer needs to waive a newly enforced rule while updating its local manifest.
