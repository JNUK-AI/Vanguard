# Parameterised assurance history fixtures

These contracts exercise parts of two Phase 1 work packages.
They cover test data generation for the assurance history pilot.
They grant no permission to edit the project or implement other parts of those packages.

## Request

Run the following command from the Vanguard root.

```sh
echo '{"version":2,"package":"VG-01","total":8,"prevented":4}' | python3 -m scripts.local_agent.delegate -
```

The same request with `VO-01` selects parser tests.
Supply exactly these four fields. Use integers with `0 <= prevented <= total <= 9`.
The host enumerates 55 pairs for each package in a separate build of the existing version 1 dispatcher.
The [contract](contract.json) uses version 2 for the router request and version 1 for the internal transport.
Only fixed instructions and the two counts reach the model.

Each proposal contains three separate lines. Keep each line in a separate file when replaying history.
The first line contains a valid observation for `OBS-1`.
For `VG-01`, the other lines repeat the record and introduce a conflict by increasing the total.
For `VO-01`, they insert a trailing comma and truncate the object respectively.
The router returns an approved proposal and trace or hands control back to Codex.
The trace includes actual command streams and exit codes. The parser reports diagnostics and offsets.
The normal review and fallback rules in the [operator guide](../v1/README.md) apply.

## Measure and qualify

Build the original dispatcher for the offline probe. Keep the original qualification binaries intact.
Use a new ignored output directory. Keep the worktree stable throughout each stage.
The first two commands build the C++23 dispatcher and VictoriOS probe.
The two live commands consume cloud tokens and contact Mac Studio.
The last command replays evidence without inference.

```sh
cmake -S scripts/local_agent -B build/local-packages -DLOCAL_PACKAGES=ON -DCMAKE_CXX_COMPILER=/usr/bin/clang++
cmake --build build/local-packages --target local-dispatch json-probe -j3
python3 -m tests.local_packages --live measure build/local-packages/new
python3 -m tests.local_packages --live qualify build/local-packages/new
python3 -m tests.replay_packages build/local-packages/new
```

Both arms pay for a fresh independent Codex review after deterministic acceptance.
Require three first passes at each measured pair, positive cloud savings for both pairs and three fresh successes per package.
Limit each review to 60 s. Require unchanged checkout fingerprints, adverse controls and successful offline verification.
The auditor prints the digest and eligible package list. It never changes routing.
Keep the approved records under `docs/reports/phase1-fixtures-27b` with their matching `approval.json` in this directory.
Repeat measurement after changing the tools, prompts, operator profile or checks.
