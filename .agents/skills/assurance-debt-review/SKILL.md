---
name: assurance-debt-review
description: >-
  Inventories owned waivers, TCB entries, open escapes, and supplemental
  exceptions while blocking expired mandatory items without auto-renewal.
---

# Assurance Debt Review

## Trigger

Use this skill before release readiness to audit waivers, `TCB` boundaries, open escapes, and supplemental exceptions.

## Exclusions

Do not auto-renew expired mandatory exceptions or alter existing `verification/TCB.md` and `[[testing.waivers]]` formats.

## Input Checklist

- Collect `verification/TCB.md`, `vanguard.toml` waivers, open records under `verification/escapes/`, and optional `verification/assurance_debt.json`.
- Confirm the review `ISO` date (`YYYY-MM-DD`) and explicit owner assignments.

## Stages

1. Run `python3 vanguard.py assurance-debt .` to collect the unified debt inventory.
2. Preserve `verification/TCB.md` and `[[testing.waivers]]` formats unchanged during audits.
3. Verify each mandatory exception carries an explicit `owner`, `disposition`, and `ISO` `review_date`.
4. Resolve or formally renew every expired mandatory exception with human sign-off.
5. Confirm `assurance-debt` exits `0` with `blockers=0` before authorising a release bundle.

## Stop Conditions

Block release readiness whenever any mandatory exception lacks an explicit owner, lacks a valid `ISO` `review_date`, or has expired.

## Output Schema

Emit a debt audit summary containing `item_count`, `blocker_count`, `items`, and `auto_renewal_allowed: false`.

## Examples

- **Positive example:** A mandatory waiver with owner `alice`, disposition `time_boxed`, and a future `ISO` date passes audit.
- **Failure example:** A mandatory exception with no owner or a past `review_date` blocks readiness fail closed.
