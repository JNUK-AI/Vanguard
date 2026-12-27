"""Offline tests for the Phase 1 fixture contracts."""

import unittest
from unittest.mock import patch

from scripts.local_agent import packages as p


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(version=2, package="VG-01", total=3, prevented=1)
        self.valid = '{"observation_id":"OBS-1","escapes_total":3,"escapes_prevented":1}'
        self.conflict = self.valid.replace(":3", ":4")
        self.body = "\n".join([self.valid, self.valid, self.conflict])

    def test_scope(self):
        self.assertEqual(p.identify(self.row), "VG-01-3-1")
        for change in (dict(total=True), dict(prevented=-1), dict(total=10), dict(version=2.0),
                       dict(total=0), dict(path="history"), dict(package="WS-01"), dict(package=[])):
            self.assertIsNone(p.identify(self.row | change))

    def test_history(self):
        trace = p.validate(self.row, self.body)
        self.assertEqual(trace["duplicate"]["exit"], 0)
        self.assertEqual(trace["conflict"]["exit"], 1)
        self.assertEqual(trace["missing"]["exit"], 0)
        for invalid in (self.body + "\nextra", self.body.replace(":3", ":true"),
                        self.body.replace(":3", ":3.0"), self.body.replace(self.conflict, self.valid),
                        self.body.replace('{"observation_id"', '{"extra":1,"observation_id"')):
            with self.assertRaises(ValueError):
                p.validate(self.row, invalid)

    def test_mutations(self):
        body = "\n".join([self.valid, self.valid[:-1] + ",}", self.valid[:-1]])
        with patch.object(p, "probe", return_value={"ok": True}) as probe:
            p.validate(dict(self.row, package="VO-01"), body)
            probe.assert_called_once()
            with self.assertRaises(ValueError):
                p.validate(dict(self.row, package="VO-01"), body.replace(",}", "}"))


class RoutingTests(unittest.TestCase):
    def test_package_counts_and_holdout(self):
        from tests import local_packages as run

        self.assertFalse(set(run.inputs(run.PAIRED)) & set(run.inputs(run.UNSEEN)))
        trials = {k: [dict(accepted=True, review_ms=1)] * 3 for k in p.PACKAGES}
        metrics = {k: dict(cloud_saving_pct=20, quality_screen=True, review_budget=True,
                           assisted=dict(tasks=3, accepted=3)) for k in run.inputs(run.PAIRED)}
        self.assertTrue(run.decide(metrics, trials, True)["VG-01"]["eligible"])
        self.assertFalse(run.decide(metrics, trials, False)["VG-01"]["eligible"])
        metrics["VG-01-7-3"]["cloud_saving_pct"] = 0
        decisions = run.decide(metrics, trials, True)
        self.assertFalse(decisions["VG-01"]["eligible"])
        self.assertTrue(decisions["VO-01"]["eligible"])

    def test_closed_routing(self):
        from scripts.local_agent import delegate as d

        row = dict(version=2, package="VO-01", total=2, prevented=1)
        with patch.object(d, "package_policy", return_value=None), patch.object(p, "attempt") as attempt:
            self.assertFalse(d.route(row)["accepted"])
            self.assertFalse(d.route(dict(row, path="other"))["accepted"])
            attempt.assert_not_called()
        with self.assertRaises(ValueError):
            d.unique_fields([("total", 1), ("total", 2)])

    def test_fallback(self):
        from scripts.local_agent import delegate as d

        row = dict(version=2, package="VO-01", total=2, prevented=1)
        usage = dict(input_tokens=10, output_tokens=2)
        good = dict(error=None, text="proposal", elapsed_ms=1, usage=usage, review_ms=2,
                    review=dict(usage=usage), trace={}, accepted=True)
        with patch.object(d, "package_policy", return_value={}), patch.object(p, "attempt", side_effect=[OSError(), good]):
            result = d.route(row)
            self.assertEqual(result["provider"], "codex")
            self.assertEqual(len(result["attempts"]), 2)

    def test_unapproved_reply(self):
        from tests import replay_packages as audit

        result = dict(provider="cloud", usage=dict(input_tokens=12, output_tokens=1),
                      error=None, accepted=True, review=None)
        with self.assertRaises(ValueError):
            audit.verify_attempt({}, result, "cloud")
