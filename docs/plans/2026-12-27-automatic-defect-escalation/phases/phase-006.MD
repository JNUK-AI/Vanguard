# Phase 006: Pilot, Migrate, and Release

[Back to Plan Index](../PLAN.md) | Previous: [Phase 005](./phase-005.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `006` |
| Title | `Pilot, Migrate, and Release` |
| Covered Regions | `R3`, `R4`, `R5` |
| Prerequisite Phases | `005` |
| Assigned Requirement Deltas | `None` (consumer pilots, documentation, full self-verification) |
| Status | `PLANNED` |

## Objective

Pilot opt-in adoption inside disposable copies of `../IronDuke` and `../victorios` without altering live consumer worktrees or gitlinks. Save reviewable patches, write the migration guide, refresh ownership and correspondence audits, and run every mandatory Vanguard verification command.

## Entry Criteria

- Phases 001 through 005 complete.
- Live consumer checkout locations confirmed read-only (`../IronDuke` and `../victorios`).

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

None.

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

- `verification/CORRESPONDENCE_AUDIT.md`: Refresh total requirements to `175` and document proof scope limits for `REQ-VG-006-17` and `REQ-VG-021`..`REQ-VG-021-08`.
- `AGENTS.md`: Refresh Requirement Ownership Map with `REQ-VG-006-17` and `REQ-VG-021`..`REQ-VG-021-08`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-006-01` | Disposable Pilots | `build/verification/consumer_patches/` (untracked build outputs) | Read-only snapshots | Check `../IronDuke` and `../victorios` hashes before and after. |
| `WP-006-02` | Migration Guide | `docs/guides/incident-escalation-migration.md (new)` | Documentation | Add to `ste100.markdown_files` in `vanguard.toml`. |
| `WP-006-03` | Ownership and Audit | `AGENTS.md`, `verification/CORRESPONDENCE_AUDIT.md (modified)` | Documentation | Record exact scope limits separating symbolic proofs from live agent runs. |
| `WP-006-04` | Full Verification | All repository gates | CLI verification | Retain exit codes, passed tests, skipped tests, and raw counts. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| Full Unit Suite | `python3 -m unittest discover -s tests -v` | All | Zero unexpected failures. |
| `dag`, `ste100`, `code-standards` | `vanguard.py` checks | All | Exit code `0`. |
| `test-matrix`, `sysml-verify` | `vanguard.py test-matrix . build`, `sysml-verify . build` | All `175` requirements | `11/11` categories green and zero orphan code. |
| Assurance Checks | `escape-check`, `assurance-debt`, `rule-audit`, `rule-test`, `incident-policy --check` | `REQ-VG-018`–`021` | Exit code `0`. |

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Accidental write to live consumer checkout | High | Copy consumers into disposable temp directories and verify git state hashes match before and after. |
| Unverified readiness claim for unavailable profile or consumer | High | State exact exercised revisions, profiles, and scenarios in the final handoff. |

- **Rollback Strategy:** Do not apply consumer patches until authorised. If any gate fails, revert the Vanguard working tree.

## Exit Criteria Checklist

- [ ] Before-and-after hashes match for `../IronDuke` and `../victorios`.
- [ ] Reviewable patches saved separately from submodule pin previews.
- [ ] Migration guide, ownership map, and correspondence audit updated and `ste100` clean.
- [ ] Mandatory verification suite green with exact counts reported.
