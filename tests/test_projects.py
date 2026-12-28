"""Test the project map independently of live sibling checkouts."""

import json
from pathlib import Path
import unittest

from scripts.migration import projects


class ProjectMap(unittest.TestCase):
    """Reject source drift and missing checks."""

    def test_diagram(self):
        """@satisfies REQ-VG-038-01 REQ-VG-038-02"""
        graph = json.loads((projects.ROOT / "vanguard/workbench_assets/projects.json").read_text())
        self.assertEqual(sum(node["kind"] == "project" for node in graph["nodes"]), 5)
        links = [node["id"] for node in graph["nodes"] if node["kind"] == "relationship"]
        self.assertEqual(len(links), 11)
        self.assertIn("Vanguard verifies Warspite", links)
        self.assertIn("Warspite implements Vanguard", links)
        self.assertTrue(any(edge.get("evidence") == "missing" for edge in graph["edges"]))

    def test_gaps(self):
        """@satisfies REQ-VG-038-03 REQ-VG-038-04"""
        self.assertEqual(projects.checks(Path("absent")), [])
        self.assertEqual(projects.observed({}, "Warspite"), [])
        self.assertEqual(projects.observed({"status": "PASS", "gates": []}, "Warspite"), [])

    def test_capture(self):
        """Require the actual result for each check. @satisfies REQ-VG-038-04"""
        report = {"run_id": "fixture", "vanguard_revision": {"head": "base", "dirty": False},
                  "build_context": {"source_digest": "original"}, "status": "FAIL",
                  "gates": [{"id": "example", "category": "unit", "status": "FAIL"}]}
        check, = projects.observed(report, "Warspite")
        self.assertEqual(check["evidence"], "fail")
        for key in ("original", "base", "fixture", "FAIL"):
            self.assertIn(key, check["description"])
        report["vanguard_revision"]["dirty"] = True
        self.assertEqual(projects.observed(report, "Warspite"), [])

    def test_mismatched_captures(self):
        """Reject changed artefacts and stale manifests. @satisfies REQ-VG-038-03"""
        import hashlib
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "build/verification"
            folder.mkdir(parents=True)
            raw = b'{"status":"PASS"}'
            (folder / "test_matrix_report.json").write_bytes(raw)
            manifest = {"artefacts": {"test_matrix_report.json": hashlib.sha256(raw).hexdigest()}}
            (folder / "run_manifest.json").write_text(json.dumps(manifest))
            with patch.object(projects, "load_config"), patch.object(projects, "verify_run_manifest") as audit:
                audit.return_value = [("STALE_PROVENANCE", "", "source mismatch")]
                self.assertEqual(projects.checks(Path(root)), [])
                audit.assert_called_once()
                (folder / "test_matrix_report.json").write_bytes(raw + b" ")
                self.assertEqual(projects.checks(Path(root)), [])
                audit.assert_called_once()
