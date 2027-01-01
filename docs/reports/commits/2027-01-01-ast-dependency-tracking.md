# Compiler dependencies for cached AST checks

## Executive summary

Vanguard now asks Clang for active dependencies before reusing analysis results.
The code standards and Doxygen checks track angle brackets, macro expansion, forced includes and system headers.
Failed dependency scans trigger fresh analysis.

## Architecture and analysis

The previous scanner followed quoted includes only. The new scan uses the driver flags for the translation unit.
Each run shares file digests across translation units. Schema version two rejects earlier records.
The cache assumes trusted storage and stable inputs during each invocation.

```mermaid
flowchart LR
    A[Clang dependency scan] --> B{Complete inputs?}
    B -->|Yes| C[Hash flags and dependency contents]
    B -->|No| D[Run fresh analysis]
    C --> E{Key matches?}
    E -->|Yes| F[Reuse result]
    E -->|No| D
```

## Quantitative results

Centurion checked 227 C++ files and 1859 documented declarations.
Code standards took 50.645 seconds on the first run and 7.180 seconds on the second run.
The equation gives the observed time saving for this check.

$$
T_{saved}=50.645-7.180=43.465\,\mathrm{s}
$$

![Change profile by subsystem](figures/2027-01-01-ast-dependency-tracking-diff-profile.svg)

## Verification evidence

Two regression tests reproduced unchanged keys after dependency changes on revision `421a054`.
All ten tests in `tests/test_ast_cache.py` pass after the correction.
The tests cover search order, changed and missing headers, stale records and a failed scan.
See `verification/escapes/ESC-2027-001.json` for the prevention record.
