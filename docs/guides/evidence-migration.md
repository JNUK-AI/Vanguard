# Release Evidence Migration Guide

This guide explains how to migrate from legacy v1 release bundles to v2 canonical evidence bundles.

## Summary of Changes

Version 2 release bundles reconcile executed test-matrix gates against the resolved plan. They enforce typed counters, finite metrics, fresh provenance digests, run-manifest bindings, and independent Vanguard revision identity. Legacy v1 bundles remain readable for inspection, but strict readiness marks them ineligible with `LEGACY_EVIDENCE_INCOMPLETE`.

## Old Versus New Evidence

- **Legacy v1 bundle:** Omits `vanguard_revision`, `run_manifest.json`, and boolean `coverage.meets_thresholds`.
- **Canonical v2 bundle:** Includes `schema_version = 2`, `vanguard_revision`, verified `build_context`, complete `run_manifest.json`, and normalised coverage counts.

## Regeneration Steps

1. Run `python3 vanguard.py test-matrix . build` to generate a fresh run manifest and bound gate reports.
2. Run `python3 vanguard.py release-bundle . build --check-readiness` to build and validate the v2 bundle.
3. Run `python3 vanguard.py evidence-check . build` to verify an existing bundle offline.

## Reason-Code Catalogue

| Reason Code | Meaning |
| :--- | :--- |
| `MISSING_MANDATORY_GATE` | A gate declared by `resolve_test_matrix_plan` is absent from the report. |
| `DUPLICATE_GATE_RESULT` | One gate identifier appears more than once in `test_matrix.gates`. |
| `UNEXPECTED_GATE_RESULT` | A reported gate identifier does not exist in the resolved plan. |
| `GATE_PLAN_MISMATCH` | Gate driver, category, profile, or entry structure differs from the plan. |
| `GATE_NOT_PASS` | A mandatory gate or evidence section reports a non-`PASS` status. |
| `INVALID_COUNTER_TYPE` | A required counter is missing, negative, boolean, or fractional. |
| `NON_FINITE_METRIC` | A numeric metric is boolean, negative, or non-finite. |
| `MISSING_EVIDENCE_SECTION` | A mandatory evidence section is absent. |
| `INCONSISTENT_TOTALS` | A blocking count is positive or covered lines exceed total lines. |
| `MISSING_WAIVER_RATIONALE` | A testing waiver omits a non-empty rationale string. |
| `NON_APPLICABILITY_UNAUTHORISED` | A section claims `NOT_APPLICABLE` without a `policy_rationale`. |
| `LEGACY_EVIDENCE_INCOMPLETE` | A legacy v1 report lacks required v2 fields. |
| `STALE_PROVENANCE` | A workspace, config, or toolchain digest differs from current inputs. |
| `MISSING_RUN_MANIFEST` | `run_manifest.json` is missing from the verification directory. |
| `RUN_MANIFEST_MISMATCH` | Run status is incomplete, run IDs differ, or an artefact hash changed. |
| `SOURCE_DRIFT_DETECTED` | Workspace source digests changed during gate execution. |
| `MISSING_COVERAGE_PROVIDER` | An applicable Python or C++ coverage summary is absent. |
| `COVERAGE_THRESHOLD_FAILED` | Unrounded coverage counts fall below configured thresholds. |
