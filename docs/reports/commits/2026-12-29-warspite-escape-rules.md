# Engineering Report: Add Warspite Escape Prevention Rules

- **Date:** `2026-12-29`
- **Scope:** `22` non-report files (`14` modified, `8` new corpus fixtures), `+378` / `-39` lines (`Delta = +339` LOC)

## 1. Executive Summary

This change adds four reusable Vanguard verification rules derived from confirmed Warspite defect escapes while preserving every upstream detector added at revision `a53b90a`.
The new rules enforce SMT tautology and inline mutant checks, local normative URI sentence matching, stateful fuzz symbol coverage, and standalone C++23 header self-containment.
Eight paired positive and negative corpus fixtures register under `tests/rule_corpus/` so the rule registry reaches `31` enforced rules and `22` executable corpus fixtures.
Module dependency updates in `models/sysml/vanguard_architecture.sysml` keep the Python package DAG acyclic and aligned with both upstream and new rule detectors.

## 2. Detector Architecture and Flow

```mermaid
flowchart TD
    Smt["smt_hygiene.py: SMT_TAUTOLOGICAL_PROVE_CALL"] --> Corpus["rule_corpus.py: _default_detector"]
    Uri["traceability.py: NORMATIVE_URI_SENTENCE_MATCH"] --> Corpus
    Fuzz["sanitisers_check.py: STATEFUL_FUZZ_SYMBOL_COVERAGE"] --> Corpus
    Hdr["clang_ast.py: HEADER_SELF_CONTAINMENT"] --> Corpus
    Up["Upstream a53b90a detectors"] --> Corpus
    Corpus --> Reg["registry.json (31 rules) and corpus_manifest.json (22 fixtures)"]
    Reg --> Tests["Unit tests and rule-test runner"]
```

The four additions address distinct verification blind spots:

- `vanguard/smt_hygiene.py` rejects complementary `And` conjuncts and unconstrained inline mutant variables in `Z3` scripts (`SMT_TAUTOLOGICAL_PROVE_CALL`, origin `warspite-ESC-2026-008`).
- `vanguard/traceability.py` verifies that local relative normative URI references exist on disk and contain the requirement ID and doc sentence (`NORMATIVE_URI_SENTENCE_MATCH`, origin `warspite-ESC-2026-006`).
- `vanguard/sanitisers_check.py` requires stateful differential fuzz targets to reference every configured `required_symbols` identifier in code after comment and string stripping (`STATEFUL_FUZZ_SYMBOL_COVERAGE`, origin `warspite-ESC-2026-009`).
- `vanguard/clang_ast.py` offers opt-in standalone C++23 header syntax checks via `check_header_self_containment` to catch hidden translation-unit include dependencies (`HEADER_SELF_CONTAINMENT`, origin `warspite-ESC-2026-010`).
- `vanguard/rule_corpus.py` dispatches both the upstream `a53b90a` corpus checks and the four new detectors across paired fixtures without leaking non-JSON fixtures into `json.loads`.

## 3. Mathematical Formulation

The diff spans twenty-two non-report files comprising fourteen modified files and eight added corpus fixtures.
The net line change is the difference between total added and total deleted lines:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 378 - 39 = 339
$$

The mean total churn across the twenty-two non-report files is:

$$
\mu_L = \frac{L_{\text{added}} + L_{\text{deleted}}}{N} = \frac{378 + 39}{22} = \frac{417}{22} \approx 18.95\ \text{LOC/file}
$$

## 4. Quantitative Diff Profile

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["manifest", "registry", "corpus", "smt", "clang", "fixtures", "trace", "sanitise", "other"]
    y-axis "Changed Lines" 0 --> 90
    bar [80, 60, 60, 58, 39, 40, 27, 26, 27]
```

| File | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: |
| `verification/rules/corpus_manifest.json` | +80 | -0 | 80 |
| `verification/rules/registry.json` | +60 | -0 | 60 |
| `vanguard/rule_corpus.py` | +49 | -11 | 60 |
| `vanguard/smt_hygiene.py` | +35 | -23 | 58 |
| `vanguard/clang_ast.py` | +38 | -1 | 39 |
| `tests/rule_corpus/*` (`8` new fixtures) | +40 | -0 | 40 |
| `vanguard/traceability.py` | +27 | -0 | 27 |
| `vanguard/sanitisers_check.py` | +24 | -2 | 26 |
| `tests/test_assurance_gates.py` | +9 | -0 | 9 |
| `tests/test_proof_hygiene.py` | +7 | -0 | 7 |
| `tests/test_rule_corpus.py` | +3 | -1 | 4 |
| `vanguard/config_schema_tables.py` | +3 | -0 | 3 |
| `models/sysml/vanguard_architecture.sysml` | +1 | -1 | 2 |
| `vanguard/code_standards.py` | +1 | -0 | 1 |
| `vanguard/code_standards_misra.py` | +1 | -0 | 1 |

## 5. Verification Evidence

Verification runs execute directly in `tools/vanguard`:

- `python3 vanguard.py rule-audit .` verifies all `31` rules with unique identifiers, owners, requirements, and fixture references.
- `python3 vanguard.py rule-test .` executes all `22` paired corpus fixtures inside isolated temporary directories.
- `python3 vanguard.py dag .`, `python3 vanguard.py code-standards .`, and `python3 vanguard.py ste100 .` check module layering, Clean Code metrics, and British English / SI prose.
- Targeted `unittest` suites cover proof hygiene, assurance gates, rule corpus, rule registry, config schema, code standards, commit reports, and self-verification.
