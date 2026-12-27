# LA-04 · Mac Studio experiment report

**27 December 2026 · Qwen3.5-4B on mqServe**
The Doxygen task passed the structural review in all 21 non-thinking trials.
The evidence task passed none. Keep evidence generation under independent review.
Use two concurrent requests for throughput when both tasks can wait. Use serial requests for lower individual latency.

## Method

The [configuration](configuration.json) records the launch profile, capability probes and exact binary hashes.
The [warm-up pair](warmup.json) and probes do not enter the [measured trials](trials.jsonl).
The [runner](../../../tests/local_experiments.py) used the same two synthetic inputs in each arm.
It alternated arm order and case order over three repetitions, with temperature zero and the server cache active.

The runs covered 48 tasks, 51 calls, 13,314 local tokens and 130.648 s of pair wall time.
The reviewer counted 21 passes, 21 shape errors, six truncations and three syntax errors.
The table counts tokens across all calls. Mean task time includes retries. Pair wall time includes launch and review.

## Measurements

| Experiment | Arm | Case | First pass | Final pass | Calls | Input tokens | Output tokens | Mean task ms | Rejections |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E1 | plain | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1162 | shape × 3 |
| E1 | plain | review-01 | 3/3 | 3/3 | 3 | 423 | 240 | 1820 | — |
| E1 | think | evidence-01 | 0/3 | 0/3 | 3 | 387 | 1536 | 10889 | truncated × 3 |
| E1 | think | review-01 | 0/3 | 0/3 | 3 | 417 | 1536 | 10893 | truncated × 3 |
| E2 | plain | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1190 | shape × 3 |
| E2 | plain | review-01 | 3/3 | 3/3 | 3 | 423 | 240 | 1820 | — |
| E2 | example | evidence-01 | 0/3 | 0/3 | 3 | 573 | 93 | 919 | shape × 3 |
| E2 | example | review-01 | 3/3 | 3/3 | 3 | 723 | 219 | 1823 | — |
| E4 | serial | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1190 | shape × 3 |
| E4 | serial | review-01 | 3/3 | 3/3 | 3 | 423 | 240 | 1871 | — |
| E4 | parallel | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1630 | shape × 3 |
| E4 | parallel | review-01 | 3/3 | 3/3 | 3 | 423 | 252 | 2352 | — |
| E5 | single | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1195 | shape × 3 |
| E5 | single | review-01 | 3/3 | 3/3 | 3 | 423 | 240 | 1869 | — |
| E5 | retry | evidence-01 | 0/3 | 0/3 | 6 | 843 | 297 | 2586 | shape × 3, syntax × 3 |
| E5 | retry | review-01 | 3/3 | 3/3 | 3 | 423 | 240 | 1891 | — |

| E4 arm | Pairs | Total wall ms | Accepted tasks per minute |
| --- | ---: | ---: | ---: |
| serial | 3 | 9213 | 19.54 |
| parallel | 3 | 7072 | 25.45 |

## Decisions

- **E1.** The capability probe confirmed that the server switched thinking on and off.
  All six thinking calls exhausted 512 output tokens. This result applies to that budget only.
- **E2.** Examples added 60 input tokens per evidence task and 100 per comment. Neither pass count improved.
- **E3.** The server rejected the table schema with HTTP 400. It only accepted text. Exclude this comparison from the results.
- **E4.** Concurrent execution increased accepted throughput by 30.3% and reduced total pair time by 23.2%.
  Mean individual latency rose for both cases. No requests timed out.
  The metrics endpoint exposed slots and generation counters. It supplied neither memory pressure nor server revision.
- **E5.** Only evidence replies needed retries. All three corrections changed shape errors to syntax errors.
  The retry arm recovered zero cases and regressed zero passes. Three second failures require escalation.
  Evidence token use rose from 540 to 1,140. Successful first replies incurred no retries.

The screen required three first-pass successes per case and arm. Only non-thinking Doxygen runs met it.
The reviewer checks comment structure, including the exact requirement tag. Human review of meaning remains necessary.
These repeated prompts establish repeatability on two cases. They cannot establish wider competence or cloud savings.
The 60 s review limit in the profile is a proposed budget for LA-05. This run did not measure human review time.

## Suggested mqServe acceptance test for E3

Use the [proposed request fragment](mqserve-response-format.json) as the value of the chat completion request's `response_format` property.
It extends the current table schema with the four permitted labels.
Enforce four rows, three Boolean values per row and a label. Reject unsupported keywords explicitly.
Test the constraints with speculative decoding active. Validate every draft token before accepting it.
Return a length finish reason if the budget expires before the array closes.

First use a deliberately conflicting prompt to check that the server enforces the schema.
Then compare identical table prompts with and without the response format. Score shape and correct labels independently.
Keep label selection independent of the decoder. A valid row can still carry the wrong label.
Treat Doxygen as text until a separate structured comment contract exists.

The [VictoriOS JSON library](../../../../victorios/userspace/libs/json/README.md) already contains a constrained decoder.
Its documented Draft-07 subset lacks the 2020-12 positional keyword `prefixItems`. Verify or extend that feature before reuse.
The current runner stops for reassessment if the server starts accepting schemas.
