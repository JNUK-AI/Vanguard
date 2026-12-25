# Vanguard Requirements Capture Checklist

Use this reference during Stage 3, Stage 4, and Stage 6 of `greenfield-requirements-capture`. Rules align with `vanguard.toml`, `rules/VERIFICATION_RULES.md`, and `vanguard/project_init.py`.

## 1. Requirement Granularity and Decomposition Rules

Check every requirement against Vanguard's `[granularity]` configuration:

- **One sentence:** Write exactly `1` sentence per requirement.
- **Word ceiling:** Keep each requirement sentence to `<= 25` words.
- **Single normative verb:** Include exactly one `shall` per requirement.
- **Conjunction ceiling:** Use `<= 2` conjunctions per requirement sentence.
- **Zero compound ambiguity:** Never write `and/or`.
- **Acyclic hierarchy:** Keep parent-child decomposition strictly acyclic (`REQ-<PREFIX>-NNN` to `REQ-<PREFIX>-NNN-MM`).
- **Minimum children:** Give every parent requirement at least `2` child leaf requirements. Use a standalone leaf when a requirement is indivisible.
- **Leaf-only bindings:** Bind `@satisfies REQ-<PREFIX>-NNN-MM` (or standalone `REQ-<PREFIX>-NNN`) only to leaf requirements.
- **Bounded fan-out:** Map each leaf requirement to at most `1` implementation file or component and at most `10` symbols.
- **No directory bindings:** Never bind a requirement to a whole directory path.

## 2. `ASD-STE100`, British English, and Metric `SI` Units

Apply these style checks to every requirement, plan file, model `doc` block, and comment:

- **Active voice:** Write clear active sentences with an explicit actor (for example, `The parser shall reject malformed frames within 5 ms.`).
- **Omit forbidden modals:** Avoid weak modals (`shall` is mandatory in requirements; avoid optional or tentative modals).
- **Omit passive auxiliaries:** Rewrite passive clauses into direct active verbs.
- **Omit contractions:** Write full forms (`do not`, `cannot`, `is not`).
- **Omit Latin abbreviations:** Write `for example`, `that is`, and `and so on`.
- **British English spellings:** Use British forms such as `behaviour`, `analyse`, `analyser`, `organise`, `summarise`, `artefact`, `catalogue`, `sanitise`, `customise`, `colour`, `centre`, `initialise`, `normalise`, `categorise`, `authorise`, `defence`, `cancelled`, and `labelled`.
- **Metric `SI` units:** Express budgets and thresholds with standard metric `SI` symbols (`ns`, `ms`, `s`, `B`, `KiB`, `MiB`, `mm`, `m`, `g`, `kg`, `Hz`, `kHz`, `W`, `K`).
- **Acronym hygiene:** Expand specialised acronyms on first use or wrap them in backticks if listed in `data/acronym-allowlist.json`.

## 3. Code Standards Limits (For Phase Work Packages)

Size implementation work packages in `phases/phase-NNN.MD` to fit `rules/CODING_STANDARDS.md` and `vanguard.toml`:

- **Function length:** `<= 50` lines (Python and C++23).
- **Parameters:** `<= 5` parameters per function.
- **Nesting depth:** `<= 4` levels.
- **Cyclomatic complexity:** `<= 12`.
- **C++23 module layout:** Mirror `SysML` architecture folders (`ARCH-001`) and match directory paths to namespaces (`MISRA-M23-022`).
- **Unavoidable C++23 exemptions:** Mark with `// misra-cpp23-exempt: <RULE-ID> (<feature-key>) - <rationale>`.

## 4. Full-Spectrum 11-Discipline Testing Matrix

Map every requirement to executed verification categories from Vanguard's 11 disciplines (or document explicit waivers with rationale):

| Discipline | Purpose | Typical Evidence |
| :--- | :--- | :--- |
| `unit` | Verify isolated functions and classes | Unit test suite (`unittest`, `ctest`, `gtest`) |
| `smoke` | Verify startup and basic entry points | `--help` or health-check command |
| `integration` | Verify module and interface contracts | Multi-module or consumer integration tests |
| `system` | Verify end-to-end user workflows | Full system workflow tests |
| `coverage` | Enforce line, function, and branch floors | Coverage summary (`python_coverage`, `gcov`) |
| `fuzz` | Test parsers and inputs with mutated bytes | Bounded fuzz suite (`python_fuzz`, `libFuzzer`) |
| `performance` | Enforce latency and memory `SI` budgets | Wall-time (`s`/`ms`) and `RSS` (`KiB`/`MiB`) benchmark |
| `security` | Detect unsafe patterns and static flaws | Static security scan or sanitiser run |
| `resilience` | Verify fault handling and failure isolation | Fault-injection and negative-path tests |
| `usability` | Verify clear diagnostics and `CLI` workflows | `cli_ux_a11y` usability checks |
| `accessibility` | Verify accessible output and plain text flags | `cli_ux_a11y` accessibility checks |

### Formal Proof Pairing (Stateful or Critical Logic)

- **`Z3` `SMT`:** Pair every proof script with one soundness check (`unsat`), one valid-model check (`sat`), and one relaxed-guard mutant check (`sat`).
- **`TLA+` / `TLC`:** Model concurrent or staged state machines with explicit invariants.
- **`ESBMC` (`BMC`):** Supply `--unwind <K>` for non-constant loops, cap memory with `--memlimit` and `ulimit -v`, and pair every harness with a failing vacuity probe macro.

## 5. Vanguard Onboarding and `SysML` v2 Handoff

Bootstrap a greenfield repository with uniform rules, templates, and Git hooks:

```bash
python3 vanguard.py init-project <dir> --profile cpp23|python --install-hooks
```

Translate each captured requirement into `models/sysml/<slug>_requirements.sysml` using this minimal valid pattern:

```sysml
package ExampleRequirements {
    doc /* Normative requirements for Example. */
    private import VanguardNormative::*;

    requirement def <'REQ-EX-001'> InputValidation {
        doc /* Example shall reject invalid input frames within 5 ms. */
        @NormativeRef {
            'standard' = "Project Specification";
            volume = "1";
            clause = "Input Validation";
            normType = "shall";
            uri = "PLAN.md";
        }
    }
}
```
