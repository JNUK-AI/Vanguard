# Vanguard Trusted Computing Base

This document defines the Trusted Computing Base (`TCB`) boundary for Vanguard Level 1 self-hosting verification.

## External Trusted Components

Vanguard trusts these external components during verification runs:

- The Python 3.11+ interpreter and standard library modules (`ast`, `ctypes`, `decimal`, `hashlib`, `importlib`, `json`, `re`, `resource`, `runpy`, `subprocess`, `tokenize`, `tomllib`, `xml.etree`).
- The host `OS` kernel, filesystem semantics, and process exit codes.
- The trusted runner passes a fresh session identifier and the original CTest receipt directly between processes.
  Digests detect changes. They cannot authenticate an untrusted producer.
- `Git` for commit diff classification and test-evidence source provenance digests.
- `syster` (`0.5.1-alpha`) for `SysML` v2 parsing and syntax validation.
- `Z3` (`4.13.4`) for `SMT` soundness and non-vacuity proofs.
- OpenJDK and `TLC` (`2.19`, bundled in `TLA+` tools `v1.7.4`) for `TLA+` state-space model checking.
- `Clang` (`libclang`, `clang++`, `clang-format`), `GCC` (`g++`, `gcov`), `Doxygen`, and `CMake`/`CTest` during C++23 quality and matrix runs.
- Optional `ESBMC`, `syside`, and Node.js (`sysml-v2-lsp`) binaries when enabled in `vanguard.toml`.

## Internal Trusted Files

These repository files form the thin I/O and bootstrap boundary:

- TCB_FILE: `vanguard/__init__.py` — Package version marker with no runtime logic.
- TCB_FILE: `vanguard/hooks.py` — Dynamic project hook loader, Git hook policy runner, and hook installer.
- TCB_FILE: `scripts/provision_tools.py` — Tool provisioning script that writes `verification/toolchain.lock`.

## Audited Gate Modules

Nine traced modules carry `audited_tcb` status in `models/sysml/vanguard_verification.sysml` rather than formal `SMT` or `TLA+` proofs:

- Style scanners (`REQ-VG-008`): `vanguard/ste100_check.py`, `vanguard/ste100_prose.py`, and `vanguard/ste100_uk_si.py`.
- C++ gate wrappers (`REQ-VG-009`): `vanguard/format_check.py`, `vanguard/doxygen_check.py`, `vanguard/coverage_check.py`, `vanguard/sanitisers_check.py`, `vanguard/build_cache.py`, and `vanguard/ast_cache.py`.

Vanguard audits these prose heuristics and subprocess wrappers through unit, integration, fuzz, and mutation test suites.

## Known Soundness Limits

Level 1 self-hosting verifies model invariants, gate orchestration logic, and parser edge cases. It does not produce a machine-checked proof of the Python runtime implementation.

The [obligation driver](check_obligation.py) runs trusted project modules in the pinned solver interpreter.
The driver checks symbolic properties under their stated assumptions. It records three queries in `SMT-LIB` format for each obligation.
Review the correspondence between those properties and the implementation separately.

## Change-Review Trigger

Any change to an owning module under `vanguard/`, `scripts/`, or `verification/` requires obligation review.
Re-run `sysml-verify`, `audit_proof_hygiene`, and refresh [CORRESPONDENCE_AUDIT.md](CORRESPONDENCE_AUDIT.md) before marking a requirement `verified`.
