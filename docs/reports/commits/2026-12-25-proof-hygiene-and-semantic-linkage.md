# Engineering Report: Proof Hygiene and Semantic Linkage

- **Date:** `2026-12-25`
- **Scope:** `15` non-report file(s), `+725` / `-21` lines (`Delta = +704` LOC)

## 1. Executive Summary

This commit promotes Vanguard to `v1.2.0` and closes four formal verification assurance gaps natively. It rejects proofless `verified` traces, audits `BMC` harnesses for symbolic inputs, sound assumption macros, unwinding waivers, and traced header linkage, and validates `TLA+` invariants and liveness properties. It also resolves multilib `libclang` resource directory discovery in `libclang_ast.py`. All `118/118` unit tests, `11/11` test matrix disciplines, `code-standards`, and `ste100` pass with zero findings.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff (15 files)"]
    S0["vanguard (6 files, +403/-10)"]
    S1["tests (1 file, +177/-0)"]
    S2["verification (3 files, +80/-6)"]
    S3["models (3 files, +62/-3)"]
    S4["(root) (1 file, +2/-2)"]
    S5["rules (1 file, +1/-0)"]
    Commit --> S0
    Commit --> S1
    Commit --> S2
    Commit --> S3
    Commit --> S4
    Commit --> S5
    Gate["Vanguard Self-Verification"]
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
    participant Cli as cli.py
    participant Tr as traceability.py
    participant Hy as proof_hygiene.py
    participant Pr as proofs.py
    Cli->>Tr: audit_requirements_and_traceability()
    Tr-->>Cli: reject proofless verified traces
    Cli->>Hy: audit_proof_hygiene(config, trace_rows)
    Hy-->>Cli: verify BMC inputs, assumptions, waivers, headers, and TLA+
    Cli->>Pr: run SMT, TLA+, BMC, and closure checks
    Pr-->>Cli: verify executed proofs and named vacuity probes
```

## 3. Mathematical and Scientific Formulation

The new `proof_hygiene_soundness.py` `Z3` proof formalises the conjunction of six mandatory hygiene predicates:

$$
H = p_{\text{sym}} \land p_{\text{assume}} \land p_{\text{unwind}} \land p_{\text{link}} \land p_{\text{taut}} \land p_{\text{live}}
$$

Soundness requires $H \land \neg H$ to be unsatisfiable, while each single-guard relaxation admits a counterexample (`sat`).

In `traceability_orphan_soundness.py`, proof closure tightens from conditional execution to mandatory proof presence for every `verified` requirement $r$:

$$
\forall r.\ \operatorname{verified}(r) \implies \bigl(\operatorname{hasProof}(r) \land \operatorname{executed}(r)\bigr)
$$

Across the `15` staged non-report files, net line delta and per-file dispersion are:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 725 - 21 = 704
$$

$$
\mu_L = 49.73\ \text{LOC/file}, \qquad \sigma_L = 93.86\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for proof-hygiene-and-semantic-linkage](figures/2026-12-25-proof-hygiene-and-semantic-linkage-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "verification", "models", "(root)", "rules"]
    y-axis "Changed Lines" 0 --> 420
    bar [413, 177, 86, 65, 4, 1]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 6 | +403 | -10 | 413 |
| `tests` | 1 | +177 | -0 | 177 |
| `verification` | 3 | +80 | -6 | 86 |
| `models` | 3 | +62 | -3 | 65 |
| `(root)` | 1 | +2 | -2 | 4 |
| `rules` | 1 | +1 | -0 | 1 |

## 5. Verification Evidence

| Check | Command | Result | Duration |
| :--- | :--- | :--- | ---: |
| Unit tests | `CCACHE_DISABLE=1 python3 -m unittest discover -s tests -v` | `PASS` (`118/118`) | `34.30 s` |
| `ASD-STE100` style | `python3 vanguard.py ste100 .` | `PASS` (`62` files, `287` sentences) | `< 2 s` |
| Code standards | `python3 vanguard.py code-standards .` | `PASS` (`27` Python, `0` findings) | `< 2 s` |
| Test matrix | `CCACHE_DISABLE=1 python3 vanguard.py test-matrix . build` | `PASS` (`11/11` categories, `0` waivers) | `93.00 s` |

## 6. Risks, Limitations, and Trade-Offs

- **Opt-in compatibility:** Downstream repositories with legacy proofless `verified` traces can temporarily set `traceability.allow_proofless_verified = true` or `proofs.forbid_no_unwinding_assertions = false` during migration.
- **Static scope:** Transitive `#include` linkage confirms header inclusion by the `BMC` translation unit, not full functional equivalence of every assertion.
- **Rollback strategy:** Reverting this commit restores Vanguard `v1.1.1` (`eae7e34`) cleanly without altering downstream repositories.
