---
name: cross-project-validation
description: >-
  Runs opt-in pinned versus candidate consumer overlay comparisons inside
  disposable snapshots without changing consumer worktrees or gitlinks.
---

# Cross-Project Validation

## Trigger

Use this skill when you compare a Vanguard candidate against pinned downstream consumer repositories.

## Exclusions

Do not treat an overlay comparison as a consumer release or modify downstream worktrees or gitlinks.

## Input Checklist

- Collect an opt-in `consumers.toml` manifest with pinned `id`, `path`, and `profile` entries.
- Confirm available local consumer checkouts and mark synthetic defect fixtures with `synthetic = true`.

## Stages

1. Validate the opt-in `consumers.toml` manifest fields before launching any snapshot.
2. Run `python3 vanguard.py consumer-check . --manifest consumers.toml` inside disposable copies.
3. Verify each compared consumer reports `worktree_unchanged: true` and unchanged gitlink hashes.
4. Classify pinned versus candidate findings as `new`, `resolved`, or `unchanged`.
5. Keep `unavailable` and `inapplicable` consumers separate from passing comparisons.
6. Exclude synthetic defect fixtures from operational cross-project yield totals.

## Stop Conditions

Stop and return non-zero status on any incompatible overlay, schema mismatch, or mutated consumer worktree. Keep reviewed portfolio summaries free of private consumer source code.

## Output Schema

Emit a portfolio summary containing `overlay_is_consumer_release: false`, `operational_results`, `synthetic_results`, and `unavailable_count`.

## Examples

- **Positive example:** A pinned C++23 consumer snapshot compares cleanly with zero gitlink or worktree changes.
- **Failure example:** Treating a missing consumer checkout as `PASS` or mixing synthetic findings into operational yield fails review.
