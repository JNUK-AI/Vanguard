# Mac Studio benchmark · Qwen3.5-9B with embedded MTP

**27 December 2026.** The 9B run saved 76,127 cloud tokens and 11.843 s across six matched deliveries.
All six initial proposals passed. Only the three independent comment reviews consumed cloud tokens in the assisted arm.

| Measure | Codex only | Mac first |
| --- | ---: | ---: |
| First pass | 6/6 | 6/6 |
| Codex calls | 9 | 3 |
| Cloud tokens including reviews | 114,562 | 38,435 |
| Cached input within cloud tokens | 29,952 | 14,976 |
| Cloud output within cloud tokens | 356 | 49 |
| Local tokens | 0 | 1,224 |
| Total elapsed time | 43.086 s | 31.243 s |
| Cloud tokens per acceptance | 19,094 | 6,406 |
| Elapsed time per acceptance | 7.181 s | 5.207 s |
| Automated review time per acceptance | 2.062 s | 2.057 s |

## Comparison with the [4B run](../la05-mac-studio/README.md)

| Local task | 4B first pass | 9B first pass | 4B mean delivery | 9B mean delivery |
| --- | ---: | ---: | ---: | ---: |
| Evidence table with schema | 0/3 | 3/3 | 5.628 s | 2.294 s |
| Doxygen with Codex review | 3/3 | 3/3 | 6.326 s | 8.121 s |

Both runs used the same prompts, rubric, C++ binaries and acceptance thresholds.
The larger model avoided three evidence replacements. The 4B workflow delivered comments faster in this sample.
Cloud token savings against each run's own baseline increased from 33.3% to 66.5%.
Fresh Codex sessions carry substantial input overhead. Batching can change the savings. These percentages do not estimate charges.

The [configuration](configuration.json) records the model profile. The [ledger](deliveries.jsonl) contains each proposal, usage counters and semantic verdict.
The [summary](summary.json) includes all paired results. Offline replay reproduced all 12 C++ decisions.
The 9B model met the three-of-three quality screen and 60 s automated review budget for each fixture.
Two repeated inputs cannot establish broader accuracy. Keep independent checks in place.

The operator's launch log reported 13.8 GiB projected against 0.1 GiB available. The run used sequential requests.
We did not measure live swap activity or verify the deployed revision. Model size, quantisation and speculative decoding also differed.

## E3 · separate evidence comparison

The [probe and configuration](e3/configuration.json), [warm-ups](e3/warmup.json) and [trials](e3/trials.jsonl) are separate from the LA-05 totals.
Use the strict schema for this task. The plain replies failed on shape before semantic checks.

| Experiment | Arm | Case | First pass | Final pass | Calls | Input tokens | Output tokens | Mean task ms | Rejections |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E3 | plain | evidence-01 | 0/3 | 0/3 | 3 | 393 | 117 | 1562 | shape × 3 |
| E3 | schema | evidence-01 | 3/3 | 3/3 | 3 | 393 | 144 | 1921 | — |

| E3 arm | Valid JSON | Matches schema | Correct table |
| --- | ---: | ---: | ---: |
| plain | 3/3 | 0/3 | 0/3 |
| schema | 3/3 | 3/3 | 3/3 |

## Reproduce the runner

The [measurement version diff](measurement-version.diff) restores the runner used for this measurement.
Run `python3 -m unittest tests.test_local_savings.SavingsTests.test_archived_runner_identity` to check both historical runners in temporary directories.
