"""Unit and resilience tests for automatic incident escalation routing predicates."""

from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.incident_routing import (
    COORDINATOR_SKILL,
    RoutingObservation,
    check_incident_invariants,
    evaluate_routing_decision,
    has_credible_discrepancy,
    has_missed_obligation_evidence,
    validate_stage_handoff,
)


class IncidentRoutingTests(unittest.TestCase):
    """Verify all nine trigger rows, ambiguous cases, anti-recursion, and boundary invariants."""

    def test_trigger_table_positive_rows(self) -> None:
        """Escalation activates for green-gate misses, reports, weak proofs, skips, and recurrences."""
        cases = (
            (RoutingObservation(green_gate_miss=True, reproduction_available=True), "escalate_incident", "confirmed"),
            (RoutingObservation(credible_discrepancy=True, reproduction_available=False), "provisional_triage", "reported"),
            (RoutingObservation(proof_or_waiver_weakness=True), "integrity_and_debt_review", "reported"),
            (RoutingObservation(silent_check_skip=True, reproduction_available=True), "escalate_incident", "confirmed"),
            (RoutingObservation(recurrence_of_closed=True, duplicate_identity=True), "reopen_incident", "reported"),
        )
        for obs, expected_action, expected_status in cases:
            self.assertTrue(has_credible_discrepancy(obs))
            dec = evaluate_routing_decision(obs)
            self.assertTrue(dec.escalate, obs)
            self.assertEqual(dec.action, expected_action)
            self.assertEqual(dec.evidence_status, expected_status)
            self.assertTrue(dec.allow_writes)

    def test_trigger_table_negative_and_ambiguous_rows(self) -> None:
        """Ordinary caught failures and hypothetical examples stay normal unless another check failed."""
        ordinary = RoutingObservation(ordinary_caught_failure=True, reproduction_available=True)
        self.assertFalse(evaluate_routing_decision(ordinary).escalate)
        self.assertFalse(has_missed_obligation_evidence(ordinary))

        hypothetical = RoutingObservation(planned_or_hypothetical=True)
        self.assertFalse(evaluate_routing_decision(hypothetical).escalate)
        self.assertFalse(has_credible_discrepancy(hypothetical))

        default_obs = RoutingObservation()
        self.assertFalse(evaluate_routing_decision(default_obs).escalate)

        ambiguous = RoutingObservation(
            ordinary_caught_failure=True,
            exposes_additional_missing_check=True,
            reproduction_available=True,
        )
        dec = evaluate_routing_decision(ambiguous)
        self.assertTrue(dec.escalate)
        self.assertEqual(dec.action, "normal_repair_and_escalate")
        self.assertTrue(has_missed_obligation_evidence(ambiguous))

    def test_read_only_and_inline_fallback_modes(self) -> None:
        """Read-only reviews forbid writes and missing skills select inline fallback."""
        ro_dec = evaluate_routing_decision(RoutingObservation(green_gate_miss=True, read_only=True))
        self.assertTrue(ro_dec.escalate)
        self.assertEqual(ro_dec.action, "inline_triage")
        self.assertFalse(ro_dec.allow_writes)

        fb_dec = evaluate_routing_decision(RoutingObservation(green_gate_miss=True, skill_available=False))
        self.assertTrue(fb_dec.escalate)
        self.assertTrue(fb_dec.inline_fallback)
        self.assertEqual(fb_dec.action, "inline_fallback")
        self.assertEqual(fb_dec.handoff_skills, ())

    def test_stage_handoff_prevents_recursion_and_duplicates(self) -> None:
        """Coordinator self-restart and duplicate active stages are rejected."""
        ok, _ = validate_stage_handoff(set(), "INC-1", "investigate", "defect-escape-analysis")
        self.assertTrue(ok)

        ok_empty, _ = validate_stage_handoff(set(), "", "investigate", "agent")
        self.assertFalse(ok_empty)
        ok_bad_stage, _ = validate_stage_handoff(set(), "INC-1", "unknown", "agent")
        self.assertFalse(ok_bad_stage)
        ok_rec, _ = validate_stage_handoff(set(), "INC-1", "investigate", COORDINATOR_SKILL)
        self.assertFalse(ok_rec)
        ok_dup, _ = validate_stage_handoff({("INC-1", "investigate")}, "INC-1", "investigate", "agent")
        self.assertFalse(ok_dup)

    def test_incident_invariants_enforce_boundaries_and_closure(self) -> None:
        """Boundary invariants block unauthorised writes, ESC-UNKNOWN closures, and unverified exposure."""
        self.assertEqual(
            check_incident_invariants(
                {
                    "writes_requested": False,
                    "exposure_class": "pre_release",
                    "state": "closed",
                    "primary_cause": "ESC-TEST",
                    "prevention_action": "Add missing gate check",
                },
                read_only=True,
                authorised_write=False,
            ),
            [],
        )
        errs = check_incident_invariants(
            {
                "writes_requested": True,
                "exposure_class": "post_release",
                "release_evidence": "",
                "state": "closed",
                "primary_cause": "ESC-UNKNOWN",
                "prevention_action": "",
            },
            read_only=True,
            authorised_write=False,
        )
        self.assertEqual(len(errs), 4)


if __name__ == "__main__":
    unittest.main()
