# Phase 002: Round-Trip SysML v2 Editor, Validation, and Safety Proof

[Back to Plan Index](../PLAN.md) | Previous: [Phase 001](./phase-001.MD) | Next: [Phase 003](./phase-003.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `002` |
| Title | `Round-Trip SysML v2 Editor, Validation, and Safety Proof` |
| Covered Regions | `R2` |
| Prerequisite Phases | `001` |
| Assigned Requirement Deltas | `REQ-VG-015-05`, `REQ-VG-015-06`, `REQ-VG-015-07`, `REQ-VG-015-08` |
| Status | `PLANNED` |

## Objective

Implement formatting-preserving structured editing, coordinated multi-file `.sysml` transactions with rollback, in-session undo/redo history, unified diff and impact previews, and live Vanguard validation within `1500 ms`. Prove write-containment, `.sysml`-only write restrictions, `SHA256` optimistic concurrency, and `HTTP` boundary invariants with `Z3` `SMT` checks (`unsat` soundness, `sat` valid model, and `sat` relaxed-guard mutant).

## Entry Criteria

- Phase `001` exit criteria verified green.
- `vanguard/workbench_model.py` and `vanguard/workbench_trace.py` produce valid snapshots and source spans.
- `Z3` `4.13.4` provisioned in `.cache/verify-tools` for formal proof execution.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-015-05` | `REQ-VG-015` | `R2` | The workbench editor engine shall apply structured edits to SysML v2 requirements, architecture elements, dependency edges, and verification traces while preserving formatting. | `vanguard/workbench_editor.py (new)` | `unit`, `integration`, `fuzz`, `coverage` |
| `REQ-VG-015-06` | `REQ-VG-015` | `R2` | The workbench editor engine shall restrict all file writes to configured SysML roots using atomic replacement and SHA256 optimistic concurrency checks. | `vanguard/workbench_editor.py (new)` | `unit`, `security`, `resilience`, `coverage`, `Z3 SMT` |
| `REQ-VG-015-07` | `REQ-VG-015` | `R2` | The workbench validation engine shall preview unified diffs and impact summaries on candidate SysML v2 edits before writing files to disk. | `vanguard/workbench_validate.py (new)` | `unit`, `integration`, `coverage` |
| `REQ-VG-015-08` | `REQ-VG-015` | `R2` | The workbench validation engine shall check candidate SysML v2 edits against syntax, hygiene, granularity, dependency acyclicity, and traceability gates within 1500 ms. | `vanguard/workbench_validate.py (new)` | `unit`, `integration`, `performance`, `resilience`, `coverage` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_architecture.sysml`: Add `part def WorkbenchEditorEngine` with `port reportIn : VerificationReportPort` and `port reportOut : VerificationReportPort`, wire `part workbenchEditorEngine : WorkbenchEditorEngine` into `VanguardSuite`, and add `ModuleDagSpec` attributes `workbench_editorDeps = "config, sysml, workbench_model"` and `workbench_validateDeps = "config, dag_check, ste100_check, sysml, toolchain, traceability, workbench_editor, workbench_model, workbench_trace"`.
- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-015-05`..`08` with direct `doc /* ... */` text matching the table above and complete `@NormativeRef` metadata.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries for `REQ-VG-015-05`..`08`, linking `REQ-VG-015-06` to `smtProof = "verification/smt/workbench_safety_soundness.py"`.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) and `MISRA C++:2023` rules. Keep leaf fan-out within `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-002-01` | `ADD REQ-VG-015-05` | `vanguard/workbench_editor.py (new)` | `EditOperation`, `PatchedFile`, `_format_requirement_block`, `_format_trace_block`, `_patch_requirement`, `_patch_architecture_node`, `_patch_dag_attribute`, `_patch_verification_trace`, `apply_structured_edits` (`9` symbols) | Add `@satisfies REQ-VG-015-05` to every top-level class and function docstring. |
| `WP-002-02` | `ADD REQ-VG-015-06` | `vanguard/workbench_editor.py (new)` | `UndoFrame`, `UndoStack`, `WriteTransactionResult`, `resolve_writable_sysml_path`, `_verify_expected_hashes`, `_atomic_write_text`, `_rollback_written_files`, `commit_sysml_transaction` (`8` symbols) | Add `@satisfies REQ-VG-015-06` to every top-level class and function docstring. |
| `WP-002-03` | `ADD REQ-VG-015-07` | `vanguard/workbench_validate.py (new)` | `FileDiffPreview`, `ImpactSummary`, `EditPreviewReport`, `_compute_unified_diff`, `_compute_downstream_impact`, `_check_bijection_deltas`, `preview_candidate_edits` (`7` symbols) | Add `@satisfies REQ-VG-015-07` to every top-level class and function docstring. |
| `WP-002-04` | `ADD REQ-VG-015-08` | `vanguard/workbench_validate.py (new)` | `ValidationFinding`, `ValidationReport`, `_check_candidate_syntax`, `_check_candidate_hygiene`, `_check_candidate_granularity`, `_check_candidate_dag`, `_check_candidate_bijection`, `validate_candidate_edits` (`8` symbols) | Add `@satisfies REQ-VG-015-08` to every top-level class and function docstring. |
| `WP-002-05` | `SMT Proof REQ-VG-015-06`, `REQ-VG-015-12` | `verification/smt/workbench_safety_soundness.py (new)` | Soundness `unsat`, valid-model `sat`, relaxed-guard mutant `sat` | Models write containment inside `sysml.roots`, `.sysml`-only extension guard, `SHA256` match, read-only `HTTP` `403` rejection, and `4 MB` body cap. |

Design notes:

- Coordinate requirement create, rename, and delete operations across `*_requirements.sysml` and `*_verification.sysml` inside one atomic transaction. When any file replacement fails, roll back earlier writes.
- Keep undo and redo state strictly in memory inside `UndoStack`; write zero `.bak` files to disk.
- Reject non-`.sysml` extensions, `..` traversal, and symlink escapes outside resolved `sysml.roots` before creating temporary files.
- Use same-directory temporary file creation followed by `os.replace` for atomic replacement, and re-verify `SHA256` digests right before writing.
- Run `validate_candidate_edits` against an in-memory overlay so dry-run previews and validation never touch workspace files. Enforce soft gates by default while supporting explicit `allow_draft=true` override for work-in-progress saves; never allow `allow_draft` to bypass path containment or `SHA256` conflict checks.

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_workbench_editor.py` | `REQ-VG-015-05`..`08` | Non-zero tests covering formatting preservation, bijection updates, undo/redo, unified diffs, and impact summaries. |
| `integration` | Multi-file transaction + rollback tests in `tests/test_workbench_editor.py` | `REQ-VG-015-05`, `REQ-VG-015-07`, `REQ-VG-015-08` | Coordinated `*_requirements.sysml` + `*_verification.sysml` updates succeed or roll back cleanly. |
| `coverage` | `coverage_python` | `REQ-VG-015-05`..`08` | Meets `80%` line/function, `65%` branch, and `45%` file line floors. |
| `fuzz` | Structured edit round-trip fuzz test | `REQ-VG-015-05` | Zero corrupted sibling blocks or unmatched braces across fuzz inputs. |
| `performance` | Validation timing test on large overlay | `REQ-VG-015-08` | Candidate edit validation completes within `1500 ms`. |
| `security` | Traversal, symlink escape, non-`.sysml` write, and stale `SHA256` tests | `REQ-VG-015-06` | All unsafe or stale writes rejected with zero bytes changed. |
| `resilience` | Simulated mid-transaction write failure + draft override test | `REQ-VG-015-06`, `REQ-VG-015-08` | Earlier files roll back verbatim; soft gates block unless `allow_draft=true`. |
| Formal Proof (`Z3` `SMT`) | `verification/smt/workbench_safety_soundness.py` | `REQ-VG-015-06` (and `REQ-VG-015-12` in Phase `003`) | Soundness check `unsat`, valid-model check `sat`, relaxed-guard mutant check `sat`. |
| `regression` | `python3 -m unittest discover -s tests -v` | Baseline `REQ-VG-001`..`014` | Zero regressions. |
| `ste100` | `python3 vanguard.py ste100 .` | Models, modules, tests, proofs | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New modules and tests | Zero Clean Code violations. |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Executed `SMT` proof closure and green report. |

Phase `002` waivers (closed in Phases `003`..`005`): `smoke`, `system`, `usability`, and `accessibility` apply once the `HTTP` server, frontend assets, and `CLI` subcommand exist.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Structured edits alter unrelated comments or indentation | High | Splice edits using exact `SourceSpan` byte offsets from `workbench_model.py` and verify untouched spans byte-for-byte. |
| Symlink escape bypasses `sysml.roots` check | High | Resolve both root and target paths with `Path.resolve(strict=False)`, reject symlink parents pointing outside roots, and enforce `.sysml` suffix. |
| `syster` subprocess latency exceeds `1500 ms` | Medium | Run `syster` only when provisioned, cache unchanged files, and bound subprocess timeout inside the validation budget. |

- **Rollback Strategy:** Revert Phase `002` model edits and delete `vanguard/workbench_editor.py`, `vanguard/workbench_validate.py`, `verification/smt/workbench_safety_soundness.py`, and `tests/test_workbench_editor.py`.

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas updated first and validated with `syster`.
- [ ] `vanguard/workbench_editor.py` and `vanguard/workbench_validate.py` bind every top-level symbol to `REQ-VG-015-05`..`08` (`<= 10` symbols per leaf).
- [ ] `verification/smt/workbench_safety_soundness.py` passes soundness (`unsat`), valid-model (`sat`), and relaxed-guard mutant (`sat`) checks.
- [ ] Validation completes within `1500 ms` on the large-repo overlay benchmark.
- [ ] `ste100`, `code-standards`, `test-matrix`, and `sysml-verify` pass with exit code `0`.
