# Harness-Agnostic Qualification Without Transcripts — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Slug | `harness-agnostic-qualification` |
| Start Date | `2026-12-27` |
| Reviewed Baseline | `24842536d10e050001cec81f131767f2df3391c6` |
| Escape Record | `ESC-2026-003` |
| Investigation | `INV-2026-12-27-HARNESS-AGNOSTIC` |

## Change Concept

Vanguard removes named-profile dependencies and transcript collection from incident qualification.
Any unchanged harness participates through offline, closed-schema observations bound to a fresh campaign manifest.
The evaluator keeps `36` expected candidate trial keys without profile labels in the key, denominator, or verdict.
Five baseline gaps (`H1`–`H5`) also close: mandatory identity verification, complete expected identity, canonical-only qualification, root schema checks, and input-preserving atomic output handling.

## Scope Boundaries

- Modify incident qualification code, models, proofs, tests, and documentation inside Vanguard only.
- Preserve existing meanings of `profile` in `init-project`, verification environments, and build settings.
- Exclude live prompts, responses, chat histories, tool traces, and session logs from all qualification paths.
- Keep live `../IronDuke`, live `../victorios`, and custom harnesses untouched.
- Retain historical `ESC-2026-002` and `v1` qualification `FAIL` records under their original schemas.

## Phase Sequence

| Phase | File | Goal |
| :--- | :--- | :--- |
| `001` | [`phase-001.MD`](phases/phase-001.MD) | Baseline triage, reproduction evidence, and `ESC-2026-003` record. |
| `002` | [`phase-002.MD`](phases/phase-002.MD) | Model-first `SysML` updates and neutral `36`-key policy migration. |
| `003` | [`phase-003.MD`](phases/phase-003.MD) | Privacy boundary module, closed `JSON` parser, and safe atomic output. |
| `004` | [`phase-004.MD`](phases/phase-004.MD) | Mandatory identity, manifest binding, scoring, and `CLI` repair. |
| `005` | [`phase-005.MD`](phases/phase-005.MD) | Regression matrix `H01`–`H15`, privacy tests, and `Z3` `SMT` proof. |
| `006` | [`phase-006.MD`](phases/phase-006.MD) | Verification gates, disposable pilots, documentation, and staged report. |

## Requirement Deltas

- `MODIFY REQ-VG-021-08`: Offline observation scoring, strict precedence (`INVALID > FAIL > INCOMPLETE > UNQUALIFIED > QUALIFIED`), and canonical-only release qualification.
- `MODIFY REQ-VG-021-09`: Neutral `36`-key policy schema `v2` and campaign manifest binding without profile keys.
- `ADD REQ-VG-021-10`: Privacy boundary excluding conversational content with closed schemas and safe reason codes.
- `ADD REQ-VG-021-11`: Input-preserving output path safety, hard-link rejection, and atomic run artefact writes.
- `ADD REQ-VG-021-12`: Mandatory independent candidate identity verification without relying on submitted results.
- `ADD REQ-VG-021-13`: Profile-independent qualification verdicts with optional comparison grouping outside release decisions.
