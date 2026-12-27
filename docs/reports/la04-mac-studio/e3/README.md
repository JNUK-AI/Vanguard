# E3 follow-up · mqServe on the Mac Studio

On 27 December 2026, the updated server returned three valid tables in three strict trials.
Plain generation produced no valid tables. Neither arm produced a completely correct classification.
The [original run](../README.md) recorded HTTP 400 before the update.

## Controlled comparison

The [configuration](configuration.json) contains the probe results, client hashes and operator profile.
The server did not report its revision. This run disabled thinking in both arms and skipped the thinking capability test.
Each arm received one [warm-up](warmup.json). The [six trials](trials.jsonl) alternated arm order across three repetitions.
Only the strict arm received the [response format](../../../../data/local-agent/v1/evidence-format.json).
Both arms used identical prompts, temperature zero, a 512-token limit and the same independent reviewer.
The server reused cached prompts. This sample cannot establish a general latency penalty.

| Experiment | Arm | Case | First pass | Final pass | Calls | Input tokens | Output tokens | Mean task ms | Rejections |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E3 | plain | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1093 | shape × 3 |
| E3 | schema | evidence-01 | 0/3 | 0/3 | 3 | 393 | 153 | 1123 | label × 3 |

| E3 arm | Valid JSON | Matches schema | Correct table |
| --- | ---: | ---: | ---: |
| plain | 3/3 | 0/3 | 0/3 |
| schema | 3/3 | 3/3 | 0/3 |

## Diagnostic probes

The capability check requested a single row of quoted Boolean values and an invalid label.
The free reply violated the schema. The constrained reply supplied four rows with Boolean inputs and allowed labels.
These observations demonstrate enforcement for this schema. They do not establish support for every JSON Schema keyword.

A separate strict smoke test returned the rows below. The second row requires `missing` and the third requires `stale`.
The schema cannot check these relationships. The reviewer rejected all three measured strict replies for incorrect labels.

```json
[[true,true,true,"pass"],[false,true,true,"pass"],[true,false,true,"pass"],[true,true,false,"fail"]]
```

A separate stress probe requested only the word BLUE and prohibited arrays.
Plain generation returned BLUE. Strict generation started an array but repeated whitespace until the 512-token limit.
The server reported `length`. Consider bounding consecutive optional whitespace outside strings during constrained decoding.
Retain the independent check for completion and label correctness.
