"""Evidence checks independent of model status and the delegated examples."""

import itertools
import json
from pathlib import Path
import unittest

from vanguard.workbench_evidence import classify, with_evidence

DATA = Path(__file__).resolve().parents[1] / "data/workbench/v1"


class EvidenceTests(unittest.TestCase):
    """Check all flag combinations, then join a real shared proof to one leaf."""

    def test_table(self):
        for exists, same, passed, expected in json.loads((DATA / "evidence.json").read_text()):
            self.assertEqual(classify(exists, same, passed), expected)
        results = [classify(*row) for row in itertools.product((False, True), repeat=3)]
        self.assertEqual(results, ["missing"] * 4 + ["stale"] * 2 + ["fail", "pass"])

    def setUp(self):
        self.graph = json.loads((DATA / "centurion.json").read_text())
        self.record = {"source": "REQ-CPP23-15-01-L01", "kind": "bmcProof",
                       "target": "verification/bmc/preprocessor_bmc.cpp",
                       "revision": self.graph["revision"], "passed": False}

    def test_identity(self):
        observed = with_evidence(self.graph, [self.record])
        hits = [e for e in observed["edges"] if e.get("evidence", "missing") != "missing"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["evidence"], "fail")
        self.assertEqual(hits[0]["result_revision"], self.graph["revision"])
        self.assertTrue(all("evidence" not in e for e in self.graph["edges"]))
        proofs = [e for e in observed["edges"] if e["kind"] == "tlaModel"]
        self.assertTrue(proofs and all(e["evidence"] == "missing" for e in proofs))

    def test_revisions(self):
        for rev, expected in (("old", "stale"), (self.graph["revision"], "pass")):
            run = dict(self.record, passed=True, revision=rev)
            graph = with_evidence(self.graph, [run])
            self.assertEqual(sum(e.get("evidence") == expected for e in graph["edges"]), 1)

    def test_invalid(self):
        for changes in ({"passed": 1}, {"revision": ""}, {"kind": "component"}, {"target": "other"}):
            with self.assertRaises(ValueError):
                with_evidence(self.graph, [dict(self.record, **changes)])
        with self.assertRaises(ValueError):
            with_evidence(self.graph, [self.record, self.record])
