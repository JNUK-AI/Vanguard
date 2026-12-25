# Phase 004: Documentation Sync, Self-Verification, and Commit Report

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: None

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `004` |
| Title | Documentation Sync, Self-Verification, and Commit Report |
| Covered Regions | `R4` |
| Prerequisite Phases | `003` |
| Assigned Requirement Deltas | None (closes documentation and release gates) |
| Status | `COMPLETED` |

## Objective

Synchronise repository documentation with the new manifest schema module, upgraded `init-project` templates, and `12` `Z3` `SMT` proofs. Run complete self-hosting verification and generate the compliant commit engineering report with `SVG` chart and LaTeX mathematical formulation.

## Entry Criteria

- Phase 003 exit criteria pass with all `11/11` test matrix disciplines green.
- Every non-`TCB` requirement in `models/sysml/vanguard_verification.sysml` holds `status = "verified"`.

## Regions and Requirement Deltas

This phase introduces zero new requirement deltas. It synchronises documentation and completes final self-hosting verification and reporting gates.

### Added Requirements (`ADD`)

None.

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

No further `SysML` v2 or `TCB` edits occur in Phase 004. Confirm `models/sysml/*.sysml` and `verification/TCB.md` match the implementation and documentation exactly.

- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep all Markdown prose in `ASD-STE100` style with British English, active voice (`<= 25` words per sentence), and metric `SI` units.

| Work Package | Action / Bound IDs | Target File (`new`/`modified`) | Planned Content | Verification Role |
| :--- | :--- | :--- | :--- | :--- |
| `WP-004-01` | Docs Sync (`REQ-VG-006*`, `REQ-VG-014*`, `REQ-VG-008*`) | `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `rules/VERIFICATION_RULES.md` (modified) | Update `AGENTS.md` ownership map (`REQ-VG-006-01`..`07` and `REQ-VG-014-01`..`03` all `verified`, adding `config_schema.py` and `project_init_templates.py`). Update `ARCHITECTURE.md` module map and list all `12` `Z3` `SMT` proofs. Document `[custom]` in `README.md` and fail-closed schema validation in `rules/VERIFICATION_RULES.md`. | `ste100`, manual traceability review |
| `WP-004-02` | Commit Report (`REQ-VG-012*`) | `docs/reports/commits/2026-12-25-manifest-schema-and-init-bootstrap.md` and companion `.svg` (new) | Scaffold with `python3 vanguard.py commit-report . --init --staged --slug manifest-schema-and-init-bootstrap`. Complete Executive Summary, Mermaid diagrams, `SVG` chart, verification evidence table, and LaTeX mathematical formulation. | `commit-report`, `ste100` |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `ste100` | `python3 vanguard.py ste100 .` | All docs, models, code | Exit code `0`, zero violations. |
| `dag` | `python3 vanguard.py dag .` | `REQ-VG-007` | Exit code `0`, acyclic `38`-module `ModuleDagSpec`. |
| `code-standards` | `python3 vanguard.py code-standards .` | All Python files | Exit code `0`, zero findings. |
| `unittest` | `python3 -m unittest discover -s tests -v` | All test suites | Exit code `0`, zero failures, zero skips. |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | All `11` disciplines | Exit code `0`, `11/11` categories green, `0` waivers. |
| `Z3` `SMT` Proofs | `.cache/verify-tools/z3-venv/bin/python verification/smt/*.py` | All `12` proofs | Every script passes soundness (`unsat`), valid model (`sat`), and mutants (`sat`). |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Exit code `0`, zero orphan code, `100%` non-`TCB` requirements `verified`. |
| `commit-report` | `python3 vanguard.py commit-report . --staged --commit-msg-file .git/COMMIT_EDITMSG` | `REQ-VG-012*` | Exit code `0`, valid report and `SVG` figure. |

Phase 004 executes the complete `11`-discipline verification suite with zero waivers.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Documentation edits introduce unapproved words or long sentences | Low | Run `python3 vanguard.py ste100 .` immediately after editing documentation. |
| Commit report lacks quantitative evidence or fails British English checks | Low | Populate verification metrics directly from real tool outputs and validate with `commit-report`. |

- **Rollback Strategy:** If final verification uncovers defects requiring an earlier-phase fix, revert Phase 004 documentation updates and remove the draft report files.

## Exit Criteria Checklist

- [x] `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, and `rules/VERIFICATION_RULES.md` reflect the new modules, `12` `Z3` proofs, and `[custom]` table.
- [x] `python3 vanguard.py ste100 .`, `dag .`, `code-standards .`, and `test-matrix . build` all exit `0`.
- [x] `python3 vanguard.py sysml-verify . build` exits `0` with all non-`TCB` requirements at `status = "verified"`.
- [x] Commit engineering report at `docs/reports/commits/2026-12-25-manifest-schema-and-init-bootstrap.md` passes `commit-report`.
