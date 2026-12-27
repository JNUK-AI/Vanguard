# Automatic Defect Escalation and Engineering Incident Response — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | `Automatic Defect Escalation and Engineering Incident Response` |
| Slug | `automatic-defect-escalation` |
| Change Type | `feature` |
| Date | `2026-12-27` |
| Baseline Commit / Tag | `0dc51acb09390617df8c3b097675cfb3684324bf` (`HEAD`, `165` requirements, `15` skills, `59` `ModuleDagSpec` nodes) |
| Capture Status | `LOCKED` |
| Total Regions | `5` (`R1`–`R5`) |
| Requirement Deltas | `ADD: 10 (1 parent, 9 leaves), MODIFY: 1, DEPRECATE: 0` (`11` total; post-change total `175`) |
| Total Phases | `6` |

## Concept Brief

Agents sometimes report defects without investigating why Vanguard verification missed them until prompted again. This feature embeds mandatory first-turn escalation instructions in root and generated `AGENTS.md` guides. One coordinator skill routes existing specialist workflows while deterministic tools check adoption, reconciliation, and closure evidence. Fresh-session behavioural trials qualify autonomous first-turn activation on supported agent profiles.

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** `AGENTS.md`, `templates/AGENTS.md.in`, `vanguard/project_init_templates.py`, `vanguard/cli.py`, `models/sysml/*.sysml`, `verification/smt/`, `.agents/skills/`, `vanguard.toml`, `ARCHITECTURE.md`, `README.md`, and `tests/`.
- **Downstream Consumers:** Vanguard self-hosting `CLI`, newly bootstrapped `cpp23` and `python` projects, `Iron Duke`, `VictoriOS`, and existing Git-submodule consumers.
- **Compatibility Policy:** Keep `vanguard/` strictly on Python 3.11+ standard libraries. Preserve `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, existing `escape-check`, `assurance-debt`, `init-project`, native defaults, and all eleven testing disciplines. Keep adoption opt-in for established consumers and never mutate external worktrees or gitlinks automatically.
- **`TCB` Impact:** None. Add or remove zero `TCB_FILE:` entries in `verification/TCB.md`.

### Constraints (`SI` Units)

- Keep local `incident-policy`, reconciliation, and evaluation scoring checks within `500 ms` wall time and `64 MB` peak resident memory.
- Keep every source file within `800` lines (`CC-009`) and every function within Clean Code metric caps.
- Keep every leaf requirement bound to at most `1` implementation file and at most `10` symbols.
- Keep `ModuleDagSpec` strictly acyclic with zero external Python runtime dependencies.

### Explicit Non-Goals

- Do not add background monitoring or hidden conversation capture.
- Do not publish commits, open issues, push branches, or auto-approve waivers.
- Do not invent release exposure or convert ordinary caught test failures into escapes.
- Do not create a second escape registry or change existing `verification/TCB.md` and `[[testing.waivers]]` formats.
- Do not edit live consumer checkouts or update consumer gitlinks without explicit maintainer approval.

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R1` | Routing Policy and Predicates | `vanguard/incident_routing.py`, `verification/smt/incident_escalation_soundness.py`, `IncidentRoutingEngine` | None | `REQ-VG-021`, `REQ-VG-021-01`, `REQ-VG-021-02` | `3` |
| `R2` | Incident Coordination Skill | `.agents/skills/engineering-incident-response/`, `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `tests/test_agent_skills.py` | None | Covered by `REQ-VG-021-02` | `0` |
| `R3` | Downstream Adoption and Managed Guide Policy | `templates/AGENTS.md.in`, `AGENTS.md`, `vanguard/project_init_templates.py`, `vanguard/incident_policy.py`, `vanguard/cli.py`, `IncidentPolicyManager` | `MODIFY REQ-VG-014-03` | `REQ-VG-006-17`, `REQ-VG-021-03`, `REQ-VG-021-04` | `4` |
| `R4` | Finding Reconciliation and Closure Evidence | `vanguard/incident_reconcile.py`, `vanguard/cli.py`, `IncidentReconciler` | None | `REQ-VG-021-05`, `REQ-VG-021-06` | `2` |
| `R5` | Behavioural Qualification and Consumer Rollout | `vanguard/incident_eval.py`, `tests/incident_scenarios/`, `tests/test_incident_*.py`, `vanguard.toml`, `IncidentQualificationRunner` | None | `REQ-VG-021-07`, `REQ-VG-021-08` | `2` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Routing Policy"] --> P002["Phase 002: Coordinator Skill"]
    P002 --> P003["Phase 003: Adoption Policy"]
    P002 --> P004["Phase 004: Evidence Reconciliation"]
    P003 --> P005["Phase 005: Behavioural Qualification"]
    P004 --> P005
    P005 --> P006["Phase 006: Pilots and Release"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Specify the Routing Decision | [Phase 001: Specify the Routing Decision](./phases/phase-001.MD) | `R1` | `REQ-VG-021`, `REQ-VG-021-01`, `REQ-VG-021-02` | None |
| `002` | Implement the Orchestration Skill | [Phase 002: Implement the Orchestration Skill](./phases/phase-002.MD) | `R2` | None (skill workflow for `REQ-VG-021-02`) | `001` |
| `003` | Activate in Vanguard and Downstream Repositories | [Phase 003: Activate in Vanguard and Downstream Repositories](./phases/phase-003.MD) | `R3` | `MODIFY REQ-VG-014-03`, `ADD REQ-VG-006-17`, `REQ-VG-021-03`, `REQ-VG-021-04` | `002` |
| `004` | Reconcile Findings and Validate Closure | [Phase 004: Reconcile Findings and Validate Closure](./phases/phase-004.MD) | `R4` | `REQ-VG-021-05`, `REQ-VG-021-06` | `002` |
| `005` | Qualify Automatic Activation | [Phase 005: Qualify Automatic Activation](./phases/phase-005.MD) | `R5` | `REQ-VG-021-07`, `REQ-VG-021-08` | `003`, `004` |
| `006` | Pilot, Migrate, and Release | [Phase 006: Pilot, Migrate, and Release](./phases/phase-006.MD) | `R3`–`R5` | None (pilots, docs, verification) | `005` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ADD` | `REQ-VG-021` | None | `R1`–`R5` | Vanguard shall classify verification omissions, manage incident escalation policies, reconcile investigation evidence, and score fresh-session activation fail closed. | `vanguard/incident_routing.py`, `vanguard/incident_policy.py`, `vanguard/incident_reconcile.py`, `vanguard/incident_eval.py` (new) | `unit`, `integration`, `system`, `coverage`, `resilience`, `usability` | `001` |
| `ADD` | `REQ-VG-021-01` | `REQ-VG-021` | `R1` | The routing policy shall classify suspected verification omissions, proof weaknesses, silent skips, and recurrences for immediate triage without escalating ordinary caught defects. | `vanguard/incident_routing.py` (new) | `unit`, `coverage`, `resilience` | `001` |
| `ADD` | `REQ-VG-021-02` | `REQ-VG-021` | `R1`, `R2` | The routing coordinator shall preserve read-only boundaries, prevent repeated active stage delegation, and block unverified closure or exposure claims. | `vanguard/incident_routing.py` (new) | `unit`, `coverage`, `resilience` | `001` |
| `MODIFY` | `REQ-VG-014-03` | `REQ-VG-014` | `R3` | Vanguard shall render starter manifests, models, sources, tests, and resolved incident escalation skill paths without unresolved template placeholders. | `vanguard/project_init_templates.py` (modified) | `unit`, `integration`, `system`, `coverage` | `003` |
| `ADD` | `REQ-VG-006-17` | `REQ-VG-006` | `R3`–`R5` | The CLI shall dispatch incident-policy, investigation reconciliation, and incident-eval subcommands fail closed within `500 ms` and `64 MB` memory for local checks. | `vanguard/cli.py` (modified) | `unit`, `smoke`, `integration`, `performance`, `usability`, `accessibility` | `003` |
| `ADD` | `REQ-VG-021-03` | `REQ-VG-021` | `R3` | The adoption checker shall detect missing, stale, locally modified, duplicate, or malformed managed escalation blocks and missing coordinator skill files. | `vanguard/incident_policy.py` (new) | `unit`, `integration`, `resilience` | `003` |
| `ADD` | `REQ-VG-021-04` | `REQ-VG-021` | `R3` | The policy installer shall preview diffs and apply managed escalation blocks atomically while preserving surrounding text, line endings, and root containment. | `vanguard/incident_policy.py` (new) | `unit`, `integration`, `security`, `resilience` | `003` |
| `ADD` | `REQ-VG-021-05` | `REQ-VG-021` | `R4` | The investigation validator shall reconcile every source finding identifier against dispositions, obligation catalogues, and explicit cross-project links. | `vanguard/incident_reconcile.py` (new) | `unit`, `integration`, `coverage` | `004` |
| `ADD` | `REQ-VG-021-06` | `REQ-VG-021` | `R4` | The closure validator shall enforce reproduction, regression, approval, reopening evidence, non-empty coverage, and rejection of closed `ESC-UNKNOWN` records. | `vanguard/incident_reconcile.py` (new) | `unit`, `resilience` | `004` |
| `ADD` | `REQ-VG-021-07` | `REQ-VG-021` | `R5` | The qualification runner shall load versioned behavioural scenarios and stage isolated disposable repositories without exposing assessor answers. | `vanguard/incident_eval.py` (new) | `unit`, `integration`, `system`, `security` | `005` |
| `ADD` | `REQ-VG-021-08` | `REQ-VG-021` | `R5` | The evaluation scorer shall separate observed skill access from inferred activation, report raw counts, and fail closed on safety violations. | `vanguard/incident_eval.py` (new) | `unit`, `coverage`, `resilience` | `005` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing source files. Then run:

```bash
python3 -m unittest discover -s tests -v
python3 vanguard.py dag .
python3 vanguard.py ste100 .
python3 vanguard.py code-standards .
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py escape-check .
python3 vanguard.py assurance-debt .
python3 vanguard.py rule-audit .
python3 vanguard.py rule-test .
python3 vanguard.py incident-policy . --check
python3 vanguard.py commit-report . --init --staged --slug automatic-defect-escalation
```
