# Portable workbench graph

## VG-03

Version 1 stores one source revision and two sorted arrays.
Each node has a unique identifier. A file uses its project path. A requirement uses its model identifier.
Lines start at one. A requirement points to its definition. An edge points to the trace declaration.
A parent points to its child. Other edges point from the requirement to a file.
The role is one of `component`, `runtimeTest`, `smtProof`, `bmcProof` or `tlaModel`.
Shared paths keep all their incoming edges. Split comma-separated paths before deduplication.
The `unresolved` list names endpoints without nodes. The three synthetic files test cycles, isolation and dangling references separately.

The Centurion reference is `66aebea154c4097ce1beb3a036dd04bde339dc53`.
An independent reading of requirement definitions and trace attributes from Git produced [reference.json](reference.json).
The expected set contains 772 requirements, 473 files and 3680 links.
There are 665 child links, 1417 component links, 768 tests and 830 proof links.
Compare the [export](centurion.json) with this oracle. Do not regenerate the oracle from the exporter.

Run from the Vanguard root with Centurion checked out at the specified revision.
The caller supplies the revision label. Check the model files before applying it.

```sh
rev=66aebea154c4097ce1beb3a036dd04bde339dc53
git -C ../Centurion diff --exit-code "$rev" -- models/sysml
python3 -m vanguard.workbench_export ../Centurion --revision "$rev" >build/centurion.json
cmp build/centurion.json data/workbench/v1/centurion.json
python3 -m unittest tests.test_workbench_export tests.test_workbench_evidence
```

## VG-04

Pass one observation per binding to `with_evidence`. Each requires `source`, `kind`, `target`, `revision` and a boolean `passed`.
Unknown bindings and duplicate observations fail the join. A declared path alone remains unconfirmed.
The [examples](evidence.json) use existence, revision equality, outcome and expected label, in that order.
The local Qwen3.8-27B model proposed four examples through `evidence-01`.
The unit test checks all eight combinations independently. Its simulated results make no claim about Centurion execution.

## VG-05 and CE-02

Run `python3 vanguard.py workbench ../Centurion --read-only` at the Vanguard root.
Open **Diagrams**, then **Explorer**. Search for `REQ-CPP23-15-01-L01`.
Use the declared links to open the header and test. Select the leaf from either file to return.
Choose the parent or follow the parent link back to the leaf. Use **Back** to restore the camera.
Drag the canvas to pan. Zoom with the wheel or toolbar. The link list also works with a keyboard.
The list remains available for offscreen neighbours. Inferred downstream impact excludes direct targets.

The read-only `/api/explorer` endpoint uses the current workbench fingerprint as its revision.
A build directory can supply `workbench-evidence.json`, an array of last-run observations described above.
Use the fingerprint returned by the workbench for observations. The fixture's Git revision identifies its source material.
A declaration without an observation displays **Unconfirmed**.

The browser loads local assets only. Rebuild Orion with `sh projects/workbench/build.sh` from its repository root.
Copy `build/workbench/scene.wasm` and `build/workbench/rules.mjs` to `vanguard/workbench_assets/`.
Run `node tests/explorer.mjs` to check every identifier. Run `python3 -m tests.accept_explorer` for the live Firefox check.
The test uses a temporary profile. It checks the pinned paths and injects the test driver only into a temporary asset copy.

The current renderer accepts 4096 identifiers and 16384 edges. It rejects larger scenes explicitly.
The complete snapshot and the other diagram modes remain available.

## Project relationships

Select **Diagrams → Projects**. This offline capture is independent of the open workspace.
Choose **Vanguard verifies Warspite** to inspect each recorded matrix check.
Select a check to see its result, run ID, source digest and Vanguard revision.
Project nodes identify their SysML package and the hash of the model file.
The diagram records the target dependencies. A link without matching evidence shows a gap.

From a complete JNUK-AI checkout, run the following commands at the Vanguard root after Warspite verification.
The exporter reads the first Mermaid diagram in the root architecture file.
It uses the five package declarations and validates the Warspite run manifest against the source tree.
A changed checkout needs a new run. The server never reads sibling repositories to serve this view.

```sh
python3 -m scripts.migration.projects >build/projects.json
cp build/projects.json vanguard/workbench_assets/projects.json
python3 -m unittest tests.test_projects
python3 -m tests.accept_explorer
```

The checked capture uses Warspite run `66c35f3209a74e3c85444e2dda88a04d` and Vanguard `4aaa70e59005e1c3584669ef3e1dd5796cb43840`.
The source digest is `40914424d9dcd2a498bc85fb8137cb8d2c81b3b155679ddad374f7169572a13a`.
All 22 matrix gates passed. This run covers the Warspite candidate with the empty default correction.
The Firefox test found all 22 checks, inspected a check and verified the gap on the reverse relationship.
The remaining ten links describe target dependencies without a bound run in this capture.

## Pane sizes

Drag the divider beside the results list or the inspector to change its width.
Drag below the diagram or the source text to change its height.
Focus a divider and press an arrow key to move it by ten pixels. Hold Shift for larger steps.
Double-click the divider or press Enter to restore the default size.
The browser remembers sizes for this workbench address when local storage is available.
Narrow windows stack the panes and hide the width controls. Widen the window to restore them.
