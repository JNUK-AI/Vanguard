---
name: reproducibility-assessment
description: >-
  Evaluates canonical reproducibility across independent clean builds while
  rejecting duplicate serialisations of a single run object.
---

# Reproducibility Assessment

## Trigger

Use this skill during candidate release rehearsals or when auditing build determinism.

## Exclusions

Do not claim identical hardware timing from container identity alone.

## Input Checklist

- Prepare two distinct clean build roots with varied input enumeration order.
- Confirm both runs keep separate execution records and run manifests.

## Stages

1. Generate two release bundles independently in distinct roots.
2. Split each bundle with `split_canonical_bundle` into canonical content and execution metadata.
3. Compare canonical JSON byte for byte and inspect every listed volatile field.
4. Record residual non-determinism or host-dependent uncertainty explicitly.

## Stop Conditions

If both bundles originate from the same in-memory object or single build root, reject the reproducibility evidence.

## Output Schema

Emit `canonical_match`, `run_ids`, `volatile_fields`, `uncertainties`, and `verdict`.

## Examples

- **Positive example:** Two independent clean builds with distinct run IDs produce identical canonical JSON.
- **Failure example:** Serialising the same dictionary twice fails acceptance as independent evidence.
