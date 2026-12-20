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
