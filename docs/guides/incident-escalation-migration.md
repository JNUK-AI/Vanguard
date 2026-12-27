# Incident Escalation Policy Migration Guide

This guide explains opt-in adoption of automatic incident escalation for existing Vanguard consuming repositories. Do not re-run `init-project` on an established repository.

## Check Policy Drift

Run a read-only drift and skill-availability check using the consumer submodule path:

```bash
python3 tools/vanguard/vanguard.py incident-policy . --check --vanguard-rel tools/vanguard
```

For custom submodule layouts, pass the exact relative path to `--vanguard-rel`.

## Preview a Reviewable Patch

Generate a unified diff without modifying any repository file:

```bash
python3 tools/vanguard/vanguard.py incident-policy . --diff --vanguard-rel tools/vanguard
```

Save this output when reviewing changes with maintainers or preparing rollback steps.

## Apply Atomically

Apply the managed block only after review and explicit authorisation:

```bash
python3 tools/vanguard/vanguard.py incident-policy . --apply --vanguard-rel tools/vanguard
```

The installer preserves unrelated text, local rules, and original line endings. It refuses duplicate, malformed, or locally modified blocks. Repeat execution produces an empty diff.

## Separate Submodule Pin Updates

A submodule update alone never changes an existing `AGENTS.md` file. Review any gitlink update separately from the guide patch. If the pinned revision omits `.agents/skills/engineering-incident-response/SKILL.md`, `incident-policy --check` reports `skill_available=False`.

## Roll Back Changes

Reverse the saved patch after checking for intervening local edits:

```bash
git apply -R incident-escalation.patch
```

## Validate Investigations

Reconcile multi-finding investigations against existing escape records using the optional manifest flag:

```bash
python3 tools/vanguard/vanguard.py escape-check . --investigation path/to/investigation.json
python3 tools/vanguard/vanguard.py assurance-debt .
```

Keep provisional findings outside `verification/escapes/`.
