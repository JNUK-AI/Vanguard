"""Offline contract, control and decision tests."""
import unittest
from unittest.mock import patch
from scripts.local_agent import delegate
from scripts.local_agent import development as dev


class DevelopmentTests(unittest.TestCase):
    def test_scope(self):
        row = dict(version=3, package="VO-03", left=0, top=1, size=5, offset=2)
        self.assertEqual(dev.identify(row), "VO-03")
        for delta in (dict(path="test"), dict(size=True), dict(offset=5), dict(left=1.0),
                      dict(package=[]), dict(version=3.0), dict(top=1025)):
            self.assertIsNone(dev.identify(row | delta))

    def test_oracles(self):
        for pkg in dev.PACKAGES:
            for row in dev.samples(pkg, "paired") + dev.samples(pkg, "held"):
                expected = dev.expected(row)
                self.assertEqual(dev.parse(row, dev.compact(expected)), expected)
                for bad in ("{}", "[]", "null", "false", dev.compact(dict(expected, extra=True))):
                    with self.assertRaises(ValueError):
                        dev.parse(row, bad)

    def test_bad_objects(self):
        row = dev.samples("OR-03", "paired")[0]
        expected = dev.expected(row)
        for change in (dict(selected=True), dict(unknown_ok=0), dict(highlighted=20)):
            with self.assertRaises(ValueError):
                dev.parse(row, dev.compact(expected | change))
        with self.assertRaises(ValueError):
            dev.parse(row, '{"selected":2,' + dev.compact(expected)[1:])

    def test_preference(self):
        pkg = "VG-04"
        data = {a: {pkg: dict(eligible=False, mean_ms=i)} for i, a in enumerate(dev.PROFILES)}
        self.assertIsNone(dev.preferred(data, pkg))
        data["mac"][pkg]["eligible"] = True
        self.assertEqual(dev.preferred(data, pkg), "mac")
        data["herald"][pkg]["eligible"] = True
        self.assertEqual(dev.preferred(data, pkg), "herald")

    @patch.dict("os.environ", VANGUARD_LOCAL_AGENT="on")
    @patch.object(dev, "policy", return_value="herald")
    @patch.object(dev, "attempt")
    def test_fallback(self, attempt, policy):
        row = dev.samples("VG-04", "held")[0]
        usage = dict(input_tokens=5, output_tokens=6)
        answer = dict(error=None, accepted=True, test="checked", text=dev.compact(dev.expected(row)),
                      review=dict(usage=usage), usage=usage, elapsed_ms=1, review_ms=2)
        attempt.side_effect = [OSError(), answer]
        result = delegate.route(row)
        self.assertEqual([a.args[1] for a in attempt.call_args_list], ["herald", "cloud"])
        self.assertEqual((result["provider"], result["proposal"]), ("codex", "checked"))
        attempt.side_effect = [dict(answer, accepted=False, error="semantic_review"), ValueError()]
        result = delegate.route(row)
        self.assertIsNone(result["proposal"])
        self.assertNotIn("checked", str(result))
        self.assertEqual(len(result["attempts"]), 2)
        policy.return_value = None
        self.assertFalse(delegate.route(row)["attempts"])

    def test_identity_and_limits(self):
        profile = {"model": "expected"}
        record = dict(model="other", choices=[dict(message={"content": "{}"}, finish_reason="stop")],
                      usage=dict(prompt_tokens=12, completion_tokens=3))
        with self.assertRaises(ValueError):
            dev.normalise(profile, record, 5)
        record.update(profile)
        self.assertIsNone(dev.normalise(profile, record, 5)["error"])
        self.assertTrue(dev.normalise(profile, record, 30001)["error"])
        record["usage"]["completion_tokens"] = 513
        self.assertTrue(dev.normalise(profile, record, 5)["error"])

    @patch.object(dev, "project_hash", return_value="fixture")
    def test_replay_requires_complete_evidence(self, project):
        from tests import development_qualification as runner
        cfg = runner.configuration()
        self.assertEqual(len(list(runner.schedule())), 18)
        self.assertEqual(len(cfg["held"]), 9)
        row = dev.samples("VG-04", "held")[0]
        usage = dict(input_tokens=10, output_tokens=5)
        text = dev.compact(dev.expected(row))
        item = dict(provider="local", model=cfg["profiles"]["mac"]["model"], accepted=True,
                    review=dict(provider="cloud", text="PASS", error=None, usage=usage),
                    usage=usage, error=None, text=text, test=dev.validate(row, text),
                    review_ms=20, elapsed_ms=50, finish="stop")
        runner.verify_attempt(row, "mac", item)
        for change in (dict(review=None), dict(model="different"), dict(review_ms=60001),
                       dict(test="changed"), dict(usage=None), dict(text="{}")):
            with self.assertRaises(ValueError):
                runner.verify_attempt(row, "mac", item | change)

    @patch.dict("os.environ", VANGUARD_LOCAL_AGENT="off")
    @patch.object(dev, "policy", side_effect=AssertionError)
    def test_disabled(self, policy):
        self.assertEqual(delegate.route(dev.samples("OR-03", "held")[0])["error"], "disabled")

    def test_drift(self):
        with patch.object(dev, "proof", return_value="stale"):
            for pkg in dev.PACKAGES:
                self.assertFalse(delegate.development_status(pkg)["approved"])

    def test_missing_project(self):
        with patch.object(dev, "project_hash", side_effect=FileNotFoundError):
            for pkg in dev.PACKAGES:
                self.assertFalse(delegate.development_status(pkg)["approved"])
