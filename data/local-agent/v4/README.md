# Compiler tasks

Version 4 accepts synthetic public values. Keep project text, identifiers, paths and diagnostic messages on the host.
Use the following examples with `python3 -m scripts.local_agent.delegate -` on standard input.

```json
{"version":4,"package":"CC-SELECT","fault":"named_zero","rotation":1}
{"version":4,"package":"CC-TRIAGE","phase":"compile","code":1}
{"version":4,"package":"CC-REDUCE","object":"constant","rotation":0}
{"version":4,"package":"CC-IMPLEMENT","edge":"inclusive","capacity":32}
{"version":4,"package":"CC-DOC","operation":"read","width":1}
```

Send one object per call. Use exact fields and integer numbers.

| Package | Allowed values | Proposal |
| --- | --- | --- |
| `CC-SELECT` | `named_zero`, `unsigned_zero`, `exact_int`, `arithmetic_zero`. Rotate by 0 to 5. | A null pointer overload test and a positive control. |
| `CC-TRIAGE` | `compile`, `link` or `run`. Use exit code 1 or 124. Runs also accept 134 and 139. | A fixture category and a timeout retry flag. |
| `CC-REDUCE` | `constant`, `temporary` or `mutable`. Rotate by 0 to 5. | A minimal compound assignment example and a positive control. |
| `CC-IMPLEMENT` | `inclusive` or `exclusive`. Capacity from 1 to 4096 bytes. | A bounded unsigned interval predicate and boundary assertions. |
| `CC-DOC` | `read`, `write` or `exchange`. Width of 1, 2, 4 or 8 bytes. | A documented word helper with the correct parameter direction and const qualifier. |

The host supplies all source templates. Clang and GCC check the resulting C++23 examples.
Triage labels describe the fixture convention. An exit code alone cannot establish a root cause.
An independent Codex session reviews every valid answer without provider details.
The router permits one local attempt and one Codex fallback. It never writes source files.
Accept only exit code zero and `accepted=true`. Inspect the proposal before integration.
Use `python3 -m scripts.local_agent.delegate --status` to inspect approvals.
Set `VANGUARD_LOCAL_AGENT=off` to disable dispatch.

## Qualification

Use the usual Vanguard tool environment and the local dispatcher.
Keep the checkout and index stable during measurement. The live stage consumes cloud tokens.
Use a fresh directory under `build`.
Add `--fedora` to the offline command for the separate Fedora tool lock.

```sh
python3 -m tests.compiler_qualification --live measure build/compiler-run
unshare --user --map-current-user --keep-caps --net sh -ec 'ip link set lo up; exec "$@"' offline python3 -m tests.compiler_qualification offline build/compiler-run
python3 -m tests.compiler_qualification decide build/compiler-run
python3 -m tests.compiler_qualification audit build/compiler-run
```

Review the evidence before publication. The decision command never changes approvals.
Use only the measured model profiles. Keep unsupported inputs with the orchestrator.

See the [qualification report](../../../docs/reports/compiler-v4/README.md) for measured results and subsequent fallback cases.
Replay the published evidence with `python3 -m tests.compiler_qualification audit docs/reports/compiler-v4` on the measured toolchain.

The Fedora run used `CXX=/usr/bin/clang++` and `VANGUARD_TOOLS_DIR=$PWD/.cache/verify-tools`.
For the workbench comparison, set `CENTURION_ROOT` to a separate export of Centurion revision `66aebea154c4097ce1beb3a036dd04bde339dc53`.
Populate its `tools/vanguard` directory from Vanguard revision `2291316e74c9e5bcceded4c56560135eca3da4d1`.
This matches the versioned graph fixture and leaves the development checkout unchanged.
