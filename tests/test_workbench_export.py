"""Compare the workbench with a separate reading of the pinned model."""

import json
import os
from pathlib import Path
import unittest

from vanguard.config import load_config
from vanguard.workbench_export import portable_graph
from vanguard.workbench_model import build_model_graph

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/workbench/v1"
CENTURION = Path(os.environ.get("CENTURION_ROOT", ROOT.parent / "Centurion")).resolve()


class PortableGraphTests(unittest.TestCase):
    """Exercise deterministic exports and the independent relationship oracle."""

    def test_synthetic_inputs(self):
        for name, missing in (("cycle", set()), ("isolated", set()), ("dangling", {"x"})):
            fixture = json.loads((DATA / f"{name}.json").read_text())
            rows = [{"id": n["id"], "file": "demo.sysml", "span": {"start_line": 1}} for n in fixture["nodes"]]
            traces = [{"requirementId": e["target"], "parentRequirementId": e["source"], "span": {}}
                      for e in fixture["edges"]]
            graph = portable_graph({"requirements": rows, "traces": traces}, "demo")
            self.assertEqual(graph["unresolved"], sorted(missing))
            self.assertEqual(len(rows), len(graph["nodes"]))
            self.assertEqual([(e["source"], e["target"]) for e in fixture["edges"]],
                             [(e["source"], e["target"]) for e in graph["edges"]])
            rows.reverse()
            traces.reverse()
            self.assertEqual(graph, portable_graph({"requirements": rows, "traces": traces}, "demo"))

    def test_duplicate(self):
        row = {"id": "a", "span": {}, "file": "demo.sysml"}
        with self.assertRaises(ValueError):
            portable_graph({"requirements": [row, row], "traces": []}, "demo")

    def test_reference(self):
        graph = json.loads((DATA / "centurion.json").read_text())
        expected = json.loads((DATA / "reference.json").read_text())
        self.assertEqual(graph["version"], 1)
        self.assertEqual(graph["revision"], expected["revision"])
        self.assertEqual(graph["unresolved"], [])
        actual = {n["id"]: [n["path"], n["line"]] for n in graph["nodes"] if n["kind"] == "requirement"}
        self.assertEqual(772, len(actual))
        self.assertEqual(actual, expected["locations"])
        self.assertEqual([[e["source"], e["kind"], e["target"]] for e in graph["edges"]], expected["edges"])
        self.assertTrue(all(e["line"] > 0 and e["path"] for e in graph["edges"]))

    @unittest.skipUnless((CENTURION / "vanguard.toml").exists(), "Consumer checkout absent")
    def test_live_model(self):
        expected = json.loads((DATA / "centurion.json").read_text())
        actual = portable_graph(build_model_graph(load_config(CENTURION)), expected["revision"])
        self.assertEqual(actual, expected)
        self.assertTrue(all((CENTURION / n["path"]).exists() for n in actual["nodes"]))
