# Compiler contract qualification

The experiment compared two local services against a shared cloud control. It used the [version 4 contracts](../../../data/local-agent/v4/README.md).

Herald served `Qwen4-35B-A3B-UD-Q4_K_M` with strict named properties.
The Mac Studio served `Qwen3.8-27B GSQ-RCO` with plain JSON and thinking off.
The services reported model identifiers. Neither supplied a server revision.

## Measured results

| Server | Package | First pass | Held out | Cloud control | Assisted cloud | Saving | Mean local time (ms) | Eligible |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| herald | `CC-SELECT` | 0/6 | 0/3 | 152,127 | 152,126 | 0.00% | 592 | False |
| herald | `CC-TRIAGE` | 6/6 | 2/3 | 152,016 | 76,157 | 49.90% | 644 | False |
| herald | `CC-REDUCE` | 6/6 | 3/3 | 151,943 | 76,111 | 49.91% | 585 | True |
| herald | `CC-IMPLEMENT` | 3/6 | 2/3 | 151,999 | 114,098 | 24.94% | 586 | False |
| herald | `CC-DOC` | 6/6 | 3/3 | 152,037 | 76,172 | 49.90% | 876 | True |
| mac | `CC-SELECT` | 0/6 | 0/3 | 152,127 | 151,738 | 0.26% | 2508 | False |
| mac | `CC-TRIAGE` | 6/6 | 3/3 | 152,016 | 76,165 | 49.90% | 2280 | True |
| mac | `CC-REDUCE` | 6/6 | 3/3 | 151,943 | 76,153 | 49.88% | 2686 | True |
| mac | `CC-IMPLEMENT` | 0/6 | 0/3 | 151,999 | 151,615 | 0.25% | 2063 | False |
| mac | `CC-DOC` | 0/6 | 0/3 | 152,037 | 152,037 | 0.00% | 3807 | False |

## Routing

- `CC-SELECT` uses the orchestrator.
- `CC-TRIAGE` uses mac.
- `CC-REDUCE` uses herald.
- `CC-IMPLEMENT` uses the orchestrator.
- `CC-DOC` uses herald.

## Interpretation

Each package used two inputs three times and three separate held-out inputs per service.
The paired arms shared one cloud control. Count that control once across services.
Cloud totals include cached inputs, generation, independent review and fallback. They exclude local tokens and held-out trials.
Each reviewer saw a task and an anonymous answer. Host validation rejected incorrect answers before review.
Every accepted answer required a separate Codex verdict. A rejected paired delivery received one Codex fallback.
The host checked generated source with Clang and GCC. It never executed model text.
These results cover synthetic templates only. The reduction task selects two necessary fragments from six choices.
The implementation task selects operations for an unsigned interval predicate. The documentation task selects word width, direction and const qualification.
Session overhead contributes to the measured savings. Direct host templates can avoid model calls for these fixed cases.
The experiment measures cloud tokens per accepted delivery. It makes no project-wide cost prediction.

## Evidence

The [configuration](configuration.json) pins prompts, profiles and checks.
The [ledger](deliveries.jsonl) records all paired attempts and review usage.
The [replay](replay.json) includes controls, checkout fingerprints and held-out answers.
The [offline proof](offline.json) records disconnected verification with the Fedora lock.
The [decisions](qualification.json) record all gates. Each paired input needs three first-pass successes and positive savings.
Every eligible family also needs three held-out successes and a review time within 60 s.
The router prefers the eligible provider with the lowest mean held-out inference time.

## Additional checks and limits

The three selected routes used 228,448 cloud tokens against 455,996 for their paired controls.
This gives a 49.90% reduction on these inputs. The experiment used 90 paired deliveries and 30 held-out attempts.
Independent sessions reviewed 90 paired answers and 16 held-out answers. Host checks rejected the other 14 held-out answers.
Herald classified a held-out timeout as a wrong result. Both services failed all nine selection cases.

A later [dispatch check](smoke.json) used five new inputs. The Mac Studio failed run triage for exit code 1.
Herald failed reduction for a mutable object with rotation 5. Codex supplied reviewed replacements in both cases.
Herald passed documentation for a four-byte exchange. The router declined both unqualified packages before dispatch.
These checks demonstrate fallback. They also show that the measured success rate does not generalise to every allowed input.
Keep the host checks and independent review in place.

An earlier run stopped after a capacity refusal. Its 57 recorded deliveries used 1,165,707 cloud tokens.
The figures above exclude this partial run, preliminary checks and the later dispatch check.
