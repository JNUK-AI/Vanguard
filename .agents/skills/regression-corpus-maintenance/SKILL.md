---
name: regression-corpus-maintenance
description: >-
  Maintains manifest-driven rule corpus fixtures, paired legitimate controls,
  and structured finding adjudications under tests/rule_corpus/.
---

# Regression Corpus Maintenance

## Trigger

Use this skill when you add, update, or retire a rule corpus fixture or adjudicate a verification finding.

## Exclusions

Do not store live production code or unmanifested test files inside `tests/rule_corpus/`.

## Input Checklist

- Collect `verification/rules/corpus_manifest.json`, the target `rule_id`, and existing test modules.
- Gather minimal failing code, legitimate control code, and any related adjudication record.

## Stages

1. Check existing test modules before you create a new corpus fixture.
2. Add one minimal failing fixture with an exact `rule_id` and `line` expectation.
3. Add one paired legitimate control fixture that emits zero matching diagnostics.
4. Keep negative fixtures isolated under `tests/rule_corpus/` so normal source scans stay clean.
5. Run `python3 vanguard.py rule-test .` and confirm every fixture passes.
6. Record deletion rationales inside commit notes and retain superseded fixture history.

## Stop Conditions

Stop promotion when any fixture is missing, duplicated, undiscovered, or lacks a legitimate control. Keep `unresolved` findings separate from confirmed defect and false-positive totals.

## Output Schema

Update `verification/rules/corpus_manifest.json` and isolated fixtures under `tests/rule_corpus/` validated by `rule-test`. Include reviewer, evidence, `vanguard_version`, and `ISO` date (`YYYY-MM-DD`) on each adjudication entry.

## Examples

- **Positive example:** A `CC-005` bare `except` fixture expects `CC-005` at line `4`, paired with a typed `except ValueError:` control.
- **Failure example:** Removing the legitimate control fixture or omitting the expected `line` fails `rule-test`.
