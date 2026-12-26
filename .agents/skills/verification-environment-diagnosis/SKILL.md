---
name: verification-environment-diagnosis
description: >-
  Diagnoses divergent native and container verification results and distinguishes
  unavailable runtimes from genuine gate or proof failures.
---

# Verification Environment Diagnosis

## Trigger

Use this skill when native and container verification runs produce different verdicts.

## Exclusions

Do not weaken thresholds, skip failing proofs, or substitute native runs under strict container policy.

## Input Checklist

- Collect both execution records, run manifests, and partial stderr diagnostics.
- Confirm exact image digests, Vanguard revision, and consumer source digest.

## Stages

1. Verify both runs targeted the same source digest, config digest, and toolchain lock.
2. Check whether the container failed before gate execution (`MISSING_RUNTIME`, `TIMEOUT`, `OOM`, `CANCELLED`).
3. Compare redirected cache and read-only mount flags across both runs.
4. Isolate the minimal failing gate or proof command and reproduce it offline.
5. Record classified differences separately from host-dependent timing deltas.

## Stop Conditions

Stop if source digests differ or the container runtime is unavailable when policy requires `OCI`.

## Output Schema

Emit a diagnostic record naming `fault_class`, `source_match`, `minimal_reproduction`, and `next_action`.

## Examples

- **Positive example:** Missing `Podman` binary reports `MISSING_RUNTIME` rather than a failed `Z3` proof.
- **Failure example:** Divergent runs with mismatched source digests cannot establish parity.
