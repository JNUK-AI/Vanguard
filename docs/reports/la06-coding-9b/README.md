# LA-06 coding qualification on Mac Studio

**Use Qwen3.5-9B only for the bounded Boolean unit test task in this extension.**
Keep implementation and compliance corrections with the orchestrator.
The [earlier qualification](../la06-mac-studio-9b/README.md) covers separate evidence and comment tasks.

| Task | Benchmark first passes | Fresh passes | Cloud baseline tokens | Cloud tokens with assistance |
| --- | ---: | ---: | ---: | ---: |
| C++23 range check | 0/3 | 0/3 | 37,910 | 37,912 |
| Compile-time unit tests | 3/3 | 3/3 | 38,129 | 0 |
| Vanguard corrections | 0/3 | 0/3 | 37,871 | 37,875 |

## Independent checks

- The range check must match a reference for all 65,536 pairs of byte values.
  Each local reply accepted every empty range. Offset 33 exceeds the 32-byte buffer even with length zero.
- The assertions passed on the reference and detected all eight mutants.
  Each mutant inverted the expected result for one combination of three Boolean inputs.
- The source fixture triggered the Vanguard lexical rules `MISRA-M23-006` and `MISRA-M23-010`.
  Each local reply added an unauthorised include directive for `demo` or `demo/demo.h`.
  The scope check rejected these replies before compilation.
  The accepted control cleared both rules and passed null and non-null pointer checks.

Clang checked constant expressions without linking or running proposals.
The runner compared the checkout before and after inference.
The first offline run caught missing component paths in the parent verification trace.
We corrected the trace and repeated offline verification with the original measurements.

## Interpretation

The [paired deliveries](deliveries.jsonl) used 113,910 cloud tokens without assistance and 75,787 with assistance.
Six local failures required fresh cloud fallbacks. The net reduction was 38,123 tokens (33.47%).
Local generation consumed 1,484 tokens in the benchmark and another 1,484 in the [fresh trials](replay.json).
Fresh Codex sessions include startup context. These figures do not predict savings in an ongoing session.

The [configuration](configuration.json) records the prompts and tool identities.
The endpoint identified Qwen3.5-9B. The operator supplied the embedded MTP and quantisation settings.
Each task used one synthetic example at temperature zero. Repetitions measure consistency on that example.
Keep all other programming tasks with the orchestrator. Retain normal repository assignments and review gates.
Use the [run instructions](../../../data/local-agent/v1/README.md) to qualify a changed prompt or model.
