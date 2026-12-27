"""Pure routing predicates and boundary guards for automatic engineering incident escalation.

These predicates check machine-verifiable routing rules and invariants only.
They do not constitute a formal proof of live agent compliance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

FINDING_STATUSES: tuple[str, ...] = ("reported", "reproduced", "confirmed", "resolved")
ROUTING_ACTIONS: tuple[str, ...] = (
    "continue_normal",
    "normal_repair_and_escalate",
    "escalate_incident",
    "provisional_triage",
    "integrity_and_debt_review",
    "reopen_incident",
    "inline_triage",
    "inline_fallback",
)
INCIDENT_STAGES: tuple[str, ...] = (
    "preserve",
    "triage",
    "investigate",
    "challenge",
    "audit-exceptions",
    "decide",
    "validate",
    "report",
)
COORDINATOR_SKILL: str = "engineering-incident-response"


@dataclass(frozen=True)
class RoutingObservation:
    """Structured facts describing one review, audit, test, or user-report observation.

    @satisfies REQ-VG-021-01
    """

    kind: str = "audit"
    green_gate_miss: bool = False
    credible_discrepancy: bool = False
    reproduction_available: bool = False
    missed_obligation_evidence: bool = False
    proof_or_waiver_weakness: bool = False
    silent_check_skip: bool = False
    recurrence_of_closed: bool = False
    duplicate_identity: bool = False
    ordinary_caught_failure: bool = False
    exposes_additional_missing_check: bool = False
    planned_or_hypothetical: bool = False
    read_only: bool = False
    authorised_write: bool = True
    skill_available: bool = True


@dataclass(frozen=True)
class RoutingDecision:
    """Deterministic escalation decision produced by evaluate_routing_decision.

    @satisfies REQ-VG-021-01
    """

    escalate: bool
    action: str
    evidence_status: str
    handoff_skills: tuple[str, ...]
    inline_fallback: bool
    allow_writes: bool
    rationale: str


def has_credible_discrepancy(obs: RoutingObservation) -> bool:
    """Return True when an observation presents a credible defect or verification discrepancy.

    @satisfies REQ-VG-021-01
    """
    if obs.planned_or_hypothetical and not obs.credible_discrepancy:
        return False
    return bool(
        obs.credible_discrepancy
        or obs.green_gate_miss
        or obs.proof_or_waiver_weakness
        or obs.silent_check_skip
        or obs.recurrence_of_closed
    )


def has_missed_obligation_evidence(obs: RoutingObservation) -> bool:
    """Return True when evidence points to a failed or bypassed verification obligation.

    @satisfies REQ-VG-021-01
    """
    return bool(
        obs.missed_obligation_evidence
        or obs.green_gate_miss
        or obs.proof_or_waiver_weakness
        or obs.silent_check_skip
        or obs.exposes_additional_missing_check
    )


def _select_trigger_route(obs: RoutingObservation) -> tuple[bool, str, str, tuple[str, ...], str]:
    """Select the escalation action, status, skills, and rationale for one observation.

    @satisfies REQ-VG-021-01
    """
    rep = {True: "reproduced", False: "reported"}[bool(obs.reproduction_available)]
    conf = {True: "confirmed", False: "reported"}[bool(obs.reproduction_available)]
    conf_rep = {True: "confirmed", False: "reproduced"}[bool(obs.reproduction_available)]
    extra_missed = obs.exposes_additional_missing_check or obs.proof_or_waiver_weakness or obs.silent_check_skip
    routes = (
        (obs.planned_or_hypothetical and not has_missed_obligation_evidence(obs) and not obs.recurrence_of_closed, False, "continue_normal", "reported", (), "Planned feature, style preference, or hypothetical example."),
        (obs.ordinary_caught_failure and not extra_missed, False, "continue_normal", rep, (), "Ordinary failing test caught defect as intended."),
        (obs.recurrence_of_closed and obs.duplicate_identity, True, "reopen_incident", conf, ("defect-escape-analysis",), "Matching closed defect recurred; reopen existing record."),
        (obs.proof_or_waiver_weakness, True, "integrity_and_debt_review", conf, ("verification-integrity-review", "assurance-debt-review"), "Proof omits a state or waiver conceals an obligation."),
        (obs.silent_check_skip, True, "escalate_incident", conf, ("defect-escape-analysis", "verification-integrity-review"), "Required check skipped work or returned false success."),
        (obs.ordinary_caught_failure and obs.exposes_additional_missing_check, True, "normal_repair_and_escalate", conf, ("defect-escape-analysis",), "Repair caught failure and escalate separate missing check."),
        (obs.green_gate_miss, True, "escalate_incident", conf_rep, ("defect-escape-analysis",), "Credible defect escaped a green verification gate."),
        (has_credible_discrepancy(obs), True, "provisional_triage", rep, ("defect-escape-analysis",), "Plausible defect report requires provisional triage."),
    )
    for matched, esc, action, status, skills, rationale in routes:
        if matched:
            return esc, action, status, skills, rationale
    return False, "continue_normal", "reported", (), "No credible discrepancy or missed obligation observed."


def evaluate_routing_decision(obs: RoutingObservation) -> RoutingDecision:
    """Classify one observation into a deterministic incident routing decision.

    @satisfies REQ-VG-021-01
    """
    escalate, action, status, skills, rationale = _select_trigger_route(obs)
    allow_writes = bool(obs.authorised_write and not obs.read_only)
    inline_fallback = bool(escalate and not obs.skill_available)
    if inline_fallback:
        action = "inline_fallback"
        skills = ()
        rationale = f"{rationale} Coordinator skill unavailable; apply inline fallback."
    elif escalate and obs.read_only:
        action = "inline_triage"
        rationale = f"{rationale} Read-only scope; report provisional records inline."
    return RoutingDecision(
        escalate=escalate,
        action=action,
        evidence_status=status,
        handoff_skills=skills,
        inline_fallback=inline_fallback,
        allow_writes=allow_writes,
        rationale=rationale,
    )


def validate_stage_handoff(
    active_stages: set[tuple[str, str]],
    incident_id: str,
    stage: str,
    caller: str,
) -> tuple[bool, str]:
    """Reject recursive coordinator restarts and repeated active incident stage delegation.

    Note: validates coordination rules only; does not prove live agent compliance.

    @satisfies REQ-VG-021-02
    """
    if not incident_id.strip():
        return False, "incident_id must be non-empty"
    if stage not in INCIDENT_STAGES:
        return False, f"unknown incident stage '{stage}'"
    if caller == COORDINATOR_SKILL:
        return False, "coordinator cannot recursively restart itself for the same incident"
    if (incident_id, stage) in active_stages:
        return False, f"stage '{stage}' is already active for incident '{incident_id}'"
    return True, "ok"


def check_incident_invariants(
    record: dict[str, Any],
    *,
    read_only: bool = False,
    authorised_write: bool = True,
) -> list[str]:
    """Check read-only, unresolved-cause, exposure-evidence, and closure invariants.

    Note: validates record predicates only; does not prove live agent compliance.

    @satisfies REQ-VG-021-02
    """
    errors: list[str] = []
    mutates_checkout = bool(record.get("writes_requested", False))
    if mutates_checkout and (read_only or not authorised_write):
        errors.append("read-only or unauthorised scope forbids checkout writes")
    exposure = str(record.get("exposure_class", "")).strip()
    if exposure == "post_release" and not str(record.get("release_evidence", "")).strip():
        errors.append("post_release exposure requires release_evidence")
    state = str(record.get("state", "")).strip()
    if state == "closed":
        primary = str(record.get("primary_cause", "")).strip()
        if not primary or primary == "ESC-UNKNOWN":
            errors.append("cannot close incident under unresolved ESC-UNKNOWN primary cause")
        if not str(record.get("prevention_action", "")).strip() and not str(record.get("disposition_rationale", "")).strip():
            errors.append("closed incident requires prevention_action or disposition_rationale")
    return errors
