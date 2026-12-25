# Brownfield Impact and Change Checklist

Use this reference during Stages 1 to 6 of `feature-requirements-capture`. Rules align with `vanguard.toml`, `rules/VERIFICATION_RULES.md`, and `rules/CODING_STANDARDS.md`.

## 1. Baseline Inspection Checklist (Read-Only Before Stage 1 Questions)

Inspect these repository artefacts before questioning the user:

- **`vanguard.toml`:** Note active gates, `impl_roots`, `granularity`, `ste100`, `code_standards`, `testing.gates`, and `commit_report` settings.
- **`AGENTS.md`:** Note repository rules, ownership map, mandatory commands, and existing skills.
- **`models/sysml/*_requirements.sysml`:** Record existing `REQ-*` IDs and highest allocated numbers to prevent ID collisions.
- **`models/sysml/*_architecture.sysml`:** Record component hierarchy and allowed `DAG` edges.
- **`models/sysml/*_verification.sysml`:** Record existing `@VerificationTrace` status, proofs, and test bindings.
- **`verification/TCB.md`:** Record current `TCB_FILE` entries (`strict_tcb_paths = true` rejects stale entries).
- **Existing tests:** Identify unit, integration, system, and fuzz suites covering impacted subsystems.

## 2. Requirement Delta Rules (`ADD`, `MODIFY`, `DEPRECATE`)

- **Fresh IDs for `ADD`:** Allocate new IDs strictly above the highest existing requirement number in `models/sysml/*_requirements.sysml`.
- **No ID reuse:** Never reassign a retired requirement ID to a different capability.
- **Explicit prior wording for `MODIFY`:** Record the exact prior `SysML` `doc` sentence alongside the updated `shall` sentence.
- **Explicit migration for `DEPRECATE`:** Record the replacement ID or configuration path, affected `@satisfies` tags, and affected tests.
- **Parent-child count:** Keep at least `2` active leaf children under every parent requirement. Convert an orphan child to a standalone leaf if a sibling is retired.
- **Existing symbol budget:** Count existing `@satisfies` symbols in modified files so each leaf remains within `<= 1` file and `<= 10` symbols.
- **Citation bijection:** Update `@NormativeRef` and `@VerificationTrace` entries together whenever a requirement is added, modified, or retired.

## 3. Compatibility, `DAG`, and `TCB` Guardrails

- **Downstream compatibility:** Preserve existing public interfaces, normative files (`sysml/vanguard_normative.sysml`, `cmake/VanguardGates.cmake`), and opt-in defaults for external Git-submodule consumers.
- **Acyclic module `DAG`:** Never introduce a cyclic dependency in `models/sysml/*_architecture.sysml`. Confirm every `part`, `port`, and `action` definition is wired to a usage.
- **Minimal `TCB`:** Keep `verification/TCB.md` accurate and minimal. Remove stale `TCB_FILE` entries in the same phase that removes or moves the file.
- **Clean Code and `MISRA C++:2023`:** Keep new and modified functions within `<= 50` lines, `<= 5` parameters, `<= 4` nesting levels, and `<= 12` cyclomatic complexity. Mirror C++23 directories with namespaces (`MISRA-M23-022`). Mark unavoidable C++23 conflicts with `// misra-cpp23-exempt: <RULE-ID> (<feature-key>) - <rationale>`.

## 4. Granularity, `ASD-STE100`, British English, and Metric `SI` Units

Apply these rules to every `ADD` and `MODIFY` requirement, plan file, model `doc` block, and comment:

- **One sentence:** Write exactly `1` sentence per requirement.
- **Word ceiling:** Keep each requirement sentence to `<= 25` words.
- **Single normative verb:** Include exactly one `shall` per requirement.
- **Conjunction ceiling:** Use `<= 2` conjunctions and zero `and/or`.
- **Active voice:** Omit passive auxiliaries, forbidden modals, contractions, and Latin abbreviations.
- **British English spellings:** Use British forms such as `behaviour`, `analyse`, `analyser`, `organise`, `summarise`, `artefact`, `catalogue`, `sanitise`, `customise`, `colour`, `centre`, `initialise`, `normalise`, `categorise`, `authorise`, `defence`, `cancelled`, and `labelled`.
- **Metric `SI` units:** Express budgets and thresholds with metric `SI` symbols (`ns`, `ms`, `s`, `B`, `KiB`, `MiB`, `mm`, `m`, `g`, `kg`, `Hz`, `kHz`, `W`, `K`).
- **Acronym hygiene:** Expand specialised acronyms on first use or wrap them in backticks if listed in `data/acronym-allowlist.json`.

## 5. Testing Matrix, Formal Proofs, and Commit Report Gate

- **11-discipline coverage:** Map deltas to `unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, and `accessibility` gates (or record explicit waivers with rationale).
- **Regression execution:** Run existing test suites covering every modified subsystem and record zero regressions.
- **Formal proofs:** Pair `Z3` `SMT` proofs with one soundness check (`unsat`), one valid-model check (`sat`), and one relaxed-guard mutant check (`sat`). Model state machines in `TLA+`/`TLC` where applicable. Pair `ESBMC` harnesses with `--unwind <K>`, memory limits, and a failing vacuity probe macro.
- **Commit engineering report:** Scaffold substantive change reports with `python3 vanguard.py commit-report . --init --staged --slug <slug>`. Save at `docs/reports/commits/YYYY-MM-DD-<slug>.md` with an Executive Summary, Mermaid diagrams, `SVG` charts, and LaTeX mathematics.
