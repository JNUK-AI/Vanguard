# Vanguard Agent and Contributor Guide

This guide defines the mandatory rules for agents and contributors working in Vanguard.

## Core Principles

- **Model First:** Update `models/sysml/*.sysml` before changing requirements, modules, or verification logic.
- **Strict Zero-Orphan Traceability:** Trace every Python file in `vanguard/`, `scripts/`, and `vanguard.py` to a requirement or `verification/TCB.md`.
- **Symbol-Level Binding:** Add `@satisfies REQ-VG-XXX` to the docstring of every top-level function, class, and class method. Match the owning requirement's `component` list.
- **Standard Library Only:** Keep `vanguard/` strictly on Python 3.11+ standard library modules.
- **Downstream Compatibility:** Preserve `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, and opt-in defaults for external Git-submodule consumers.

## Requirement Ownership Map

| Requirement | Owning Files | Status |
| :--- | :--- | :--- |
| `REQ-VG-001` | `vanguard/toolchain.py`, `scripts/provision_tools.py` | `verified` |
| `REQ-VG-002` | `vanguard/sysml.py` | `verified` |
| `REQ-VG-003` | `vanguard/traceability.py` | `verified` |
| `REQ-VG-004` | `vanguard/abi.py` | `verified` |
| `REQ-VG-005` | `vanguard/proofs.py`, `verification/check_obligation.py` | `verified` |
| `REQ-VG-006` | `vanguard/cli.py`, `vanguard/config.py`, `vanguard.py` | `verified` |
| `REQ-VG-007` | `vanguard/dag_check.py` | `verified` |
| `REQ-VG-008` | `vanguard/ste100_check.py` | `audited_tcb` |
| `REQ-VG-009` | `vanguard/format_check.py`, `vanguard/doxygen_check.py`, `vanguard/coverage_check.py`, `vanguard/sanitizers_check.py` | `audited_tcb` |
| `REQ-VG-010` | `vanguard/hooks.py`, `vanguard/__init__.py` | `audited_tcb` |

## Mandatory Verification Commands

Run these checks before finishing any change:

```bash
# Provision local tools when .cache/verify-tools is absent
python3 scripts/provision_tools.py --write-lock

# Run unit tests, parser regressions, and mutation tests
python3 -m unittest discover -s tests -v

# Check ASD-STE100 style across tracked Markdown docs
python3 vanguard.py ste100 .

# Run full self-hosting formal verification
python3 vanguard.py sysml-verify . build
```

## Documentation and Proof Rules

- **Style Compliance:** Write Markdown in `ASD-STE100` style with active sentences of `<= 25` words (`<= 20` for numbered steps). Avoid forbidden modals (`should`, `may`, `could`, `might`), passive auxiliaries, and unapproved words. Wrap specialized acronyms in backticks.
- **Proof Rigor:** Pair every `Z3` `SMT` proof with one soundness check (`unsat`), one valid-model check (`sat`), and one relaxed-guard mutant check (`sat`).
- **TCB Accuracy:** Keep `verification/TCB.md` accurate and minimal. Vanguard enforces `strict_tcb_paths = true`, so stale entries fail `sysml-verify`.
- **Parser Hygiene:** Strip or mask `SysML` v2 comments while preserving quoted strings before matching keywords, braces, or annotations.
