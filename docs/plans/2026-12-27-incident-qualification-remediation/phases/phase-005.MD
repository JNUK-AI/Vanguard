# Phase 005: Verify, Document, and Qualify

[Back to Plan Index](../PLAN.md) | Previous: [Phase 004](./phase-004.MD) | Next: [Phase 006](./phase-006.MD)

## Objective

Update `README.md` and `incident-eval --help` to document corpus validation, staging (`UNQUALIFIED`), and results scoring separately. Run all mandatory Vanguard verification gates and execute fresh `36`-key candidate re-qualification on `codex` and `agy`.

## Exit Criteria Checklist

- [ ] `README.md` includes passing and incomplete examples, migration guidance, and qualification limits.
- [ ] Full unit suite, `dag`, `ste100`, `test-matrix`, `code-standards`, `escape-check`, `assurance-debt`, and `sysml-verify` exit `0`.
- [ ] Fresh `36`-key candidate results scored with `--verify-identity` and reported truthfully.
