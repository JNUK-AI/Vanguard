---
name: feature-requirements-capture
description: >-
  Walks the user through Vanguard-aligned requirements capture when adding a
  feature or improvement to an existing project: inspecting the repository
  baseline, capturing a brief change concept, decomposing impacted regions of
  effort, recording atomic "shall" requirement deltas, and saving a multi-phase
  plan at docs/plans/YYYY-MM-DD-<slug>/PLAN.md with phase files in
  phases/phase-***.MD. Use when planning a new feature, enhancement, refactor,
  or improvement on an existing codebase.
---

# Feature Requirements Capture

Guide the user through Vanguard-aligned requirements capture for a feature or improvement on an existing project. Save the resulting multi-phase plan first as an index at `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` and then as phase files in `docs/plans/YYYY-MM-DD-<slug>/phases/phase-***.MD`.

## Operating Rules

- Inspect the existing repository read-only before asking questions already answered by the codebase.
- Run one stage at a time. Ask focused questions and wait for user answers before advancing.
- Do not write `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` or any `phases/phase-***.MD` file until the user explicitly declares all requirements captured in Stage 4.
- Name the plan directory `docs/plans/YYYY-MM-DD-<slug>/` with today's ISO date (no time) and a kebab-case `<slug>`.
- Preserve exact uppercase `.MD` extensions for phase files (`phases/phase-001.MD`, `phases/phase-002.MD`, and so on).
- Write all prose, requirements, plans, and diagrams in British English with metric `SI` units (`ms`, `s`, `KiB`, `MiB`, `m`, `kg`, `Hz`).
- Apply `ASD-STE100` clarity and brownfield change rules from [impact-and-change-checklist.md](./references/impact-and-change-checklist.md).

## Workflow

### Stage 1 — Baseline Inspection and Brief Feature Concept

Inspect the existing repository read-only first:

- Read `vanguard.toml` and `AGENTS.md` to confirm project profile, active gates, and conventions.
- Read `models/sysml/*.sysml` to catalogue existing `REQ-*` IDs, highest allocated ID numbers, and module `DAG` edges.
- Read `verification/TCB.md` and check test targets under `tests/` (or configured test directories).

Then ask focused questions to confirm:

1. Feature or improvement title, kebab-case `<slug>`, and change type (`feature`, `enhancement`, `refactor`, `performance`, `security`, or `deprecation`).
2. Problem statement, motivation, and desired outcome in two to four sentences.
3. Affected callers, downstream consumers, and backwards-compatibility or opt-in policy.
4. Key constraints (`SI` performance and memory budgets, safety or security invariants, `TCB` impact) and explicit non-goals.
5. Target plan directory `docs/plans/YYYY-MM-DD-<slug>/`.

Present a concise Baseline Snapshot and Feature Concept Brief table. Obtain explicit confirmation before Stage 2.

### Stage 2 — Break the Change into Distinct Regions of Effort and Impact

Decompose the change into distinct, non-overlapping regions of effort and impact:

1. Propose a mutually exclusive, collectively exhaustive region list separating new capabilities, modified existing subsystems, interface or compatibility boundaries, migration steps, and verification or regression gates.
2. Map each region to:
   - Existing owning files and `SysML` architecture components or `DAG` boundaries.
   - Impacted existing `REQ-*` IDs marked `MODIFY` or `DEPRECATE`.
   - New `REQ-<PREFIX>-NNN` or `REQ-<PREFIX>-NNN-MM` ranges allocated strictly above existing IDs.
3. Exclude overlapping responsibilities and note explicit out-of-scope boundaries for each region.
4. Ask the user to add, split, merge, rename, or remove regions.
5. Record the finalised region list and obtain explicit confirmation before Stage 3.

### Stage 3 — Capture Requirements Region by Region

Iterate through each confirmed region one by one. Display progress across regions (for example, `Region 2 of 4`).

For each region:

1. Ask focused questions covering functional behaviour, interaction with existing behaviour, edge cases, backwards compatibility and opt-in defaults, migration or rollback behaviour, failure modes, `SI` budgets, `TCB` changes, and verification or regression strategy.
2. Tag every requirement with an explicit Change Action:
   - `ADD`: new atomic requirement with a fresh unused ID.
   - `MODIFY`: updated existing requirement recording both prior wording and new `shall` statement.
   - `DEPRECATE`: retired existing requirement recording migration path, affected `@satisfies` bindings, and affected tests.
3. Apply Vanguard granularity rules from [impact-and-change-checklist.md](./references/impact-and-change-checklist.md):
   - Use a parent requirement (`REQ-<PREFIX>-NNN`) decomposed into at least two leaf requirements (`REQ-<PREFIX>-NNN-MM`), or a standalone leaf when indivisible.
   - Write each `ADD` or `MODIFY` requirement as one active `shall` sentence of at most 25 words, with at most 2 conjunctions and zero `and/or`.
   - Use British English and metric `SI` units. Omit forbidden modals, passive auxiliaries, contractions, and Latin abbreviations.
   - Bound each leaf to at most one implementation file or component and at most ten symbols, accounting for existing `@satisfies` bindings in modified files.
4. Record for each leaf requirement: Change Action, Requirement ID, Parent ID (or `standalone`), normative `shall` statement (plus prior wording for `MODIFY`), target file (`new` or `modified`), verification categories from the 11 Vanguard disciplines plus formal proofs and regression suites, and rationale.
5. Present the region delta table to the user. Confirm the region is complete before advancing to the next region.

### Stage 4 — Review, Impact Audit, and Explicit Capture Completion Gate

Present the full consolidated delta catalogue across all regions.

1. Run a quality and regression audit across every requirement:
   - One sentence per requirement, at most 25 words, and exactly one `shall` for every `ADD` and `MODIFY`.
   - At most 2 conjunctions and zero `and/or`.
   - Zero ID collisions with existing `models/sysml/*_requirements.sysml` IDs.
   - Acyclic parent-child decomposition with at least two children per parent.
   - Acyclic module `DAG` edges in `models/sysml/*_architecture.sysml`.
   - Bounded leaf fan-out (`<= 1` file and `<= 10` symbols) checked against existing symbols in modified files.
   - Backwards-compatibility and downstream consumer constraints preserved.
   - British English spelling, metric `SI` units, and zero orphan requirements.
2. Fix any defect before asking for lock-off.
3. Present a concise summary table showing region count, `ADD` / `MODIFY` / `DEPRECATE` counts, impacted files, and verification coverage.
4. Ask the user to either:
   - Explicitly declare that all requirements are captured and approve plan generation, or
   - Add, revise, or remove regions or requirements before locking capture.

**Hard Gate:** Stop and wait. Do not create `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` or any file under `phases/` until the user explicitly declares all requirements captured.

### Stage 5 — Save the Multi-Phase Plan

After the user declares all requirements captured, group all requirement deltas into ordered, dependency-respecting phases. Sequence phases from Model-First `SysML` updates, through safe incremental implementation and compatibility wiring, to formal verification, regression checks, and commit report readiness.

Read [feature-plan-templates.md](./references/feature-plan-templates.md) before writing files. Save files in this exact sequence under `<project-root>/docs/plans/YYYY-MM-DD-<slug>/`:

1. **First**, write `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` as the master index. Include:
   - Feature metadata table (title, slug, change type, date, baseline commit or tag, counts).
   - Concept brief, baseline context, compatibility policy, `SI` constraints, and non-goals.
   - Regions of effort and impact matrix.
   - Mermaid `flowchart LR` phase dependency diagram.
   - Ordered Phase Index linking to `./phases/phase-001.MD`, `./phases/phase-002.MD`, and so on.
   - Complete Master Requirements Delta Registry with Change Action (`ADD`, `MODIFY`, `DEPRECATE`).
   - Model-First and Vanguard verification handoff commands.
2. **Second**, write each phase file at `docs/plans/YYYY-MM-DD-<slug>/phases/phase-NNN.MD` using a zero-padded three-digit index and uppercase `.MD` extension (`phase-001.MD`, `phase-002.MD`, and so on). Include:
   - Navigation links back to `../PLAN.md` and adjacent phases.
   - Phase metadata, objective, and entry criteria.
   - Covered regions and verbatim `ADD`, `MODIFY` (before and after wording), and `DEPRECATE` requirements.
   - Model-First `SysML` v2 and `TCB.md` deltas.
   - Implementation work packages separating new and modified files, symbol counts (`<= 10` per leaf), and `@satisfies` updates.
   - Verification, formal proof, and existing regression matrix plan.
   - Risks, mitigations, rollback strategy, and exit criteria checklist.

### Stage 6 — Validate Output and Offer Execution Handoff

Validate the generated plan immediately after writing:

1. Confirm `docs/plans/YYYY-MM-DD-<slug>/PLAN.md` exists as the master index.
2. Confirm every phase link in `PLAN.md` resolves to an existing `phases/phase-NNN.MD` file with uppercase `.MD`.
3. Confirm every captured `ADD`, `MODIFY`, and `DEPRECATE` leaf requirement appears in `PLAN.md` and in at least one `phases/phase-NNN.MD` file (zero orphan deltas).
4. Confirm zero ID collisions exist against `models/sysml/*_requirements.sysml`.
5. Confirm every `ADD` and `MODIFY` requirement meets Vanguard granularity (`1` sentence, `<= 25` words, single `shall`, British English, metric `SI` units).

Report the saved file paths and validation results. Then offer to begin Phase 001:

- Apply Model-First edits in `models/sysml/*.sysml` before modifying source files.
- Run `python3 vanguard.py ste100 .`, `python3 vanguard.py code-standards .`, `python3 vanguard.py test-matrix . build`, and `python3 vanguard.py sysml-verify . build`.
- Scaffold the commit engineering report with `python3 vanguard.py commit-report . --init --staged --slug <slug>`.
