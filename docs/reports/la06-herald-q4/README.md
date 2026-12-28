# Herald Qwen4-35B-A3B qualification

Herald qualified for named evidence tables and Boolean unit tests.
See the [combined decisions](summary.json), [original tasks](la06/qualification.json) and [coding tasks](coding/qualification.json).
Both offline gates passed with only loopback available. The source digests matched before and after each run.

Vanguard tested five synthetic tasks at temperature zero on 2026-12-28.
Use [the recorded profile](profile.json) and the exact contracts. These results cover one fixture per task.
Repetition measures consistency. It cannot establish general coding ability.

## Paired delivery costs

Each arm delivered all 15 tasks. Herald passed six local attempts and required nine fresh cloud fallbacks.
The cloud arm used 229,245 tokens. The assisted arm used 152,721 cloud tokens and 3,288 local tokens.
The difference was 76,524 cloud tokens (33.38%). Summed delivery times were 102.058 s and 100.118 s respectively.
These totals include cached input, fallback and required semantic review. They measure tokens, not monetary cost.
The fresh trials used another 3,288 local tokens.

| Task | Local first pass | Fresh pass | Cloud tokens | Assisted cloud tokens | Mean fresh dispatch (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Named evidence | 3/3 | 3/3 | 38,274 | 0 | 3,350 |
| Doxygen | 0/3 | 0/3 | 76,758 | 76,746 | 1,764 |
| Range check | 0/3 | 0/3 | 38,009 | 38,007 | 642 |
| Boolean assertions | 3/3 | 3/3 | 38,232 | 0 | 2,262 |
| Compliance correction | 0/3 | 0/3 | 37,972 | 37,968 | 612 |

The [original ledger](la05/deliveries.jsonl) and [coding ledger](coding/deliveries.jsonl) contain all generation attempts.
The schedule reversed arm order between repetitions. Each rejection retained its original verdict and cost.
The two successful tasks account for 76,506 saved tokens. Small differences between fallback calls explain the remaining 18 tokens.

## Independent review

The C++ reviewer checked four named rows, Boolean types, label priority, coverage and a stale passing test.
Clang checked the eight assertions against the reference and eight mutants.
Each structurally valid Doxygen delivery received an independent read-only Codex review without provider labels.
The three cloud drafts and three fallback drafts passed. Their reviews consumed 38,488 and 38,481 cloud tokens respectively.

A separate [blind audit](semantic.jsonl) checked all five distinct Herald outputs and the Mac comment.
It used six fresh Codex sessions and 77,183 additional cloud tokens outside the paired delivery costs.
Including this one-off audit brings assisted usage to 229,904 cloud tokens, 659 above the baseline.
Every fresh Herald reply matched the corresponding reviewed text by digest.
The audit did not change the original scores.

- The evidence table and unit tests met both semantic and output requirements.
- The Doxygen text explained the predicate correctly. The block lacked the required spaces before the asterisks.
- The range predicate handled the boundary correctly. Markdown fences violated the statement-only contract.
- The correction qualified the function name as `demo::valid`. This changed the identity of the global function.

## Model selection

Prefer Herald for the named evidence fixture and exhaustive Boolean assertions after enabling the qualified profile.
Prefer the Mac for the range check and correction under its [existing coding approvals](../la06-mac-studio-27b/coding/qualification.json).
The earlier Mac assertion mean was 9,081 ms. This comparison uses separate runs.

The [Mac screen](mac-screen.jsonl) used the new named corpus with the existing 27B profile.
All three evidence calls reached the 30 s timeout. The three Doxygen drafts passed structure and matched the same independently approved text.
The changed corpus digest invalidates the old evidence and comment approvals.
Keep Doxygen with Codex until a fresh Mac benchmark and qualification pass. This screen grants no approval.
Keep existing project assignments, human review requirements and fallback rules. This report does not change automatic routing.

## Reproduction and isolation

The isolated qualification checkout used Vanguard `f8d08cf` plus the named-property contract in the working tree.
The configuration records identify the base commit. Use the corpus and executable digests to identify the measured versions.
The [qualification patch](qualification.patch) applies after the contract update, in a separate checkout only.
It admits the Herald model in the coding harness and omits the unsupported `chat_template_kwargs` request field.
The server selected its default thinking behaviour. The patch leaves prompts, timeouts, budgets and acceptance checks intact.

Copy [the profile](profile.json) to `data/local-agent/v1/herald-q4.json` in that checkout.
Follow [the five-task procedure](../../../data/local-agent/v1/README.md#mac-studio-27b) with the Herald profile and fresh output paths.
Use the same sibling projects and verification tools. Supply the existing reproduction record for `ESC-2026-003` before the offline gate.

The first [coding verification](first-offline/qualification.json) failed the escape registry check.
The clone lacked `build/verification/harness-agnostic/before_repro.json`, which Git ignores.
The original file had digest `cb9a31cd271421ce32fa1f50b29de0d5abdd5625a3661d8c3625a5041f26b208` under `SHA-256`.
The recheck used a byte-identical copy, the same source tree and the original measurements.
It repeated the offline stage under `unshare` without new paid requests.
The [replay script](replay.py.txt) uses Vanguard's scoring functions and verifies the saved attempts, controls, hashes and blind verdicts.
The [audit script](semantic.py.txt) records the provider-blind prompts, answers and usage.
