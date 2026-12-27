# LA-05 and LA-06 · Qwen3.8-27B on Mac Studio

All five synthetic tasks met the qualification thresholds for the [recorded profile](../../../data/local-agent/v1/mac-studio-27b.json).
Keep the orchestrator responsible for all other tasks and all integration decisions.

| Task | Local first pass | Fresh pass | Baseline cloud tokens | Assisted cloud tokens | Fresh mean dispatch (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Evidence classification | 3/3 | 3/3 | 37,998 | 0 | 5,698 |
| Doxygen draft | 3/3 | 3/3 | 76,554 | 38,374 | 6,128 |
| C++23 range check | 3/3 | 3/3 | 37,908 | 0 | 1,846 |
| Boolean unit tests | 3/3 | 3/3 | 38,127 | 0 | 9,081 |
| Vanguard correction | 3/3 | 3/3 | 37,881 | 0 | 2,378 |

## Paired costs

The [combined results](summary.json) cover 15 matched deliveries per arm.
Cloud usage fell from 228,468 to 38,374 tokens.
This saved 190,094 tokens (83.20%).
The benchmark used 2,706 local tokens. Fresh qualification used another 2,706.
Total delivery time including review was 81.5 s for cloud and 90.5 s with local assistance.
Neither arm needed fallback.

Fresh Codex sessions include startup context and cached input. Token counts do not measure price or predict savings in a continuing session.
Each task used one fixture three times per stage at temperature zero. Repetition tests consistency on that fixture.

## Review and acceptance

- The [first ledger](la05/deliveries.jsonl) includes every generation and semantic review.
  Separate read-only Codex sessions received the task and candidate without provider labels.
  All six Doxygen drafts passed the [rubric](la05/configuration.json).
  The three fresh comments matched approved drafts exactly. Request independent review for changed prose.
- The evidence reviewer checked the strict schema, label priority and branch coverage.
  The [replay](la06/replay.json) includes controls and isolated previews.
- The [coding ledger](coding/deliveries.jsonl) and [fresh trials](coding/replay.json) use the [coding configuration](coding/configuration.json).
  Clang checked all 65,536 input pairs for the range function.
  The generated assertions passed the reference and detected eight mutants.
  The correction cleared `MISRA-M23-006` and `MISRA-M23-010` within the permitted edit and preserved both pointer outcomes.

Both runs checked checkout isolation and completed offline verification with loopback only.
See the [original task decisions](la06/qualification.json) and [coding decisions](coding/qualification.json).
Require three first passes, positive cloud savings, review within 60 s per acceptance and three successful fresh trials.
Return failed or unknown cases to the orchestrator. Retain all project gates.

The endpoint confirmed the model identifier. The operator supplied quantisation and speculative decoding settings.
The server revision and live memory pressure remain unknown.
Use the [run instructions](../../../data/local-agent/v1/README.md) after changes to the model, prompts or review procedure.
