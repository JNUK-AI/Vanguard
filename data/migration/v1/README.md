# Phase 6 comparison and recovery

These are hosted application tasks. The [dependency inventory](../../../PLAN.md) separates runtime from collection and verification.
Use the [inputs](inputs.json), [expected results](expected.json) and [module hashes](sha256.txt) for this capture.
The first five commands consume records on standard input. Only the history pilot needs a directory grant.

| Package and owner | Command after build | Isolated result |
| --- | --- | --- |
| WS-06 Warspite | `node scripts/migration/run.mjs scores` | Three exact Markdown tables. The first contains one initial pass, two final passes and 19 repair tokens. Empty input produces an unavailable ratio. |
| VO-06 VictoriOS | `node scripts/migration/run.mjs ratios` | Seven, one and zero ratios. Input uses cycles per operation. Each result has no unit. Missing and zero samples omit the corresponding key. |
| OR-05 Orion | `node scripts/migration/run.mjs rims` | Both feature IDs and all point counts matched. The comparison uses the absolute tolerance of 1e-9 grid units set in the inventory. |
| CE-03 Centurion | `node scripts/migration/run.mjs totals` | 4798 passes and 11658 failures. Crashes account for 47 failures. No regression. |
| VG-08 Vanguard | `node scripts/migration/run.mjs decision` | Accepted current passing evidence only. Rejected stale, missing and failed observations. |
| VG-07 Vanguard | [History pilot](../../assurance-history/v1/README.md#vg-02-paired-report) | All eight cases matched on the native runtime and the prior ECMAScript path. Compared streams, exit status and decoded JSON. No files changed. |

Pass a single case to scores, ratios or decision. Pass the complete rims array or totals dictionary to its command.
Scores expect complete attempts. Group by task and target. Use ascending attempt order.
The rim host supplies grid lines, removes coincident cuts and preserves order. The input range is one million grid units per axis and diagonal.
Use finite numbers and signed 32-bit counts within the Warspite application limits.

## Rebuild and compare

Use sibling worktrees with the Phase 6 files. Run from Vanguard on Linux x86-64.
This capture used Node.js 22.23.4 and Clang 22.1.8. Build tools include Git, tar, CMake and a C++23 compiler.
The [bootstrap](../../../scripts/migration/build.sh) extracts compiler sources from Warspite `7de0b949540564188ad6406ad62866a3cda06def`.
The candidate contains the empty default correction. The shared pilot uses explicit match alternatives compatible with both compilers.
Compare both compilers' ECMAScript and WSBC outputs for all six applications. Stop on any byte difference.
Use the earlier compiler for the frozen WSBC corpus. The standalone host comes from VO-02.

```sh
set -e
sh scripts/history/build.sh
sh scripts/migration/build.sh
sha256sum -c data/migration/v1/sha256.txt
node ../Warspite/verification/wsbc/replay.mjs build/migration/trusted ../victorios/build/userspace/libs/wsbc/wsbc-run
/usr/bin/python3 scripts/migration/reference.py >build/migration/oracle.json
cmp build/migration/oracle.json data/migration/v1/expected.json
node scripts/migration/check.mjs
sh scripts/migration/clean.sh
```

The [independent reference](../../../scripts/migration/reference.py) uses the original Python functions and the archived dashboard totals.
It needs NumPy, Shapely and GEOS. The import isolates unused Rasterio dependencies. Raster calls have no implementation in this test.
Keep the reference and captured expectations independent of candidate outputs.

The [isolated replay](../../../scripts/migration/clean.sh) uses Bubblewrap namespaces and fresh temporary directories.
Each root contains Node, explicit dynamic libraries, selected scripts, fixtures and runtime files. It has no network, Python executable, compiler or source checkout.
The native history root includes the WSBC host and bytecode. The rollback root uses the earlier ECMAScript launcher.
The [history replay](../../../scripts/migration/history.mjs) checks the output and directory contents on each host.
The four reports and decision use compiled ECMAScript with Node adapters. The history bridge forwards synchronous grants to the parent.
It currently uses private WSBC codec headers. Rebuild the bridge with the library after a header change.

## Recovery and remaining work

1. If the comparison fails, retain the previous implementation. Inspect the input and compiler hashes before updating any baseline.
2. For the pilot, set `WARSPITE_HISTORY_BACKEND=js` with the same trusted grant to use the ECMAScript path.
3. Run `python3 vanguard.py assurance-history` with the original arguments for the original write behaviour.
4. Repeat the [decision comparison](../../../scripts/migration/check.mjs). It rejects a deliberately faulty rule that accepts missing evidence.
5. Recheck the saved answers with the previous compiler's decision module. Keep the existing Python verification gate authoritative.

Vanguard owns remaining command dispatch, observation writes, model parsing, local agent coordination and proof execution.
Warspite owns corpus generation, full scoring, differential checks and release decisions.
VictoriOS owns QEMU collection and the rest of the system report.
Orion owns raster preparation, terrain generation and simulation checks.
Centurion owns conformance collection, suite classification and dashboard generation.
Repeat this comparison for each subsequent command before retiring a Python caller.
