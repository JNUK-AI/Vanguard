"""Exercise synthetic compiler proposals without model access."""
import unittest
from unittest.mock import patch
from scripts.local_agent import compiler_tasks as c, delegate


class CompilerTasks(unittest.TestCase):
    def test_contract(self):
        for pkg in c.PACKAGES:
            for row in c.samples(pkg, "paired") + c.samples(pkg, "held"):
                self.assertEqual(c.identify(row), pkg)
                for change in (dict(version=4.0), dict(package=[]), dict(path="private"),
                               {c.PACKAGES[pkg]["fields"][1]: True}):
                    self.assertIsNone(c.identify(row | change))
                self.assertTrue(c.validate(row, c.compact(c.expected(row))))
                for bad in ('{}', '[]', '{"x":1,"x":2}', 'null'):
                    with self.assertRaises(ValueError):
                        c.validate(row, bad)

    def test_strict_keys_and_numbers(self):
        row = c.samples("CC-SELECT", "paired")[0]
        for answer in ('{"probe":5,"control":3.0}', '{"probe":5,"control":3,"probe":5}', " " * 2049):
            with self.assertRaises(ValueError):
                c.validate(row, answer)
        self.assertFalse(c.validate(row, '{"control":3,"probe":5}')["compiles"])
        for pkg, change in (("CC-DOC", {"width": 3}), ("CC-IMPLEMENT", {"capacity": 0}),
                            ("CC-TRIAGE", {"code": 139}), ("CC-REDUCE", {"rotation": 6})):
            self.assertIsNone(c.identify(c.samples(pkg, "paired")[0] | change))

    def test_unapproved_and_disabled(self):
        row = c.samples("CC-SELECT", "paired")[0]
        with patch.object(c, "policy", return_value=None), patch.object(c, "attempt") as attempt:
            self.assertFalse(delegate.route(row)["accepted"])
            attempt.assert_not_called()
        with patch.dict("os.environ", VANGUARD_LOCAL_AGENT="off"):
            self.assertEqual(delegate.route(row)["error"], "disabled")

    def test_fallback_and_blind_review(self):
        row = c.samples("CC-DOC", "paired")[0]
        good = c.compact(c.expected(row))
        usage = dict(input_tokens=12, output_tokens=3)
        def event(text):
            return dict(provider="cloud", text=text, usage=usage, error=None, elapsed_ms=1)
        with patch.object(c, "policy", return_value="mac"), patch.object(c, "local", return_value=event(good)), \
             patch.object(c.savings, "cloud", side_effect=[event("FAIL"), event(good), event("PASS")]) as cloud:
            result = delegate.route(row)
            self.assertTrue(result["accepted"])
            self.assertEqual(result["provider"], "codex")
            self.assertEqual(result["attempts"][0]["error"], "semantic_review")
            self.assertEqual(cloud.call_count, 3)
            self.assertNotIn("mac", cloud.call_args.args[0])
            self.assertNotIn("CC-DOC", cloud.call_args.args[0])

    def test_replay_needs_evidence(self):
        from tests import compiler_qualification as runner
        self.assertEqual(len(list(runner.schedule())), 30)
        self.assertEqual(len(runner.controls()), 25)
        row = c.samples("CC-IMPLEMENT", "paired")[0]
        with self.assertRaises(ValueError):
            runner.verify_attempt(row, "herald", {"usage": None})
        with patch.object(c.dev, "proof", return_value="changed"):
            self.assertFalse(delegate.development_status("CC-DOC", c)["approved"])

    def test_wrong_reply_has_no_review(self):
        row = c.samples("CC-REDUCE", "paired")[0]
        with patch.object(c, "local", return_value=dict(text="{}", error=None)), \
             patch.object(c.savings, "cloud") as cloud:
            self.assertEqual(c.attempt(row, "herald")["error"], "fixture")
            cloud.assert_not_called()

    def test_capacity_is_not_a_free_delivery(self):
        from tests import compiler_qualification as runner
        refusal = dict(usage=None, accepted=False, text="", error="capacity", review=None)
        runner.verify_usage("herald", refusal)
        for bad in (dict(accepted=True), dict(error="fixture"), dict(text="reply")):
            with self.assertRaises(ValueError):
                runner.verify_usage("herald", refusal | bad)
        with self.assertRaises(ValueError):
            runner.verify_usage("cloud", refusal)
