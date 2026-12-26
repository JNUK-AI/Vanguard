"""Governed rule promotion stage evaluator and demotion record validator."""

from __future__ import annotations

from typing import Any

PROMOTION_STAGES: tuple[str, ...] = (
    "proposed",
    "experimental",
    "advisory",
    "enforced",
    "deprecated",
    "retired",
)

_ALLOWED_STAGE_TRANSITIONS: dict[str, frozenset[str]] = {
    "proposed": frozenset({"experimental", "advisory", "retired"}),
    "experimental": frozenset({"advisory", "enforced", "deprecated", "retired"}),
    "advisory": frozenset({"enforced", "experimental", "deprecated", "retired"}),
    "enforced": frozenset({"advisory", "deprecated", "retired"}),
    "deprecated": frozenset({"retired", "advisory"}),
    "retired": frozenset(),
}


def check_enforcement_prerequisites(evidence: dict[str, Any]) -> list[str]:
    """Verify every prerequisite required before promoting a rule to enforced status.

    @satisfies REQ-VG-019-06
    """
    blockers: list[str] = []
    if not bool(evidence.get("applicability_defined", False)):
        blockers.append("Missing explicit rule applicability declaration.")
    if not bool(evidence.get("paired_controls_passing", False)):
        blockers.append("Paired negative and legitimate control fixtures are not passing.")
    wall_s = evidence.get("measured_wall_s")
    if not isinstance(wall_s, (int, float)) or isinstance(wall_s, bool) or wall_s < 0:
        blockers.append("Missing measured execution cost (measured_wall_s).")
    if int(evidence.get("unresolved_false_positives", 0)) > 0:
        blockers.append("Unresolved false-positive findings block enforcement promotion.")
    if not bool(evidence.get("consumer_evidence_reviewed", False)):
        blockers.append("Missing reviewed consumer or self-hosting evidence.")
    return blockers


def validate_demotion_record(record: dict[str, Any]) -> list[str]:
    """Ensure demotions or retirements record rationale, owner, and replacement if applicable.

    @satisfies REQ-VG-019-06
    """
    errors: list[str] = []
    for field in ("rule_id", "from_stage", "to_stage", "owner", "rationale"):
        if not str(record.get(field, "")).strip():
            errors.append(f"Demotion record missing '{field}'.")
    return errors


def evaluate_promotion_eligibility(
    current_stage: str,
    target_stage: str,
    evidence: dict[str, Any],
) -> tuple[bool, list[str]]:
    """Evaluate a proposed rule lifecycle transition fail closed.

    @satisfies REQ-VG-019-06
    """
    if current_stage not in PROMOTION_STAGES:
        return False, [f"Invalid current stage '{current_stage}'."]
    if target_stage not in PROMOTION_STAGES:
        return False, [f"Invalid target stage '{target_stage}'."]
    if target_stage not in _ALLOWED_STAGE_TRANSITIONS.get(current_stage, frozenset()):
        return False, [f"Disallowed stage transition '{current_stage}' -> '{target_stage}'."]
    if target_stage == "enforced":
        blockers = check_enforcement_prerequisites(evidence)
        return len(blockers) == 0, blockers
    if current_stage == "enforced" and target_stage in {"advisory", "deprecated", "retired"}:
        errors = validate_demotion_record(evidence)
        return len(errors) == 0, errors
    return True, []
