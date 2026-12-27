# Finding Register Schema

Assign one row per original source finding. Map duplicates explicitly using `duplicate_of` rather than deleting or silently merging rows.

| Column | Meaning |
| :--- | :--- |
| `finding_id` | Stable local identifier allocated for the source finding |
| `severity` | Impact priority separate from confirmation status |
| `evidence_status` | `reported`, `reproduced`, `confirmed`, or `resolved` |
| `violated_obligation` | Real requirement or rule ID, or explicit unresolved marker |
| `first_failed_layer` | Specification, model, trace, proof, test, execution, waiver, or decision |
| `owner` | Responsible repository or maintainer |
| `project_action` | Local defect correction or containment step |
| `prevention_action` | Reusable rule, gate repair, config fix, or local-only note |
| `next_check` | Exact command or evidence required next |
| `record_ref` | Persisted `verification/escapes/<ESC-ID>.json` path or inline label |
