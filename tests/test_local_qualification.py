"""Offline LA-06 decision regressions. No server or live approval during discovery."""

import unittest

from tests import local_qualification as q


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.baseline = dict(quality_screen=True, review_budget=True, cloud_saving_pct=25,
                             assisted={"tasks": 3, "accepted": 3})
        self.trials = [dict(accepted=True, elapsed_ms=100, review_ms=50) for _ in range(3)]

    def decide(self, **options):
        kwargs = dict(isolated=True, offline=True)
        return q.decision("evidence-01", self.baseline, self.trials, **(kwargs | options))

    def test_requires_all_conditions(self):
        self.assertTrue(self.decide()["eligible"])
        for key in ("offline", "isolated"):
            self.assertFalse(self.decide(**{key: False})["eligible"])
        for key, value in (("quality_screen", False), ("review_budget", False),
                           ("cloud_saving_pct", 0), ("cloud_saving_pct", None), ("cloud_saving_pct", -1)):
            previous = self.baseline[key]
            self.baseline[key] = value
            self.assertFalse(self.decide()["eligible"])
            self.baseline[key] = previous

    def test_no_partial_qualification(self):
        self.trials[0]["review_ms"] = 60001
        self.assertFalse(self.decide()["eligible"])
        self.trials[0].update(review_ms=10, accepted=False)
        self.assertFalse(self.decide()["eligible"])
        self.assertFalse(q.decision("unknown", self.baseline, self.trials, True, True)["eligible"])
        self.trials.pop(0)
        self.assertFalse(self.decide()["eligible"])

    def test_wrong_model_or_corpus(self):
        profile = {"model": "expected", "quantisation": "Q8"}
        config = dict(profile, corpus="digest", repetitions=3, max_review_ms=60000, first_pass_required=1)
        q.match(profile, config, "digest")
        for key, value in (("model", "other"), ("quantisation", "Q4"), ("repetitions", 1),
                           ("max_review_ms", 90000), ("first_pass_required", 0), ("corpus", "old")):
            with self.assertRaises(ValueError):
                q.match(profile, {**config, key: value}, "digest")

    def test_prose_needs_review(self):
        candidate = dict(text="candidate", review=dict(provider="cloud", error=None, text="PASS"))
        self.assertTrue(q.approved_comment(candidate))
        for change in (None, {"text": "FAIL"}, {"text": "PASS", "provider": "local", "error": None}):
            self.assertFalse(q.approved_comment(dict(candidate, review=change)))

    def test_offline_proof(self):
        proof = dict(interfaces=["lo"], error="transport_error", exit_code=0, status="COMPLETE",
                     pre_source_digest="fixed", post_source_digest="fixed")
        self.assertTrue(q.offline_ok(proof))
        for key, value in (("interfaces", ["lo","eth0"]), ("error", None), ("exit_code", 1),
                           ("status", "FAILED"), ("post_source_digest", "drift")):
            self.assertFalse(q.offline_ok({**proof, key: value}))

    def test_replay_detects_changed_verdict(self):
        from unittest.mock import patch
        record = dict(arm="assisted", case="evidence-01",
                      attempts=[dict(provider="local", model="expected", error=None)])
        with patch.object(q.local_savings, "gate", return_value="label"):
            with self.assertRaises(ValueError):
                q.replay_ledger({"model": "expected"}, record, set())

    def test_new_comment_stays_with_orchestrator(self):
        from unittest.mock import patch
        record = dict(model="expected", usage=dict(prompt_tokens=10, completion_tokens=5),
                      error=None, content="new", elapsed_ms=2)
        with patch.object(q, "dispatch", return_value=record), \
                patch.object(q, "preview", return_value=dict(error=None, diff="+++ b/Review.hpp")):
            result = q.trial({"model": "expected"}, "review-01", {"old"})
            self.assertEqual(result["error"], "fresh_review_required")
            self.assertFalse(result["accepted"])
            self.assertTrue(q.trial({"model": "expected"}, "review-01", {"new"})["accepted"])
