# Phase 003 — Implement the Privacy Boundary

## Objective

Create `vanguard/incident_eval_evidence.py` using only Python `3.11+` standard library modules to enforce closed schemas, safe errors, and atomic writes.

## Tasks

1. Implement `ClosedSchemaError` emitting only stable reason codes and optional numeric offsets.
2. Implement `parse_closed_json` rejecting oversized payloads, duplicate keys, non-finite numbers, and invalid UTF-8.
3. Implement `validate_profile_label`, `validate_dimension_observation`, `validate_v3_payload`, and `validate_v3_row`.
4. Implement `check_output_path_safety` rejecting identical paths, symlinks, and hard-link aliases.
5. Implement `write_json_atomic` and `create_campaign_manifest` with restrictive file permissions (`0o600`).

## Exit Criteria

- No rejected key, raw value, path, or parser excerpt leaks into diagnostics.
- No free-text field accepts conversational content.
