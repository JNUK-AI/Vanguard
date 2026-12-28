"""Replay the VG-01 oracle in temporary directories, offline and without build artefacts."""

import json
import unittest

from scripts import assurance_baseline as baseline


class HistoryBaselineTests(unittest.TestCase):
    """Compare the command and report API with independent expectations. @satisfies REQ-VG-030-01"""

    @classmethod
    def setUpClass(cls):
        """Collect each result once. @satisfies REQ-VG-030-01"""
        cls.actual = baseline.capture()

    def test_saved_cases(self):
        """Detect changed streams, metrics or file effects. @satisfies REQ-VG-030-02"""
        expected = json.loads((baseline.DATA / "expected.json").read_text(encoding="utf-8"))
        self.assertEqual(set(self.actual), {"valid", "single", "empty", "missing", "duplicate",
                                            "conflict", "malformed", "missing_id"})
        self.assertEqual(set(self.actual), set(expected))
        for name, result in self.actual.items():
            with self.subTest(case=name):
                self.assertEqual(json.dumps(result, sort_keys=True), json.dumps(expected[name], sort_keys=True))

    def test_directory_states(self):
        """Distinguish missing and empty without relying on output. @satisfies REQ-VG-030-03"""
        empty, missing = self.actual["empty"], self.actual["missing"]
        self.assertTrue(empty["directory_exists"])
        self.assertFalse(missing["directory_exists"])
        self.assertEqual(empty["process"], missing["process"])
        self.assertEqual(empty["report"], missing["report"])
        self.assertEqual(empty["process"]["exit"], 0)
        self.assertEqual(empty["report"]["observation_count"], 0)
        self.assertFalse(empty["report"]["metrics"]["automated_prevention"]["available"])

    def test_duplicates_and_errors(self):
        """Reject conflicts and preserve the successful duplicate. @satisfies REQ-VG-030-02"""
        self.assertEqual(self.actual["duplicate"], self.actual["single"])
        self.assertEqual(len(self.actual["duplicate"]["created"]), 1)
        for name, diagnostic in (("conflict", "Conflicting duplicate"), ("malformed", "unreadable history"),
                                 ("missing_id", "missing non-empty")):
            with self.subTest(case=name):
                result = self.actual[name]
                self.assertEqual(result["process"]["exit"], 1)
                self.assertEqual(result["process"]["stdout"], "")
                self.assertIn(diagnostic, result["process"]["stderr"])
                self.assertFalse(result["created"])
                self.assertEqual(result["report"]["metrics"], {})

    def test_metrics(self):
        """Check aggregation, units and rounding independently. @satisfies REQ-VG-030-04"""
        single = self.actual["single"]["report"]["metrics"]
        self.assertEqual(single["automated_prevention"]["value"], 0.666667)
        valid = self.actual["valid"]
        self.assertEqual(valid["report"]["observation_count"], 2)
        self.assertEqual(len(valid["created"]), 2)
        metrics = valid["report"]["metrics"]
        self.assertEqual(len(metrics), 11)
        self.assertTrue(all(metric["available"] for metric in metrics.values()))
        self.assertEqual(metrics["escapes"]["value"], 5)
        self.assertEqual(metrics["automated_prevention"]["value"], 0.6)
        self.assertEqual(metrics["execution_cost"]["wall_time"]["value"], 0.125)
        self.assertEqual(metrics["execution_cost"]["peak_rss"]["unit"], "kB")
