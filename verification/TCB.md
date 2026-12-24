# Vanguard Trusted Computing Base

This document defines the Trusted Computing Base (`TCB`) boundary for Vanguard Level 1 self-hosting verification.

## External Trusted Components

Vanguard trusts these external components during verification runs:

- The Python 3.11+ interpreter and standard library modules (`ast`, `hashlib`, `json`, `re`, `resource`, `subprocess`, `tokenize`, `tomllib`, `xml.etree`).
- The host `OS` kernel, filesystem semantics, and process exit codes.
- `syster` (`0.5.1-alpha`) for `SysML` v2 parsing and syntax validation.
- `Z3` (`4.13.4`) for `SMT` soundness and non-vacuity proofs.
- OpenJDK and `TLC` (`2026.12.16.022133`) for `TLA+` state-space model checking.

## Internal Trusted Files

These repository files form the thin I/O and bootstrap boundary:

- TCB_FILE: `vanguard/__init__.py` — Empty package marker with no runtime logic.
- TCB_FILE: `vanguard/hooks.py` — Dynamic project hook loader, Git hook policy runner, and hook installer.
- TCB_FILE: `vanguard.py` — Thin `CLI` launcher that invokes `vanguard.cli.main`.
- TCB_FILE: `scripts/provision_tools.py` — Tool provisioning script that writes `verification/toolchain.lock`.

## Known Soundness Limits

Level 1 self-hosting verifies model invariants, gate orchestration logic, and parser edge cases. It does not produce a machine-checked proof of the Python runtime implementation.

The [obligation driver](check_obligation.py) runs trusted project modules in the pinned solver interpreter.
The driver checks symbolic properties under their stated assumptions. It records three queries in `SMT-LIB` format for each obligation.
Review the correspondence between those properties and the implementation separately.
