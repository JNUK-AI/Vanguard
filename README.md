# Vanguard

**Vanguard** is a config-driven formal verification and quality-gate suite for `SysML` v2 projects. It drives `toolchain.lock` pinning, `SysML` v2 validation, `@NormativeRef` and `@VerificationTrace` traceability, ABI refinement checks, `Z3` `SMT`, `TLA+`/`TLC`, `ESBMC` bounded model checking with vacuity probes, WebKit formatting, Doxygen AST coverage, `ASD-STE100` style checks, `gcov` coverage, and `ASan`/`UBSan`/`libFuzzer` smoke runs.

Vanguard uses only Python 3.11+ standard library modules (`tomllib`, `subprocess`, `json`, `re`, `xml.etree`).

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

- `sysml-verify`: Validate toolchain pins, `SysML` v2 models, ABI refinement, traceability, orphan code, hooks, `SMT`, `TLA+`, and `BMC` proofs.
- `format`: Verify WebKit formatting with `clang-format --dry-run --Werror`.
- `doxygen`: Run `doxygen` and verify 100% Clang JSON-AST comment coverage.
- `ste100`: Check `ASD-STE100` rules across Markdown, C++ `///` comments, and optional Doxygen XML.
- `coverage`: Compile host tests with `g++ --coverage` and check `gcov` thresholds.
- `sanitizers`: Build and run `libFuzzer` and `ASan`/`UBSan` host test suites.
- `dag`: Check module include DAG rules and reusable-library isolation.
- `install-hooks`: Install the Git `pre-commit` hook template.

## Naming

Vanguard honors `HMS` Vanguard, the last Royal Navy battleship (1946), and reflects verification leading at the front of every project.
