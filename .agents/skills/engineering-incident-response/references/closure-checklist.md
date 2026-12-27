# Incident Closure Checklist

Complete each applicable check before closing a confirmed escape record.

- Confirm `primary_cause` is valid and not `ESC-UNKNOWN`.
- Confirm `exposure_class` is `pre_release`, or `post_release` with accessible `release_evidence`.
- For `fixed` or `prevented`, attach reproducible steps, the correction reference, and a permanent regression test path.
- For `accepted-risk`, record maintainer approval (`approved_by`), `residual_risk`, and `disposition_rationale`.
- For `duplicate` or `unreproducible`, record `disposition_rationale` and omit `verified_fix`.
- For `reopened`, preserve prior closure evidence before updating the state.
- Reconcile every source finding identifier against an explicit disposition before finalising the report.
- Run `escape-check` and `assurance-debt` and compare actual record IDs against the expected set.
