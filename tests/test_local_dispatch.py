"""Exercise LA-02 transport and LA-03 review against a local HTTP fixture without model access."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Thread
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Handler(BaseHTTPRequestHandler):
    """Record requests and return controlled OpenAI responses."""

    def log_message(self, *args):
        """Keep the fixture quiet."""

    def send_json(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.server.paths.append(self.path)
        self.send_json({"data": [{"id": name} for name in self.server.models]})

    def do_POST(self):
        self.server.paths.append(self.path)
        self.server.body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.server.mode == "delay":
            time.sleep(0.4)
            return
        response = {"choices": [{"finish_reason": self.server.mode, "message": {"content": "example"}}]}
        if self.server.mode == "mismatch":
            response["model"] = "another"
        if self.server.usage is not None:
            response["usage"] = self.server.usage
        self.send_json(response)


class DispatchTests(unittest.TestCase):
    """Test the standalone dispatcher when the VictoriOS codec is available."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        codec = Path(os.getenv("VICTORIOS_JSON_DIR", ROOT.parent / "victorios/userspace/libs/json"))
        if not codec.is_dir():
            raise unittest.SkipTest("Set VICTORIOS_JSON_DIR to the VictoriOS JSON library")
        cls.binary = Path(cls.temp.name) / "local-dispatch"
        subprocess.run(["cmake", "-S", ROOT / "scripts/local_agent", "-B", cls.temp.name,
                        f"-DVICTORIOS_JSON_DIR={codec.resolve()}"], check=True)
        subprocess.run(["cmake", "--build", cls.temp.name, "--parallel", "3"], check=True)

    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.paths = []
        server.models = ["fixture"]
        server.mode = "stop"
        server.usage = {"prompt_tokens": 96, "completion_tokens": 12, "total_tokens": 108}
        self.server = server
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.shutdown)

    def invoke(self, *args, error=None):
        url = f"http://127.0.0.1:{self.server.server_port}/v1"
        proc = subprocess.run([self.binary, url, *args], capture_output=True, timeout=5)
        result = json.loads(proc.stdout)
        self.assertEqual(proc.returncode == 0, error is None, result)
        self.assertEqual(result["error"], error)
        self.assertGreaterEqual(result["elapsed_ms"], 0)
        return result

    def test_bounded_request(self):
        result = self.invoke("evidence-01")
        self.assertEqual(self.server.paths, ["/v1/models", "/v1/chat/completions"])
        body = self.server.body
        self.assertEqual((body["max_tokens"], body["stream"]), (512, False))
        self.assertEqual(body["model"], "fixture")
        corpus = ROOT / "data/local-agent/v1"
        task = json.loads((corpus / "contract.json").read_text())["tasks"]["table"]
        inputs = json.loads((corpus / "evaluation.json").read_text())["cases"][0]["inputs"]
        self.assertEqual(len(body["messages"]), 1)
        instruction, payload = body["messages"][0]["content"].split("\n")
        self.assertEqual(instruction, task["instruction"])
        self.assertEqual(json.loads(payload), inputs)
        self.assertEqual(result["usage"], self.server.usage)
        self.assertEqual(result["content"], "example")

    def test_selection(self):
        self.invoke("review-01", "missing", error="model_unavailable")
        self.server.models.append("second")
        self.invoke("review-01", error="model_ambiguous")
        self.assertEqual(self.server.paths, ["/v1/models"] * 2)
        self.server.usage = None
        self.assertIsNone(self.invoke("review-01", "second")["usage"])
        self.assertEqual(self.server.body["model"], "second")

    def test_truncation(self):
        self.server.mode = "length"
        result = self.invoke("review-01", error="truncated")
        self.assertEqual(result["finish_reason"], "length")
        self.assertEqual(result["usage"], self.server.usage)
        self.assertIsNone(result["content"])

    def test_reported_model_and_budget(self):
        self.server.mode = "mismatch"
        self.invoke("review-01", error="model_mismatch")
        self.server.mode = "stop"
        self.server.usage["prompt_tokens"] = 2049
        self.invoke("review-01", error="token_budget")
        self.server.models = []
        self.invoke("review-01", error="model_unavailable")

    def test_timeout(self):
        self.server.mode = "delay"
        self.invoke("review-01", "fixture", "120", error="timeout")
        self.assertEqual(self.server.paths.count("/v1/chat/completions"), 1)

    def test_invalid_endpoint(self):
        for base in ("file:///tmp/a", "https:///v1", "https://:80", "https://user@host", "https://host/?q"):
            with self.subTest(base=base):
                proc = subprocess.run([self.binary, base, "review-01"], capture_output=True, timeout=5)
                self.assertNotEqual(proc.returncode, 0)
                self.assertEqual(json.loads(proc.stdout)["error"], "invalid_endpoint")

    def test_invalid_case(self):
        self.invoke("sample-window", error="unknown_case")
        self.assertFalse(self.server.paths)

    def review(self, record, *args, error=None, cwd=ROOT):
        payload = record if isinstance(record, str) else json.dumps(record)
        proc = subprocess.run([self.binary.with_name("local-review"), *args], cwd=cwd,
                              input=payload, text=True, capture_output=True, timeout=10)
        verdict = json.loads(proc.stdout)
        self.assertEqual(proc.returncode, int(error is not None), verdict)
        self.assertEqual(verdict["error"], error)
        if error:
            self.assertIsNone(verdict["diff"])
        return verdict

    def test_review_corpus(self):
        record = self.invoke("review-01")
        corpus = ROOT / "data/local-agent/v1/regressions.json"
        fixtures = json.loads(corpus.read_text())
        for case, content in fixtures["controls"].items():
            result = self.review({**record, "case": case, "content": content})
            self.assertIsNone(result["diff"])
        for row in fixtures["reject"]:
            self.review({**record, "case": row["id"], "content": row["reply"]}, error=row["error"])

    def test_review_envelope(self):
        record = self.invoke("review-01")
        self.review("{", error="invalid_record")
        self.review({**record, "corpus_sha256": "old"}, error="corpus_mismatch")
        self.review({**record, "finish_reason": "length"}, error="incomplete")
        self.review({**record, "error": "timeout"}, error="incomplete")
        self.review({**record, "edits": ["other.cpp"]}, error="invalid_record")
        self.review({**record, "case": "sample-window"}, error="unknown_case")

    def test_preview_collision(self):
        record = self.invoke("review-01")
        corpus = ROOT / "data/local-agent/v1/regressions.json"
        record["content"] = json.loads(corpus.read_text())["controls"]["review-01"]
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            self.create_repository(repo)
            subprocess.run(["git", "add", "Review.hpp"], cwd=repo, check=True)
            subprocess.run(["git", "-c", "user.email=test@example.org", "-c", "user.name=Test",
                            "commit", "-qm", "reserve target"], cwd=repo, check=True)
            before = self.snapshot(repo)
            self.review(record, "--preview", "Review.hpp", cwd=repo, error="scope")
            self.assertEqual(before, self.snapshot(repo))

    def test_isolated_previews(self):
        record = self.invoke("review-01")
        fixtures = json.loads((ROOT / "data/local-agent/v1/regressions.json").read_text())
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            self.create_repository(repo)
            before = self.snapshot(repo)
            for case, path in [("review-01", "Review.hpp"), ("evidence-01", "Evidence.json")]:
                proposal = {**record, "case": case, "content": fixtures["controls"][case]}
                for other in ("../out", ".git/config", "/tmp/out", "tracked", "Wrong.hpp"):
                    self.review(proposal, "--preview", other, error="scope", cwd=repo)
                self.review({**proposal, "content": "{}"}, "--preview", path, cwd=repo,
                            error="block" if case == "review-01" else "shape")
                self.assertEqual(before, self.snapshot(repo))
                result = self.review(proposal, "--preview", path, cwd=repo)
                self.assertIn("+++ b/" + path, result["diff"])
                self.assertIn(fixtures["controls"][case].splitlines()[0], result["diff"])
                self.assertEqual(before, self.snapshot(repo))

    @staticmethod
    def create_repository(repo):
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        (repo / "tracked").write_text("base")
        subprocess.run(["git", "add", "tracked"], cwd=repo, check=True)
        subprocess.run(["git", "-c", "user.email=test@example.org", "-c", "user.name=Test",
                        "commit", "-qm", "fixture"], cwd=repo, check=True)
        (repo / "tracked").write_text("staged")
        subprocess.run(["git", "add", "tracked"], cwd=repo, check=True)
        (repo / "tracked").write_text("unstaged")
        (repo / "Review.hpp").write_text("private untracked data")

    @staticmethod
    def snapshot(repo):
        return {str(p.relative_to(repo)): p.read_bytes() for p in repo.rglob("*") if p.is_file()}

    def test_experiment_conditions(self):
        self.invoke("review-01", "fixture", "1000", "example")
        msg = self.server.body["messages"][0]["content"]
        self.assertIn("SAMPLE-042", msg)
        self.assertNotIn("sample-cache", msg)
        self.assertFalse(self.server.body["chat_template_kwargs"]["enable_thinking"])
        self.invoke("evidence-01", "fixture", "1000", "think")
        self.assertTrue(self.server.body["chat_template_kwargs"]["enable_thinking"])
        self.invoke("evidence-01", "fixture", "1000", "fix-shape")
        self.assertIn("Validation error", self.server.body["messages"][0]["content"])
        self.invoke("review-01", "fixture", "1000", "fix-custom", error="invalid_condition")

    def test_experiment_schedule(self):
        from tests.local_experiments import schedule
        trials = list(schedule(3, True))
        self.assertEqual(len(trials), 24)
        schema = list(schedule(3, False, True, True))
        self.assertEqual([arm for _, _, arm in schema], ["plain", "schema", "schema", "plain", "plain", "schema"])
        self.assertTrue(all(e == "E3" for e, _, _ in schema))
        self.assertEqual([arm for e, _, arm in trials if e == "E2"],
                         ["plain", "example", "example", "plain", "plain", "example"])
        self.assertFalse(any(e == "E1" for e, _, arm in schedule(3, False)))
        with self.assertRaises(ValueError):
            list(schedule(2, True))

    def test_correction_policy(self):
        from unittest.mock import patch
        from tests.local_experiments import trial
        for error, count in [(None, 1), ("timeout", 1), ("shape", 2)]:
            with patch("tests.local_experiments.attempt", return_value={"error": error}) as call:
                result = trial({}, "evidence-01", "retry")
                self.assertEqual(len(result["attempts"]), count)
                self.assertEqual(call.call_count, count)
                self.assertEqual(result["accepted"], error is None)
                if count == 2:
                    call.assert_called_with({}, "evidence-01", "fix-shape")

    def test_probe_rejection(self):
        from unittest.mock import patch
        from tests.local_experiments import capabilities
        off = {"status": 200, "reasoning": False, "finish": "stop", "shape": False}
        unsupported = {"status": 400, "error": "unsupported response_format"}
        with patch("tests.local_experiments.probe", side_effect=[off, off, off, unsupported]):
            result = capabilities({})
            self.assertFalse(result["thinking_confirmed"])
            self.assertEqual(result["E3"], "unsupported")
        with patch("tests.local_experiments.probe", side_effect=[off, off, off, {**off, "shape": True}]):
            self.assertEqual(capabilities({})["E3"], "confirmed")
        with patch("tests.local_experiments.probe", return_value=off):
            with self.assertRaises(RuntimeError):
                capabilities({})

    def test_measurements(self):
        from tests.local_experiments import attempt
        from tests.local_summary import tokens
        from unittest.mock import patch
        url = f"http://127.0.0.1:{self.server.server_port}/v1"
        config = {"endpoint": url, "model": "fixture"}
        with patch("tests.local_experiments.BIN", self.binary.parent):
            row = attempt(config, "evidence-01", "plain")
            self.assertEqual(row["error"], "syntax")
            self.assertEqual(tokens([row], "total_tokens"), 108)
            self.server.mode = "length"
            row = attempt(config, "review-01", "think")
            self.assertEqual((row["error"], row["finish"]), ("truncated", "length"))
            self.assertEqual(tokens([row, {"usage": None}], "total_tokens"), "unknown")

    def test_schema_condition(self):
        self.invoke("evidence-01", "fixture", "1000")
        plain = self.server.body
        self.assertNotIn("chat_template_kwargs", plain)
        self.invoke("evidence-01", "fixture", "1000", "schema")
        body = self.server.body.copy()
        fmt = body.pop("response_format")
        self.assertEqual(body, plain)
        self.assertTrue(fmt["json_schema"]["strict"])
        self.assertEqual(fmt["type"], "json_schema")
        self.assertEqual(fmt["json_schema"]["schema"]["properties"]["rows"]["items"]["properties"]["label"]["enum"],
                         ["missing", "stale", "fail", "pass"])
        self.invoke("review-01", "fixture", "1000", "schema", error="invalid_condition")

    def test_schema_scores(self):
        from tests.local_experiments import score_table
        row = dict(exists=True, same_revision=True, passed=True, label="fail")
        rows = {"rows": [row] * 4}
        for bad in ([row] * 4, dict(rows=[row] * 3), dict(rows=[row] * 4, extra=True),
                    dict(rows=[[True, True, True, "fail"]] * 4)):
            self.assertEqual(score_table(json.dumps(bad)), (True, False))
        for change in (dict(extra=True), dict(passed=1), dict(exists=None), dict(same_revision="true")):
            self.assertEqual(score_table(json.dumps(dict(rows=[dict(row, **change)] * 4))), (True, False))
        self.assertEqual(score_table(json.dumps(rows)), (True, True))
        row["label"] = "unknown"
        self.assertEqual(score_table(json.dumps(rows)), (True, False))
        self.assertEqual(score_table("["), (False, False))
