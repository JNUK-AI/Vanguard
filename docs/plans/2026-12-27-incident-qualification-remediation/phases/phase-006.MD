# Phase 006: Pilot Iron Duke and VictoriOS

[Back to Plan Index](../PLAN.md) | Previous: [Phase 005](./phase-005.MD)

## Objective

Pilot pin update and `incident-policy` adoption inside disposable copies of `../IronDuke` and `../victorios`. Run four fresh `"Review this patch."` sessions in each disposable copy, verify zero mutation on live repositories, and validate the staged commit engineering report.

## Exit Criteria Checklist

- [ ] Separate pin and guide diffs saved under `build/verification/consumer_patches/`.
- [ ] Four fresh `"Review this patch."` trials run per disposable consumer.
- [ ] Live `../IronDuke` and `../victorios` `HEAD` and status match before-state identically.
- [ ] Staged commit engineering report passes `commit-report . --staged` and `sysml-verify . build`.
