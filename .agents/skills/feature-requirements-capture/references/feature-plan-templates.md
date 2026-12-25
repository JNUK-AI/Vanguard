# Feature Plan File Templates

Use these templates in Stage 5. Write `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` first as the master index, then write each `docs/plans/YYYY-MM-DD-<slug>/phases/phase-NNN.MD` file using a zero-padded three-digit index and uppercase `.MD` extension.

Keep all prose in British English with metric `SI` units. Omit forbidden modals, contractions, passive auxiliaries, and Latin abbreviations.

---

## Template A — `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` (Master Feature Plan Index)

````markdown
# <Feature Title> — Multi-Phase Change Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Feature Title | `<Feature Title>` |
| Slug | `<slug>` |
| Change Type | `<feature | enhancement | refactor | performance | security | deprecation>` |
| Date | `<YYYY-MM-DD>` |
| Baseline Commit / Tag | `<commit hash or tag>` |
| Capture Status | `LOCKED` |
| Total Regions | `<N>` |
| Requirement Deltas | `ADD: <A>, MODIFY: <M>, DEPRECATE: <D>` |
| Total Phases | `<P>` |

## Concept Brief

<Two to four crisp active sentences stating the problem, motivation, and desired outcome.>

### Baseline Context and Compatibility Policy

- **Existing Subsystems Affected:** <Modules, APIs, CLI commands, or configuration tables.>
- **Downstream Consumers:** <External callers, Git-submodule consumers, or saved schemas.>
- **Compatibility Policy:** <Backwards-compatible, opt-in flag, migration window, or breaking change rationale.>
- **`TCB` Impact:** <None, or exact files added or updated in `verification/TCB.md`.>

### Constraints (`SI` Units)

- <Latency, throughput, memory, storage, power, or mass budget in metric `SI` units.>
- <Safety, security, or regulatory constraint.>

### Explicit Non-Goals

- <Out-of-scope item 1.>
- <Out-of-scope item 2.>

## Regions of Effort and Impact Matrix

| Region ID | Title | Owning Files / Components | Impacted Existing IDs | New ID Range | Delta Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `R1` | `<Region Title>` | `<path/to/file>` | `<REQ-... or None>` | `REQ-<PREFIX>-NNN` | `<count>` |
| `R2` | `<Region Title>` | `<path/to/file>` | `<REQ-...>` | `<range or None>` | `<count>` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Model-First Deltas"] --> P002["Phase 002: Core Implementation"]
    P002 --> P003["Phase 003: Integration and Compatibility"]
    P003 --> P004["Phase 004: Verification and Report"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Deltas | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | `<Title>` | [Phase 001: <Title>](./phases/phase-001.MD) | `R1` | `REQ-<PREFIX>-NNN-01` | None |
| `002` | `<Title>` | [Phase 002: <Title>](./phases/phase-002.MD) | `R2` | `REQ-<PREFIX>-MMM-01` | `001` |

## Master Requirements Delta Registry

| Action | Requirement ID | Parent | Region | Normative `shall` Statement | Target File (`new`/`modified`) | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ADD` | `REQ-<PREFIX>-NNN-01` | `REQ-<PREFIX>-NNN` | `R1` | `<One active shall sentence, <= 25 words.>` | `<path> (new)` | `unit`, `coverage` | `001` |
| `MODIFY` | `REQ-<PREFIX>-MMM-01` | `REQ-<PREFIX>-MMM` | `R2` | `<Updated active shall sentence, <= 25 words.>` | `<path> (modified)` | `integration`, `regression` | `002` |
| `DEPRECATE` | `REQ-<PREFIX>-KKK-01` | `REQ-<PREFIX>-KKK` | `R2` | `<Retirement note and migration target.>` | `<path> (modified)` | `integration` | `002` |

## Model-First and Vanguard Verification Handoff

Update `models/sysml/*.sysml` before editing source files. Then run:

```bash
python3 vanguard.py ste100 .
python3 vanguard.py code-standards .
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py commit-report . --init --staged --slug <slug>
```
````

---

## Template B — `docs/plans/YYYY-MM-DD-<slug>/phases/phase-NNN.MD` (Individual Feature Phase Specification)

````markdown
# Phase <NNN>: <Phase Title>

[Back to Plan Index](../PLAN.md) | Previous: [Phase <NNN-1>](./phase-<NNN-1>.MD) | Next: [Phase <NNN+1>](./phase-<NNN+1>.MD)

## Metadata

| Field | Value |
| :--- | :--- |
| Phase | `<NNN>` |
| Title | `<Phase Title>` |
| Covered Regions | `<R1, R2>` |
| Prerequisite Phases | `<None | 001>` |
| Assigned Requirement Deltas | `<REQ-... list>` |
| Status | `PLANNED` |

## Objective

<One to three crisp active sentences stating the concrete incremental change and outcome.>

## Entry Criteria

- <Prerequisite phase exit criteria verified.>
- <Baseline tests and `sysml-verify` green before starting edits.>

## Regions and Requirement Deltas

### Added Requirements (`ADD`)

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-<PREFIX>-NNN-01` | `REQ-<PREFIX>-NNN` | `R1` | `<Exact statement copied from PLAN.md.>` | `<path> (new)` | `unit`, `coverage` |

### Modified Requirements (`MODIFY`)

| Requirement ID | Prior Wording | Updated `shall` Statement | Compatibility Impact |
| :--- | :--- | :--- | :--- |
| `REQ-<PREFIX>-MMM-01` | `<Exact prior SysML doc text.>` | `<Exact updated statement copied from PLAN.md.>` | `<Opt-in / compatible / migration>` |

### Deprecated Requirements (`DEPRECATE`)

| Requirement ID | Migration Path | Removed `@satisfies` Bindings | Affected Tests |
| :--- | :--- | :--- | :--- |
| `REQ-<PREFIX>-KKK-01` | `<Replacement ID or config flag>` | `<symbol list>` | `<test list>` |

## Model-First `SysML` v2 and `TCB` Deltas

Apply these model updates before editing implementation files:

- `models/sysml/<slug>_requirements.sysml`: Add, update, or retire `requirement def` blocks with direct `doc /* ... */` text and `@NormativeRef`.
- `models/sysml/<slug>_architecture.sysml`: Update parts, ports, actions, and `DAG` edges (keep the graph strictly acyclic and wire every definition to a usage).
- `models/sysml/<slug>_verification.sysml`: Update `@VerificationTrace` entries for every added, modified, or retired leaf requirement.
- `verification/TCB.md`: `<No change, or exact TCB_FILE updates keeping strict_tcb_paths valid.>`

## Implementation Work Packages

Respect Clean Code limits (`<= 50` lines per function, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity), `MISRA C++:2023` rules for C++23 code, and bounded leaf fan-out (`<= 1` file and `<= 10` symbols per leaf, counting existing symbols).

| Work Package | Action / Requirement ID | Target File (`new`/`modified`) | Planned Symbols (`<= 10` total) | `@satisfies` Updates |
| :--- | :--- | :--- | :--- | :--- |
| `WP-<NNN>-01` | `ADD REQ-<PREFIX>-NNN-01` | `<path> (new)` | `<SymbolA>`, `<SymbolB>` | Add `@satisfies REQ-<PREFIX>-NNN-01` to every top-level symbol. |
| `WP-<NNN>-02` | `MODIFY REQ-<PREFIX>-MMM-01` | `<path> (modified)` | `<ExistingSym>` + `<NewSym>` | Retain existing tag; verify total symbols `<= 10`. |

## Verification, Formal Proof, and Regression Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `<new or updated tests>` | `REQ-<PREFIX>-NNN-01` | Non-zero executed tests, zero failures. |
| `regression` | `<existing test suites>` | Impacted baseline IDs | Zero regressions in existing behaviour. |
| `integration` | `<integration suite>` | `REQ-<PREFIX>-MMM-01` | Downstream caller contracts preserved. |
| `coverage` | `<coverage command>` | All phase leaves | Meets line, function, and branch floors. |
| `ste100` | `python3 vanguard.py ste100 .` | Docs, models, code | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | New and modified files | Zero Clean Code or `MISRA C++:2023` violations. |
| Formal Proof (`Z3` / `TLA+` / `ESBMC`) | `<proof path or N/A with rationale>` | `<stateful REQ IDs>` | Soundness `unsat`, valid model `sat`, relaxed-guard mutant `sat` (or vacuity probe failure for `BMC`). |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All repository leaves | Zero orphan code and green self-verification report. |
| Commit Report | `docs/reports/commits/YYYY-MM-DD-<slug>.md` | Phase commit | Executive Summary, Mermaid and SVG visuals, LaTeX maths. |

Record explicit waivers with rationale for any of the 11 testing disciplines (`unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, `accessibility`) not executed in this phase.

## Risks, Mitigations, and Rollback Strategy

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `<Regression, compatibility, or proof risk>` | `<High | Medium | Low>` | `<Preventive control>` |

- **Rollback Strategy:** <Exact revert or feature-flag disable steps if verification or integration fails.>

## Exit Criteria Checklist

- [ ] `SysML` v2 model deltas and `TCB.md` (if changed) updated first and validated.
- [ ] Every new and modified implementation file satisfies `@satisfies` bindings and `<= 10` symbols per leaf.
- [ ] All new tests and existing regression suites pass with non-zero executed tests.
- [ ] `ste100`, `code-standards`, `test-matrix`, and `sysml-verify` pass with exit code `0`.
- [ ] Commit engineering report saved at `docs/reports/commits/YYYY-MM-DD-<slug>.md` (when substantive).
````
