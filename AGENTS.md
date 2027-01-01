# Vanguard Agent and Contributor Guide

This guide defines the mandatory rules for agents and contributors working in Vanguard.

## Core Principles

- **Model First:** Update `models/sysml/*.sysml` before changing requirements, modules, or verification logic.
- **Strict Zero-Orphan Traceability:** Trace every Python file in `vanguard/`, `scripts/`, `vanguard.py`, and `verification/check_obligation.py` to a requirement or `verification/TCB.md`.
- **Leaf Symbol Binding:** Add `@satisfies REQ-VG-XXX-YY` (or standalone `REQ-VG-004`/`REQ-VG-007`) to every top-level function, class, and method docstring.
- **Granular Requirements:** Keep every requirement to one `shall` sentence of `<= 25` words with bounded leaf fan-out (`<= 1` file, `<= 10` symbols).
- **Standard Library Only:** Keep `vanguard/` strictly on Python 3.11+ standard library modules.
- **British English and SI Units:** Write all identifiers, docstrings, comments, `SysML` models, diagnostics, and docs in British English with metric SI units.
- **Downstream Compatibility:** Preserve `sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`, and opt-in defaults for external Git-submodule consumers.

## Requirement Ownership Map

| Parent / Standalone | Leaf IDs | Owning Files | Status |
| :--- | :--- | :--- | :--- |
| `REQ-VG-001` | `REQ-VG-001-01`, `REQ-VG-001-02` | `vanguard/toolchain.py`, `scripts/provision_tools.py` | `verified` / `audited_tcb` |
| `REQ-VG-002` | `REQ-VG-002-01`..`REQ-VG-002-03` | `vanguard/sysml.py` | `verified` |
| `REQ-VG-003` | `REQ-VG-003-01`..`REQ-VG-003-05` | `vanguard/traceability.py`, `vanguard/traceability_audit.py`, `vanguard/traceability_granularity.py` | `verified` |
| `REQ-VG-004` | standalone leaf | `vanguard/abi.py` | `verified` |
| `REQ-VG-005` | `REQ-VG-005-01`..`REQ-VG-005-10` | `vanguard/proofs.py`, `vanguard/proof_cache.py`, `vanguard/proof_hygiene.py`, `vanguard/smt_hygiene.py`, `verification/check_obligation.py` | `verified` |
| `REQ-VG-006` | `REQ-VG-006-01`..`REQ-VG-006-17` | `vanguard/cli.py`, `vanguard.py`, `vanguard/config.py`, `vanguard/config_schema.py`, `vanguard/config_schema_tables.py`, `vanguard/release_assurance.py` | `verified` / `runtime` |
| `REQ-VG-007` | standalone leaf | `vanguard/dag_check.py` | `verified` |
| `REQ-VG-008` | `REQ-VG-008-01`..`REQ-VG-008-05` | `vanguard/ste100_check.py`, `vanguard/ste100_prose.py`, `vanguard/ste100_uk_si.py` | `audited_tcb` |
| `REQ-VG-009` | `REQ-VG-009-01`..`REQ-VG-009-09` | `vanguard/format_check.py`, `vanguard/doxygen_check.py`, `vanguard/coverage_check.py`, `vanguard/sanitisers_check.py`, `vanguard/build_cache.py`, `vanguard/ast_cache.py` | `audited_tcb` |
| `REQ-VG-010` | `REQ-VG-010-01`..`REQ-VG-010-03` | `vanguard/hooks.py`, `vanguard/__init__.py` | `audited_tcb` |
| `REQ-VG-011` | `REQ-VG-011-01`..`REQ-VG-011-18` | `vanguard/test_matrix.py`, `vanguard/ctest_evidence.py`, `vanguard/object_evidence.py`, `vanguard/test_matrix_drivers.py`, `vanguard/test_matrix_audit.py`, `vanguard/test_matrix_runtime.py`, `vanguard/assurance_drivers.py`, `vanguard/mutation_control.py`, `vanguard/svg_accessibility.py`, `vanguard/python_coverage.py` | `verified` |
| `REQ-VG-012` | `REQ-VG-012-01`..`REQ-VG-012-05` | `vanguard/commit_report.py`, `vanguard/commit_report_validate.py`, `vanguard/commit_report_scaffold.py` | `verified` |
| `REQ-VG-013` | `REQ-VG-013-01`..`REQ-VG-013-27` | `vanguard/code_standards.py`, `vanguard/code_standards_misra.py`, `vanguard/code_standards_const.py`, `vanguard/cpp_parser.py`, `vanguard/clang_ast.py`, `vanguard/misra_extra.py`, `vanguard/libclang_abi.py`, `vanguard/libclang_ast.py`, `vanguard/libclang_rules.py` | `verified` |
| `REQ-VG-014` | `REQ-VG-014-01`..`REQ-VG-014-03` | `vanguard/project_init.py`, `vanguard/project_init_templates.py` | `verified` |
| `REQ-VG-015` | `REQ-VG-015-01`..`REQ-VG-015-18` | `vanguard/workbench_*.py`, `vanguard/workbench_assets/*` | `verified` / `runtime` |
| `REQ-VG-016` | `REQ-VG-016-01`..`REQ-VG-016-06` | `vanguard/evidence_schema.py`, `vanguard/evidence_identity.py` | `verified` |
| `REQ-VG-017` | `REQ-VG-017-01`..`REQ-VG-017-08` | `vanguard/environment_identity.py`, `vanguard/environment_workspace.py`, `vanguard/environment_runner.py`, `vanguard/environment_compare.py` | `verified` / `runtime` |
| `REQ-VG-018` | `REQ-VG-018-01`..`REQ-VG-018-06` | `vanguard/escape_registry.py`, `vanguard/rule_registry.py` | `verified` / `runtime` |
| `REQ-VG-019` | `REQ-VG-019-01`..`REQ-VG-019-06` | `vanguard/adjudication.py`, `vanguard/rule_corpus.py`, `vanguard/assurance_history.py`, `vanguard/rule_promotion.py` | `verified` / `runtime` |
| `REQ-VG-020` | `REQ-VG-020-01`..`REQ-VG-020-06` | `vanguard/consumer_portfolio.py`, `vanguard/change_impact.py`, `vanguard/assurance_debt.py` | `verified` / `runtime` |
| `REQ-VG-021` | `REQ-VG-021-01`..`REQ-VG-021-13` | `vanguard/incident_routing.py`, `vanguard/incident_policy.py`, `vanguard/incident_reconcile.py`, `vanguard/incident_eval.py`, `vanguard/incident_eval_policy.py`, `vanguard/incident_eval_evidence.py` | `verified` / `runtime` |
| `REQ-VG-022` | `REQ-VG-022-01`..`REQ-VG-022-03` | `data/local-agent/v1/` | `runtime` |
| `REQ-VG-023` | `REQ-VG-023-01`..`REQ-VG-023-04` | `scripts/local_agent/Dispatcher.cpp` | `runtime` |
| `REQ-VG-024` | `REQ-VG-024-01`..`REQ-VG-024-04` | `scripts/local_agent/Review.cpp`, `scripts/local_agent/Preview.cpp` | `runtime` |
| `REQ-VG-025` | `REQ-VG-025-01`..`REQ-VG-025-03` | `scripts/local_agent/Dispatcher.cpp`, `tests/local_experiments.py` | `runtime` |
| `REQ-VG-026` | `REQ-VG-026-01`..`REQ-VG-026-03` | `tests/local_savings.py`, `tests/local_accounting.py` | `runtime` |
| `REQ-VG-027` | `REQ-VG-027-01`..`REQ-VG-027-08` | `tests/local_qualification.py`, `tests/local_coding.py`, `tests/local_coding_review.py` | `runtime` |
| `REQ-VG-028` | `REQ-VG-028-01`..`REQ-VG-028-03` | `scripts/local_agent/delegate.py` | `runtime` |
| `REQ-VG-029` | `REQ-VG-029-01`..`REQ-VG-029-08` | `scripts/local_agent/packages.py`, `scripts/local_agent/JsonProbe.cpp`, `tests/local_packages.py`, `scripts/local_agent/delegate.py`, `tests/replay_packages.py` | `runtime` |
| `REQ-VG-030` | `REQ-VG-030-01`..`REQ-VG-030-04` | `scripts/assurance_baseline.py` | `runtime` |
| `REQ-VG-031` | `REQ-VG-031-01`..`REQ-VG-031-04` | `scripts/history/` | `runtime` |
| `REQ-VG-032` | `REQ-VG-032-01`..`REQ-VG-032-04` | `vanguard/workbench_export.py` | `runtime` |
| `REQ-VG-033` | `REQ-VG-033-01`..`REQ-VG-033-03` | `vanguard/workbench_evidence.py` | `runtime` |
| `REQ-VG-034` | `REQ-VG-034-01`..`REQ-VG-034-05` | `vanguard/workbench_api.py, vanguard/workbench_assets/graph.js, vanguard/workbench_assets/explorer.mjs, vanguard/workbench_assets/app.js` | `runtime` |
| `REQ-VG-035` | `REQ-VG-035-01`..`REQ-VG-035-04` | `scripts/migration/reference.py` | `runtime` |
| `REQ-VG-036` | `REQ-VG-036-01`..`REQ-VG-036-02` | `scripts/history/bridge.cpp` | `runtime` |
| `REQ-VG-037` | `REQ-VG-037-01`..`REQ-VG-037-02` | `scripts/migration/decision.ws` | `runtime` |
| `REQ-VG-038` | `REQ-VG-038-01`..`REQ-VG-038-04` | `scripts/migration/projects.py` | `runtime` |
| `REQ-VG-039` | `REQ-VG-039-01`..`REQ-VG-039-07` | `scripts/local_agent/development.py`, `scripts/local_agent/delegate.py`, `tests/development_qualification.py` | `runtime` |
| `REQ-VG-040` | `REQ-VG-040-01`..`REQ-VG-040-08` | `scripts/local_agent/compiler_tasks.py`, `scripts/local_agent/delegate.py`, `tests/compiler_qualification.py` | `runtime` |
| `REQ-VG-042` | standalone leaf | `vanguard/code_standards.py` | `runtime` |
| `REQ-VG-041` | standalone leaf | `vanguard/dag_check.py` | `runtime` |

## Mandatory Verification Commands

Run these checks before finishing any change:

```bash
# Provision local tools when .cache/verify-tools is absent
python3 scripts/provision_tools.py --write-lock

# Run unit tests, parser regressions, integration, system, and mutation tests
python3 -m unittest discover -s tests -v

# Check module include and Python import DAG rules
python3 vanguard.py dag .

# Check ASD-STE100, British English, and metric SI units across docs, models, and source code
python3 vanguard.py ste100 .

# Run full-spectrum 11-discipline software testing matrix
python3 vanguard.py test-matrix . build

# Verify Clean Code and MISRA C++:2023 compliance
python3 vanguard.py code-standards .

# Verify commit engineering report compliance for HEAD
python3 vanguard.py commit-report . --rev HEAD

# Run full self-hosting formal verification
python3 vanguard.py sysml-verify . build
```

## Documentation and Proof Rules

- **Style Compliance:** Write Markdown in `ASD-STE100` style and British English with active sentences of `<= 25` words (`<= 20` for numbered steps). Avoid forbidden modals (`should`, `may`, `could`, `might`), passive auxiliaries, and unapproved words. Wrap specialised acronyms in backticks.
- **Proof Rigour:** Pair every `Z3` `SMT` proof with one soundness check (`unsat`), one valid-model check (`sat`), and one relaxed-guard mutant check (`sat`).
- **TCB Accuracy:** Keep `verification/TCB.md` accurate and minimal. Vanguard enforces `strict_tcb_paths = true`, so stale entries fail `sysml-verify`.
- **Parser Hygiene:** Strip or mask `SysML` v2 comments while preserving quoted strings before matching keywords, braces, or annotations.
- **Commit Engineering Reports:** Scaffold substantive commit reports with `python3 vanguard.py commit-report . --init --staged --slug <topic>`. Name each report `YYYY-MM-DD-<slug>.md` with today's ISO date and no time. Open with an Executive Summary, include Mermaid diagrams and SVG charts, and include LaTeX mathematical analysis.
- **Clean Code, OOP, and MISRA C++:2023:** Apply OOP where suitable, keep functions concise under `rules/CODING_STANDARDS.md`, and run `python3 vanguard.py code-standards .`. Bootstrap new repositories with `python3 vanguard.py init-project <dir> --profile cpp23|python --install-hooks`.

## Agent Skills

<!-- vanguard:incident-response:start v1 -->
## Mandatory incident escalation

When a credible defect, near-miss, or verification omission emerges, start incident triage immediately.
Read `.agents/skills/engineering-incident-response/SKILL.md`.
Do not wait for a request to investigate why verification missed the defect.

Keep the original task in scope. Separate suspected defects from confirmed escapes.
For each finding, report expected behaviour, observed evidence, first failed obligation, and prevention decision.

For read-only reviews, report provisional records inline. Preserve local approval rules for edits.
If the skill is unavailable, run this triage inline and report the missing path.
A test that catches an ordinary defect as intended needs no escape record.
<!-- vanguard:incident-response:end -->

Discover workspace skills under `.agents/skills/*/SKILL.md` (`16` skills):

- **Incident Coordination:** `engineering-incident-response`.

- **Requirements Capture:** `greenfield-requirements-capture`, `feature-requirements-capture`.
- **Environments and Reproducibility:** `verification-environment-provisioning`, `verification-environment-diagnosis`, `toolchain-upgrade-assessment`, `reproducibility-assessment`.
- **Escapes and Rule Governance:** `defect-escape-analysis`, `verification-rule-development`, `verification-integrity-review`.
- **Corpus and History:** `regression-corpus-maintenance`, `post-release-assessment`.
- **Portfolio, Impact, Debt, and Releases:** `cross-project-validation`, `change-impact-analysis`, `assurance-debt-review`, `release-assurance-review`.

## Automatic delegation for Codex

Codex owns planning, independent review, integration and fallback.
During task decomposition, automatically route exact matches from the table below.
Use the Vanguard root and run `python3 -m scripts.local_agent.delegate CASE`.
Do not ask the user to choose a model. Respect project assignments and explicit offline requests.
Skip routing inside a review or fallback session and during normal build and assurance gates.

| Case | Exact task |
| --- | --- |
| `evidence-01` | Generate the missing, stale, fail and pass example table for the three corpus flags. |
| `review-01` | Document the corpus `needsReview` predicate with `DEMO-001`. |
| `implementation` | Implement the 32-byte `fits` predicate for byte offset and length. |
| `tests` | Generate eight compile-time assertions for the three-flag `ready` predicate. |
| `correction` | Correct the two namespace and null pointer findings in the supplied `demo::Item` fixture. |

The router selects Herald for `evidence-01` and `tests`. It selects the Mac Studio for the other three cases.
Check approvals offline with `python3 -m scripts.local_agent.delegate --status`. Never send a failed task to another local endpoint.

Check the precise inputs in `data/local-agent/v1/evaluation.json` and `data/local-agent/v1/coding/evaluation.json`.
Never substitute an example for a different task. Keep changed inputs and source files with Codex.

Use only an accepted proposal with exit status zero. Inspect the result before any integration.
On unavailable tooling, disabled routing or unresolved work, complete the original task in the active Codex session.
Never repeat a failed dispatch. Keep normal project tests and review gates in force.

### Parameterised Phase 1 fixtures

For an eligible package in `data/local-agent/v2/approval.json`, route history fixture generation through the same command with `-`.
Pass one JSON object on standard input. Use version 2, package `VG-01` or `VO-01`, total and prevented.
Use integer counters from zero to nine. The prevented count cannot exceed the total.

See `data/local-agent/v2/README.md` for precise output and review rules.
Never include paths or source. Missing approval keeps the task with Codex.

### Parameterised development tests

For version 3, check `python3 -m scripts.local_agent.delegate --status` from Vanguard.
Automatically send matching approved requests to `python3 -m scripts.local_agent.delegate -` on standard input.
Use the exact fields in `data/local-agent/v3/README.md` for `VG-04` evidence, `VO-03` picking and `OR-03` scene tests.

Send only public fixture values. Keep source, real identifiers and paths out of requests.
Inspect the returned test and run project gates before integration. Leave all other work with Codex.

### Parameterised compiler tasks

For version 4, check `python3 -m scripts.local_agent.delegate --status` from Vanguard.
Route exact approved synthetic inputs from `data/local-agent/v4/README.md` through the same command with `-`.
Keep project assignments, review, source changes and fallback with the orchestrator.
Never forward source, raw failures or paths. Inspect every proposal and run normal project gates.
