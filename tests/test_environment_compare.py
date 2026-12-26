"""Unit tests for environment upgrade comparison, rollback verification, and qualification lanes."""

from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.environment_compare import (
    classify_proof_deltas,
    compare_environment_runs,
    summarise_qualification_lanes,
    verify_rollback_digest,
)


class EnvironmentCompareTests(unittest.TestCase):
    """Verify proof regression holds, metric diffs, rollback checks, and incomplete lane flags."""

    def test_compare_runs_holds_on_inconclusive_proof(self) -> None:
        base = {"rules": {"R1": "PASS"}, "proofs": {"p1": "PASS", "p2": "PASS"}, "coverage": {"lines_covered": 10}, "duration_s": 1.0, "peak_rss_kb": 10000}
        cand = {"rules": {"R1": "PASS"}, "proofs": {"p1": "PASS", "p2": "INCONCLUSIVE"}, "coverage": {"lines_covered": 12}, "duration_s": 1.5, "peak_rss_kb": 11000}
        diff = compare_environment_runs(base, cand)
        self.assertTrue(diff["hold_promotion"])
        self.assertEqual(diff["recommendation"], "HOLD")
        self.assertEqual(diff["coverage_delta"]["lines_covered"], 2)
        self.assertEqual(diff["duration_delta_s"], 0.5)
        self.assertEqual(diff["peak_rss_delta_kb"], 1000)

    def test_classify_improvements_and_rollback_digest(self) -> None:
        deltas, hold = classify_proof_deltas({"p1": "FAIL"}, {"p1": "PASS"})
        self.assertFalse(hold)
        self.assertEqual(deltas[0]["classification"], "IMPROVEMENT")
        prior = "localhost/vanguard-full@sha256:" + "d" * 64
        self.assertTrue(verify_rollback_digest(prior, prior)[0])
        self.assertFalse(verify_rollback_digest("bad:tag", prior)[0])
        self.assertFalse(verify_rollback_digest(prior, "localhost/vanguard-full@sha256:" + "e" * 64)[0])

    def test_qualification_lanes_mark_untested_incomplete(self) -> None:
        summary = summarise_qualification_lanes({"native": {"status": "PASS", "evidence": "build/native"}})
        self.assertFalse(summary["all_lanes_passed"])
        self.assertEqual(summary["lanes"]["native"]["status"], "PASS")
        self.assertEqual(summary["lanes"]["podman_rootless"]["status"], "INCOMPLETE")
        self.assertIn("docker", summary["incomplete_lanes"])


if __name__ == "__main__":
    unittest.main()
