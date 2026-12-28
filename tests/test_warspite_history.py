"""Compare the read-only Warspite pilot and the Python command on the same paths."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts import assurance_baseline as baseline


ROOT = baseline.ROOT
PILOT = ROOT / "scripts/history"
CASES = json.loads((baseline.DATA / "inputs.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((baseline.DATA / "expected.json").read_text(encoding="utf-8"))


def run_pilot(directory, *, report=False, authorised=True, args=None):
    """Use a separate trusted grant for the application request."""
    grant = {"source": ".", "history": str(directory), "build": "", "config": ""}
    env = dict(os.environ)
    env.pop("WARSPITE_HISTORY_GRANT", None)
    if authorised:
        env["WARSPITE_HISTORY_GRANT"] = json.dumps(grant)
    command = ["node", str(PILOT / "run.mjs")]
    if report:
        command.append("--json")
    command.extend(args if args is not None else [".", "--history-dir", str(directory)])
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=10)
    return {"exit": result.returncode, "stdout": result.stdout.decode(), "stderr": result.stderr.decode()}


class HistoryPilot(unittest.TestCase):
    """Replay the installed candidate when the cross-project sources are available."""

    @classmethod
    def setUpClass(cls):
        warspite = Path(os.getenv("WARSPITE_DIR", ROOT.parent / "Warspite"))
        library = Path(os.getenv("VICTORIOS_JSON_DIR", ROOT.parent / "victorios/userspace/libs/json"))
        if not warspite.exists() or not library.exists():
            if os.getenv("REQUIRE_HISTORY_PILOT") == "1":
                raise RuntimeError("Warspite and VictoriOS JSON sources are required")
            raise unittest.SkipTest("Cross-project history dependencies are absent")
        subprocess.run(["sh", PILOT / "build.sh"], check=True, cwd=ROOT, timeout=90)

    def test_paired_replay(self):
        self.assertEqual(CASES.keys(), EXPECTED.keys())
        for name, records in CASES.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                history = Path(tmp) / "history"
                originals = baseline.populate(history, records)
                expected = EXPECTED[name]
                result = run_pilot(history)
                self.assertEqual(result, expected["process"])
                report = run_pilot(history, report=True)
                self.assertEqual(report["exit"], result["exit"])
                self.assertEqual(json.loads(report["stdout"]), expected["report"])
                self.assertEqual(report["stderr"], result["stderr"])
                self.assertEqual(history.is_dir(), records is not None)
                self.assertEqual(baseline.additions(history, originals), {})
                self.assertEqual(baseline.command(history), result)
                self.assertEqual(baseline.additions(history, originals), expected["created"])

    def test_authority_and_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for result in (run_pilot(directory, authorised=False), run_pilot(directory, args=["."])):
                self.assertEqual(result, {"exit": 1, "stderr": "[FAIL] denied\n", "stdout": ""})
            self.assertEqual(run_pilot(directory, args=[])["exit"], 2)

    def test_new_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / "history"
            record = {"observation_id": " demo ", "escapes_total": 7, "escapes_prevented": 5,
                      "confirmed_defects": True, "false_positives": 3, "wall_time_s": 2.5, "cost_samples": 2}
            rows = [json.dumps(record), json.dumps(record, sort_keys=True), "[]"]
            baseline.populate(history, rows)
            got = run_pilot(history, report=True)
            self.assertEqual(got["exit"], 0, got)
            metrics = json.loads(got["stdout"])["metrics"]
            self.assertEqual(metrics["escapes"]["value"], 7)
            self.assertEqual(metrics["automated_prevention"]["value"], 0.714286)
            self.assertEqual(metrics["false_positive_proportion"]["value"], 1)
            self.assertEqual(metrics["execution_cost"]["wall_time"]["value"], 1.25)
