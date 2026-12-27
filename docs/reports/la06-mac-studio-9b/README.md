# LA-06 · Mac Studio model qualification

**Decision for 27 December 2026.** Qwen3.5-9B with embedded MTP qualifies for two bounded synthetic tasks.
Keep repository assignments and independent acceptance checks in force.
This report grants no automatic routing, source access or permission to change the primary checkout.

## Eligibility and fallback

| Model profile | Task and mode | Live pass | LA-05 cloud reduction | Decision |
| --- | --- | ---: | ---: | --- |
| Qwen3.5-9B UD-Q8_K_XL | Evidence classification, strict schema | 3/3 | 100% | Eligible with the independent label and coverage checks |
| Qwen3.5-9B UD-Q8_K_XL | Doxygen draft, plain text | 3/3 | 49.8% | Eligible with structural and semantic review |
| Qwen3.5-9B UD-Q8_K_XL | Evidence classification, plain text | 0/3 in E3 | Unknown | Orchestrator only |
| Qwen3.5-9B UD-Q8_K_XL | Other tasks, including code generation and verification decisions | Untested | Unknown | Orchestrator only |
| Other profiles, including 4B | All tasks | Outside this run | Outside this run | Require separate qualification |

The [profile](../../../data/local-agent/v1/mac-studio-9b.json) selects the model identifier `Qwen3.5-9B`.
The operator's launch log identifies the quantisation and embedded MTP. The endpoint did not expose the server revision.
Use the recorded configuration with thinking disabled. The run used one request at a time.
Qualify again after material changes to the model, prompt, schema, server or review procedure.

1. Check the project's agent assignments before dispatch. Keep stricter rules in force.
2. On missing evidence, endpoint failure, refusal or mismatch, withhold local eligibility.
3. Discard invalid proposals and retain diagnostics. Return the original task to the orchestrator without forwarding source.
4. Obtain a fresh semantic review for any changed comment. Require all ordinary project checks before integration.

## Evidence

The [runner](../../../tests/local_qualification.py) replayed the [matched benchmark](../la05-mac-studio-9b/README.md).
It recomputed token totals from the delivery ledger and checked the dispatcher, reviewer, schema and corpus digests.
Each task met the three-of-three first-pass threshold and averaged under 60 s of automated review per acceptance.
The benchmark saved 76,127 of 114,562 cloud tokens across six deliveries with fresh Codex sessions.
The qualification run reused those savings measurements. It did not repeat the cloud benchmark.

The [replay evidence](replay.json) contains all six live replies, local usage, independent verdicts and disposable worktree diffs.
The evidence requests averaged 2,008 ms and consumed 537 local tokens in total.
The comment requests averaged 3,661 ms and consumed 687 local tokens in total.
No live case needed a retry. The comment text matched an independently approved LA-05 proposal byte for byte.

For example, the first evidence proposal supplied a passing current test, a stale passing test, a current failure and a missing result.
The reviewer accepted all four labels and returned the isolated addition to `Evidence.json`.
The [negative control](../../../data/local-agent/v1/regressions.json) changed the stale label to pass.
The reviewer returned `label` with no diff. Both positive controls, eight adverse fixtures and two forbidden paths met expectations.
The index, registered worktrees and non-ignored checkout contents retained the same fingerprint throughout the replay.

## Disconnected verification

The runner used an isolated Linux network namespace with loopback only. The Mac service remained running.
The dispatcher returned `transport_error` for the configured Mac endpoint.
The ordinary Vanguard verification command passed with matching source digests before and after testing.
See the [machine-readable decision](qualification.json) and [offline evidence](offline.json).
The [operating instructions](../../../data/local-agent/v1/README.md) describe how to reproduce the run.
