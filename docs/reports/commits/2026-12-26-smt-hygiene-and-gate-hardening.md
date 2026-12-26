# Engineering Report: SMT Hygiene and Gate Hardening

- **Date:** `2026-12-26`
- **Scope:** `17` non-report file(s), `+794` / `-99` lines (`Delta = +695` LOC)

## 1. Executive Summary

This commit hardens Vanguard against vacuous formal proofs, silent C++ symbol traceability skips, and weak testing matrix gates, and registers every new manifest key in `vanguard/config_schema.py`. It introduces `vanguard/smt_hygiene.py` (`REQ-VG-005-07`) to reject orphan, solver-free, tautological, and vacuous-mutant `Z3` scripts before execution. It fixes `verification/check_obligation.py` to reject verbatim tautologies and require feasible or relaxed mutants. It also rejects `TypeOK`-duplicate `TLA+` invariants, degenerate `TLC` state spaces, unused `BMC` headers, bypassed Doxygen C++ symbol audits, assertion-free fuzzers, and inflated GoogleTest command counts. Native executable support is added to `cli_ux_a11y`. All `81` Python files pass `code-standards` with zero findings, and all `11/11` testing matrix disciplines pass with zero waivers.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff (17 files)"]
    S0["vanguard (8 files, +503/-82)"]
    S1["tests (4 files, +202/-3)"]
    S2["verification (2 files, +56/-11)"]
    S3["models (3 files, +33/-3)"]
    Commit --> S0
    Commit --> S1
    Commit --> S2
    Commit --> S3
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
```

```mermaid
sequenceDiagram
    autonumber
    participant Cli as cli.py
    participant Tr as traceability_audit.py
    participant Hy as proof_hygiene.py
    participant Smt as smt_hygiene.py
    participant Pr as proofs.py
    participant Tm as test_matrix
    Cli->>Tr: audit_zero_orphan_code()
    Tr-->>Cli: Enforce Doxygen C++ symbol granularity
    Cli->>Hy: audit_proof_hygiene(config, trace_rows)
    Hy->>Smt: audit_smt_hygiene(config, trace_rows)
    Smt-->>Hy: Reject orphan, tautological, and vacuous SMT scripts
    Hy-->>Cli: Verify BMC symbol usage and TLA+ TypeOK duplicates
    Cli->>Pr: run SMT, TLA+, and BMC checks
    Pr-->>Cli: Enforce non-degenerate TLC state spaces
    Cli->>Tm: Execute fuzz, command count, and native CLI probes
    Tm-->>Cli: Validate actual passed counts and zero-coverage rejection
```

## 3. Mathematical and Scientific Formulation

The updated `proof_hygiene_soundness.py` proof extends the hygiene conjunction to seven mandatory predicates:

$$
H = p_{\text{sym}} \land p_{\text{assume}} \land p_{\text{unwind}} \land p_{\text{link}} \land p_{\text{taut}} \land p_{\text{live}} \land p_{\text{smt}}
$$

Soundness requires $H \land \neg H$ to be unsatisfiable, while relaxing any single guard admits a satisfiable counterexample.

For per-requirement `Z3` obligations in `check_obligation.py`, a domain $D$, claim $C$, witness $W$, and mutant $M$ (or relaxed domain $D'$) must satisfy:

$$
\operatorname{UNSAT}(D \land \neg C) \;\land\; \operatorname{SAT}(D \land C \land W) \;\land\; \Bigl(\bigl(\operatorname{SAT}(D' \land \neg C) \land \operatorname{SAT}(D' \land C)\bigr) \;\lor\; \bigl(\operatorname{SAT}(D \land C \land \neg M) \land \operatorname{SAT}(D \land M)\bigr)\Bigr)
$$

Across the `17` staged non-report files, net line delta and per-file dispersion are:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 794 - 99 = 695
$$

$$
\mu_L = 52.53\ \text{LOC/file}, \qquad \sigma_L = 48.21\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for smt-hygiene-and-gate-hardening](figures/2026-12-26-smt-hygiene-and-gate-hardening-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification", "models"]
    y-axis "Changed Lines" 0 --> 600
    bar [585, 205, 67, 36]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 8 | +503 | -82 | 585 |
| `tests` | 4 | +202 | -3 | 205 |
| `verification` | 2 | +56 | -11 | 67 |
| `models` | 3 | +33 | -3 | 36 |

## 5. Verification Evidence

| Check | Command | Result | Key Metric |
| :--- | :--- | :--- | :--- |
| Code standards | `python3 tools/vanguard/vanguard.py code-standards tools/vanguard` | `PASS` | `81` Python, `0` findings |
| `DAG` isolation | `python3 tools/vanguard/vanguard.py dag tools/vanguard` | `PASS` | `0` violations |
| `ASD-STE100` style | `python3 tools/vanguard/vanguard.py ste100 tools/vanguard` | `PASS` | `115` files, `1005` sentences |
| Self `SysML`, traceability, and proofs | `syster`, `audit_zero_orphan_code`, `audit_proof_hygiene`, `13` `SMT`, `1` `TLA+` | `PASS` | `110` requirements, `664` symbols |
| Test matrix (`11/11` categories) | `CCACHE_DISABLE=1 python3 tools/vanguard/vanguard.py test-matrix tools/vanguard /tmp/vanguard-self-build` | `PASS` | `11/11` categories, `0` waivers, `181` coverage checks |
| Adversarial check (`Dreadnought`) | `python3 tools/vanguard/vanguard.py sysml-verify . build` + `audit_proof_hygiene` | `FAIL` (expected) | Caught `40/40` vacuous `SMT`, `19` tautologies, `2` fan-out overflows, `1` `TypeOK` duplicate |

## 6. Risks, Limitations, and Trade-Offs

- **Static AST scope:** `smt_hygiene.py` detects verbatim tautologies and unrelaxed `And(claim, Not(mutant))` queries, not arbitrary semantic equivalence across helper functions.
- **Compatibility flags:** Legacy repositories can opt out per policy via `forbid_smt_tautology = false`, `forbid_vacuous_smt_mutant = false`, or `require_fuzz_assertions = false`.
- **Toolchain lock note:** `tools/vanguard/verification/toolchain.lock` keeps upstream pins unchanged; local verification used Dreadnought's cached `syster`, `z3` `5.5.0`, and `tla2tools.jar`.
- **Rollback strategy:** Reverting this commit restores upstream `e888518` cleanly without altering downstream repositories.
