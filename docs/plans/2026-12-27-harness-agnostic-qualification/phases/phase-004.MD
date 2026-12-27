# Phase 004 — Repair Identity, Scoring, and CLI

## Objective

Update `vanguard/incident_eval_policy.py` and `vanguard/incident_eval.py` to enforce mandatory independent identity, manifest binding, and profile-independent verdicts.

## Tasks

1. Enforce policy schema `v2` bounds, unknown-override rejection, and `rubrics` coverage checks.
2. Hash all material inputs including coordinator references and evaluator modules in `compute_qualification_identity`.
3. Require complete, non-empty expected identity matching the local snapshot reference.
4. Bind every trial row to its issued manifest `trial_id` and reject reuse or mixed campaigns.
5. Enforce verdict precedence `INVALID > FAIL > INCOMPLETE > UNQUALIFIED > QUALIFIED`.
6. Add `--manifest`, `--manifest-out`, `--predecessor-run-id`, `--group-by-profile`, and `--legacy-v2` flags.

## Exit Criteria

- Results mode verifies candidate identity without requiring `--verify-identity`.
- Non-canonical policies, corpora, and `prior` guides never exit `0` or report `QUALIFIED`.
