# Vanguard work packages

Use the top-level delivery plan for dependencies and acceptance criteria.
These records describe the working tree based on `1cd4af6278d2a858c381fcbcb10ac9fa7e84941f`.

| Package | Contract and acceptance |
| --- | --- |
| VG-01 | [Assurance baseline](data/assurance-history/v1/README.md). Freeze eight command outcomes and report documents. |
| VG-02 | [Warspite report](scripts/history/report.ws), `REQ-VG-031`. Eight paired cases matched the previous implementation using WS-02. |
| VG-03 | [Portable graph](data/workbench/v1/README.md), `REQ-VG-032`. The independent Centurion oracle matches 772 declarations and 3680 typed links. |
| VG-04 | [Result classification](vanguard/workbench_evidence.py), `REQ-VG-033`. All eight combinations passed. Missing evidence stays unconfirmed. |
| VG-05 | [Offline explorer](vanguard/workbench_assets/graph.js), `REQ-VG-034`. Run [the browser check](tests/accept_explorer.py) against the CE-01 revision. |

Use this command for integrated verification after building all five projects.

```sh
REQUIRE_HISTORY_PILOT=1 python3 vanguard.py sysml-verify . build
```

## VG-06 — Python dependency inventory

The first batch covers the following five owners. Compare saved inputs before replacing any caller.
The baseline uses Python 3.11 or newer. The migration build uses a trusted Warspite compiler, CMake, Ninja and Clang.
Stage the compiled modules separately from build and verification tools.

| Owner and baseline workflow | Direct Python dependency | Transitive dependency and external tools | Runtime and comparison |
| --- | --- | --- | --- |
| Vanguard assurance report | `vanguard.assurance_history` | Configuration, schema checks, standard library, command dispatch | Compare the eight cases with `python3 -m unittest tests.test_warspite_history`. The host uses Node.js and the VictoriOS JSON parser. |
| Warspite benchmark scores | `benchmarks.scorer.aggregate_metrics` | Corpus loader and tasks AB, CD and EF. The aggregate uses saved observations. Generation separately needs the target toolchain. | Compare first and final outcomes, repairs, gate totals and unavailable ratios. |
| VictoriOS core benchmark ratios | `tools.bench_core_os_report.compute_derived_ratios` | Standard library. Collection uses QEMU and Clang. Only collection needs those tools. | Compare seven dimensionless ratios. Missing or zero cycles omit a ratio. |
| Orion offline rim subdivision | `tools.orion_geography.edge_points` | NumPy, Shapely, GEOS. The enclosing module also imports Rasterio and GDAL. | Compare ordered feature identifiers, counts and coordinates. Use absolute tolerance 1e-9 grid units before display rounding. |
| Centurion conformance totals | `tools.conformance_report.build_report` | `conformance_specs.TestResult`, standard library and Git. Collection uses the compiler and downloaded suites. | Compare pass, failure, crash and regression counts from archived results, excluding skipped tests. |

The migrated batch uses a local bytecode runner and Node.js for transport.
The comparison command for the four numeric workflows is `node scripts/migration/check.mjs` from this repository.
The separate reference capture uses `/usr/bin/python3 scripts/migration/reference.py`.
Verification still requires Python for Vanguard, Z3 bindings, proof orchestration and test discovery.
CI, model validation, compiler conformance collection, terrain ingestion and QEMU collection remain with their respective owners.

## VG-07 to VG-09 — Migration

* VG-07 uses [the native bridge](scripts/history/bridge.cpp) under REQ-VG-036.
  The read-only grants stay with the parent. Native and fallback reports matched all eight inputs.
* VG-08 qualifies [the decision](scripts/migration/decision.ws) under REQ-VG-037.
  The check rejected missing, failed and stale evidence. The previous compiler recovered the expected outcome after a deliberately faulty decision.
* VG-09 records [the migration batch and owners](data/migration/v1/README.md).
  The [project map](scripts/migration/projects.py) captures all eleven target relationships under REQ-VG-038.
  Checks without a bound run remain gaps.
* VG-10 depends on WS-08. Defer it because the Firefox scene commands met the WS-07 target.
