# Engineering Report: Add 2027 Warspite Escape Prevention Rules and Resolve Leaf Fan-Out

- **Date:** `2027-01-02`
- **Scope:** `29` non-report files (`21` modified, `8` new corpus fixtures), `+676` / `-42` lines (`Delta = +634` LOC)

## 1. Executive Summary

This change adjudicates all eighteen Warspite defect escape records (`ESC-2026-001` through `ESC-2026-010` and `ESC-2027-001` through `ESC-2027-008`) and promotes four reusable, zero-false-positive verification rules into Vanguard.
It hardens `SMT_TAUTOLOGICAL_PROVE_CALL` to reject identical `Implies` arguments and literal false `And` conjuncts, adds an explicit `30 s` download timeout in `scripts/provision_tools.py`, and splits `REQ-VG-007` and `REQ-VG-013-03` so every leaf requirement stays within ten bound symbols.
Eight paired positive and negative corpus fixtures register under `tests/rule_corpus/`, expanding the registry to `35` enforced rules and `30` isolated executable fixtures across `278` traced `SysML` v2 requirements.

## 2. Detector Architecture and Flow

```mermaid
flowchart TD
    Slicing["libclang_rules.py and misra_extra.py: CPP_THROW_OBJECT_SLICING"] --> Corpus["rule_corpus.py: _default_detector"]
    Archive["code_standards.py: PY_ARCHIVE_PATH_TRAVERSAL"] --> Corpus
    Network["code_standards.py: PY_UNBOUNDED_NETWORK_CALL"] --> Corpus
    Escape["escape_registry.py: ESCAPE_FILENAME_ID_MISMATCH"] --> Corpus
    Smt["smt_hygiene.py: Implies(P, P) and And(..., False)"] --> Corpus
    Splits["dag_check.py and code_standards.py: leaf fan-out <= 10"] --> Sysml["278 SysML v2 requirements"]
    Corpus --> Reg["registry.json (35 rules) and corpus_manifest.json (30 fixtures)"]
    Reg --> Tests["Unit tests and rule-test runner"]
```

The changes address five distinct assurance gaps:

- `vanguard/libclang_rules.py` and `vanguard/misra_extra.py` reject C++23 `throw` expressions that slice derived exception objects to base types by value across both native `libclang` and streaming JSON-AST backends (`CPP_THROW_OBJECT_SLICING`, origin `warspite-ESC-2027-004`).
- `vanguard/code_standards.py` rejects Python archive extraction attribute calls lacking `filter="data"` or path containment checks inside modules importing `tarfile` or `zipfile` (`PY_ARCHIVE_PATH_TRAVERSAL`, origin `warspite-ESC-2027-007`) and rejects `urllib`/`http.client` calls lacking explicit non-`None` timeouts (`PY_UNBOUNDED_NETWORK_CALL`, origin `warspite-ESC-2027-007`).
- `vanguard/escape_registry.py` rejects `ESC-*` files whose filename stem disagrees with their `escape_id` field (`ESCAPE_FILENAME_ID_MISMATCH`, origin `warspite-ESC-2027-007`).
- `vanguard/smt_hygiene.py` rejects `Implies(P, P)` and literal `False`/`BoolVal(False)` conjuncts inside `And(...)` calls (`SMT_TAUTOLOGICAL_PROVE_CALL`) and anchors equality-swap checks on top-level `Compare(...)` expressions so `Starred(ListComp(...))` calls do not false-positive.
- `vanguard/traceability.py` marks the `http://`/`https://` scheme prefix guard with `# sec-allow scheme-check` so `security_static` passes.
- `models/sysml/vanguard_requirements.sysml`, `models/sysml/vanguard_verification.sysml`, `vanguard/dag_check.py`, and `vanguard/code_standards.py` split `REQ-VG-007` into `REQ-VG-007-01`/`REQ-VG-007-02` and add `REQ-VG-013-26`, eliminating the two pre-existing leaf fan-out violations.
- `scripts/provision_tools.py` adds an explicit `30 s` timeout to `urllib.request.urlopen(TLC_JAR_URL, timeout=30)`.

## 3. Mathematical Formulation

The diff spans twenty-nine non-report files comprising twenty-one modified files and eight added corpus fixtures.
The net line change equals added minus deleted lines:

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 676 - 42 = 634
$$

The mean total churn across the twenty-nine non-report files is:

$$
\mu_L = \frac{L_{\text{added}} + L_{\text{deleted}}}{N} = \frac{676 + 42}{29} = \frac{718}{29} \approx 24.76\ \text{LOC/file}
$$

## 4. Quantitative Diff Profile

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["code_std", "tests", "manifest", "registry", "sysml", "misra", "fixtures", "corpus", "other"]
    y-axis "Changed Lines" 0 --> 150
    bar [115, 135, 80, 66, 91, 74, 37, 36, 84]
```

| File Group | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: |
| `tests/test_*.py` (`4` files) | +133 | -2 | 135 |
| `vanguard/code_standards.py` | +110 | -5 | 115 |
| `models/sysml/*.sysml` (`3` files) | +89 | -2 | 91 |
| `verification/rules/corpus_manifest.json` | +80 | -0 | 80 |
| `vanguard/libclang_rules.py` and `vanguard/misra_extra.py` | +74 | -0 | 74 |
| `verification/rules/registry.json` | +63 | -3 | 66 |
| `tests/rule_corpus/*` (`8` new fixtures) | +37 | -0 | 37 |
| `vanguard/rule_corpus.py` | +35 | -1 | 36 |
| `vanguard/smt_hygiene.py` | +19 | -10 | 29 |
| `vanguard/dag_check.py` | +12 | -12 | 24 |
| `vanguard/escape_registry.py` | +14 | -0 | 14 |
| `vanguard/traceability.py` | +1 | -1 | 2 |
| Docs and scripts (`AGENTS.md`, `README.md`, `CORRESPONDENCE_AUDIT.md`, `provision_tools.py`) | +9 | -6 | 15 |

## 5. Verification Evidence

Verification runs execute directly inside `tools/vanguard`:

- `python3 vanguard.py rule-audit .` verifies all `35` rules with unique identifiers, owners, requirements, and fixture references.
- `python3 vanguard.py rule-test .` executes all `30` paired corpus fixtures inside isolated temporary directories.
- `python3 vanguard.py escape-check .`, `python3 vanguard.py dag .`, `python3 vanguard.py ste100 .`, and `python3 vanguard.py code-standards .` pass with zero findings (`python=170, cpp=0, findings=0`).
- Targeted `unittest` suites cover escape registry, code standards (including both `libclang` and `json` AST backends for throw slicing), proof hygiene, rule corpus, rule registry, self-verification, assurance gates, config schema, commit reports, and core checks.
- `python3 vanguard.py commit-report . --rev HEAD` passes, and all `11/11` test-matrix disciplines (`unit_core` `294`, `smoke_cli`, `integration_pipeline` `93`, `system_e2e` `18`, `coverage_python` `313`, `fuzz_parsers` `400`, `performance_budget`, `security_static` `89`, `resilience_faults` `78`, `usability_cli` `22`, `accessibility_cli` `2`) plus `19/19` `Z3` `SMT` proofs and `TLA+` `VanguardGatePipeline.tla` pass across all `278` requirements.
- The pre-existing `docs/reports/commits/2026-12-29-harden-assurance-detectors.md` report from `a53b90a` now includes its missing `## 5. Verification Evidence` section so `tests.test_commit_report` passes across every repository report.
