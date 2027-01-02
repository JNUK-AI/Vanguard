# Engineering Report: Merge Warspite Escape Rules with Upstream 8f48bb2

## Executive Summary

This merge integrates the eight Warspite-originated escape-prevention rules and sixteen paired corpus fixtures (`b74df42` and `493b9cf`) with twelve upstream `origin/main` commits through `8f48bb23e53c9fdbd0042a8ffd66efd8209687dc`. Both historical commits `b74df424fbfbc5738a26674a6ea37353bf3b341d` and `493b9cf17eec3f3cbeb721a221b8b787992256d9` stay reachable in Git history so existing Warspite escape records remain valid. Requirement IDs, module dependencies, and file-length limits reconcile cleanly across `302` requirements, `40` enforced rules, and `40` paired corpus fixtures with zero suppressions or waivers.

## Architecture and Behaviour

Conflict resolution preserves upstream architecture and caching improvements while retaining every Warspite-originated detector:

- `vanguard/clang_ast.py` (`800` lines) and `vanguard/dag_check.py` remain identical to `origin/main`, keeping upstream AST caching, persistent `libclang` workers, and the `REQ-VG-041` port-binding leaf split.
- Standalone header self-containment (`HEADER_SELF_CONTAINMENT`, `REQ-VG-013-30`) lives in `vanguard/code_standards_misra.py` (`check_standalone_headers`), keeping `vanguard/clang_ast.py` within the `800`-line limit.
- Python archive path-traversal and network timeout checks (`PY_ARCHIVE_PATH_TRAVERSAL`, `PY_UNBOUNDED_NETWORK_CALL`) trace to `REQ-VG-013-29` in `vanguard/code_standards.py`, alongside upstream `REQ-VG-042` source-entrypoint coverage checks.
- Stateful fuzz required-symbol checks (`STATEFUL_FUZZ_SYMBOL_COVERAGE`) trace to `REQ-VG-009-11` in `vanguard/sanitisers_check.py`, alongside upstream `REQ-VG-009-10` unused fuzz include checks.
- Extended rule corpus dispatchers in `vanguard/rule_corpus.py` trace to `REQ-VG-019-07`, keeping every leaf within the `10`-symbol limit.
- `coverage_python` `timeout_s` in `vanguard.toml` increases from `180.0 s` to `300.0 s` to accommodate the `46` merged test modules (`152.5 s` un-instrumented) with all coverage thresholds unchanged.

```mermaid
flowchart LR
    Local["Local Warspite Rules (b74df42, 493b9cf)"] --> Merge["Merge Commit (302 reqs, 40 rules, 40 fixtures)"]
    Upstream["Upstream origin/main (8f48bb2)"] --> Merge
    Merge --> Gates["hook-run pre-commit and sysml-verify"]
```

## Formal Model and Analysis

Let $R_{\text{up}} = 32$ be the enforced rule count in `origin/main` (`8f48bb2`) and $R_{\text{ws}} = 8$ be the Warspite-originated rules from `b74df42` and `493b9cf`. Similarly, let $Q_{\text{up}} = 298$ be the upstream requirement count and $Q_{\text{new}} = 4$ be the non-overlapping leaf requirements added during reconciliation (`REQ-VG-009-11`, `REQ-VG-013-29`, `REQ-VG-013-30`, `REQ-VG-019-07`):

$$
R_{\text{merged}} = R_{\text{up}} + R_{\text{ws}} = 32 + 8 = 40, \qquad Q_{\text{merged}} = Q_{\text{up}} + Q_{\text{new}} = 298 + 4 = 302
$$

Every paired corpus fixture adds one negative and one positive control:

$$
F_{\text{merged}} = 24 + 16 = 40
$$

## Quantitative Results

```mermaid
xychart-beta
    title "Merged Vanguard assurance counts"
    x-axis ["Rules", "Corpus fixtures", "Requirements"]
    y-axis "Count" 0 --> 320
    bar [40, 40, 302]
```

| Metric | Upstream `8f48bb2` | Local `493b9cf` | Merged total |
| :--- | ---: | ---: | ---: |
| Traced requirements | `298` | `278` | `302` |
| Enforced rules | `32` | `35` | `40` |
| Paired corpus fixtures | `24` | `30` | `40` |
| File-length limit (`CC-004`) | `<= 800` lines | `<= 800` lines | `<= 800` lines |
| Leaf symbol ceiling | `<= 10` symbols | `<= 10` symbols | `<= 10` symbols |

## Verification Evidence

- Zero conflict markers remain across the repository tree.
- Pre-commit gates (`format`, `ste100`, `code-standards`, `dag`, `escape-check`, `rule-audit`, `rule-test`) run via `python3 vanguard.py hook-run pre-commit . build`.
- Full self-hosting verification runs via `python3 vanguard.py sysml-verify . build`, confirming `302` requirements, `40` rules, `40/40` corpus fixtures, zero code-standards findings, SMT proofs, TLC model checks, and all `11/11` test-matrix disciplines.
- All `180` Python files and `12` escape records from `origin/main` produced `0` findings under the new archive, network, and escape-filename detectors.
