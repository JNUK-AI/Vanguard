# LA-05 · Mac Studio token savings benchmark

**27 December 2026 · Qwen3.5-4B via mqServe**

The assisted workflow used **38,142 fewer cloud tokens across six accepted deliveries**.
Doxygen drafts accounted for the entire reduction. The evidence task needed a cloud replacement on every trial.

| Measure | Codex only | Mac first |
| --- | ---: | ---: |
| First attempts accepted | 6/6 | 3/6 |
| Final deliveries accepted | 6/6 | 6/6 |
| Codex calls including review | 9 | 6 |
| Cloud tokens including review | 114,556 | 76,414 |
| Cached input within cloud tokens | 19,968 | 19,968 |
| Cloud output within cloud tokens | 355 | 151 |
| Local calls | 0 | 6 |
| Local tokens | 0 | 1,199 |
| Review tokens within cloud tokens | 38,384 | 38,414 |
| Total delivery time | 42.083 s | 35.862 s |
| Cloud tokens per accepted task | 19,093 | 12,736 |
| Local tokens per accepted task | 0 | 200 |
| Automated review per accepted task | 2.218 s | 2.172 s |
| Elapsed time per accepted task | 7.014 s | 5.977 s |

## Where the savings came from

| Task | First pass on Mac | Cloud tokens per acceptance, Codex only | Cloud tokens per acceptance, Mac first | Cloud reduction | Elapsed time per acceptance |
| --- | ---: | ---: | ---: | ---: | --- |
| Evidence table | 0/3 | 12,667 | 12,667 | 0% | 4.365 s → 5.628 s |
| Doxygen comment | 3/3 | 25,519 | 12,805 | 49.8% | 9.663 s → 6.326 s |

The screen required three first-pass successes per task and at most 60 s of automated review per accepted delivery.
The evidence task failed the quality screen. Its mean review time rose from 3 ms to 6 ms with the extra check.
The comment met both thresholds. Mean review time fell from 4.433 s to 4.338 s.
These repeated synthetic inputs support further evaluation of comment drafting. They do not establish general delegation eligibility.

## Method and limits

The [run profile](configuration.json) fixes the inputs, review rubric, thresholds and binaries.
The [delivery log](deliveries.jsonl) retains all 15 proposals, rejection codes and six semantic verdicts.
The [summary](summary.json) includes each task and the combined batch.

1. Run each task three times per arm. Alternate the starting arm and case order.
2. Use a fresh, read-only Codex CLI session or the local dispatcher for the first proposal.
3. Apply the same C++ reviewer. Use strict local JSON generation for evidence and plain generation for comments.
4. Submit structurally valid comments to a fresh Codex session without identifying the producer.
5. On rejection, allow one new Codex proposal with the original task. Apply the same gates again.

The C++ reviewer checks all evidence labels and coverage directly.
For example, the first local table labelled an absent result as a pass. The reviewer rejected it.
A fresh Codex proposal passed. All three local evidence attempts incurred the full replacement cost.
Offline replay reproduced every C++ verdict. Semantic review used a model. The run did not measure human review time.

For each arm, divide all reported cloud input and output tokens by accepted deliveries.
Count cached input once within input tokens and reasoning once within output tokens.
Include failed attempts and reviews. Withhold savings for missing usage or unmatched accepted tasks.

The measured reduction was 33.3% in cloud tokens and 14.8% in elapsed time.
Avoiding three fresh Codex sessions drove the result. Of the 38,142 saved tokens, 37,938 were input tokens.
Shared sessions or batched processing can change this result substantially. Token reduction does not imply the same reduction in charges.
The figures cover the benchmark only. They exclude development, verification, this chat and the separate CLI readiness probe.
The server did not expose a revision. The CLI used its configured default model and did not identify it in the usage events.

## Reproduce

Run the [benchmark instructions](../../../data/local-agent/v1/README.md) from the Vanguard root.
The [measurement version diff](measurement-version.diff) records how to reconstruct the measured runner from this checkout.
After launch, the runner gained profile selection and a simpler missing-usage check. The measured prompts and decision rules remain unchanged.
