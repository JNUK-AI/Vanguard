# Phase 001: Specify the Routing Decision

[Back to Plan Index](../PLAN.md) | Next: [Phase 002](./phase-002.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `001` |
| Title | `Specify the Routing Decision` |
| Covered Regions | `R1` |
| Prerequisite Phases | `None` |
| Assigned Requirement Deltas | `REQ-VG-021`, `REQ-VG-021-01`, `REQ-VG-021-02` |
| Status | `PLANNED` |

## Objective

Model the nine-row trigger policy, finding status distinctions, and anti-recursion stage guards as pure decision predicates. Verify those predicates with a `Z3` `SMT` soundness proof and paired unit tests. Keep agent compliance claims outside symbolic proofs.

## Entry Criteria

- Baseline commit `0dc51acb09390617df8c3b097675cfb3684324bf` verified clean.
- Requirements capture locked in `../PLAN.md`.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-021` | None | `R1`–`R5` | Vanguard shall classify verification omissions, manage incident escalation policies, reconcile investigation evidence, and score fresh-session activation fail closed. | `vanguard/incident_routing.py`, `vanguard/incident_policy.py`, `vanguard/incident_reconcile.py`, `vanguard/incident_eval.py` (new) | `unit`, `integration`, `system`, `coverage`, `resilience`, `usability` |
| `REQ-VG-021-01` | `REQ-VG-021` | `R1` | The routing policy shall classify suspected verification omissions, proof weaknesses, silent skips, and recurrences for immediate triage without escalating ordinary caught defects. | `vanguard/incident_routing.py` (new) | `unit`, `coverage`, `resilience` |
| `REQ-VG-021-02` | `REQ-VG-021` | `R1`, `R2` | The routing coordinator shall preserve read-only boundaries, prevent repeated active stage delegation, and block unverified closure or exposure claims. | `vanguard/incident_routing.py` (new) | `unit`, `coverage`, `resilience` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add parent `REQ-VG-021` and leaves `REQ-VG-021-01`, `REQ-VG-021-02` with direct `doc /* ... */` text and `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def IncidentRoutingEngine` wired into `VanguardSuite` and add `incident_routingDeps = ""` in `ModuleDagSpec`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-021`, `REQ-VG-021-01`, and `REQ-VG-021-02`.
- `verification/TCB.md`: No change (`0` new `TCB_FILE:` entries).

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-001-01` | `ADD REQ-VG-021-01` | `vanguard/incident_routing.py (new)` | `RoutingObservation`, `RoutingDecision`, `has_credible_discrepancy`, `has_missed_obligation_evidence`, `evaluate_routing_decision` (`5/10`) | Add `@satisfies REQ-VG-021-01` to every top-level symbol. |
| `WP-001-02` | `ADD REQ-VG-021-02` | `vanguard/incident_routing.py (new)` | `validate_stage_handoff`, `check_incident_invariants` (`2/10`) | Add `@satisfies REQ-VG-021-02` to every top-level symbol. |
| `WP-001-03` | Formal Proof | `verification/smt/incident_escalation_soundness.py (new)` | `main` plus check helpers | Verify `unsat` soundness, `sat` witness, and `sat` relaxed-guard mutants. |
| `WP-001-04` | Paired Tests | `tests/test_incident_routing.py (new)` | `IncidentRoutingTests` | Test all nine trigger rows, ambiguous failing test, recursion, and invariants. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_incident_routing.py` | `REQ-VG-021-01`, `REQ-VG-021-02` | Non-zero executed tests and zero failures. |
| `coverage` | `coverage_python` (`vanguard.toml`) | All phase leaves | Meets line, function, and branch floors. |
| `resilience` | Negative routing and recursion fixtures | `REQ-VG-021-02` | Rejects repeated active stage delegation and unverified closure. |
| Formal Proof (`Z3`) | `verification/smt/incident_escalation_soundness.py` | `REQ-VG-021-01`, `REQ-VG-021-02` | Soundness `unsat`, valid model `sat`, mutants `sat`. |
| `ste100` | `python3 vanguard.py ste100 .` | Docs, models, code | Zero style, British English, or `SI` violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New files | Zero Clean Code findings. |

Waivers: `smoke`, `integration`, `system`, `fuzz`, `performance`, `security`, `usability`, and `accessibility` apply in later phases and repository `test-matrix`.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Symbolic proof mistaken for agent compliance proof | Medium | State explicitly in docstrings and audit docs that proofs cover decision predicates only. |
| Over-broad trigger escalates ordinary unit failures | High | Add explicit negative fixtures for caught failures, plans, and hypothetical examples. |

- **Rollback Strategy:** Revert `vanguard/incident_routing.py`, `verification/smt/incident_escalation_soundness.py`, `tests/test_incident_routing.py`, and the Phase 001 `SysML` blocks.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated.
- [ ] Every top-level symbol carries `@satisfies` within `<= 10` symbols per leaf.
- [ ] `Z3` `SMT` proof passes soundness, witness, and mutant checks.
- [ ] `tests/test_incident_routing.py`, `dag`, `ste100`, and `code-standards` pass.
