# VG-01 · Assurance history reference

This directory freezes the Python reference for the Warspite pilot.
The reference uses Vanguard revision `8e8320bc3c4f3ffe98d23c908b99bacc302fdb4d` and Python 3.14.11 on Linux.
The [command](../../../vanguard/cli.py) and [report implementation](../../../vanguard/assurance_history.py) remain unchanged.

## Replay from a clean checkout

Run these commands at the Vanguard root. Replay requires only Python and the standard library.
It needs no local model, network, development build or VictoriOS checkout.

```sh
python3 -B -m unittest -v tests.test_assurance_baseline
python3 -B -m scripts.assurance_baseline | diff -u data/assurance-history/v1/expected.json -
```

The test compares every field. The second command also checks the serialisation of the complete capture.
The capture writes only to standard output and disposable directories.
Keep the reference fixed during replay. Review any intended behaviour change before updating the reference.

## Input and output contract

[Inputs](inputs.json) maps each case to a list of exact file contents.
Encode each string as UTF-8 without an extra line feed.
Name the files `0.json`, `1.json` and so on in a fresh history directory.
An empty list creates an empty directory. A null entry leaves the directory absent.

Each case invokes `python3 -B vanguard.py assurance-history . --history-dir PATH` from the repository root.
[Expected results](expected.json) stores four fields per case.

| Field | Meaning |
| --- | --- |
| `process` | Exact UTF-8 standard output, standard error and exit status. Preserve whitespace and final line feeds. |
| `report` | Structured result from `summarise_history` on a separate copy of the same inputs. The command prints only counts on success. |
| `directory_exists` | Whether the history directory exists after the command. |
| `created` | Names and exact contents of files the command added. Replay also checks the original input bytes. |

No path, timestamp or diagnostic normalisation applies. Other Python versions can change JSON decoder diagnostics.
Use the recorded interpreter version to investigate differences.

| Case | Exit | Observations | Expected behaviour |
| --- | ---: | ---: | --- |
| `valid` | 0 | 2 | All eleven measures available. Three prevented escapes out of five. |
| `single` | 0 | 1 | Two out of three rounds to 0.666667. |
| `empty` | 0 | 0 | Unavailable ratios have null values. |
| `missing` | 0 | 0 | Same output as empty. The directory remains absent. |
| `duplicate` | 0 | 1 | Two identical records count once. |
| `conflict` | 1 | 0 | The same identifier carries different content. |
| `malformed` | 1 | 0 | A missing closing brace produces a decoder diagnostic. |
| `missing_id` | 1 | 0 | Valid JSON lacks an observation identifier. |

## Implications for WS-01 and VG-02

The Python command reads the repository configuration, enumerates JSON files and can write canonical copies during replay.
It names each copy with the first 24 hexadecimal digits of the SHA-256 digest of the observation identifier.
These writes explain why the harness uses fresh directories.
Keep file creation separate from the planned read-only report capability.
Record any intentional divergence when comparing the Warspite implementation.
Compare the report data as well as the command streams. Equal counts alone cannot establish metric equivalence.

The [Phase 1 delegation contract](../../local-agent/v2/README.md) supplied the base, duplicate and conflicting records.
The Mac Studio ran Qwen3.8-27B with total 3 and prevented 2. Independent host checks and Codex review accepted the first proposal.
The remaining inputs exercise aggregation, missing data and error handling.
The Python implementation supplied all reference results.
