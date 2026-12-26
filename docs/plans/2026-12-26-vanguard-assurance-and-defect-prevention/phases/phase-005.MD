# Phase 005: Disposable Container Runner and Workspace Staging

[Back to Plan Index](../PLAN.md) | Previous: [Phase 004](./phase-004.MD) | Next: [Phase 006](./phase-006.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `005` |
| Title | `Disposable Container Runner and Workspace Staging` |
| Covered Regions | `B` |
| Prerequisite Phases | `004` |
| Assigned Requirement Deltas | `REQ-VG-006-13`, `REQ-VG-017-03`, `REQ-VG-017-04`, `REQ-VG-017-05`, `REQ-VG-017-08` |
| Status | `COMPLETED` |

## Objective

Add a standard-library disposable container runner and isolated workspace stager supporting rootless `Podman` and `Docker` behind one interface. Wire `environment-check` and `--container` flags for `test-matrix`, `sysml-verify`, and `release-bundle` while blocking recursive launches, automatic pulls, and silent native fallbacks.

## Entry Criteria

- Phase 004 image inventories and `environment_identity.py` pass.
- `vanguard/toolchain.py` recognises the pinned image layout without altering lock expectations.

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-13` | `REQ-VG-006` | `B` | The CLI shall dispatch environment-check and container execution flags for test-matrix, sysml-verify, and release-bundle fail closed. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` |
| `REQ-VG-017-03` | `REQ-VG-017` | `B` | The container runner shall launch disposable non-privileged offline instances with read-only inputs, redirected caches, and zero host secrets. | `vanguard/environment_runner.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` |
| `REQ-VG-017-04` | `REQ-VG-017` | `B` | The container runner shall reject recursive container launches, automatic image pulls, and silent native fallbacks under container policy. | `vanguard/environment_runner.py (new)` | `unit`, `security`, `resilience`, `Z3` `SMT` |
| `REQ-VG-017-05` | `REQ-VG-017` | `B` | The container runner shall propagate inner exits, classify runtime faults, retain partial diagnostics, and clean run-owned resources. | `vanguard/environment_runner.py (new)` | `unit`, `integration`, `resilience` |
| `REQ-VG-017-08` | `REQ-VG-017` | `B` | The environment stager shall verify input digests before disposable copies, preserve submodule metadata, and gate optional device access. | `vanguard/environment_workspace.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-006-13`, `REQ-VG-017-03`, `REQ-VG-017-04`, `REQ-VG-017-05`, and `REQ-VG-017-08` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def ContainerRunner` wired inside `VanguardSuite`. Add `environment_workspaceDeps = "config, evidence_identity, test_matrix_runtime"` and `environment_runnerDeps = "config, environment_identity, environment_workspace, test_matrix_runtime"`. Update `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `verification/smt/environment_policy_soundness.py` and runner tests.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-005-01` | `ADD REQ-VG-017-08` | `vanguard/environment_workspace.py (new)` | `stage_disposable_workspace`, `resolve_git_metadata`, `prepare_private_vm_dir`, `authorise_device_mounts` (`<= 8/10`) | Bind every symbol to `REQ-VG-017-08`. Verify input digests before copying, keep `QEMU` images private, and allow `/dev/kvm` Kernel-based Virtual Machine (`KVM`) access only when explicitly authorised. |
| `WP-005-02` | `ADD REQ-VG-017-03`, `REQ-VG-017-04`, `REQ-VG-017-05` | `vanguard/environment_runner.py (new)` | `build_container_args`, `check_nesting_and_policy`, `run_in_container`, `classify_runtime_fault`, `cleanup_run_resources` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Enforce `--network=none`, read-only root and source mounts, redirected caches (`ccache`, bytecode, temp, home), zero socket or secret mounts, and explicit fault classification (`OOM` out-of-memory, timeout, missing runtime, cancellation, gate failure). |
| `WP-005-03` | `ADD REQ-VG-006-13` | `vanguard/cli.py (modified)` | `_cmd_environment_check`, `_register_environment_parsers`, `_maybe_run_container` (`<= 4/10`) | Bind new symbols to `REQ-VG-006-13`. Add `environment-check` and `--container` support while keeping `REQ-VG-006-01` at `10/10` symbols. |
| `WP-005-04` | Formal Proof Extension | `verification/smt/environment_policy_soundness.py (modified)` | Add fallback, recursion, and `/dev/kvm` lemmas | Prove no silent native fallback under `require_for_release = true`, recursive-launch rejection, and `/dev/kvm` authorisation guard. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_environment_runner.py` | `REQ-VG-017-03`..`05`, `REQ-VG-017-08`, `REQ-VG-006-13` | Mocks verify argument arrays, secret exclusions, redirected caches, recursive-launch rejection, and fault classes. |
| `integration` | Live `Podman` / `Docker` runs (unsandboxed host lane) | `REQ-VG-017-03`..`05` | Second run cannot see first build directory; source tree stays clean; cancellation and concurrent isolation clean only run-owned resources. |
| `security` | `static_security` gate plus mount audit | `REQ-VG-017-03`, `REQ-VG-017-08` | Zero runtime socket, credential, or host home mounts; zero shell interpolation. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/environment_policy_soundness.py` | `REQ-VG-017-04`, `REQ-VG-017-08` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record explicit deferral: cross-runtime qualification and upgrade comparison execute in Phase 006.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Rootless `Podman` output ownership differs from host user | Medium | Configure user-namespace mapping and verify output file ownership before returning success. |
| `Git` worktree metadata points outside staged mount | High | Resolve `gitdir` and submodule paths safely without exposing unrelated host directories. |
| Interrupted run leaks container or temp storage | Medium | Track run-specific labels and remove only resources owned by the active run identifier. |

- **Rollback Strategy:** Revert Phase 005 runner and `CLI` flag changes; native execution remains untouched when `[environment]` is absent.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Argument-array adapter launches non-privileged offline instances with zero host secrets or sockets.
- [x] Recursive launch, automatic pull, and silent native fallback fail closed.
- [x] Source contents stay unchanged and concurrent runs remain isolated.
- [x] Mandatory Vanguard checks and `Z3` proof pass with exit `0`.
