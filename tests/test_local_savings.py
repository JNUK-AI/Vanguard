"""Offline LA-05 regression tests. Never launch a model during test discovery."""

import unittest
from unittest.mock import patch

from tests import local_accounting as ledger
from tests import local_savings as bench


def generation(provider, tokens, passed):
    return dict(provider=provider, usage=dict(input_tokens=tokens, output_tokens=5, cached_input_tokens=2),
                error=None if passed else "label", review_ms=10, review=None)


def sample():
    return [dict(arm="cloud", case="a", pair=1, elapsed_ms=100,
                 attempts=[generation("cloud", 95, True)]),
            dict(arm="assisted", case="a", pair=1, elapsed_ms=200,
                 attempts=[generation("local", 45, False), generation("cloud", 95, True)])]


class SavingsTests(unittest.TestCase):
    def test_fallback_and_review(self):
        rows = sample()
        report = ledger.compare(rows)
        self.assertEqual(report["cloud_saving_pct"], 0)
        assisted = report["assisted"]
        self.assertEqual(assisted["local_tokens"], 50)
        self.assertEqual(assisted["cloud_tokens"], 100)
        self.assertEqual(assisted["first_pass"], 0)
        self.assertEqual(assisted["review_ms_per_accept"], 20)
        self.assertEqual(assisted["elapsed_ms_per_accept"], 200)
        rows[1]["attempts"][1]["review"] = generation("cloud", 15, True)
        self.assertEqual(ledger.compare(rows)["assisted"]["cloud_tokens"], 120)

    def test_unknown_and_zero(self):
        rows = sample()
        rows[1]["attempts"][0]["usage"] = None
        self.assertIsNone(ledger.compare(rows)["cloud_saving_pct"])
        rows[1]["attempts"].pop()
        report = ledger.compare(rows)
        self.assertIsNone(report["assisted"]["cloud_per_accept"])
        self.assertIsNone(report["cloud_saving_pct"])

    def test_pair_integrity(self):
        rows = sample()
        rows[0]["case"] = "b"
        self.assertIsNone(ledger.compare(rows)["cloud_saving_pct"])
        with self.assertRaises(ValueError):
            ledger.compare(sample() * 2)

    def test_cached_usage(self):
        usage = {"input_tokens": 90, "cached_input_tokens": 45, "output_tokens": 10,
                 "reasoning_output_tokens": 5}
        self.assertEqual(ledger.count(usage), 100)
        self.assertIsNone(ledger.count({"input_tokens": 1}))
        self.assertIsNone(ledger.count({"input_tokens": -1, "output_tokens": 10}))

    def test_schedule(self):
        jobs = list(bench.schedule(3))
        self.assertEqual(len(jobs), 12)
        self.assertEqual([arm for _, case, arm in jobs if case == "review-01"],
                         ["cloud", "assisted", "assisted", "cloud", "cloud", "assisted"])

    def test_cloud_events(self):
        events = [{"type":"item.completed","item":{"type":"agent_message","text":"PASS"}},
                  {"type":"turn.completed","usage":{"input_tokens":3,"output_tokens":1}}]
        self.assertEqual(bench.decode(events)["text"], "PASS")
        self.assertIsNone(bench.decode(events[:-1])["usage"])
        self.assertIsNotNone(bench.decode(events + events)["error"])

    def test_bounded_fallback(self):
        with patch.object(bench, "attempt", return_value=generation("local", 12, False)) as mock:
            row = bench.deliver({}, 1, "evidence-01", "assisted")
        self.assertEqual(len(row["attempts"]), 2)
        self.assertEqual([call.args[-1] for call in mock.call_args_list], ["local", "cloud"])

    def test_failed_pair_counts_towards_per_accept(self):
        rows = sample()
        for arm, provider in (("cloud", "cloud"), ("assisted", "local")):
            rows.append(dict(arm=arm, case="a", pair=2, elapsed_ms=60,
                             attempts=[generation(provider, 15, False)]))
        result = ledger.compare(rows)
        self.assertEqual(result["cloud"]["cloud_per_accept"], 120)
        self.assertEqual(result["assisted"]["local_per_accept"], 70)
        self.assertEqual(result["assisted"]["elapsed_ms_per_accept"], 260)

    def test_reviewer_is_source_blind(self):
        config = {"prompts": {"review-01": "synthetic"}}
        answer = dict(text="comment", error=None, usage={}, provider="local")
        verdict = dict(text="FAIL", error=None, usage={}, provider="cloud")
        with patch.object(bench, "local", return_value=answer), patch.object(bench, "gate", return_value=None), \
                patch.object(bench, "cloud", return_value=verdict) as mock:
            result = bench.attempt(config, "review-01", "local")
        self.assertEqual(result["error"], "semantic_review")
        self.assertEqual(result["review"], verdict)
        self.assertEqual(mock.call_args.args[0], bench.RUBRIC + 'synthetic\nCandidate:\n"comment"')

    def test_common_cpp_gate(self):
        config = {"prompts": {"evidence-01": "question"}}
        with patch.object(bench, "gate", return_value="label") as check, \
                patch.object(bench, "cloud", return_value=dict(error=None)), \
                patch.object(bench, "local", return_value=dict(error=None)):
            for provider in ("local", "cloud"):
                self.assertEqual(bench.attempt(config, "evidence-01", provider)["error"], "label")
            self.assertEqual(check.call_count, 2)

    def test_archived_runner_identity(self):
        """Reconstruct the recorded benchmark versions without changing the checkout."""
        from hashlib import sha256
        import json
        from pathlib import Path
        import subprocess
        import tempfile

        runner = Path(bench.__file__).resolve()
        reports = runner.parents[1] / "docs/reports"
        for name in ("la05-mac-studio", "la05-mac-studio-9b"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "tests" / runner.name
                target.parent.mkdir()
                target.write_bytes(runner.read_bytes())
                folder = reports / name
                hashes = json.loads((folder / "configuration.json").read_text())["hashes"]
                subprocess.run(["git", "apply", "-p0", str(folder / "measurement-version.diff")],
                               cwd=tmp, check=True, capture_output=True)
                self.assertEqual(sha256(target.read_bytes()).hexdigest(), hashes[runner.name])
