# Vanguard Assurance Integrity, Reproducible Environments, and Defect-Prevention Programme (Releases A–E) — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | `Vanguard Assurance Integrity, Reproducible Environments, and Defect-Prevention Programme (Releases A–E)` |
| Slug | `vanguard-assurance-and-defect-prevention` |
| Change Type | `enhancement` |
| Date | `2026-12-26` |
| Baseline Commit / Tag | `978aa0b14c56adda93a639ea86fd8db14dc81cad` (`HEAD`, `119` requirements, `49` `ModuleDagSpec` nodes) |
| Capture Status | `LOCKED` |
| Total Regions | `5` (`A`–`E`) |
| Requirement Deltas | `ADD: 46 (5 parents, 41 leaves), MODIFY: 6, DEPRECATE: 0` (`52` total; post-programme total `165`) |
| Total Phases | `12` (`5` milestones, `13` new agent skills) |

## Concept Brief

Vanguard currently accepts missing mandatory gates, untyped or defaulted evidence fields, unchecked provenance, and partial coverage during release readiness evaluation. Its mutation driver also treats any non-zero failure as a kill, and verification runs on unpinned host environments. This programme hardens release evidence integrity and adds reproducible disposable Open Container Initiative (`OCI`) verification environments. It links escaped defects to owned rules, measures detector effectiveness, and validates changes across downstream consumers.

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** `vanguard/release_assurance.py`, `vanguard/cli.py`, `vanguard/config.py`, `vanguard/config_schema.py`, `vanguard/toolchain.py`, `vanguard/test_matrix.py`, `vanguard/test_matrix_drivers.py`, `vanguard/assurance_drivers.py`, `vanguard/project_init_templates.py`, `models/sysml/*.sysml`, `verification/smt/`, `.agents/skills/`, `templates/`, `AGENTS.md`, `vanguard.toml`, and `tests/`.
- **Downstream Consumers:** Vanguard self-hosting `CLI` and hooks, `VictoriOS`, optional siblings (`Iron Duke`, `Dreadnought`, `Centurion`, `Valiant`, `Orion`, `Warspite`), `CMake` consumers using `cmake/VanguardGates.cmake`, and coding agents using `.agents/skills/`.
- **Compatibility Policy:** Preserve Python 3.11+ standard-library-only `vanguard/` and native defaults when `[environment]` is absent. Preserve existing `CLI` subcommands (`release-bundle --check-readiness`, `sysml-verify`, `test-matrix`), eleven testing disciplines, `sysml/vanguard_normative.sysml`, and `cmake/VanguardGates.cmake`. Keep new consumer policies opt-in, retain legacy report readability, and mark incomplete legacy evidence ineligible for strict readiness.
- **`TCB` Impact:** None. Do not add or remove `TCB_FILE:` entries in `verification/TCB.md`.

### Constraints (`SI` Units)

- Keep evidence evaluation and bundle assembly at `<= 500 ms` wall time and `<= 64 MB` peak resident set size (`RSS`).
- Keep `environment-check` startup validation at `<= 5 s` wall time and `<= 64 MB` peak `RSS`.
- Use default container resource targets of `8` `CPU` cores, `memory_bytes = 16000000000` (`16 GB` metric `SI`), and `pids_limit = 2048` process identifiers (`PID`), pending solver calibration.
- Keep `escape-check`, `rule-audit`, and `assurance-history` replay at `<= 500 ms` wall time and `<= 64 MB` peak `RSS`.
- Keep `change-impact` and `assurance-debt` audits at `<= 1 s` wall time and `<= 128 MB` peak `RSS`.
- Keep every source file at `<= 800` lines (`CC-009`), every function within Clean Code caps, and every leaf requirement at `<= 1` file and `<= 10` symbols.
- Keep all modules strictly on Python 3.11+ standard library packages and keep `ModuleDagSpec` acyclic.

### Explicit Non-Goals

- Do not build a hosted service or central database.
- Do not edit consumer repositories or update gitlinks automatically.
- Do not promote rules autonomously or compute a composite assurance score.
- Do not publish container images, tag releases, or push commits.
- Do not add container profiles beyond `full` and `victorios` without measured demand.
- Do not move `POSIX` interpretation, guest boot expectations, or image packaging out of `VictoriOS`.

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `A` | Evidence Integrity, Coverage, Mutation, and Reproducibility | `vanguard/config_schema.py`, `vanguard/config_schema_tables.py`, `vanguard/release_assurance.py`, `vanguard/cli.py`, `vanguard/test_matrix.py`, `vanguard/test_matrix_drivers.py`, `vanguard/assurance_drivers.py`, `vanguard/mutation_control.py`, `vanguard/evidence_schema.py`, `vanguard/evidence_identity.py` | `REQ-VG-006-06`, `REQ-VG-006-09`, `REQ-VG-011-01`, `REQ-VG-011-08` | `REQ-VG-006-10`..`REQ-VG-006-11`, `REQ-VG-011-13`..`REQ-VG-011-14`, `REQ-VG-016`..`REQ-VG-016-06` | `15` |
| `B` | Reproducible Verification Environments | `vanguard/toolchain.py`, `vanguard/config.py`, `vanguard/cli.py`, `vanguard/config_schema_tables.py`, `vanguard/environment_identity.py`, `vanguard/environment_workspace.py`, `vanguard/environment_runner.py`, `vanguard/environment_compare.py`, `containers/full/Containerfile`, `containers/victorios/Containerfile` | `REQ-VG-001-01` | `REQ-VG-006-12`..`REQ-VG-006-13`, `REQ-VG-017`..`REQ-VG-017-08` | `12` |
| `C` | Defect Escape Records and Rule Ownership | `vanguard/cli.py`, `vanguard/project_init_templates.py`, `vanguard/escape_registry.py`, `vanguard/rule_registry.py`, `templates/`, `AGENTS.md` | `REQ-VG-014-03` | `REQ-VG-006-14`, `REQ-VG-018`..`REQ-VG-018-06` | `9` |
| `D` | Detector Effectiveness, Corpus Adjudication, and Promotion | `vanguard/cli.py`, `vanguard/rule_corpus.py`, `vanguard/adjudication.py`, `vanguard/assurance_history.py`, `vanguard/rule_promotion.py`, `tests/rule_corpus/` | None | `REQ-VG-006-15`, `REQ-VG-019`..`REQ-VG-019-06` | `8` |
| `E` | Portfolio Validation, Change Impact, Assurance Debt, and Release Rehearsal | `vanguard/cli.py`, `vanguard/consumer_portfolio.py`, `vanguard/change_impact.py`, `vanguard/assurance_debt.py` | None | `REQ-VG-006-16`, `REQ-VG-020`..`REQ-VG-020-06` | `8` |

## Phase Dependency Graph

```mermaid
flowchart LR
    subgraph A["Release A: Evidence Integrity"]
        P001["Phase 001: Evidence Schema and Provenance"] --> P002["Phase 002: Coverage and Mutation Controls"]
        P002 --> P003["Phase 003: Reproducibility and Negative Fixtures"]
    end
    subgraph B["Release B: Verification Environments"]
        P004["Phase 004: Images, Inputs, and Identity"] --> P005["Phase 005: Disposable Container Runner"]
        P005 --> P006["Phase 006: Qualification and Upgrades"]
    end
    subgraph C["Release C: Defect Prevention"]
        P007["Phase 007: Escape Records and Investigation"] --> P008["Phase 008: Rule Ownership and Skills"]
    end
    subgraph D["Release D: Detector Effectiveness"]
        P009["Phase 009: Fixtures and Adjudication"] --> P010["Phase 010: Metrics, History, and Promotion"]
    end
    subgraph E["Release E: Portfolio and Release"]
        P011["Phase 011: Cross-Project Comparisons"] --> P012["Phase 012: Impact, Debt, and Rehearsal"]
    end
    P003 --> P004
    P006 --> P007
    P008 --> P009
    P010 --> P011
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | Evidence Schema, Provenance, and Modular Schema Tables | [Phase 001: Evidence Schema, Provenance, and Modular Schema Tables](./phases/phase-001.MD) | `A` | `REQ-VG-006-06`, `REQ-VG-006-09`, `REQ-VG-006-10`, `REQ-VG-006-11`, `REQ-VG-011-01`, `REQ-VG-016`, `REQ-VG-016-01`, `REQ-VG-016-02`, `REQ-VG-016-04`, `REQ-VG-016-05` | None |
| `002` | Coverage Normalisation and Mutation Controls | [Phase 002: Coverage Normalisation and Mutation Controls](./phases/phase-002.MD) | `A` | `REQ-VG-011-08`, `REQ-VG-011-13`, `REQ-VG-011-14`, `REQ-VG-016-03` | `001` |
| `003` | Reproducibility and Negative Fixtures | [Phase 003: Reproducibility and Negative Fixtures](./phases/phase-003.MD) | `A` | `REQ-VG-016-06` | `002` |
| `004` | Container Images, Inputs, and Environment Identity | [Phase 004: Container Images, Inputs, and Environment Identity](./phases/phase-004.MD) | `B` | `REQ-VG-001-01`, `REQ-VG-006-12`, `REQ-VG-017`, `REQ-VG-017-01`, `REQ-VG-017-02` | `003` |
| `005` | Disposable Container Runner and Workspace Staging | [Phase 005: Disposable Container Runner and Workspace Staging](./phases/phase-005.MD) | `B` | `REQ-VG-006-13`, `REQ-VG-017-03`, `REQ-VG-017-04`, `REQ-VG-017-05`, `REQ-VG-017-08` | `004` |
| `006` | Environment Qualification, Upgrades, and Skills | [Phase 006: Environment Qualification, Upgrades, and Skills](./phases/phase-006.MD) | `B` | `REQ-VG-017-06`, `REQ-VG-017-07` | `005` |
| `007` | Escape Records and Investigation | [Phase 007: Escape Records and Investigation](./phases/phase-007.MD) | `C` | `REQ-VG-006-14`, `REQ-VG-018`, `REQ-VG-018-01`, `REQ-VG-018-02`, `REQ-VG-018-03` | `006` |
| `008` | Rule Ownership, Templates, and Verification Skills | [Phase 008: Rule Ownership, Templates, and Verification Skills](./phases/phase-008.MD) | `C` | `REQ-VG-014-03`, `REQ-VG-018-04`, `REQ-VG-018-05`, `REQ-VG-018-06` | `007` |
| `009` | Rule Corpus Fixtures and Adjudication | [Phase 009: Rule Corpus Fixtures and Adjudication](./phases/phase-009.MD) | `D` | `REQ-VG-006-15`, `REQ-VG-019`, `REQ-VG-019-01`, `REQ-VG-019-02`, `REQ-VG-019-03` | `008` |
| `010` | Operational Metrics, History, and Rule Promotion | [Phase 010: Operational Metrics, History, and Rule Promotion](./phases/phase-010.MD) | `D` | `REQ-VG-019-04`, `REQ-VG-019-05`, `REQ-VG-019-06` | `009` |
| `011` | Cross-Project Portfolio Comparisons | [Phase 011: Cross-Project Portfolio Comparisons](./phases/phase-011.MD) | `E` | `REQ-VG-006-16`, `REQ-VG-020`, `REQ-VG-020-01`, `REQ-VG-020-02` | `010` |
| `012` | Change Impact, Assurance Debt, and Release Rehearsal | [Phase 012: Change Impact, Assurance Debt, and Release Rehearsal](./phases/phase-012.MD) | `E` | `REQ-VG-020-03`, `REQ-VG-020-04`, `REQ-VG-020-05`, `REQ-VG-020-06` | `011` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `MODIFY` | `REQ-VG-006-06` | `REQ-VG-006` | `A` | Vanguard shall validate manifest tables, keys, and semantic constraints against modular schema definitions fail closed. | `vanguard/config_schema.py (modified)` | `unit`, `fuzz`, `security`, `resilience`, `Z3` `SMT` | `001` |
| `MODIFY` | `REQ-VG-006-09` | `REQ-VG-006` | `A` | The release evaluator shall assemble canonical release bundles and block readiness on missing gates, mismatched provenance, or invalid evidence. | `vanguard/release_assurance.py (modified)` | `unit`, `integration`, `coverage`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-006-10` | `REQ-VG-006` | `A` | The CLI shall dispatch release-bundle and evidence-check subcommands and return non-zero status for ineligible bundles. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` | `001` |
| `ADD` | `REQ-VG-006-11` | `REQ-VG-006` | `A` | The schema table module shall declare typed manifest sections, nested tables, and mutation expectation keys. | `vanguard/config_schema_tables.py (new)` | `unit`, `fuzz`, `coverage`, `Z3` `SMT` | `001` |
| `MODIFY` | `REQ-VG-011-01` | `REQ-VG-011` | `A` | The matrix runner shall enforce profiles, waivers, budgets, executed-test closure, and pre-run to post-run source identity. | `vanguard/test_matrix.py (modified)` | `unit`, `integration`, `resilience`, `Z3` `SMT`, `TLA+` | `001` |
| `ADD` | `REQ-VG-016` | None | `A` | Vanguard shall validate typed release evidence, normalise multi-provider coverage, bind run provenance, and emit reproducible canonical bundles. | `vanguard/evidence_schema.py (new)`, `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `coverage`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-016-01` | `REQ-VG-016` | `A` | The evidence validator shall reconcile executed matrix gates against the resolved plan and reject missing, duplicate, or unexpected gates. | `vanguard/evidence_schema.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-016-02` | `REQ-VG-016` | `A` | The evidence validator shall enforce typed counters, finite metrics, explicit non-applicability policies, and stable diagnostic reason codes. | `vanguard/evidence_schema.py (new)` | `unit`, `fuzz`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-016-04` | `REQ-VG-016` | `A` | The provenance verifier shall match matrix context digests against fresh workspace, configuration, toolchain, and Vanguard revision identities. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `001` |
| `ADD` | `REQ-VG-016-05` | `REQ-VG-016` | `A` | The run manifest checker shall bind gate artefacts to one run identifier and reject stale or interrupted outputs. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `001` |
| `MODIFY` | `REQ-VG-011-08` | `REQ-VG-011` | `A` | The assurance drivers shall enforce C++ stack budgets and execute isolated source mutations against passing unmodified baselines. | `vanguard/assurance_drivers.py (modified)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `002` |
| `ADD` | `REQ-VG-011-13` | `REQ-VG-011` | `A` | The mutation evaluator shall classify baseline failures, expected kills, survivors, timeouts, infrastructure errors, and inconclusive outcomes distinctly. | `vanguard/mutation_control.py (new)` | `unit`, `resilience`, `coverage`, `Z3` `SMT` | `002` |
| `ADD` | `REQ-VG-011-14` | `REQ-VG-011` | `A` | The coverage drivers shall write per-gate raw coverage summaries to distinct configured paths without overwriting sibling gates. | `vanguard/test_matrix_drivers.py (modified)` | `unit`, `integration`, `coverage` | `002` |
| `ADD` | `REQ-VG-016-03` | `REQ-VG-016` | `A` | The coverage adapter shall normalise Python and C++ summaries using unrounded counts and reject missing applicable coverage providers. | `vanguard/evidence_schema.py (new)` | `unit`, `integration`, `coverage` | `002` |
| `ADD` | `REQ-VG-016-06` | `REQ-VG-016` | `A` | The bundle exporter shall separate volatile execution metadata from canonical decision content across independent clean builds. | `vanguard/evidence_identity.py (new)` | `unit`, `integration`, `system`, `coverage` | `003` |
| `MODIFY` | `REQ-VG-001-01` | `REQ-VG-001` | `B` | Vanguard shall verify `SHA-256` digests and exact versions for pinned tools with documented path translation without modifying lock files. | `vanguard/toolchain.py (modified)` | `unit`, `resilience`, `security`, `Z3` `SMT`, `TLA+` | `004` |
| `ADD` | `REQ-VG-006-12` | `REQ-VG-006` | `B` | The configuration loader shall expose the optional versioned environment section and default to native execution when omitted. | `vanguard/config.py (modified)` | `unit`, `coverage`, `resilience`, `Z3` `SMT` | `004` |
| `ADD` | `REQ-VG-017` | None | `B` | Vanguard shall verify pinned container environments, execute isolated disposable verification runs, and compare candidate toolchain upgrades reproducibly. | `vanguard/environment_identity.py (new)`, `vanguard/environment_runner.py (new)`, `vanguard/environment_workspace.py (new)`, `vanguard/environment_compare.py (new)` | `unit`, `integration`, `system`, `security`, `resilience`, `Z3` `SMT` | `004` |
| `ADD` | `REQ-VG-017-01` | `REQ-VG-017` | `B` | The environment validator shall verify pinned image digests, tool inventories, target platforms, and runtime support with corrective diagnostics. | `vanguard/environment_identity.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `004` |
| `ADD` | `REQ-VG-017-02` | `REQ-VG-017` | `B` | The environment validator shall capture local runtime versions, resolved image digests, host kernel metadata, and effective resource limits. | `vanguard/environment_identity.py (new)` | `unit`, `integration`, `coverage` | `004` |
| `ADD` | `REQ-VG-006-13` | `REQ-VG-006` | `B` | The CLI shall dispatch environment-check and container execution flags for test-matrix, sysml-verify, and release-bundle fail closed. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` | `005` |
| `ADD` | `REQ-VG-017-03` | `REQ-VG-017` | `B` | The container runner shall launch disposable non-privileged offline instances with read-only inputs, redirected caches, and zero host secrets. | `vanguard/environment_runner.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` | `005` |
| `ADD` | `REQ-VG-017-04` | `REQ-VG-017` | `B` | The container runner shall reject recursive container launches, automatic image pulls, and silent native fallbacks under container policy. | `vanguard/environment_runner.py (new)` | `unit`, `security`, `resilience`, `Z3` `SMT` | `005` |
| `ADD` | `REQ-VG-017-05` | `REQ-VG-017` | `B` | The container runner shall propagate inner exits, classify runtime faults, retain partial diagnostics, and clean run-owned resources. | `vanguard/environment_runner.py (new)` | `unit`, `integration`, `resilience` | `005` |
| `ADD` | `REQ-VG-017-08` | `REQ-VG-017` | `B` | The environment stager shall verify input digests before disposable copies, preserve submodule metadata, and gate optional device access. | `vanguard/environment_workspace.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` | `005` |
| `ADD` | `REQ-VG-017-06` | `REQ-VG-017` | `B` | The environment comparator shall diff rule verdicts, proof outcomes, coverage counts, duration, and memory across candidate images. | `vanguard/environment_compare.py (new)` | `unit`, `integration`, `coverage` | `006` |
| `ADD` | `REQ-VG-017-07` | `REQ-VG-017` | `B` | The environment comparator shall classify proof regressions, verify rollback digests, and mark untested qualification lanes incomplete. | `vanguard/environment_compare.py (new)` | `unit`, `resilience`, `Z3` `SMT` | `006` |
| `ADD` | `REQ-VG-006-14` | `REQ-VG-006` | `C` | The CLI shall dispatch escape-check and rule-audit subcommands and exit non-zero on registry validation failures. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` | `007` |
| `ADD` | `REQ-VG-018` | None | `C` | Vanguard shall validate project-local defect escape records and audit machine-readable verification rule registries fail closed. | `vanguard/escape_registry.py (new)`, `vanguard/rule_registry.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `007` |
| `ADD` | `REQ-VG-018-01` | `REQ-VG-018` | `C` | The escape registry shall validate versioned escape schemas, immutable offline evidence links, and distinct pre-release or post-release classifications. | `vanguard/escape_registry.py (new)` | `unit`, `integration`, `coverage`, `Z3` `SMT` | `007` |
| `ADD` | `REQ-VG-018-02` | `REQ-VG-018` | `C` | The escape registry shall enforce lifecycle transitions, cause taxonomy codes, disposition rationales, and recurrence reopening without premature closure. | `vanguard/escape_registry.py (new)` | `unit`, `resilience`, `Z3` `SMT` | `007` |
| `ADD` | `REQ-VG-018-03` | `REQ-VG-018` | `C` | The escape registry shall reject duplicate identifiers, unknown obligation references, missing evidence, and closure under `ESC-UNKNOWN` cause. | `vanguard/escape_registry.py (new)` | `unit`, `resilience`, `fuzz`, `Z3` `SMT` | `007` |
| `MODIFY` | `REQ-VG-014-03` | `REQ-VG-014` | `C` | Vanguard shall render C++23 and Python starter manifests, models, sources, skill paths, and tests satisfying Vanguard gates. | `vanguard/project_init_templates.py (modified)` | `unit`, `integration`, `system`, `coverage`, `Z3` `SMT` | `008` |
| `ADD` | `REQ-VG-018-04` | `REQ-VG-018` | `C` | The rule registry shall store existing rule identifiers, owners, severity, applicability, implementation links, limitations, status, and origin. | `vanguard/rule_registry.py (new)` | `unit`, `integration`, `coverage` | `008` |
| `ADD` | `REQ-VG-018-05` | `REQ-VG-018` | `C` | The rule auditor shall verify bidirectional requirement, escape, and discovered fixture links while keeping identifier namespaces distinct. | `vanguard/rule_registry.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `008` |
| `ADD` | `REQ-VG-018-06` | `REQ-VG-018` | `C` | The rule auditor shall reject duplicate rule identifiers, unknown owners, invalid lifecycle transitions, and promoted rules lacking controls. | `vanguard/rule_registry.py (new)` | `unit`, `resilience`, `Z3` `SMT` | `008` |
| `ADD` | `REQ-VG-006-15` | `REQ-VG-006` | `D` | The CLI shall dispatch rule-test and assurance-history subcommands with rule selection, profile filtering, and fail-closed exits. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` | `009` |
| `ADD` | `REQ-VG-019` | None | `D` | Vanguard shall execute manifest-driven rule corpora, validate finding adjudications, recompute operational metrics, and govern rule promotions. | `vanguard/rule_corpus.py (new)`, `vanguard/adjudication.py (new)`, `vanguard/assurance_history.py (new)`, `vanguard/rule_promotion.py (new)` | `unit`, `integration`, `coverage`, `resilience`, `Z3` `SMT` | `009` |
| `ADD` | `REQ-VG-019-01` | `REQ-VG-019` | `D` | The corpus runner shall execute isolated manifest fixtures by rule and profile while matching expected diagnostics and locations. | `vanguard/rule_corpus.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `009` |
| `ADD` | `REQ-VG-019-02` | `REQ-VG-019` | `D` | The corpus auditor shall verify paired negative controls alongside legitimate examples and reject missing, duplicate, undiscovered, or empty fixtures. | `vanguard/rule_corpus.py (new)` | `unit`, `integration`, `resilience` | `009` |
| `ADD` | `REQ-VG-019-03` | `REQ-VG-019` | `D` | The adjudication store shall classify reviewed findings with reviewer, evidence, version, and date while keeping unresolved items separate. | `vanguard/adjudication.py (new)` | `unit`, `coverage`, `resilience` | `009` |
| `ADD` | `REQ-VG-019-04` | `REQ-VG-019` | `D` | The history store shall keep run observations immutable, deduplicate identical imports, and reject conflicting records order independently. | `vanguard/assurance_history.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `010` |
| `ADD` | `REQ-VG-019-05` | `REQ-VG-019` | `D` | The metrics engine shall compute eleven operational measures with numerators, denominators, SI units, and explicit unavailable ratios. | `vanguard/assurance_history.py (new)` | `unit`, `coverage`, `Z3` `SMT` | `010` |
| `ADD` | `REQ-VG-019-06` | `REQ-VG-019` | `D` | The promotion evaluator shall gate rule enforcement on applicability, paired controls, measured cost, resolved false positives, and consumer evidence. | `vanguard/rule_promotion.py (new)` | `unit`, `resilience`, `Z3` `SMT` | `010` |
| `ADD` | `REQ-VG-006-16` | `REQ-VG-006` | `E` | The CLI shall dispatch consumer-check and assurance-debt subcommands while returning non-zero status on incompatible overlays or expired mandatory exceptions. | `vanguard/cli.py (modified)` | `unit`, `smoke`, `integration`, `usability`, `accessibility` | `011` |
| `ADD` | `REQ-VG-020` | None | `E` | Vanguard shall compare pinned downstream consumers safely, compute advisory change impact, and audit owned assurance debt fail closed. | `vanguard/consumer_portfolio.py (new)`, `vanguard/change_impact.py (new)`, `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `system`, `resilience`, `Z3` `SMT` | `011` |
| `ADD` | `REQ-VG-020-01` | `REQ-VG-020` | `E` | The portfolio runner shall validate opt-in consumer manifests, execute disposable overlay snapshots, and preserve consumer worktrees and gitlinks unchanged. | `vanguard/consumer_portfolio.py (new)` | `unit`, `integration`, `security`, `resilience`, `Z3` `SMT` | `011` |
| `ADD` | `REQ-VG-020-02` | `REQ-VG-020` | `E` | The portfolio comparator shall classify pinned versus candidate findings, report unavailable consumers explicitly, and separate synthetic checks from operational metrics. | `vanguard/consumer_portfolio.py (new)` | `unit`, `integration`, `coverage`, `Z3` `SMT` | `011` |
| `ADD` | `REQ-VG-020-03` | `REQ-VG-020` | `E` | The impact analyser shall map repository diffs across models, code, proofs, tests, and consumers with explained dependency edges. | `vanguard/change_impact.py (new)` | `unit`, `integration`, `coverage` | `012` |
| `ADD` | `REQ-VG-020-04` | `REQ-VG-020` | `E` | The impact analyser shall keep selection advisory and fall back to all applicable gates on unresolved dependency edges. | `vanguard/change_impact.py (new)` | `unit`, `resilience`, `Z3` `SMT` | `012` |
| `ADD` | `REQ-VG-020-05` | `REQ-VG-020` | `E` | The debt auditor shall inventory waivers, exclusions, assumptions, open escapes, advisory findings, and stale evidence while preserving existing formats. | `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `coverage` | `012` |
| `ADD` | `REQ-VG-020-06` | `REQ-VG-020` | `E` | The debt auditor shall record owners, review dates, and dispositions while blocking readiness on expired mandatory exceptions without auto-renewal. | `vanguard/assurance_debt.py (new)` | `unit`, `integration`, `resilience`, `Z3` `SMT` | `012` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing implementation files. Run the mandatory verification sequence after each phase:

```bash
python3 -m unittest discover -s tests -v
python3 vanguard.py dag .
python3 vanguard.py ste100 .
python3 vanguard.py test-matrix . build
python3 vanguard.py code-standards .
python3 vanguard.py commit-report . --rev HEAD
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --init --staged --slug <phase-slug>
```
