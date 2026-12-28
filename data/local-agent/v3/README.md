# Project regression tests

Version 3 covers one narrow test family per work package.
Run these commands from Vanguard. Check the [qualification report](../../../docs/reports/development-v3/README.md) for current coverage.

```sh
python3 -m scripts.local_agent.delegate --status
echo '{"version":3,"package":"VG-04","kind":"smtProof","revision":9,"previous":7,"passed":true}' | python3 -m scripts.local_agent.delegate -
echo '{"version":3,"package":"VO-03","left":1,"top":-3,"size":9,"offset":3}' | python3 -m scripts.local_agent.delegate -
echo '{"version":3,"package":"OR-03","first":21,"second":22,"allow_select":false,"allow_highlight":true}' | python3 -m scripts.local_agent.delegate -
```

Use exactly the fields in each example. Use only synthetic values.
Use integers for numbers and JSON booleans for flags. Omit all source, paths and free text.

| Package | Inputs | Test |
| --- | --- | --- |
| `VG-04` | `runtimeTest`, `smtProof`, `bmcProof` or `tlaModel`. Distinct revisions from 1 to 9999 and a result flag. | Join four bindings to one target. Check missing, stale, pass and fail labels with `with_evidence`. |
| `VO-03` | Coordinates from −1024 to 1024. Size from 2 to 128. Positive offset below size. | Check five picks, exclusive edges, empty boxes and overlap. Even offsets reverse the two visible boxes. |
| `OR-03` | Distinct identifiers from 1 to 4095 and separate selection and highlight grants. | Check actions, state retention and rejection of unknown identifier 4096. |

## Operation

Vanguard checks the evidence digest, model profile, harness and relevant project files before dispatch.
Keep sibling checkouts at `../victorios` and `../Orion` for their respective tests.
The native checks use `/usr/bin/clang++`, C++23 and GoogleTest.
The local model receives a fixed question and synthetic inputs. It returns expected values only.
Vanguard checks the exact field names, types and answers. Trusted templates supply all code.

The host exercises Vanguard directly or builds and runs a native test in a temporary directory.
A separate Codex session reviews the candidate against the rules without project access.
After a failed local attempt, the router permits one Codex attempt with the same checks.
It never switches to another local model. Set `VANGUARD_LOCAL_AGENT=off` to disable dispatch.

Accept only exit code zero with `accepted=true`. Inspect `proposal` and `trace` before integration.
The router never edits project files. Exit code 2 leaves the task with Codex.
Keep normal project review and verification gates in force.

## Reproduction

Use a fresh build folder. Live measurement consumes both local servers and cloud tokens.
Keep the checkout and index unchanged until measurement ends.
Provision the normal Vanguard tools and local dispatcher first.
Run the offline step with permission to create a private network namespace.

```sh
python3 -m tests.development_qualification --live measure build/new-run
unshare --user --map-current-user --keep-caps --net sh -ec 'ip link set lo up; exec "$@"' offline python3 -m tests.development_qualification offline build/new-run
python3 -m tests.development_qualification decide build/new-run
python3 -m tests.development_qualification audit build/new-run
python3 -m tests.development_qualification audit docs/reports/development-v3
```

The audit replays checks without inference. Compare its output with [approval.json](approval.json).
A new run does not overwrite the active approval. Review the complete evidence before publishing any new decision.
