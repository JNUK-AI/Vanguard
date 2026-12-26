---
name: change-impact-analysis
description: >-
  Maps repository diffs across models, code, proofs, tests, and consumers with
  advisory full-gate fallback on unresolved edges.
---

# Change Impact Analysis

## Trigger

Use this skill when you inspect repository diffs before running targeted local verification checks.

## Exclusions

Do not treat advisory gate selections as a substitute for full mandatory release verification.

## Input Checklist

- Collect changed, renamed, and deleted file paths from the repository diff.
- Load `vanguard.toml` so resolved applicable gates remain available for full fallback.

## Stages

1. Pass changed, renamed, and deleted file paths to `map_diff_to_obligations`.
2. Inspect every explained edge connecting a file path to its target verification stage.
3. Keep all change-impact selections strictly advisory across local development workflows.
4. Confirm `full_fallback_applied: true` whenever any edge is unresolved, empty, or global.
5. Run full `sysml-verify` and `test-matrix` before approving any release candidate.

## Stop Conditions

Force full applicable gate selection whenever a diff touches global configuration, toolchain locks, container files, or unknown paths.

## Output Schema

Emit an impact map with `advisory_only: true`, `edges`, `unresolved_edge_detected`, `full_fallback_applied`, and `selected_gates`.

## Examples

- **Positive example:** A change under `vanguard.toml` triggers `unresolved_edge_detected: true` and selects every applicable gate.
- **Failure example:** Treating an advisory subset as a release substitute or ignoring deleted file paths fails review.
