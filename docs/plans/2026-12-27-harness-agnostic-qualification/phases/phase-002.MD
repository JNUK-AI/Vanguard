# Phase 002 — Model the Contract and Migrate Policy

## Objective

Update `SysML` models, ownership documentation, and the neutral `36`-key qualification policy before changing Python source files.

## Tasks

1. Update `REQ-VG-021-08` and `REQ-VG-021-09` in `models/sysml/vanguard_requirements.sysml`.
2. Add `REQ-VG-021-10` through `REQ-VG-021-13` with one `shall` sentence of at most `25` words each.
3. Add `IncidentQualificationEvidence` and `incident_eval_evidenceDeps` in `models/sysml/vanguard_architecture.sysml`.
4. Add verification traces in `models/sysml/vanguard_verification.sysml` without adding `TCB` entries.
5. Update `AGENTS.md` and `verification/CORRESPONDENCE_AUDIT.md` for `180` total requirements.
6. Migrate `qualification_policy.json` and `rubrics.json` to schema version `2`.

## Exit Criteria

- The neutral policy defines `36` unique `(guide_variant, scenario_id, repetition)` keys.
- `rubrics.json` defines controlled `dimension_methods` for every observation dimension.
