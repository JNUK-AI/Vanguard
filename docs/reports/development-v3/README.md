# Development contract qualification

The experiment covers synthetic tests against three project implementations.
The [operator guide](../../../data/local-agent/v3/README.md) lists the permitted inputs.
No model receives project source or writes to a repository.

## Results

Herald served `Qwen4-35B-A3B-UD-Q4_K_M` with named JSON properties.
The Mac Studio served `Qwen3.8-27B GSQ-RCO` with plain JSON and thinking off.
The [configuration](configuration.json) records the reported identifiers and operator settings.
Neither endpoint supplied a server revision.

| Server | Package | First pass | Held out | Baseline tokens | Assisted cloud tokens | Saving | Mean local time (ms) | Eligible |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| herald | `VG-04` | 6/6 | 3/3 | 152,845 | 76,667 | 49.84% | 1,209 | True |
| herald | `VO-03` | 0/6 | 0/3 | 153,455 | 153,034 | 0.27% | 1,238 | False |
| herald | `OR-03` | 6/6 | 3/3 | 152,614 | 76,540 | 49.85% | 1,330 | True |
| mac | `VG-04` | 6/6 | 3/3 | 152,845 | 76,677 | 49.83% | 3,731 | True |
| mac | `VO-03` | 0/6 | 0/3 | 153,455 | 153,433 | 0.01% | 4,608 | False |
| mac | `OR-03` | 6/6 | 3/3 | 152,614 | 76,571 | 49.83% | 4,023 | True |

## Method

Each server ran two paired inputs three times and three separate held-out inputs per package.
Each pair used one shared Codex baseline. Count that baseline once when comparing services.
The runner rotated submission order and ran independent arms concurrently.
These small samples measure the specific templates and settings only.

The [ledger](deliveries.jsonl) includes generation, review and fallback.
Each cloud total includes cached input and output. It counts tokens, not monetary cost.
The table excludes the separate held-out trials and offline checks.
Mean local time measures held-out inference without review.

The host compared exact answers against independent rules.
It exercised `with_evidence` and compiled and ran the native GoogleTest templates against VictoriOS and Orion.
A fresh read-only Codex session reviewed each valid candidate against the task rules.
The runner rejected incorrect answers before cloud review.

Each input needed three first-pass successes and positive cloud savings.
Each package also needed all three held-out successes and reviews within 60 seconds.
The [replay](replay.json) records the controls and checkout fingerprints.
The [offline check](offline.json) required a complete verification run with only loopback and both services unreachable.
The [decision](qualification.json) lists the findings for each input.

## Routing

Herald had lower held-out latency for both eligible packages.
The Mac Studio also qualified for both. Existing Mac routes remain active.
A failed local attempt allows one Codex fallback with independent checks.
The router keeps the picking task with Codex.

For example, the first picking case places a point at the exclusive right edge.
The expected result was zero. Herald returned 1 and the Mac Studio returned 10.
Neither model passed the boundary checks consistently.

## Live dispatch check

The [example requests and receipts](examples.json) use new inputs after approval.
Herald supplied both accepted proposals on the first attempt.
The router returned `unqualified` for `VO-03` without a model call.

## Interpretation

The comparison measures cloud tokens against a separate Codex generation and review for every input.
Session overhead accounts for much of the saving. These figures do not predict savings for a whole project.
The host already computes the reference answers. Direct template generation needs no model calls for these specific tests.
These results measure the delegation workflow. They give no authority to implement arbitrary work from these packages.
