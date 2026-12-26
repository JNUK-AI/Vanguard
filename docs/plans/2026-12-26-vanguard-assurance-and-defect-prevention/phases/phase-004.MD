# Phase 004: Container Images, Inputs, and Environment Identity

[Back to Plan Index](../PLAN.md) | Previous: [Phase 003](./phase-003.MD) | Next: [Phase 005](./phase-005.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `004` |
| Title | `Container Images, Inputs, and Environment Identity` |
| Covered Regions | `B` |
| Prerequisite Phases | `003` |
| Assigned Requirement Deltas | `REQ-VG-001-01`, `REQ-VG-006-12`, `REQ-VG-017`, `REQ-VG-017-01`, `REQ-VG-017-02` |
| Status | `COMPLETED` |

## Objective

Define reproducible Open Container Initiative (`OCI`) image recipes derived from `scripts/provision_tools.py` and `verification/toolchain.lock`. Add optional `[environment]` manifest configuration defaulting to native execution. Verify tool digests with documented path translation without altering lock files, and capture runtime and host metadata.

## Entry Criteria

- Release A exit criteria pass with independently produced canonical bundles.
- Inventory actual binaries, versions, lock entries, licences, paths, and cache assumptions before writing recipes.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-12` | `REQ-VG-006` | `B` | The configuration loader shall expose the optional versioned environment section and default to native execution when omitted. | `vanguard/config.py (modified)` | `unit`, `coverage`, `resilience`, `Z3` `SMT` |
| `REQ-VG-017` | None | `B` | Vanguard shall verify pinned container environments, execute isolated disposable verification runs, and compare candidate toolchain upgrades reproducibly. | `vanguard/environment_identity.py (new)`, `vanguard/environment_runner.py (new)`, `vanguard/environment_workspace.py (new)`, `vanguard/environment_compare.py (new)` | `unit`, `integration`, `system`, `security`, `resilience`, `Z3` `SMT` |
| `REQ-VG-017-01` | `REQ-VG-017` | `B` | The environment validator shall verify pinned image digests, tool inventories, target platforms, and runtime support with corrective diagnostics. | `vanguard/environment_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` |
| `REQ-VG-017-02` | `REQ-VG-017` | `B` | The environment validator shall capture local runtime versions, resolved image digests, host kernel metadata, and effective resource limits. | `vanguard/environment_identity.py (new)` | `unit`, `integration`, `coverage` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-VG-001-01` | Vanguard shall verify `SHA-256` digests and exact versions for every pinned tool. | Vanguard shall verify `SHA-256` digests and exact versions for pinned tools with documented path translation without modifying lock files. | Preserves existing native path lookup and exact `SHA-256` verification. |

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Update `REQ-VG-001-01`. Add `REQ-VG-006-12`, `REQ-VG-017`, `REQ-VG-017-01`, and `REQ-VG-017-02` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def EnvironmentVerifier` wired inside `VanguardSuite`. Add `environment_identityDeps = "config, toolchain"`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `verification/smt/environment_policy_soundness.py` and config/toolchain test suites.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-004-01` | Container Recipes | `containers/full/Containerfile (new)`, `containers/victorios/Containerfile (new)` | Image recipes (non-Python) | Pin base image digest, package versions, and downloaded tool hashes. Derive `victorios` from `full` with `QEMU` emulator, Open Virtual Machine Firmware (`OVMF`), and image utilities. Keep consumers outside both images. |
| `WP-004-02` | `ADD REQ-VG-006-12` | `vanguard/config.py (modified)`, `vanguard/config_schema_tables.py (modified)` | `environment` property and helper (`<= 3/10` on new leaf) | Leave `REQ-VG-006-03`/`04` at `10/10` symbols. Add `[environment]` and `[environment.resources]` (`memory_bytes` in metric `SI` bytes, `> 0`) rejecting unknown keys. |
| `WP-004-03` | `MODIFY REQ-VG-001-01` | `vanguard/toolchain.py (modified)` | Existing `7` symbols plus `translate_tool_path` (`<= 8/10`) | Retain `REQ-VG-001-01`. Translate documented container paths without changing locked expectations or rewriting locks. |
| `WP-004-04` | `ADD REQ-VG-017-01`, `ADD REQ-VG-017-02` | `vanguard/environment_identity.py (new)` | `validate_image_ref`, `verify_environment_inventory`, `detect_runtime_capabilities`, `capture_host_metadata`, `build_environment_record` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Reject unpinned tags, missing tools, wrong platforms, and mismatched locks with corrective diagnostics. |
| `WP-004-05` | Formal Proof | `verification/smt/environment_policy_soundness.py (new)` | `main` and guard builders | Prove soundness (`unsat`), valid model (`sat`), and mutants (`sat`) for unpinned digests and mismatched tool hashes. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_config_schema.py`, `tests/test_environment_identity.py` | `REQ-VG-001-01`, `REQ-VG-006-12`, `REQ-VG-017-01`, `REQ-VG-017-02` | Reject unknown keys, non-positive `memory_bytes`, unpinned digests, wrong platform, missing tool, and mismatched lock. |
| `integration` | Local offline image inspection (host/unsandboxed lane) | `REQ-VG-017-01`, `REQ-VG-017-02` | Local `full` and `victorios` builds verify offline; record redistribution constraints without publishing. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/environment_policy_soundness.py` | `REQ-VG-017-01` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record host constraint: do not publish images in this phase. Run container builds on an unsandboxed host when sandbox storage is read-only.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Base image or package mirror drifts over time | High | Pin immutable `sha256` manifest digests, package snapshots, and downloaded tool hashes. |
| Redistribution licence restricts bundling a tool | Medium | Document unresolved redistribution limits in the image inventory before distributing any image. |
| Default memory cap breaks large solver runs | Medium | Calibrate `cpus = 8`, `memory_bytes = 16000000000`, and `pids_limit = 2048` in Phase 006. |

- **Rollback Strategy:** Omit `[environment]` to remain native or revert Phase 004 commits cleanly.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Both `Containerfile` recipes pin immutable base digests and tool hashes derived from the lock.
- [x] Absent `[environment]` keeps native execution unchanged.
- [x] Startup checks reject mismatched digests, missing tools, wrong platforms, and unknown schema keys.
- [x] `verification/smt/environment_policy_soundness.py` and mandatory Vanguard checks pass with exit `0`.
