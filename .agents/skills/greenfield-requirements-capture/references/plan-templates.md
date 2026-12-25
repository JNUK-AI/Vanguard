# Plan File Templates

Use these templates in Stage 5. Write `PLAN.md` first as the master index, then write each `phases/phase-NNN.MD` file using a zero-padded three-digit index and uppercase `.MD` extension.

Keep all prose in British English with metric `SI` units. Omit forbidden modals, contractions, passive auxiliaries, and Latin abbreviations.

---

## Template A — `PLAN.md` (Master Plan Index)

````markdown
# <Project Name> — Multi-Phase Implementation Plan

## Metadata

| Field | Value |
| :--- | :--- |
| Project Name | `<Project Name>` |
| Slug | `<slug>` |
| Requirement Prefix | `REQ-<PREFIX>` |
| Target Profile | `<cpp23 | python | other>` |
| Date | `<YYYY-MM-DD>` |
| Capture Status | `LOCKED` |
| Total Regions | `<N>` |
| Total Leaf Requirements | `<M>` |
| Total Phases | `<P>` |

## Concept Brief

<Two to four crisp active sentences stating the problem and core mission.>

### Target Users and Runtime Environment

- **Users:** <Primary users or downstream systems.>
- **Runtime:** <Operating system, hardware class, compiler or interpreter version.>

### Constraints (`SI` Units)

- <Latency, throughput, memory, storage, power, or mass budget in metric `SI` units.>
- <Safety, security, or regulatory constraint.>

### Explicit Non-Goals

- <Out-of-scope item 1.>
- <Out-of-scope item 2.>

## Regions of Effort

| Region ID | Title | Responsibility Boundary | Parent Range | Leaf Count |
| :--- | :--- | :--- | :--- | :--- |
| `R1` | `<Region Title>` | `<Bounded responsibility>` | `REQ-<PREFIX>-001`..`REQ-<PREFIX>-002` | `<count>` |
| `R2` | `<Region Title>` | `<Bounded responsibility>` | `REQ-<PREFIX>-003` | `<count>` |

## Phase Dependency Graph

```mermaid
flowchart LR
    P001["Phase 001: Foundation and Models"] --> P002["Phase 002: Core Domain"]
    P002 --> P003["Phase 003: Interfaces and Integration"]
    P003 --> P004["Phase 004: Verification and Release"]
```

## Phase Index

| Phase | Title | Link | Covered Regions | Assigned Requirements | Depends On |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `001` | `<Title>` | [Phase 001: <Title>](./phases/phase-001.MD) | `R1` | `REQ-<PREFIX>-001-01`, `REQ-<PREFIX>-001-02` | None |
| `002` | `<Title>` | [Phase 002: <Title>](./phases/phase-002.MD) | `R2` | `REQ-<PREFIX>-002-01`, `REQ-<PREFIX>-002-02` | `001` |

## Master Requirements Traceability Registry

| Requirement ID | Parent | Region | Normative `shall` Statement | Target File | Verification | Phase |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-<PREFIX>-001-01` | `REQ-<PREFIX>-001` | `R1` | `<One active shall sentence, <= 25 words.>` | `<path/to/file>` | `unit`, `coverage` | `001` |
| `REQ-<PREFIX>-001-02` | `REQ-<PREFIX>-001` | `R1` | `<One active shall sentence, <= 25 words.>` | `<path/to/file>` | `integration`, `Z3` | `001` |

## Optional Vanguard Bootstrap and Model-First Handoff

```bash
# Bootstrap target repository with uniform Vanguard standards and hooks
python3 vanguard.py init-project <target-dir> --profile <cpp23|python> --install-hooks

# Verify formal models, traceability, style, and tests after scaffolding
python3 vanguard.py ste100 <target-dir>
python3 vanguard.py code-standards <target-dir>
python3 vanguard.py sysml-verify <target-dir> build
```

Translate the Master Requirements Traceability Registry into:

- `models/sysml/<slug>_requirements.sysml`
- `models/sysml/<slug>_architecture.sysml` (mandatory for `cpp23` `DAG` checks)
- `models/sysml/<slug>_verification.sysml`
````

---

## Template B — `phases/phase-NNN.MD` (Individual Phase Specification)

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
| Assigned Leaf Requirements | `<REQ-... list>` |
| Status | `PLANNED` |

## Objective

<One to three crisp active sentences stating the concrete deliverable and outcome of this phase.>

## Entry Criteria

- <Prerequisite phase exit criteria verified.>
- <Required toolchains, schemas, or specifications ready.>

## Regions and Assigned Requirements

| Requirement ID | Parent | Region | Verbatim `shall` Statement | Target File | Verification |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `REQ-<PREFIX>-NNN-01` | `REQ-<PREFIX>-NNN` | `R1` | `<Exact statement copied from PLAN.md.>` | `<path/to/file>` | `unit`, `coverage` |

## Model-First and `SysML` v2 Deliverables

Update `SysML` v2 models before writing implementation code:

- `models/sysml/<slug>_requirements.sysml`: Add `requirement def` blocks with direct `doc /* ... */` text and `@NormativeRef` tags for every assigned requirement.
- `models/sysml/<slug>_architecture.sysml`: Define module parts, ports, actions, and allowed dependency DAG edges (wire every definition to a usage).
- `models/sysml/<slug>_verification.sysml`: Add `@VerificationTrace` links binding each leaf requirement to implementation file, proof harness, and test target.

## Implementation Work Packages

Each leaf requirement targets at most one implementation file and at most ten symbols. Respect Clean Code limits (`<= 50` lines per function, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) and `MISRA C++:2023` rules for `cpp23` projects.

| Work Package | Requirement ID | Target File | Planned Symbols (`<= 10`) | Key Implementation Notes |
| :--- | :--- | :--- | :--- | :--- |
| `WP-<NNN>-01` | `REQ-<PREFIX>-NNN-01` | `<path/to/file>` | `<SymbolA>`, `<SymbolB>` | Add `@satisfies REQ-<PREFIX>-NNN-01` to every top-level symbol docstring. |

## Verification and Testing Matrix Plan

| Discipline / Gate | Target / Command | Bound Requirements | Pass Criterion |
| :--- | :--- | :--- | :--- |
| `unit` | `<test suite>` | `REQ-<PREFIX>-NNN-01` | Non-zero executed tests, zero failures. |
| `integration` | `<integration suite>` | `REQ-<PREFIX>-NNN-02` | All interfaces verified end to end. |
| `coverage` | `<coverage command>` | All phase leaves | Meets configured line, function, and branch floors. |
| `ste100` | `python3 vanguard.py ste100 .` | Docs, models, code | Zero style, British English, or `SI` unit violations. |
| `code-standards` | `python3 vanguard.py code-standards .` | Implementation files | Zero Clean Code or `MISRA C++:2023` violations. |
| Formal Proof (`Z3` / `TLA+` / `ESBMC`) | `<proof path or N/A with rationale>` | `<stateful REQ IDs>` | Soundness `unsat`, valid model `sat`, relaxed-guard mutant `sat` (or vacuity probe failure for `BMC`). |
| `sysml-verify` | `python3 vanguard.py sysml-verify . build` | All phase leaves | Zero orphan code and green self-verification report. |
| Commit Report | `docs/reports/commits/YYYY-MM-DD-<slug>.md` | Phase commit | Executive Summary, Mermaid and SVG visuals, LaTeX maths. |

Record explicit waivers with rationale for any of the 11 testing disciplines (`unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, `accessibility`) not executed in this phase.

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| `<Specific technical or verification risk>` | `<High | Medium | Low>` | `<Concrete preventive action>` |

## Exit Criteria Checklist

- [ ] `SysML` v2 models updated and valid for all assigned requirements.
- [ ] Every implementation file and top-level symbol carries `@satisfies REQ-<PREFIX>-...` bindings.
- [ ] All planned testing matrix gates pass with non-zero executed tests (or explicit waivers recorded).
- [ ] `ste100`, `code-standards`, and `sysml-verify` pass with exit code `0`.
- [ ] Phase commit engineering report saved at `docs/reports/commits/YYYY-MM-DD-<slug>.md` (when substantive).
````
