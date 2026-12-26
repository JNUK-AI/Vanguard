# Phase 011: Cross-Project Portfolio Comparisons

[Back to Plan Index](../PLAN.md) | Previous: [Phase 010](./phase-010.MD) | Next: [Phase 012](./phase-012.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `011` |
| Title | `Cross-Project Portfolio Comparisons` |
| Covered Regions | `E` |
| Prerequisite Phases | `010` |
| Assigned Requirement Deltas | `REQ-VG-006-16`, `REQ-VG-020`, `REQ-VG-020-01`, `REQ-VG-020-02` |
| Status | `COMPLETED` |

## Objective

Add an opt-in consumer manifest runner (`consumer-check`) executing pinned versus candidate verifier overlays in disposable snapshots without modifying downstream worktrees or gitlinks. Classify finding deltas cleanly, report unavailable checkouts explicitly, segregate synthetic checks from operational metrics, and deliver the `cross-project-validation` skill.

## Entry Criteria

- Release D exit criteria pass with stable operational metrics.
- Confirm permitted local consumer checkouts and exact revisions (`VictoriOS` first, optional siblings as profiles permit).

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-VG-006-16` | `REQ-VG-006` | `E` | The CLI shall dispatch consumer-check and assurance-debt subcommands while returning non-zero status on incompatible overlays or expired mandatory exceptions. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` |
| `REQ-VG-020` | None | `E` | Vanguard shall compare pinned downstream consumers safely, compute advisory change impact, and audit owned assurance debt fail closed. | `vanguard/consumer_portfolio.py (new)`, `vanguard/change_impact.py (new)`, `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `system`, `resilience`, `Z3` `SMT` |
| `REQ-VG-020-01` | `REQ-VG-020` | `E` | The portfolio runner shall validate opt-in consumer manifests, execute disposable overlay snapshots, and preserve consumer worktrees and gitlinks unchanged. | `vanguard/consumer_portfolio.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` |
| `REQ-VG-020-02` | `REQ-VG-020` | `E` | The portfolio comparator shall classify pinned versus candidate findings, report unavailable consumers explicitly, and separate synthetic checks from operational metrics. | `vanguard/consumer_portfolio.py (new)` | `unit`, `integration`, `coverage`, `Z3` `SMT` |

### Modified Requirements (`MODIFY`)

None.

### Deprecated Requirements (`DEPRECATE`)

None.

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/vanguard_requirements.sysml`: Add `REQ-VG-006-16`, `REQ-VG-020`, `REQ-VG-020-01`, and `REQ-VG-020-02` with `@NormativeRef`.
- `models/sysml/vanguard_architecture.sysml`: Add `part def PortfolioComparisonRunner` wired inside `VanguardSuite`. Add `consumer_portfolioDeps = "config, environment_runner, evidence_identity, rule_registry"`. Update `cliDeps`.
- `models/sysml/vanguard_verification.sysml`: Add `@VerificationTrace` entries linked to `verification/smt/portfolio_debt_soundness.py` and portfolio tests.
- `verification/TCB.md`: No change.

## Implementation Work Packages

Keep every function within Clean Code limits, every file at `<= 800` lines (`CC-009`), and every leaf at `<= 1` file and `<= 10` symbols.

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-011-01` | `ADD REQ-VG-020-01`, `ADD REQ-VG-020-02` | `vanguard/consumer_portfolio.py (new)` | `load_consumer_manifest`, `snapshot_consumer_repo`, `run_overlay_comparison`, `classify_finding_deltas`, `verify_gitlink_unchanged`, `summarise_portfolio` (`<= 8/10` per leaf) | Bind every symbol to its owning leaf. Record overlays explicitly; classify `new`, `resolved`, `unchanged`, `incompatible`, `unavailable`, and `inapplicable`. |
| `WP-011-02` | `ADD REQ-VG-006-16` | `vanguard/cli.py (modified)` | `_cmd_consumer_check`, `_register_portfolio_parsers` (`<= 4/10`) | Bind new symbols to `REQ-VG-006-16`. Wire `consumer-check --manifest consumers.toml`; add `assurance-debt` in Phase 012. |
| `WP-011-03` | Agent Skill | `.agents/skills/cross-project-validation/SKILL.md (new)` | Skill definition | Record unavailable checkouts separately from passes and keep reviewed summaries free of private consumer code. |
| `WP-011-04` | Formal Proof | `verification/smt/portfolio_debt_soundness.py (new)` | `main` and portfolio guard builders | Prove overlay runs never count as consumer releases, preserve gitlinks, and segregate synthetic checks from operational metrics. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `tests/test_consumer_portfolio.py` | `REQ-VG-020-01`, `REQ-VG-020-02`, `REQ-VG-006-16` | Test missing revisions, absent tools, incompatible schemas, uninitialised submodules, duplicate findings, and interrupted consumers. |
| `integration` | Python self-hosting run plus one C++23 consumer comparison | `REQ-VG-020-01`, `REQ-VG-020-02` | Verify synthetic shared defect and legitimate control; confirm consumer worktrees and gitlinks remain byte-identical. |
| Formal Proof (`Z3` `SMT`) | `.cache/verify-tools/z3-venv/bin/python verification/smt/portfolio_debt_soundness.py` | `REQ-VG-020-01`, `REQ-VG-020-02` | Soundness `unsat`, valid model `sat`, relaxed-guard mutants `sat`. |
| `ste100`, `code-standards`, `dag`, `sysml-verify` | Mandatory Vanguard commands | All repository leaves | Exit `0` with zero violations. |

Record explicit deferral: change-impact analysis, assurance-debt review, skill discovery tests, and final release rehearsal execute in Phase 012.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Overlay run alters a consumer checkout or gitlink | High | Execute exclusively in disposable snapshots and verify `git status` and gitlink hashes before and after. |
| Synthetic defect contaminates operational yield metrics | High | Tag synthetic fixtures explicitly and exclude them from operational history imports. |

- **Rollback Strategy:** Revert Phase 011 manifest runner cleanly; downstream consumer repositories remain untouched.

## Exit Criteria Checklist

- [x] `SysML` v2 deltas updated first and validated.
- [x] Python self-hosting run and one C++23 consumer comparison complete cleanly.
- [x] Consumer worktrees and gitlinks remain unchanged after overlay runs.
- [x] Unavailable consumers report `UNAVAILABLE`, never `PASS`.
- [x] `cross-project-validation` skill, `Z3` proof, and mandatory Vanguard checks pass with exit `0`.
