# Engineering Report: Svg Accessibility Gate

- **Date:** `2026-12-26`
- **Scope:** `9` non-report file(s), `+692` / `-27` lines (`Delta = +665` LOC)

## 1. Executive Summary

This change adds the opt-in `svg_accessibility` test-matrix driver to `Vanguard` (`REQ-VG-011-09` and `REQ-VG-011-10`) using pure Python standard-library parsing. It checks `SVG` `ARIA` semantics, font-size floors, worst-case `WCAG` 2.1 text contrast, `UI` stroke contrast, colour-vision deficiency separation, and optional hex palette membership.

It also upgrades `render_diff_profile_svg` to the high-contrast obsidian cyan-and-gold palette so generated commit charts remain accessible across projects. All `11/11` `test-matrix` gates, `50` targeted unit tests, `SysML` validation, traceability, zero-orphan audits, and `Z3` `SMT` proofs pass with zero waivers.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (4 files, +499/-24)"]
    Commit --> S0
    S1["tests (1 files, +130/-0)"]
    Commit --> S1
    S2["models (3 files, +61/-2)"]
    Commit --> S2
    S3["(root) (1 files, +2/-1)"]
    Commit --> S3
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
```

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Developer or Agent
    participant Git as Git Hook or CI
    participant Gate as Vanguard Verification
    Dev->>Git: Stage changes and commit message
    Git->>Gate: Classify diff and validate report
    Gate-->>Git: PASS, EXEMPT, or FAIL verdict
    Git-->>Dev: Accept or block commit
```

## 3. Mathematical and Scientific Formulation

Contrast ratios follow `WCAG` 2.1 relative luminance over sRGB linearised channels and compare the darkest-versus-lightest worst-case gradient stop pairs:

$$
CR = \frac{\max(L_1, L_2) + 0.05}{\min(L_1, L_2) + 0.05}
$$

Colour-vision deficiency checks apply `3 × 3` Viénot simulation matrices across protanopia, deuteranopia, and tritanopia, rejecting categorical accent pairs with Euclidean distance below `min_cvd_delta`.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 692 - 27 = 665
$$

$$
\mu_L = 79.89\ \text{LOC/file}, \qquad \sigma_L = 139.08\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for svg-accessibility-gate](figures/2026-12-26-svg-accessibility-gate-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "(root)"]
    y-axis "Changed Lines" 0 --> 530
    bar [523, 130, 63, 3]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +499 | -24 | 523 |
| `tests` | 1 | +130 | -0 | 130 |
| `models` | 3 | +61 | -2 | 63 |
| `(root)` | 1 | +2 | -1 | 3 |

## 5. Verification Evidence

| Gate | Command / Scope | Exit | Evidence |
| :--- | :--- | ---: | :--- |
| `unittest` | `5` targeted test modules (`test_svg_accessibility` included) | `0` | `PASS` (`50` tests, `1` skipped, `3.036 s`) |
| `dag` | `python3 vanguard.py dag .` | `0` | `PASS` |
| `ste100` | `python3 vanguard.py ste100 .` | `0` | `PASS` (`119` files, `1005` sentences) |
| `code-standards` | `python3 vanguard.py code-standards .` | `0` | `PASS` (`python=85`, `findings=0`) |
| `test-matrix` | `python3 vanguard.py test-matrix . build` | `0` | `PASS` (`profile=cli_tool`, `11/11` gates, `0` waivers, `3 m 6 s`) |
| `syster` | `syster --no-stdlib` (staged `sysml` + `models/sysml`) | `0` | `PASS` (`2562` symbols, `0` warnings) |
| `traceability` | `audit_requirements_and_traceability` + `audit_zero_orphan_code` | `0` | `PASS` (`116` reqs, `100%` cited, `51` files, `709` symbols) |
| `Z3` `SMT` | `manifest_schema_soundness.py` + `test_taxonomy_soundness.py` | `0` | `PASS` (`unsat`, `sat`, mutant `sat`) |

## 6. Risks, Limitations, and Trade-Offs

Background resolution handles axis-aligned `<rect>` panels and cards exactly in reverse paint order, skipping narrow accent bars (`<= 8 px`). Transformed `<g>` groups or arbitrary `<path>` backdrops fall back to the root canvas colour.

All new `svg_accessibility` keys default to opt-in inside `[[testing.gates]]`, so existing manifests stay backward compatible. `ET.fromstring` rejects `<!DOCTYPE` and `<!ENTITY` declarations before parsing to avoid XML entity expansion.
