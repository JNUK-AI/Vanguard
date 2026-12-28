"""Exercise the production read-only endpoint and offline rendering assets."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from vanguard.workbench_api import dispatch_get_request
from vanguard.workbench_server import _resolve_static_asset

ROOT = Path(__file__).resolve().parents[1]


class ExplorerTests(unittest.TestCase):
    """Exercise the API without any proof inference from declared status."""

    def test_revision_and_evidence(self):
        model = {"requirements": [{"id": "r", "file": "model.sysml", "span": {"start_line": 1}}],
                 "traces": [{"requirementId": "r", "runtimeTest": "test.cpp", "span": {"start_line": 2}}]}
        with tempfile.TemporaryDirectory() as folder:
            state = {"history": {"undo": [], "redo": []}, "config": None, "build_dir": Path(folder)}
            snapshot = {"revision": "now", "model": model}
            with patch("vanguard.workbench_api.get_cached_snapshot", return_value=snapshot):
                status, payload, _ = dispatch_get_request(state, "/api/explorer")
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(payload)["edges"][0]["evidence"], "missing")
                path = Path(folder) / "workbench-evidence.json"
                path.write_text(json.dumps([dict(source="r", target="test.cpp", kind="runtimeTest",
                                                 revision="before", passed=True)]))
                _, payload, _ = dispatch_get_request(state, "/api/explorer")
                self.assertEqual(json.loads(payload)["edges"][0]["evidence"], "stale")
                for malformed in ("[]x", "null", "[{}]", "[1]"):
                    path.write_text(malformed)
                    self.assertEqual(dispatch_get_request(state, "/api/explorer")[0], 400)

    def test_module(self):
        path, mime = _resolve_static_asset("/scene.wasm")
        self.assertEqual(mime, "application/wasm")
        self.assertEqual(path.read_bytes()[:4], b"\x00asm")

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_browser_core(self):
        subprocess.run(["node", "tests/explorer.mjs"], cwd=ROOT, check=True, timeout=30)
