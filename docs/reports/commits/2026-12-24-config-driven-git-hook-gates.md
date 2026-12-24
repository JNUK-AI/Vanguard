# Engineering Report: Config Driven Git Hook Gates

- **Date:** `2026-12-24`
- **Scope:** `19` non-report file(s), `+574` / `-42` lines (`Delta = +532` LOC)

## 1. Executive Summary

This change moves Git hook gate selection out of hardcoded bash templates and into `vanguard.toml`, resolving the design inconsistency between `ARCHITECTURE.md` and the hook layer. Previously, `templates/pre-commit` forced `format`, `ste100`, `code-standards`, and the full `sysml-verify` pipeline (`82 s` including `Z3`, `TLA+`, and the 11-discipline test matrix) on every commit, encouraging `--no-verify` bypasses. Vanguard now declares `[hooks.pre_commit]`, `[hooks.commit_msg]`, and `[hooks.pre_push]` tables in the manifest and dispatches them through the fail-closed `vanguard.py hook-run <hook-name>` subcommand. The `pre-commit`, `commit-msg`, and new `pre-push` templates reduce to single-command dispatch wrappers, fast checks (`format`, `ste100`, `code-standards`) run at commit time, and full `sysml-verify` verification shifts to `pre-push`. Model-first leaf requirements `REQ-VG-006-05` and `REQ-VG-010-03` trace all 9 new Python symbols, starter manifests in `vanguard/project_init.py` include default hook tables, and full self-hosting `sysml-verify` passes across 64 requirements, 381 symbols, 9/9 `Z3` `SMT` proofs, `TLA+`, and 11/11 test matrix categories.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Commit["Repository Diff"]
    S0["vanguard (3 files, +252/-7)"]
    Commit --> S0
    S1["tests (5 files, +209/-3)"]
    Commit --> S1
    S2["models (3 files, +61/-3)"]
    Commit --> S2
    S3["(root) (4 files, +38/-7)"]
    Commit --> S3
    S4["templates (3 files, +13/-21)"]
    Commit --> S4
    S5["verification (1 files, +1/-1)"]
    Commit --> S5
    Gate["Verification Gates"]
    S0 --> Gate
    S1 --> Gate
    S2 --> Gate
    S3 --> Gate
    S4 --> Gate
    S5 --> Gate
```

```mermaid
sequenceDiagram
    autonumber
    participant Dev as Developer or Agent
    participant Hook as Git Hook Template
    participant CLI as vanguard.py hook-run
    participant Config as vanguard.toml Policy
    participant Gate as Gate Runner
    Dev->>Hook: Run commit or push
    Hook->>CLI: exec hook-run <hook-name>
    CLI->>Config: Resolve [hooks.<hook>] gates and build_dir
    Config-->>CLI: Validated ordered gate list
    loop For each gate in sequence
        CLI->>Gate: Execute gate
        Gate-->>CLI: Exit code (0 or non-zero)
        CLI-->>Hook: Abort immediately on non-zero
    end
    CLI-->>Hook: PASS when all gates exit 0
    Hook-->>Dev: Accept or block Git operation
```

## 3. Mathematical and Scientific Formulation

Let $H = \{\text{pre-commit}, \text{commit-msg}, \text{pre-push}\}$ denote the set of supported Git hooks and $G$ the finite set of allowed quality gates. The manifest policy defines a partial mapping $P : H \to G^*$ resolved from `[hooks.<hook>]` (with hyphen-to-underscore normalisation and fail-closed rejection of conflicting tables, invalid types, or unknown gate names). For any hook $h \in H$ with resolved ordered gate list $P(h) = (g_1, \dots, g_k)$ and gate exit-code function $r : G \to \mathbb{Z}_{\ge 0}$, the sequential runner enforces the fail-closed conjunction:

$$
\text{Pass}(h) = \bigwedge_{i=1}^{k} \bigl(r(g_i) = 0\bigr)
$$

Evaluation short-circuits at the smallest index $j$ with $r(g_j) \neq 0$, returning $r(g_j)$ without running $g_{j+1}, \dots, g_k$; an empty list ($k = 0$) returns `0` explicitly as a skip. Deferring `sysml-verify` from `pre-commit` to `pre-push` reduces commit-time wall latency from $T_{\text{sysml-verify}} \approx 82\ \text{s}$ to the fast commit-time sum:

$$
T_{\text{commit}} = \sum_{g \in P(\text{pre-commit})} t(g) \ll T_{\text{sysml-verify}}
$$

Here $P(\text{pre-commit}) = (\text{format}, \text{ste100}, \text{code-standards})$ runs without invoking `Z3`, `TLA+`, or coverage tracing, while full formal proof and test-matrix closure remains enforced on `pre-push` and manual `sysml-verify` runs.

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 574 - 42 = 532
$$

$$
\mu_L = 32.42\ \text{LOC/file}, \qquad \sigma_L = 38.66\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for config-driven-git-hook-gates](figures/2026-12-24-config-driven-git-hook-gates-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "(root)", "templates", "verification"]
    y-axis "Changed Lines" 0 --> 260
    bar [259, 212, 64, 45, 34, 2]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 3 | +252 | -7 | 259 |
| `tests` | 5 | +209 | -3 | 212 |
| `models` | 3 | +61 | -3 | 64 |
| `(root)` | 4 | +38 | -7 | 45 |
| `templates` | 3 | +13 | -21 | 34 |
| `verification` | 1 | +1 | -1 | 2 |

## 5. Verification Evidence

- `python3 vanguard.py ste100 .`: exit `0` (`57` files, `259` sentences checked).
- `python3 vanguard.py code-standards .`: exit `0` (`python=23`, `cpp=0`, `cpp23_exemptions=0`, `findings=0`).
- `python3 vanguard.py hook-run pre-commit .`: exit `0` (`3` gates: `format`, `ste100`, `code-standards`).
- `python3 vanguard.py commit-report . --rev HEAD`: exit `0`.
- `python3 -m unittest discover -s tests -v`: exit `0` (`94` tests in `25.710 s`), covering unit policy validation, CLI fail-closed cases, bootstrapped Python hooks, and direct execution of installed `pre-commit`, `commit-msg`, and `pre-push` scripts.
- `python3 vanguard.py sysml-verify . build`: exit `0` (`82 s`), verifying `toolchain.lock` (`3` pinned tools), `SysML` v2 validation (`4` files), traceability (`64` requirements, `100%` cited), zero-orphan audit (`24` files, `381` symbols traced), `9/9` `Z3` `SMT` proofs (`0.069 s`–`0.108 s`), `TLA+` (`0.691 s`), `11/11` test matrix categories (`0` waivers, peak RSS `277275 kB`, including `usability_cli` probing `hook-run --help` and `coverage_python` running `94` tests), `code-standards`, and `HEAD` commit report.

## 6. Risks, Limitations, and Trade-Offs

- **Backward-compatible defaults:** Repositories that omit `[hooks.*]` tables fall back to `DEFAULT_HOOK_GATES` (`format`, `ste100`, `code-standards` for `pre-commit`; `commit-report` for `commit-msg`; `sysml-verify` for `pre-push`). Existing `[hooks] module = "..."` declarations continue to coexist with hook gate tables.
- **Build-dependent gate requirements:** Gates requiring compiled outputs (`doxygen`, `coverage`, `sanitisers`) fail closed when neither a CLI `build_dir` argument nor a `[hooks]`/`[hooks.<hook>]` `build_dir` value (or default `build/` directory) exists.
- **Committed vs. installed hooks:** Updating templates in-tree does not automatically rewrite existing `.git/hooks/` files; contributors run `python3 vanguard.py install-hooks .` to install the new single-command dispatchers including `pre-push`.
- **Rollback:** Revert the commit with `git revert` and re-run `python3 vanguard.py install-hooks .` to restore the previous templates without external state migration.
