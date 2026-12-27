# mqServe whitespace retest and E3 · 27 December 2026

The [original stress probe](../e3/README.md) exhausted 512 tokens before completing its array.
All three strict replies now matched the schema and stopped after 93 tokens.
Each contained 40 optional whitespace bytes outside strings, with a maximum consecutive run of one byte.
All three plain controls returned BLUE in one token.

The [stress records](stress.json) include the prompt, response format and replies.
The [additional checks](additional.json) also passed.
The streaming replay returned a complete table, a stop reason and the final event marker.
A separate single-element array schema required the string `A   B`. The reply preserved all three spaces.

## Fresh E3 comparison

The [configuration](configuration.json) records the same dispatcher, reviewer, runner and schema hashes as the prior E3 run.
The endpoint advertised Qwen3.5-4B. The server revision and launch settings remain unconfirmed.
The runner excluded [warm-ups](warmup.json) and alternated the two conditions in [six measured calls](trials.jsonl).

| Experiment | Arm | Case | First pass | Final pass | Calls | Input tokens | Output tokens | Mean task ms | Rejections |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E3 | plain | evidence-01 | 0/3 | 0/3 | 3 | 393 | 147 | 1105 | shape × 3 |
| E3 | schema | evidence-01 | 0/3 | 0/3 | 3 | 393 | 144 | 1092 | label × 3 |

| E3 arm | Valid JSON | Matches schema | Correct table |
| --- | ---: | ---: | ---: |
| plain | 3/3 | 0/3 | 0/3 |
| schema | 3/3 | 3/3 | 0/3 |

Strict generation used 48 completion tokens per measured table, down from 51 in the previous run.
All strict replies failed the independent label check. The whitespace fix addresses completion and preserves the schema in this sample.
The small sample and prompt caching limit conclusions about latency.
