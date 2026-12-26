# Toolchain Upgrade Assessment Report

## Identity

- **Prior digest:** `<sha256:...>`
- **Candidate digest:** `<sha256:...>`
- **Verifier revision:** `<git-sha>`
- **Recommendation:** `<HOLD | REVIEW_FOR_PROMOTION>`

## Evidence Summary

| Dimension | Baseline | Candidate | Delta |
| :--- | :--- | :--- | :--- |
| Rule verdicts | `<summary>` | `<summary>` | `<count>` |
| Proof outcomes | `<summary>` | `<summary>` | `<regressions / improvements>` |
| Coverage counts | `<lines / branches>` | `<lines / branches>` | `<delta>` |
| Wall duration (`s`) | `<value>` | `<value>` | `<delta>` |
| Peak `RSS` (`kB`) | `<value>` | `<value>` | `<delta>` |

## Rollback Verification

- Confirm the prior image digest remains retained and passes `environment-check`.
