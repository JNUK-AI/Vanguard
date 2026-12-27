# Incident Qualification Remediation — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | `Incident Qualification Remediation` |
| Slug | `incident-qualification-remediation` |
| Change Type | `defect-remediation` |
| Date | `2026-12-27` |
| Baseline Commit / Tag | `98c9ff6c6f735e151d7a24b2df65bcc60a413071` (`HEAD`, `175` requirements, `1` escape `ESC-2026-001`) |
| Capture Status | `LOCKED` |
| Total Regions | `3` (`R1` Policy, `R2` Evaluator, `R3` Proof and Pilots) |
| Requirement Deltas | `ADD: 1, MODIFY: 1, DEPRECATE: 0` (`REQ-VG-021-09` new, `REQ-VG-021-08` modified; post-change total `176`) |
| Total Phases | `6` |

## Concept Brief

Baseline `incident-eval` accepts empty trial lists, mixed passed and incomplete rows, string booleans such as `"false"`, and omitted evidence fields as passing. It also omits independent policy matrices and provenance verification. This remediation records escape `ESC-2026-002` and defines a versioned `36`-key qualification policy. It enforces strict validation and authoritative fail-closed verdicts, extends the `Z3` `SMT` proof, updates documentation, runs fresh trials, and pilots disposable consumer checkouts.

### Constraints (`SI` Units) and Non-Goals

- Keep local `incident-eval` validation and scoring within `500 ms` wall time and `64 MB` peak resident memory.
- Keep source files within `800` lines (`CC-009`) and leaf fan-out within `1` file and `10` symbols.
- Do not modify live `../IronDuke` or `../victorios` repositories, fabricate behavioural observations, or push commits unprompted.
- No `TCB` expansion (`0` new `TCB_FILE:` entries in `verification/TCB.md`).

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Reproduce and Record"] --> P002["Phase 002: Qualification Contract"]
    P002 --> P003["Phase 003: Repair Evaluator"]
    P003 --> P004["Phase 004: Integrity and SMT"]
    P004 --> P005["Phase 005: Verify and Qualify"]
    P005 --> P006["Phase 006: Pilots and Report"]
```

## Phase Index

| Phase | Title | Link | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- |
| `001` | Reproduce and Record | [Phase 001: Reproduce and Record](./phases/phase-001.MD) | `ESC-2026-002` | None |
| `002` | Specify the Qualification Contract | [Phase 002: Specify the Qualification Contract](./phases/phase-002.MD) | `MODIFY REQ-VG-021-08`, `ADD REQ-VG-021-09` | `001` |
| `003` | Repair the Evaluator and Verdict | [Phase 003: Repair the Evaluator and Verdict](./phases/phase-003.MD) | `vanguard/incident_eval_policy.py`, `vanguard/incident_eval.py` | `002` |
| `004` | Evidence Integrity and Prevention | [Phase 004: Evidence Integrity and Prevention](./phases/phase-004.MD) | `incident_escalation_soundness.py`, sibling audit | `003` |
| `005` | Verify, Document, and Qualify | [Phase 005: Verify, Document, and Qualify](./phases/phase-005.MD) | `README.md`, fresh `codex` and `agy` runs | `004` |
| `006` | Pilot Iron Duke and VictoriOS | [Phase 006: Pilot Iron Duke and VictoriOS](./phases/phase-006.MD) | Disposable pilots, commit report | `005` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Normative `shall` Statement | Target File | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `MODIFY` | `REQ-VG-021-08` | `REQ-VG-021` | The evaluation scorer shall require affirmative evidence, observed skill access, exact policy coverage, and fail-closed verdicts while rejecting incomplete or invalid trials. | `vanguard/incident_eval.py` (modified) | `002` |
| `ADD` | `REQ-VG-021-09` | `REQ-VG-021` | The qualification policy loader shall validate expected trial matrices, strict field types, and candidate provenance digests independently from results files. | `vanguard/incident_eval_policy.py` (new) | `002` |
