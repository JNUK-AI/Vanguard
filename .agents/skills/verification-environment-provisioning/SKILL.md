---
name: verification-environment-provisioning
description: >-
  Guides offline verification environment provisioning from toolchain.lock,
  producing an image inventory and startup check while rejecting mismatched tools.
---

# Verification Environment Provisioning

## Trigger

Use this skill when a required reference verification environment is absent or outdated.

## Exclusions

Do not publish container images, rewrite consumer locks, or bypass `SHA-256` digest checks.

## Input Checklist

- Confirm `verification/toolchain.lock` and `scripts/provision_tools.py`.
- Confirm target platform (`linux/amd64` or `linux/arm64`) and available container runtime.
- Confirm resource caps (`cpus`, `memory_bytes`, `pids_limit`).

## Stages

1. Inspect installed runtime versions and host kernel metadata.
2. Build `containers/full/Containerfile` offline or in an authorised preparation host.
3. Derive `containers/victorios/Containerfile` when `QEMU` and `OVMF` are required.
4. Record the base digest, recipe digest, tool hashes, and image manifest digest.
5. Run `python3 vanguard.py environment-check .` to verify startup invariants.

## Stop Conditions

Stop immediately on an unpinned image tag, wrong platform, missing tool, or mismatched `SHA-256` digest.

## Output Schema

Emit a structured inventory JSON with `provider`, `image`, `platform`, `runtime`, `tools`, and `host` fields.

## Examples

- **Positive example:** Pinned image matches every locked tool digest and `environment-check` exits `0`.
- **Failure example:** Local `syster` binary digest differs from `toolchain.lock`, so startup check exits `1`.
