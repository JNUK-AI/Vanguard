# Vanguard

**Vanguard** is a config-driven formal verification and quality-gate suite for `SysML` v2 projects. It uses only Python 3.11+ standard library modules (`ast`, `hashlib`, `json`, `re`, `subprocess`, `tomllib`, `xml.etree`).

Vanguard drives `toolchain.lock` pinning, `SysML` v2 validation, `@NormativeRef` and `@VerificationTrace` traceability, and ABI refinement checks. It also runs `Z3` `SMT`, `TLA+`/`TLC`, and `ESBMC` bounded model checking with vacuity probes. Quality gates cover WebKit formatting, Doxygen AST coverage, `ASD-STE100` style checks, `gcov` coverage, and `ASan`/`UBSan`/`libFuzzer` runs.

## Consumption via Git Submodule

Add Vanguard to a project repository:

```bash
git submodule add ../Vanguard tools/vanguard
```

Create a `vanguard.toml` manifest at the repository root and register CTest gates in `CMakeLists.txt`:

```cmake
include("${CMAKE_SOURCE_DIR}/tools/vanguard/cmake/VanguardGates.cmake")
vanguard_register_gates(
    VANGUARD_DIR "${CMAKE_SOURCE_DIR}/tools/vanguard"
    CONFIG "${CMAKE_SOURCE_DIR}/vanguard.toml"
)
```

## CLI Subcommands

Invoke directly via `python3 tools/vanguard/vanguard.py <subcommand> <source_root> [build_dir]`:

- `gtest-trace`: Check allocations and verification objectives against active suites in compiled GoogleTest executables.
- `sysml-verify`: Validate toolchain pins, `SysML` v2 models, ABI refinement, strict file/symbol zero-orphan traceability, hooks, `SMT`, `TLA+`, and `BMC` proofs.
- `format`: Verify WebKit formatting with `clang-format --dry-run --Werror`.
- `doxygen`: Run `doxygen` and verify 100% Clang JSON-AST comment coverage.
- `ste100`: Check `ASD-STE100` rules across Markdown, C++ `///` comments, and optional Doxygen XML.
- `coverage`: Compile host tests with `g++ --coverage` and check `gcov` thresholds.
- `sanitizers`: Build and run `libFuzzer` and `ASan`/`UBSan` host test suites.
- `dag`: Check module include Directed Acyclic Graph (DAG) rules and reusable-library isolation.
- `install-hooks`: Install the Git `pre-commit` hook template.

## Self-Hosting Verification

Vanguard verifies its own models, traceability bijection, Python AST symbols, `Z3` `SMT` proofs, `TLA+` pipeline, and docs:

```bash
python3 scripts/provision_tools.py --write-lock
python3 -m unittest discover -s tests -v
python3 vanguard.py ste100 .
python3 vanguard.py sysml-verify . build
```

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md): Pipeline stages, module map, traceability layers, and proof summary.
- [AGENTS.md](AGENTS.md): Contributor and agent workflow, requirement ownership map, and mandatory checks.
- [rules/VERIFICATION_RULES.md](rules/VERIFICATION_RULES.md): Baseline verification rules for consuming projects.
- [verification/TCB.md](verification/TCB.md): Trusted Computing Base (`TCB`) boundary and soundness limits.

## Naming

Vanguard honors `HMS` Vanguard, the last Royal Navy battleship (1946), and reflects verification leading at the front of every project.

## GoogleTest profile

Use `vanguard_register_gtest` for models with `requirement <R01>`, `assert satisfy`, and `objective { verify ...; }`.
This profile checks links and declarations. Run the tests separately with `CTest`.
Use `sysml-verify` for formal proofs.

```toml
[gtest]
model = "model/Game.sysml"
single_host = false
contracts = ["attribute speed : ScalarValues::Real;"]
```

```cmake
find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
include("${VANGUARD_DIR}/cmake/VanguardGates.cmake")
vanguard_register_gtest(TARGETS game_tests SOURCE_LIST "${manifest}")
```

Pass one absolute path per line in the source list for `check-format`.
Use `TRACE_ALL` to run the trace check during each build.
Use `DEMO` with a separate test target to check suite isolation.
The default `single_host = true` requires one allocation per requirement.
Set it to `false` to permit both `editor` and `player`.

```sh
python3 vanguard.py gtest-trace . build/game_tests
```

Add `FORMAL` to `vanguard_register_gtest` to register `sysml_verify` and the `verify_all` target.
Set `include_vanguard_normative = true` in `[sysml]` to include the shared metadata definitions.
Use `runtime` for traces with a test file and no formal proof.
Use `verified` for the documented proof scope.

### Per-requirement proofs

Set `per_requirement = true` under `[proofs]` for one symbolic obligation per requirement.
Name each module after the requirement ID, for example `R01.py`.
Match the module docstring to `proofScope` in the verification trace.
Keep the runtime test reference and the corresponding objective together for the GoogleTest profile.
Use the [driver](verification/check_obligation.py) with the pinned `Z3` interpreter.

Define four Boolean expressions in each module.
Use `domain` for assumptions and `claim` for the property.
Supply a reachable `witness` and a `mutant` with a faulty rule.
The driver rejects counterexamples to the claim, infeasible witnesses and undetected mutants.
The report includes concrete models for both satisfiable queries.
Replay the three queries from each `smt2` record with `z3 -smt2 -in`.
