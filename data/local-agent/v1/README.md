# Local assistant evaluation corpus, version 1

This directory implements `LA-01` for Phase 0. Run the checks from the Vanguard root.

```sh
python3 -m unittest -v tests.test_local_agent_corpus
```

The checks need no server, credentials or model. They qualify the fixtures only.

## Request boundary

1. Select one case from [evaluation.json](evaluation.json) by its unique identifier.
2. Look up its task in [contract.json](contract.json). Reject unknown versions, tasks and input fields.
3. Send only the task instruction and the case inputs. Keep the identifier in the local run record.
4. For experiment `E2`, prepend the matching worked example from [examples.json](examples.json) to the example arm only.
5. Keep [regressions.json](regressions.json) and the test code outside all model prompts.

The file lists grant no read or write access to the model. The host loads these fixtures.
The input budget includes any example. Each attempt allows 2,048 input tokens, 512 output tokens and 30,000 ms.
The baseline permits one attempt. Record any correction in experiment `E5` as a separate attempt with its own cost.
Record the corpus version, case identifier and repository revision. Create a new version for incompatible scoring changes.

## Independent checks

The output schemas use the `JSON` Schema 2020-12 vocabulary. Apply the table schema to parsed data.
Apply the comment schema to the response text. Check the named semantic conditions after the shape checks.

- **Evidence table** — Require four rows and three Boolean inputs per row. Reject numbers and nulls.
  Missing evidence takes priority over revision mismatch. Only current evidence uses the test result.
  Require each label once and include a passing test from an old revision. Row order has no significance.
- **Doxygen** — Require one block with a brief description, named parameters in declaration order, a return description and the exact requirement identifier.
  Reject an empty description or a substitute tag. A reviewer checks the meaning of the prose before acceptance.

The [strict response format](evidence-format.json) requires one object with a `rows` array.
Each row contains exactly `exists`, `same_revision`, `passed` and `label`. Property order has no significance.
The evaluation schema limits labels to the four evaluation values. Worked examples use their own labels.

```json
{
  "rows": [
    {"exists": false, "same_revision": false, "passed": false, "label": "missing"},
    {"exists": true, "same_revision": false, "passed": true, "label": "stale"},
    {"exists": true, "same_revision": true, "passed": false, "label": "fail"},
    {"exists": true, "same_revision": true, "passed": true, "label": "pass"}
  ]
}
```

Rebuild the dispatcher and reviewer after a contract change. Repeat qualification before enabling delegation for the new corpus digest.
Keep historical reports with their original digests. The reviewer rejects positional arrays.

The regression file contains positive controls and three original `mqServe` replies from `Qwen3.5-4B`.
The original replies came from earlier prompts. Use them to test rejection, not to estimate model accuracy.
Each negative fixture records the first expected error. Separate mutations isolate label, coverage, binding and field errors.
The [offline tests](../../../tests/test_local_agent_corpus.py) implement the reference checks.
The dispatcher and live qualification runs belong to later packages.

## Run the dispatcher

The optional `LA-02` host tool uses a C++23 compiler, CMake, the VictoriOS JSON library and the host `curl` executable.
Build from the Vanguard root. Set `-DVICTORIOS_JSON_DIR=/path/to/userspace/libs/json` for a separate checkout.

```sh
cmake -S scripts/local_agent -B build/local-agent
cmake --build build/local-agent --parallel 3
build/local-agent/local-dispatch http://m1-mac-studio:9999/v1 evidence-01
build/local-agent/local-dispatch http://m1-mac-studio:9999/v1 review-01 Qwen3.5-4B 30000
python3 -m unittest -v tests.test_local_dispatch
```

Supply the base URL and case identifier. Optionally supply the model and a shorter timeout in milliseconds.
The client selects a model automatically only when discovery returns one model.
Use a trusted endpoint without authentication. The client bypasses proxies and ignores user curl settings.
Discovery and completion share one deadline. The client requests one non-streaming completion and limits each response to 1 MiB.

The build embeds the contract and evaluation inputs. Rebuild after changing either file.
The result identifies the base commit at configuration and the digest of the embedded inputs.
The client budgets one input token per prompt byte plus 128 tokens for framing. Exact token counts depend on the server.
The client checks reported counts and records null for absent usage.

Read one JSON record from standard output. Exit status zero indicates a complete transport response.
Check the reply independently before use. The dispatcher never applies changes.
Errors include `timeout`, `model_unavailable`, `model_ambiguous`, `truncated` and `token_budget`.
The integration tests use loopback only. They skip without the VictoriOS library.

## Review one result

Run `local-review` from the repository root. Supply one dispatcher record on standard input.
The reviewer compares the corpus digest and checks the response against the selected task.
It returns one JSON verdict. Exit status zero indicates a structural pass.
The reviewer cannot certify the meaning of prose or the origin of a saved record.

```sh
build/local-agent/local-dispatch http://m1-mac-studio:9999/v1 review-01 > build/local-agent/review.json
build/local-agent/local-review < build/local-agent/review.json
build/local-agent/local-review --preview Review.hpp < build/local-agent/review.json
```

Without `--preview`, the reviewer performs no Git operations.
The optional host preview accepts only `Review.hpp` for `review-01` or `Evidence.json` for `evidence-01`.
These files contain synthetic examples. The host supplies the declaration. Model replies cannot select files or issue commands.

The host creates a temporary bare clone and a detached worktree at the committed revision.
The preview excludes staged, unstaged and untracked changes. It refuses to overwrite an existing target.
The host returns the addition as a diff and removes the temporary directory on normal exit or rejection.
A rejected result carries an error code and no diff. Review the diff before any independent integration decision.

## Run the controlled comparisons

The opt-in `LA-04` test harness uses the C++ dispatcher and reviewer. It requires Python 3.11 or later for measurement.
The normal test suite uses local fixtures only. The live command sends synthetic prompts to the configured endpoint.
Review [the Mac Studio profile](mac-studio.json) before use. Select a fresh output directory for each run.

```sh
python3 -m tests.local_experiments data/local-agent/v1/mac-studio.json build/local-agent/results/new-run
python3 -m tests.local_summary build/local-agent/results/new-run
```

The harness probes thinking support and schema enforcement. It records a reasoning presence flag without retaining reasoning text.
It skips thinking comparisons without evidence of a switch.
The E3 probe requests a malformed table. The runner compares plain and constrained replies against the same [format](evidence-format.json).
Both E3 arms use the server default for thinking. Only the constrained arm sends `response_format`.
It skips E3 on explicit rejection and stops on inconclusive probes. E3 covers the evidence table only.
The reviewer checks labels and coverage independently. Keep Doxygen as text.

Run only E3 in a new directory with the following commands.

```sh
python3 -m tests.local_experiments --only-schema data/local-agent/v1/mac-studio.json build/local-agent/results/new-e3
python3 -m tests.local_summary build/local-agent/results/new-e3
```

See the [Mac Studio E3 follow-up](../../../docs/reports/la04-mac-studio/e3/README.md) for the controlled results.

The runner separates warm-ups and alternates both condition order and case order across repetitions.
Each trial records the corpus digest, usage, elapsed time, finish reason and independent rejection code.
The per-case latency sums all dispatcher attempts per task. Pair wall time includes process launch and review.

The example arm prepends one example with distinct inputs. The correction arm repeats the original task with one fixed diagnostic.
It never supplies a control answer. Transport failures and second failures return to the orchestrator.
The tests use deterministic sampling. Repeated prompts measure repeatability and latency, with no claim of generalisation.

## Measure cloud tokens with local assistance

The opt-in LA-05 harness consumes real cloud and local tokens.
It sends the synthetic tasks to the configured providers. It sends structurally valid comment drafts to Codex for semantic review.
It runs the Codex CLI in fresh temporary directories with read-only access and subagents disabled.
Normal test discovery uses offline accounting fixtures only.

Build both local executables first. Check the model identifier and endpoint in the profile.
Choose a new directory for each live measurement.

```sh
python3 -m tests.local_savings --live build/local-agent/results/new-la05
python3 -m tests.local_accounting build/local-agent/results/new-la05
```

Use `--profile PATH` with a copy of the Mac Studio profile to test a different model.
Keep task settings fixed. Record the actual quantisation, draft model and server configuration in that copy.
Save distinct runs for each model. The [4B report](../../../docs/reports/la05-mac-studio/README.md) gives the first results.

## Qualify the configured model

Run the opt-in LA-06 harness on Linux from the Vanguard root. Build the same local binaries used for LA-05.
Select the matching profile and benchmark. The defaults select Qwen3.5-9B with embedded MTP.

```sh
python3 -m tests.local_qualification --live build/local-agent/results/new-la06
```

The harness replays the benchmark and checks both positive controls, all regression cases and prohibited preview targets.
It runs three fresh trials per case and checks the checkout before and after the previews.
The offline stage uses `unshare` and `ip` to give ordinary Vanguard verification only a loopback interface.
It leaves the host network and the Mac unchanged. Inspect `offline.log`, `offline.json`, `replay.json` and `qualification.json`.
An absent or failed qualification leaves work with the orchestrator.

Eligibility covers the recorded model configuration, task, format and review procedure only.
Require all three first passes, positive measured cloud savings and a review budget of 60 s per acceptance.
Require successful live checks, isolated replay and offline verification.
A Doxygen sample needs an exact match to an independently approved comment. Obtain fresh semantic review for changed prose.
Model output never authorises changes to the primary checkout.

### Fallback

1. Check the repository's model assignments before dispatch. Keep stricter assignments in force.
2. Keep unknown tasks and changed configurations with the orchestrator until a new benchmark and qualification pass.
3. On any timeout, invalid reply, mismatch or isolation failure, discard the proposal. Retain the diagnostic and usage.
4. Return the original task to the orchestrator. Never forward source automatically to another service.
5. Run the same project checks before integration. Continue normal verification when the model server is offline.

## Qualify bounded coding tasks

Use separate build directories for the original dispatcher and the coding dispatcher.
The offline check uses the original dispatcher to confirm loss of access to the endpoint.
The live command consumes cloud tokens for fresh Codex sessions and sends synthetic prompts to the Mac.
Run the commands from the Vanguard root on Linux with Clang, Codex, Git, CMake, curl, unshare and ip available.

```sh
cmake -S scripts/local_agent -B build/local-agent -DCMAKE_CXX_COMPILER=/usr/bin/clang++
cmake --build build/local-agent
cmake -S scripts/local_agent -B build/local-coding -DLOCAL_CODING=ON -DCMAKE_CXX_COMPILER=/usr/bin/clang++
cmake --build build/local-coding --target local-dispatch
python3 -m unittest tests.test_local_coding
python3 -u -m tests.local_coding --live build/local-coding/results/new-run
```

The [coding contract](coding/contract.json) and [fixtures](coding/evaluation.json) use the same limits as the original tasks.
The runner compares three pairs per task, then requests three fresh local proposals per task.
It counts the cost of a fresh cloud fallback after a failed delivery. A fallback never repairs a failed first pass.
The reviewer checks restricted fragments in temporary directories with Clang in syntax-only mode.
It never links or runs a proposal. Each task needs independent evidence under the same qualification thresholds.
See the [coding report](../../../docs/reports/la06-coding-9b/README.md) for the scope and results.

### Mac Studio 27B

Use the [27B profile](mac-studio-27b.json) for all five tasks.
Build both dispatchers as above. Use a new output directory for each run.

```sh
profile=data/local-agent/v1/mac-studio-27b.json
python3 -m tests.local_savings --live --profile "$profile" build/formal27/la05
python3 -m tests.local_qualification --live --profile "$profile" --baseline build/formal27/la05 build/formal27/la06
python3 -m tests.local_coding --live --profile "$profile" build/formal27/coding
```

The coding runner measures both arms before it requests fresh replies.
Keep the same operator profile throughout the run.

## Automatic delegation

Codex follows the [workspace instructions](../../../AGENTS.md) to select a matching task during planning.
Use the [router](../../../scripts/local_agent/delegate.py) from the Vanguard root.
It accepts a case identifier or one complete evaluation object on standard input.
The object must match an existing case exactly. Extra fields disqualify the task.

```sh
python3 -m scripts.local_agent.delegate --status
python3 -m scripts.local_agent.delegate implementation
python3 -m scripts.local_agent.delegate - < task.json
VANGUARD_LOCAL_AGENT=off python3 -m scripts.local_agent.delegate tests
```

The router checks the task, profile, paired ledger, fresh trials, offline decision and tool digests.
Use `--status` to check the local approvals and enable switch offline. This command does not check server availability.

| Selected endpoint | Cases | Approval |
| --- | --- | --- |
| Herald, Qwen4-35B-A3B | `evidence-01`, `tests` | [Herald qualification](../../../docs/reports/la06-herald-q4/README.md) |
| Mac Studio, Qwen3.8-27B | `review-01` | [Doxygen requalification](../../../docs/reports/la06-mac-doxygen-27b/README.md) |
| Mac Studio, Qwen3.8-27B | `implementation`, `correction` | [Coding qualification](../../../docs/reports/la06-mac-studio-27b/README.md) |
| Mac Studio, Qwen3.8-27B | `VG-01`, `VO-01` | [Typed history fixtures](../v2/README.md) |

Only the selected endpoint receives the fixed public task. The router never transfers a rejected proposal to the other local model.
The Mac coding dispatcher stays in `build/local-coding`. Keep the measured host reviewer in `build/local-agent`.
The [Herald profile](../../../docs/reports/la06-herald-q4/profile.json) uses the server default for thinking.
The current sources include the two changes from its historical qualification patch.
The router checks the exact coding harness revision that added the Herald model identifier.

Build the shared evidence and comment dispatcher separately from the Herald coding dispatcher.

```sh
cmake -S scripts/local_agent -B build/dual/agent -DCMAKE_CXX_COMPILER=/usr/bin/clang++
cmake --build build/dual/agent --target local-dispatch local-review
cmake -S scripts/local_agent -B build/dual/coding -DLOCAL_CODING=ON -DCMAKE_CXX_COMPILER=/usr/bin/clang++
cmake --build build/dual/coding --target local-dispatch
python3 -m scripts.local_agent.delegate --status
```

Keep the original executables. A rebuild can change their digests.
Repeat qualification and update the evidence digest after a material change.
The endpoint reports the model identifier. Check the operator settings after a restart.

The host validates the proposal before a fresh read-only Codex session reviews it.
On failure, the router requests one fresh Codex answer using only the original public prompt.
The same validation and independent review apply to that answer.
The router returns JSON with provider, proposal, attempt diagnostics and usage.
For task requests, exit status zero indicates an approved proposal. Status two returns the task to the active orchestrator.
Keep the original task with Codex if evidence, tools or permissions are missing.
Set `VANGUARD_LOCAL_AGENT=off` to disable both providers in the router.

No build, hook or verification command calls an inference service.
The router never writes proposals to the checkout. Codex owns the final review and application.
This workflow uses an independent Codex turn for every proposal.
The earlier benchmark used cloud review for comments only. Measure the additional review cost separately.
