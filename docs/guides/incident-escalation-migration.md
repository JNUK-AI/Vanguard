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

## Harness-Agnostic Qualification (Schema `v3`)

Ordinary development, verification checks, and escape records require zero qualification runs and zero profile labels.
Qualification uses `tests/incident_scenarios/qualification_policy.json` (`incident-candidate-neutral-v2`, `36` keys) without named profiles or harness integration.
Do not collect live prompts, replies, reasoning, chat histories, or session logs.
Record only bounded `v3` observation enums and controlled measurement methods in a file outside the staged workspace.

Generate a fresh campaign manifest and stage disposable scenarios:

```bash
python3 vanguard.py incident-eval . --stage-out build/qual_stage --manifest-out build/qual_manifest.json
```

Score closed-schema `v3` observations offline (identity verification runs unconditionally):

```bash
python3 vanguard.py incident-eval . --results obs_v3.json --manifest build/qual_manifest.json --json-out verdict.json
```

Read historical `v2` records strictly as `UNQUALIFIED` diagnostics without promoting them:

```bash
python3 vanguard.py incident-eval . --legacy-v2 path/to/v2_results.json
```

| Version | Status | Compatibility |
| :--- | :--- | :--- |
| Policy `v1` (`profiles`) | Historical | Preserved under original reports; not converted into `v2` repetitions. |
| Policy `v2` (neutral `36` keys) | Current | Required for canonical `QUALIFIED` verdicts (`incident-candidate-neutral-v2`). |
| Results `v2` | Historical | Read via `--legacy-v2` only (`UNQUALIFIED`, exit `1`). |
| Results `v3` | Current | Closed schema with `run_id`, `trial_id`, `observations`, and mandatory `identity`. |

Matching local digests confirm consistency with one run manifest.
They do not prove which agent ran or guarantee that a human observer reported truthfully.
