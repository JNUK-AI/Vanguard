# Phase 1 fixture qualification on Mac Studio

The two parameterised contracts passed for Qwen3.8-27B GSQ-RCO.
Only fixture generation qualifies. The results cover part of VG-01 and VO-01.
The tests used the current Vanguard history command and the VictoriOS JSON library.
They do not establish completion of Phase 1 or its Warspite dependencies.

| Package | Local first pass | Unseen inputs | Baseline cloud tokens | Assisted cloud tokens | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| VG-01 | 6/6 | 3/3 | 152,532 | 76,442 | 49.88% |
| VO-01 | 6/6 | 3/3 | 152,785 | 76,579 | 49.88% |

## Evidence

The [configuration](configuration.json) records the prompts, project revisions, executable hashes and operator profile.
The server identified the model. The operator reported IQ3_XXS quantisation and speculative decoding.
The service did not expose its revision or live memory pressure.
Only fixed instructions and two integer counts reached the model.

The [ledger](deliveries.jsonl) contains three pairs at each of two settings per package.
We used zero prevented out of zero and three out of seven.
Each arm used a separate read-only Codex review after host checks.
Both arms delivered all 12 first attempts without fallback.
The cloud baseline consumed 305,317 tokens in 121.4 s.
Assistance consumed 153,021 cloud tokens and 2,208 local tokens in 137.6 s.
The saving of 152,296 cloud tokens cost 16.2 s of additional delivery time.
Fresh sessions include cached input and setup context. Token counts do not measure monetary cost.

The [fresh trials](replay.json) used one out of one, zero out of nine and five out of six.
These trials consumed another 76,553 cloud review tokens and 1,105 local tokens.
The [host controls](controls.jsonl) cover all 110 combinations without model inference.
A deterministic generator can produce these narrowly specified fixtures directly.
The measured savings apply to the paired Codex workflow only.

## Reusable fixtures

- [VG-01](fixtures/VG-01-6-5/trace.json) records the six command outcomes and the prevention ratio.
  File 0 contains a valid record. File 1 repeats it. File 2 conflicts with file 0.
  Use files 0 and 1 together for deduplication, or 1 and 2 together for a conflict.
  A missing directory and an empty directory both returned success with zero observations.
  Truncating file 0 produced an unreadable observation and exit status one.
- [VO-01](fixtures/VO-01-6-5/trace.json) records the decoded value and diagnostics.
  File 0 contains the same valid observation. File 1 has a trailing comma. File 2 lacks a closing brace.
  The library rejected both mutations. Vanguard reported a read error for each.
  The two tools use different diagnostic wording and positions.
- Each [fixture directory](fixtures/) contains three raw documents with text extensions.
  Copy the selected documents into a fresh temporary directory with distinct JSON filenames before calling Vanguard.
  Never combine the negative cases with production history.

The [decisions](qualification.json) include per-condition metrics and [offline verification](offline.json).
Use the [contract guide](../../../data/local-agent/v2/README.md) to replay the evidence or repeat qualification.

## Routing smoke tests

The installed router sent four prevented out of eight to [VG-01](VG-01.json) and [VO-01](VO-01.json).
Both proposals passed host checks and fresh independent review without fallback.
These two checks used 368 local tokens and 25,511 cloud tokens outside the paired benchmark.
