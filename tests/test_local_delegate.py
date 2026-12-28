"""Offline delegation tests. Never call a live provider."""

import json
import os
import unittest
from unittest.mock import patch

from scripts.local_agent import delegate as d


def answer(text):
    return dict(text=text, error=None, usage=dict(input_tokens=10, output_tokens=2), elapsed_ms=30)


def record(text):
    return dict(content=text, usage=dict(prompt_tokens=12, completion_tokens=4), elapsed_ms=15,
                model=d.MODEL, error=None, finish_reason="stop")


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.scope = patch.object(d, "ready", return_value=True)
        self.scope.start()
        self.addCleanup(self.scope.stop)
        self.local = patch.object(d, "dispatch", return_value=record("return offset + length <= 32;"))
        self.send = self.local.start()
        self.addCleanup(self.local.stop)
        self.review = patch.object(d.savings, "cloud", return_value=answer("PASS"))
        self.codex = self.review.start()
        self.addCleanup(self.review.stop)

    def test_scope(self):
        for case in ("unknown", {"task": "tests", "inputs": {"source": "secret"}}):
            self.assertFalse(d.route(case)["accepted"])
        with patch.dict(os.environ, VANGUARD_LOCAL_AGENT="off"):
            self.assertFalse(d.route("implementation")["accepted"])
        with patch.object(d, "ready", return_value=False):
            self.assertFalse(d.route("implementation")["accepted"])
        self.send.assert_not_called()
        self.codex.assert_not_called()

    def test_exact_match(self):
        row = d.q.read(d.DATA / "coding/evaluation.json")["cases"][0]
        self.assertFalse(d.route(dict(row, extra=True))["accepted"])
        result = d.route(row)
        self.assertEqual(result["provider"], "local")
        self.assertTrue(result["accepted"])
        self.codex.assert_called_once()

    def test_review_rejection(self):
        self.codex.side_effect = [answer("FAIL"), answer("return offset + length <= 32;"), answer("PASS")]
        result = d.route("implementation")
        self.assertEqual(result["provider"], "codex")
        self.assertEqual(result["attempts"][0]["error"], "semantic_review")
        self.assertEqual(self.codex.call_count, 3)

    def test_outage_and_bad_fallback(self):
        self.send.side_effect = OSError()
        self.codex.return_value = answer("return true;")
        result = d.route("implementation")
        self.assertFalse(result["accepted"])
        self.assertIsNone(result["proposal"])
        self.send.assert_called_once()
        self.codex.assert_called_once()

    def test_bad_model_and_missing_usage(self):
        for change in (dict(model="4B"), dict(usage=None), dict(finish_reason="length")):
            self.send.return_value = dict(record("return offset + length <= 32;"), **change)
            self.assertFalse(d.route("implementation")["accepted"])

    def test_rejected_text_stays_local(self):
        self.send.return_value = record("#include <invented>")
        self.codex.side_effect = [answer("return offset + length <= 32;"), answer("PASS")]
        result = d.route("implementation")
        self.assertEqual(result["provider"], "codex")
        self.assertNotIn("invented", str(self.codex.call_args_list))
        self.assertNotIn("invented", json.dumps(result))

    def test_wrong_or_missing_review(self):
        self.codex.side_effect = [answer("PASS with changes"), answer("return true;")]
        self.assertFalse(d.route("implementation")["accepted"])
        self.codex.side_effect = OSError()
        self.assertFalse(d.route("implementation")["accepted"])

    def test_evidence_review_format(self):
        fixtures = json.loads((d.DATA / "regressions.json").read_text())
        self.send.return_value = dict(record(fixtures["controls"]["evidence-01"]), model=d.HERALD)
        with patch.object(d.savings, "gate", return_value=None):
            self.assertEqual(d.route("evidence-01")["provider"], "local")
            self.codex.assert_called_once()
        prompt = self.codex.call_args.args[0]
        self.assertNotIn("Return JSON only", prompt)
        self.assertIn("PASS", prompt)


class EligibilityTests(unittest.TestCase):
    def test_decision(self):
        case = "tests"
        good = dict(eligible=True, failed=[], first_pass=3, cloud_saving_pct=100, mode="plain")
        offline = dict(interfaces=["lo"], error="transport_error", exit_code=0, status="COMPLETE",
                       pre_source_digest="match", post_source_digest="match")
        self.assertTrue(d.approved(case, dict(decisions={case: good}, offline=offline)))
        for key, bad in (("mode", "schema"), ("eligible", False), ("first_pass", 2),
                         ("cloud_saving_pct", 0), ("failed", ["offline"])):
            verdict = {**good, key: bad}
            self.assertFalse(d.approved(case, dict(decisions={case: verdict}, offline=offline)))

    def test_stale_profile_and_checker(self):
        cfg = d.configuration("implementation")
        self.assertFalse(d.ready("implementation", dict(cfg, endpoint="other")))
        with self.assertRaises(ValueError):
            d.ready("implementation", dict(cfg, model="wrong"))
        with patch.object(d, "digest", return_value="stale"):
            self.assertFalse(d.ready("implementation", cfg))


class CapabilityTests(unittest.TestCase):
    def test_capabilities(self):
        for case in ("evidence-01", "tests", "review-01", "implementation", "correction"):
            with self.subTest(case=case):
                profile = d.configuration(case)
                herald = case in ("evidence-01", "tests")
                self.assertEqual(profile["model"], d.HERALD if herald else d.MODEL)
                host = "127.0.0.1" if herald else "m1-mac-studio"
                self.assertEqual(profile["endpoint"], f"http://{host}:9999/v1")
                self.assertIn(case, profile["prompts"])

    def test_wrong_capability(self):
        with patch.object(d, "configuration", return_value=d.configuration("implementation")), \
                patch.object(d, "dispatch") as send, patch.object(d.savings, "cloud") as cloud:
            self.assertFalse(d.route("tests")["accepted"])
            send.assert_not_called()
            cloud.assert_not_called()

    def test_pinned_evidence(self):
        for case, cap in d.CAPABILITIES.items():
            with self.subTest(case=case):
                self.assertTrue(d.measured(case, cap))
                self.assertIsNone(d.measured(case, cap._replace(proof="stale")))

    def test_herald_failure_falls_back_once_to_codex(self):
        proposed = d.review.CONTROLS["tests"]
        with patch.object(d, "ready", return_value=True), patch.object(d, "dispatch", side_effect=OSError()) as send, \
                patch.object(d.savings, "cloud", side_effect=[answer(proposed), answer("PASS")]) as cloud:
            result = d.route("tests")
        self.assertEqual(result["provider"], "codex")
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[1]["model"], d.HERALD)
        self.assertEqual(cloud.call_count, 2)
        self.assertEqual(cloud.call_args_list[0].args[0], d.configuration("tests")["prompts"]["tests"])
        self.assertEqual(len(result["attempts"]), 2)

    def test_dispatch_envelope(self):
        for case, route in d.CAPABILITIES.items():
            cfg = d.configuration(case)
            data = dict(record("proposal"), model=route.model, revision=cfg["revision"],
                        corpus_sha256=cfg["corpus"], corpus_version=1, case=case)
            with patch.object(d.subprocess, "run") as proc:
                proc.return_value.returncode = 0
                proc.return_value.stdout = json.dumps(data)
                self.assertEqual(d.dispatch(case, cfg), data)
                self.assertEqual(proc.call_args.args[0], [route.dispatcher, cfg["endpoint"], case,
                                                         route.model, "30000", d.MODES[case]])
                for mutation in (dict(case="other"), dict(revision="old"), dict(corpus_sha256="old")):
                    proc.return_value.stdout = json.dumps(dict(data, **mutation))
                    with self.assertRaises(ValueError):
                        d.dispatch(case, cfg)

    def test_status_checks_approvals_without_inference(self):
        with patch.object(d, "dispatch") as send, patch.object(d.savings, "cloud") as cloud, \
                patch.object(d, "checked_tools", return_value=True), patch.object(d, "package_policy", return_value=None):
            result = d.status()
            self.assertTrue(all(result["routes"][case]["approved"] for case in d.CAPABILITIES))
            self.assertFalse(result["routes"]["VG-01"]["approved"])
            with patch.dict(os.environ, VANGUARD_LOCAL_AGENT="off"):
                self.assertFalse(d.status()["enabled"])
            send.assert_not_called()
            cloud.assert_not_called()

    def test_correction_context(self):
        prompt = d.audit_prompt("correction", d.configuration("correction"), dict(text=d.review.FIXED))
        self.assertIn("global function", prompt)
        self.assertIn("demo::Item is already declared", prompt)
        self.assertIn(d.review.FIXED, prompt)
