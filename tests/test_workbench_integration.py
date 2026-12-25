"""End-to-end CLI, subprocess lifecycle, and packaging tests for the offline workbench."""

from __future__ import annotations

import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_workbench_model import _write_demo_workspace
from tests.test_workbench_server import _http_req
from vanguard.cli import build_parser, main as vanguard_main
from vanguard.config import load_config
from vanguard.config_schema import ManifestSchemaError


def _read_listening_port(proc: subprocess.Popen[str]) -> int:
    """Read stdout lines from the workbench subprocess until the listening URL appears."""
    assert proc.stdout is not None
    for _ in range(20):
        line = proc.stdout.readline()
        if not line:
            break
        match = re.search(r"http://127\.0\.0\.1:(\d+)/", line)
        if match:
            return int(match.group(1))
    raise AssertionError("Workbench subprocess did not emit listening URL")


class WorkbenchIntegrationTests(unittest.TestCase):
    """End-to-end integration and system tests for `vanguard.py workbench`."""

    def test_cli_workbench_help_and_parser_defaults(self) -> None:
        args = build_parser().parse_args(["workbench", "."])
        self.assertEqual(args.command, "workbench")
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 8765)
        self.assertFalse(args.no_browser)
        self.assertFalse(args.read_only)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "vanguard.py"), "workbench", "--help"],
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for flag in ("--host", "--port", "--no-browser", "--read-only", "--build-dir"):
            self.assertIn(flag, proc.stdout)

    def test_cli_workbench_in_process_dispatch_and_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_demo_workspace(root)
            with mock.patch("vanguard.cli.serve_workbench", return_value=0) as mocked:
                rc = vanguard_main(["workbench", str(root), "--port", "0", "--no-browser", "--read-only"])
            self.assertEqual(rc, 0)
            self.assertTrue(mocked.called)
            _, kwargs = mocked.call_args
            self.assertEqual(kwargs["port"], 0)
            self.assertTrue(kwargs["options"]["no_browser"])
            self.assertTrue(kwargs["options"]["read_only"])

            fail_rc = vanguard_main(["workbench", str(root), "--host", "0.0.0.0", "--port", "0", "--no-browser"])
            self.assertEqual(fail_rc, 1)

    def test_cli_workbench_live_subprocess_round_trip_and_sigint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_demo_workspace(root)
            env = {**os.environ, "PYTHONUNBUFFERED": "1"}
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "vanguard.py"), "workbench", str(root), "--host", "127.0.0.1", "--port", "0", "--no-browser"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            try:
                port = _read_listening_port(proc)
                st, _, html_body = _http_req(port, "GET", "/")
                self.assertEqual(st, 200)
                tok_m = re.search(rb'name="vanguard-token"\s+content="([^"]+)"', html_body)
                self.assertIsNotNone(tok_m)
                tok_hdr = {"X-Vanguard-Token": tok_m.group(1).decode("utf-8"), "Content-Type": "application/json"}
                self.assertEqual(_http_req(port, "GET", "/styles.css")[0], 200)
                snap = json.loads(_http_req(port, "GET", "/api/snapshot")[2])
                self.assertEqual(snap["summary"]["requirements_total"], 3)
                src = json.loads(_http_req(port, "GET", "/api/source?path=src/alpha.py")[2])
                self.assertTrue(src["read_only"])
                op = {"op": "update_requirement", "file": "models/sysml/reqs.sysml", "id": "REQ-DM-001-01", "name": "ChildAlpha", "parent_name": "ParentReq", "doc_text": "System shall read packets within 5 ms."}
                self.assertEqual(_http_req(port, "POST", "/api/preview", json.dumps({"operations": [op]}).encode(), tok_hdr)[0], 200)
                self.assertEqual(_http_req(port, "POST", "/api/save", json.dumps({"operations": [op], "allow_draft": True}).encode(), tok_hdr)[0], 200)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"{}", tok_hdr)[0], 200)
                proc.send_signal(signal.SIGINT)
                self.assertEqual(proc.wait(timeout=10), 0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                if proc.stdout:
                    proc.stdout.close()
                if proc.stderr:
                    proc.stderr.close()

    def test_pyproject_declares_workbench_asset_package_data(self) -> None:
        data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        pkg_data = data.get("tool", {}).get("setuptools", {}).get("package-data", {})
        self.assertIn("workbench_assets/*", pkg_data.get("vanguard", []))
        assets_dir = ROOT / "vanguard" / "workbench_assets"
        for name in ("index.html", "styles.css", "app.js", "graph.js", "matrix.js", "editor.js"):
            self.assertTrue((assets_dir / name).is_file(), name)

    def test_workbench_manifest_section_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write_demo_workspace(root)
            manifest = root / "vanguard.toml"
            base = manifest.read_text(encoding="utf-8")
            manifest.write_text(base + "\n[workbench]\nallow_remote_bind = true\n", encoding="utf-8")
            cfg = load_config(root)
            self.assertTrue(cfg.section("workbench")["allow_remote_bind"])
            manifest.write_text(base + "\n[workbench]\nunknown_key = true\n", encoding="utf-8")
            with self.assertRaises(ManifestSchemaError):
                load_config(root)


if __name__ == "__main__":
    unittest.main()
