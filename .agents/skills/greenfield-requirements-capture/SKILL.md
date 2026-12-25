---
name: greenfield-requirements-capture
description: >-
  Walks the user through Vanguard-aligned requirements capture for a greenfield
  project: first defining the brief concept, then decomposing into distinct
  regions of effort to capture granular "shall" requirements, and finally saving
  a multi-phase implementation plan indexed at PLAN.md with phase files in
  phases/phase-***.MD. Use when starting a new project, scoping greenfield
  requirements, or creating a phased PLAN.md from scratch.
---

# Greenfield Requirements Capture

Guide the user through structured, Vanguard-aligned requirements capture for a greenfield project. Save the resulting multi-phase plan first as an index at `PLAN.md` and then as phase files in `phases/phase-***.MD`.

## Operating Rules

- Run one stage at a time. Ask focused questions and wait for user answers before advancing.
- Do not write `PLAN.md` or any `phases/phase-***.MD` file until the user explicitly declares all requirements captured in Stage 4.
- Confirm the target output directory for `PLAN.md` and `phases/phase-***.MD`. Default to the greenfield project root.
- Write all prose, requirements, plans, and diagrams in British English with metric `SI` units (`ms`, `s`, `KiB`, `MiB`, `m`, `kg`, `Hz`).
- Apply `ASD-STE100` clarity and Vanguard requirement granularity rules from [vanguard-requirements-checklist.md](./references/vanguard-requirements-checklist.md).
- Preserve exact uppercase `.MD` extensions for phase files (`phases/phase-001.MD`, `phases/phase-002.MD`, and so on).

## Workflow

### Stage 1 — Capture the Overall Brief Concept

Elicit and confirm a concise concept brief before proposing any architecture or requirements:

1. Ask for the project name, normalised lowercase slug, and requirement prefix (`REQ-<PREFIX>-NNN`).
2. Ask for the problem statement and core mission in two to four sentences.
3. Ask for target users, runtime environment, and target language or Vanguard profile (`cpp23`, `python`, or other).
4. Ask for key constraints (performance and memory budgets in metric `SI` units, safety, security, compliance) and explicit non-goals.
5. Confirm the target output directory for `PLAN.md` and `phases/phase-***.MD`.

Present the consolidated Concept Brief back to the user in a short table. Obtain explicit confirmation before Stage 2.

### Stage 2 — Break the Concept into Distinct Regions of Effort

Decompose the confirmed concept into distinct, non-overlapping regions of effort or solution areas:

1. Propose a mutually exclusive, collectively exhaustive list of regions tailored to the concept. Typical regions include Core Domain Logic, Interfaces (`CLI` or `API`), Persistence and Data, Formal Verification and Testing Matrix, and Build, Packaging, and Operations.
2. Assign each region a short title, a clear boundary of responsibility, and a parent requirement range (`REQ-<PREFIX>-001`, `REQ-<PREFIX>-002`, and so on).
3. Exclude overlapping responsibilities and note explicit out-of-scope boundaries for each region.
4. Ask the user to add, split, merge, rename, or remove regions.
5. Record the finalised region list and obtain explicit confirmation before Stage 3.

### Stage 3 — Capture Requirements Region by Region

Iterate through each confirmed region one by one. Display progress across regions (for example, `Region 2 of 5`).

For each region:

1. Ask focused questions covering functional behaviour, input and output boundaries, error and failure modes, interfaces, quantitative `SI` budgets, security or safety invariants, and verification methods.
2. Convert raw user statements into atomic Vanguard requirements following [vanguard-requirements-checklist.md](./references/vanguard-requirements-checklist.md):
   - Use a parent requirement (`REQ-<PREFIX>-NNN`) decomposed into at least two leaf requirements (`REQ-<PREFIX>-NNN-MM`), or a standalone leaf when indivisible.
   - Write each requirement as one active `shall` sentence of at most 25 words, with at most 2 conjunctions and zero `and/or`.
   - Use British English and metric `SI` units. Omit forbidden modals, passive auxiliaries, contractions, and Latin abbreviations.
   - Bound each leaf to at most one implementation file or component and at most ten symbols.
3. Record for each leaf requirement:
   - Requirement ID (`REQ-<PREFIX>-NNN-MM` or standalone `REQ-<PREFIX>-NNN`).
   - Parent ID (or `standalone`).
   - Normative `shall` statement.
   - Target file or component path.
   - Verification category from the 11 Vanguard testing disciplines (`unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, `accessibility`) plus formal methods (`Z3` `SMT`, `TLA+`, `ESBMC`) where applicable.
   - Normative source or rationale.
4. Present the region table to the user. Confirm the region is complete before advancing to the next region.

### Stage 4 — Review and Explicit Capture Completion Gate

Present the full consolidated catalogue of all regions and captured requirements.

1. Run a quality audit across every requirement:
   - One sentence per requirement, at most 25 words, and exactly one `shall`.
   - At most 2 conjunctions and zero `and/or`.
   - Acyclic parent-child decomposition with at least two children per parent.
   - Bounded leaf fan-out (`<= 1` file and `<= 10` symbols per leaf).
   - British English spelling, metric `SI` units, and zero orphan requirements.
2. Fix any defect before asking for lock-off.
3. Present a concise summary table showing region count, parent count, leaf count, and verification coverage.
4. Ask the user to either:
   - Explicitly declare that all requirements are captured and approve plan generation, or
   - Add, revise, or remove regions or requirements before locking capture.

**Hard Gate:** Stop and wait. Do not create `PLAN.md` or any file under `phases/` until the user explicitly declares all requirements captured.

### Stage 5 — Save the Multi-Phase Plan

After the user declares all requirements captured, group all requirements into ordered, dependency-respecting phases. Typically order phases from Model-First foundation and scaffolding, through core domains, interfaces, integration, formal verification and hardening, to release readiness.

Read [plan-templates.md](./references/plan-templates.md) before writing files. Save files in this exact sequence:

1. **First**, write `<target-root>/PLAN.md` as the master index. Include:
   - Project metadata table.
   - Executive concept brief, `SI` constraints, and non-goals.
   - Regions of effort summary table.
   - Complete Master Requirements Traceability Registry mapping every `REQ-*` ID to its parent, region, verbatim `shall` statement, target file, verification method, and assigned phase.
   - Mermaid `flowchart LR` phase dependency diagram.
   - Ordered Phase Index linking to `./phases/phase-001.MD`, `./phases/phase-002.MD`, and so on.
   - Optional Vanguard bootstrap and `SysML` v2 handoff commands.
2. **Second**, write each phase file at `<target-root>/phases/phase-NNN.MD` using a zero-padded three-digit index and uppercase `.MD` extension (`phase-001.MD`, `phase-002.MD`, and so on). Include:
   - Navigation links back to `../PLAN.md` and adjacent phases.
   - Phase metadata, objective, and entry criteria.
   - Covered regions and verbatim assigned `REQ-*` `shall` statements.
   - Model-First `SysML` v2 deliverables (`models/sysml/<slug>_requirements.sysml`, `_architecture.sysml`, and `_verification.sysml`).
   - Concrete implementation work packages bounded to `<= 1` file and `<= 10` symbols per leaf, aligned with Clean Code and `MISRA C++:2023` or Python limits.
   - Verification and testing matrix gates covering the assigned disciplines and formal proofs.
   - Risks, mitigations, and exit criteria checklist.

### Stage 6 — Validate Output and Offer Vanguard Handoff

Validate the generated plan immediately after writing:

1. Confirm `<target-root>/PLAN.md` exists as the master index.
2. Confirm every phase link in `PLAN.md` resolves to an existing `phases/phase-NNN.MD` file with uppercase `.MD`.
3. Confirm every captured leaf `REQ-*` ID appears in `PLAN.md` and in at least one `phases/phase-NNN.MD` file (zero orphan requirements).
4. Confirm every requirement statement meets Vanguard granularity (`1` sentence, `<= 25` words, single `shall`, British English, metric `SI` units).

Report the saved file paths and validation results. Then offer these optional next steps:

- Bootstrap the new repository with `python3 vanguard.py init-project <dir> --profile cpp23|python --install-hooks`.
- Translate the requirement registry into `models/sysml/<slug>_requirements.sysml`, `models/sysml/<slug>_architecture.sysml`, and `models/sysml/<slug>_verification.sysml`.
- Run `python3 vanguard.py sysml-verify <dir> build` after scaffolding the initial `SysML` v2 models.
