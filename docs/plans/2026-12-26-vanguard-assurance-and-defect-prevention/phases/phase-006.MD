# Phase 006: Environment Qualification, Upgrades, and Skills

[Back to Plan Index](../PLAN.md) | Previous: [Phase 005](./phase-005.MD) | Next: [Phase 007](./phase-007.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `006` |
| Title | `Environment Qualification, Upgrades, and Skills` |
| Covered Regions | `B` |
| Prerequisite Phases | `005` |
| Assigned Requirement Deltas | `REQ-VG-017-06`, `REQ-VG-017-07` |
| Status | `COMPLETED` |

## Objective

Implement controlled old-versus-candidate image comparisons, rollback verification, and qualification-lane reporting. Cover native, rootless `Podman`, `Docker`, `VictoriOS` `QEMU` Tiny Code Generator (`TCG`), independent host, and optional `KVM` lanes. Deliver the four Release B agent skills, offline operator guide, and upgrade report template.

## Entry Criteria

- Phase 005 runtime adapter tests pass.
- Local `full` and `victorios` images verify offline.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-017-06` | `REQ-VG-017` | `B` | The environment comparator shall diff rule verdicts, proof outcomes, coverage counts, duration, and memory across candidate images. | `vanguard/environment_compare.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-017-07` | `REQ-VG-017` | `B` | The environment comparator shall classify proof regressions, verify rollback digests, and mark untested qualification lanes incomplete. | `vanguard/environment_compare.py (new)` | `unit`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-017-06` and `REQ-VG-017-07` under `REQ-VG-017` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `environment_compareDeps = "config, environment_identity, evidence_identity"`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `tests/test_environment_compare.py` and `verification/smt/environment_policy_soundness.py`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-006-01` | `ADD REQ-VG-017-06`, `ADD REQ-VG-017-07` | `vanguard/environment_compare.py (new)` | `compare_environment_runs`, `classify_proof_deltas`, `verify_rollback_digest`, `summarise_qualification_lanes` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Hold upgrade promotion when any proof becomes inconclusive or regresses. Mark untested lanes incomplete. |
| `WP-006-02` | Release B Skills | `.agents/skills/verification-environment-provisioning/SKILL.md (new)`, `.agents/skills/verification-environment-diagnosis/SKILL.md (new)`, `.agents/skills/toolchain-upgrade-assessment/SKILL.md (new)`, `.agents/skills/reproducibility-assessment/SKILL.md (new)` | Skill definitions | Include trigger, exclusions, checklist, numbered steps, stop conditions, output schema, positive example, and failure example in each skill. |
| `WP-006-03` | Guides and Templates | `docs/guides/offline-environment-operator.md (new)`, `templates/toolchain_upgrade_report.md (new)` | Docs and template | Document offline execution, qualification lanes, resource calibration, and rollback steps. |
| `WP-006-04` | Formal Proof Extension | `verification/smt/environment_policy_soundness.py (modified)` | Add upgrade-hold lemma | Prove promotion holds whenever a proof transitions to inconclusive or regressed. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_environment_compare.py` | `REQ-VG-017-06`, `REQ-VG-017-07` | Detect solver deltas, inconclusive holds, rollback digest verification, and untested-lane markers. |
| Qualification Lanes | Native, rootless `Podman` (2 fresh runs), `Docker`, `VictoriOS` `QEMU` `TCG`, independent host, optional `KVM` | `REQ-VG-017` | Record actual pass or incomplete status per lane on maintainer host; keep host-dependent timings separate from canonical decisions. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/environment_policy_soundness.py` | `REQ-VG-017-07` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record Release B exit: demonstrate repeatable container decisions, a rejected mismatched tool, no silent fallback, and a tested rollback to the prior digest.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Untested runtime lane looks like a pass | High | Default absent lane evidence to `INCOMPLETE` and block unqualified parity claims. |
| Timing differences mask deterministic parity | Low | Compare canonical decision content separately from duration and peak `RSS`. |

- **Rollback Strategy:** Revert `[environment].image` to the retained prior digest and confirm parity with the recorded baseline run.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Old versus candidate comparator classifies every verdict, proof, coverage, duration, and memory delta.
- [x] Inconclusive proof transitions hold upgrade promotion.
- [x] All four Release B skills pass `ste100` checks and contain both valid and incomplete examples.
- [x] Release B qualification summary marks every lane honestly (`PASS` or `INCOMPLETE`).
- [x] Mandatory Vanguard checks pass with exit `0`.
