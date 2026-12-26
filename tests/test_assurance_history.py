"""Unit and performance tests for immutable assurance history, metrics, and rule promotion."""

from __future__ import annotations

import pathlib
import tempfile
import time
import unittest

from vanguard.assurance_history import (
    compute_operational_metrics,
    deduplicate_records,
    import_observations,
    run_assurance_history_cli,
)
from vanguard.rule_promotion import evaluate_promotion_eligibility

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class AssuranceHistoryAndPromotionTests(unittest.TestCase):
    """Verify order-independent replay, zero denominators, conflicts, and promotion gates."""

    def test_order_independent_replay_and_conflict_rejection(self) -> None:
        """Two import orders yield identical summaries; conflicting duplicates fail closed."""
        ev1 = {"observation_id": "OBS-1", "escapes_total": 1, "escapes_prevented": 1, "negative_fixtures_total": 2, "negative_fixtures_killed": 2, "confirmed_defects": 3, "false_positives": 1}
        ev2 = {"observation_id": "OBS-2", "escapes_total": 1, "escapes_prevented": 0, "mutants_killed": 4, "mutants_survived": 1, "cost_samples": 1, "wall_time_s": 0.25, "peak_rss_kb": 16384}
        t0 = time.monotonic()
        r_a, e_a = deduplicate_records([ev1, ev2, ev1])
        r_b, e_b = deduplicate_records([ev2, ev1])
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        self.assertFalse(e_a)
        self.assertFalse(e_b)
        self.assertEqual(compute_operational_metrics(r_a), compute_operational_metrics(r_b))
        self.assertLessEqual(elapsed_ms, 500.0)
        conflict = dict(ev1, escapes_total=9)
        _, errs = deduplicate_records([ev1, conflict])
        self.assertTrue(any("Conflicting" in e for e in errs))

    def test_zero_denominators_and_immutable_history_import(self) -> None:
        """Empty observation sets mark ratios unavailable and preserve immutable files."""
        metrics = compute_operational_metrics([])
        self.assertEqual(len(metrics), 11)
        self.assertFalse(metrics["recurrence"]["available"])
        self.assertIsNone(metrics["recurrence"]["value"])
        self.assertEqual(metrics["execution_cost"]["peak_rss"]["unit"], "kB")
        with tempfile.TemporaryDirectory() as tmp:
            hdir = pathlib.Path(tmp) / "history"
            ok1, e1, _ = import_observations(hdir, [{"observation_id": "O1", "escapes_total": 1}])
            self.assertTrue(ok1, e1)
            ok2, e2, _ = import_observations(hdir, [{"observation_id": "O1", "escapes_total": 2}])
            self.assertFalse(ok2)
            self.assertTrue(any("Conflicting" in e for e in e2))
        self.assertEqual(run_assurance_history_cli(REPO_ROOT), 0)

    def test_promotion_and_demotion_gating(self) -> None:
        """Missing enforcement prerequisites block promotion; demotion requires rationale."""
        ok_bad, blockers = evaluate_promotion_eligibility("advisory", "enforced", {"unresolved_false_positives": 1})
        self.assertFalse(ok_bad)
        self.assertGreaterEqual(len(blockers), 4)
        full_ev = {
            "applicability_defined": True,
            "paired_controls_passing": True,
            "measured_wall_s": 0.12,
            "unresolved_false_positives": 0,
            "consumer_evidence_reviewed": True,
        }
        self.assertEqual(evaluate_promotion_eligibility("advisory", "enforced", full_ev), (True, []))
        ok_dem, dem_errs = evaluate_promotion_eligibility("enforced", "advisory", {})
        self.assertFalse(ok_dem)
        self.assertTrue(dem_errs)


if __name__ == "__main__":
    unittest.main()
