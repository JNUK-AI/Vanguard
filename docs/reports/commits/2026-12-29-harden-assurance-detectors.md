# Engineering Report: Harden Assurance Detectors

- **Date:** `2026-12-29`
- **Scope:** `7` non-report files, `+409` / `-27` lines (`Delta = +382` LOC)

## 1. Executive Summary

This change hardens four Vanguard verification detectors against false passes found during the IronDuke correctness audit.
It places active-text extraction helpers in `vanguard/proofs.py` so `vanguard/proof_hygiene.py` stays within the `800`-line limit.
It also adds `SysML` port-binding checks, fuzz module-call validation, and source-root gate checks.
Two unit test modules verify every new detector check and paired legitimate control.

## 2. Detector Architecture and Flow

```mermaid
flowchart TD
    Proofs["proofs.py: active Python and TLA+ extraction"] --> Proof["proof_hygiene.py: enum coverage caller"]
    Proof --> Tests["tests/test_proof_hygiene.py"]
    Dag["dag_check.py: SysML part port binding checks"] --> Gates["tests/test_assurance_gates.py"]
    San["sanitisers_check.py: fuzz header symbol call checks"] --> Gates
    Code["code_standards.py: configured source-root gate checks"] --> Gates
```

The detector updates close specific blind spots:

- `vanguard/proofs.py` extracts active `Python` and `TLA+` text without comments or dead literal assignments.
- `vanguard/proof_hygiene.py` imports that helper to check formal enum coverage while keeping file length bounded.
- `vanguard/dag_check.py` strips `SysML` comments and validates that composition blocks bind matching `part def` ports.
- `vanguard/sanitisers_check.py` checks that each fuzz target calls active symbols from its included module headers.
- `vanguard/code_standards.py` verifies configured source-root membership and reports missing gate names for entrypoints.

## 3. Mathematical Formulation

The diff spans seven files across two subsystems.
The net line change is the difference between added and deleted lines.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 409 - 27 = 382
$$

The mean total churn across the seven modified files is:

$$
\mu_L = \frac{409 + 27}{7} = \frac{436}{7} \approx 62.29\ \text{LOC/file}
$$

## 4. Quantitative Diff Profile

```mermaid
xychart-beta
    title "Total Line Churn by File (LOC)"
    x-axis ["sanitisers", "dag", "code_std", "proofs", "t_gates", "t_proof", "hygiene"]
    y-axis "Changed Lines" 0 --> 120
    bar [104, 88, 66, 65, 56, 53, 4]
```

| File | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: |
| `vanguard/sanitisers_check.py` | +96 | -8 | 104 |
| `vanguard/dag_check.py` | +82 | -6 | 88 |
| `vanguard/code_standards.py` | +55 | -11 | 66 |
| `vanguard/proofs.py` | +65 | -0 | 65 |
| `tests/test_assurance_gates.py` | +56 | -0 | 56 |
| `tests/test_proof_hygiene.py` | +53 | -0 | 53 |
| `vanguard/proof_hygiene.py` | +2 | -2 | 4 |

## 5. Verification Evidence

Verification checks covering commit `a53b90a` execute inside `tools/vanguard`:

- `tests/test_assurance_gates.py` verifies `SysML` port-binding checks, unused fuzz include detection, and cross-gate `src/` entrypoint checks.
- `tests/test_proof_hygiene.py` verifies active-text enum coverage checks ignoring dead tuples and `TLA+` comments.
- `python3 vanguard.py dag .`, `python3 vanguard.py code-standards .`, and `python3 vanguard.py ste100 .` confirm module layering, Clean Code compliance, and British English / SI unit prose.

