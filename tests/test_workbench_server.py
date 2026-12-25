"""Unit, integration, system, security, resilience, and fuzz tests for the workbench HTTP API and server."""

from __future__ import annotations

import http.client
import io
import json
import os
import pathlib
import random
import sys
import tempfile
import threading
import unittest
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_workbench_model import _write_demo_workspace
from vanguard.workbench_api import create_workbench_state, dispatch_get_request, dispatch_post_request
from vanguard.workbench_server import (
    MAX_REQUEST_BODY_BYTES,
    _resolve_static_asset,
    _serve_static_bytes,
    build_security_headers,
    create_workbench_server,
    is_loopback_host,
    read_bounded_body,
    serve_workbench,
    validate_host_header,
    validate_origin_header,
    validate_session_token,
)
from vanguard.workbench_trace import clear_snapshot_cache


def _http_req(
    port: int,
    method: str,
    path: str,
    body: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    """Send one loopback HTTP request and return (status, lower-cased headers, body)."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        hdrs = {"Host": f"127.0.0.1:{port}"}
        if headers:
            hdrs.update(headers)
        conn.request(method, path, body=body, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, data
    finally:
        conn.close()


def _start_bg(cfg: Any, read_only: bool = False) -> tuple[Any, dict[str, Any], threading.Thread]:
    """Launch an ephemeral loopback workbench server on a background thread."""
    server, ctx = create_workbench_server(cfg, host="127.0.0.1", port=0, read_only=read_only)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    return server, ctx, thread


def _stop_bg(server: Any, thread: threading.Thread) -> None:
    """Shut down a background workbench server cleanly."""
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


class WorkbenchHttpApiTests(unittest.TestCase):
    """Integration tests covering read-only and mutating HTTP API endpoints."""

    def tearDown(self) -> None:
        clear_snapshot_cache()

    def test_get_endpoints_headers_and_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            server, ctx, thread = _start_bg(cfg)
            try:
                port = ctx["port"]
                st, hdrs, html_body = _http_req(port, "GET", "/")
                self.assertEqual(st, 200)
                self.assertIn(ctx["session_key"].encode("utf-8"), html_body)
                self.assertIn("default-src 'self'", hdrs["content-security-policy"])
                self.assertEqual(hdrs["x-content-type-options"], "nosniff")
                self.assertEqual(hdrs["referrer-policy"], "no-referrer")
                self.assertEqual(hdrs["x-frame-options"], "DENY")

                st, _, data = _http_req(port, "GET", "/api/snapshot")
                self.assertEqual(st, 200)
                snap = json.loads(data)
                self.assertEqual(snap["summary"]["requirements_total"], 3)

                st, _, data = _http_req(port, "GET", "/api/revision")
                self.assertEqual(st, 200)
                self.assertEqual(json.loads(data)["revision"], snap["revision"])

                st, _, data = _http_req(port, "GET", "/api/model?q=alpha")
                self.assertEqual(st, 200)
                self.assertEqual(len(json.loads(data)["requirements"]), 1)

                st, _, data = _http_req(port, "GET", "/api/source?path=src/alpha.py")
                self.assertEqual(st, 200)
                src = json.loads(data)
                self.assertTrue(src["read_only"])
                self.assertTrue(src["bindings"])

                st, _, data = _http_req(port, "GET", "/api/file?path=models/sysml/reqs.sysml")
                self.assertEqual(st, 200)
                self.assertTrue(json.loads(data)["writable"])

                for fmt, ctype in (("json", "application/json"), ("csv", "text/csv"), ("md", "text/markdown")):
                    st, ehdrs, _ = _http_req(port, "GET", f"/api/export?format={fmt}")
                    self.assertEqual(st, 200)
                    self.assertIn(ctype, ehdrs["content-type"])
                self.assertEqual(_http_req(port, "GET", "/api/export?format=xml")[0], 400)
                self.assertEqual(_http_req(port, "GET", "/api/source?path=../secret.py")[0], 400)
                self.assertEqual(_http_req(port, "GET", "/api/file?path=models/sysml/missing.sysml")[0], 404)
                self.assertEqual(_http_req(port, "GET", "/api/nope")[0], 404)
            finally:
                _stop_bg(server, thread)

    def test_post_preview_validate_save_conflict_undo_and_revision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            server, ctx, thread = _start_bg(cfg)
            try:
                port = ctx["port"]
                tok_hdr = {"X-Vanguard-Token": ctx["session_key"], "Content-Type": "application/json"}
                rev_before = json.loads(_http_req(port, "GET", "/api/revision")[2])["revision"]
                op = {
                    "op": "update_requirement",
                    "file": "models/sysml/reqs.sysml",
                    "id": "REQ-DM-001-01",
                    "name": "ChildAlpha",
                    "parent_name": "ParentReq",
                    "doc_text": "System shall read sensor packets within 5 ms.",
                }
                st, _, pdata = _http_req(port, "POST", "/api/preview", json.dumps({"operations": [op]}).encode(), tok_hdr)
                self.assertEqual(st, 200)
                self.assertIn("REQ-DM-001-01", json.loads(pdata)["impact"]["requirements_modified"])

                bad_op = {**op, "doc_text": "bad should fail"}
                st, _, _ = _http_req(port, "POST", "/api/validate", json.dumps({"operations": [bad_op]}).encode(), tok_hdr)
                self.assertEqual(st, 200)
                st, _, _ = _http_req(port, "POST", "/api/save", json.dumps({"operations": [bad_op]}).encode(), tok_hdr)
                self.assertEqual(st, 422)

                st, _, _ = _http_req(port, "POST", "/api/save", json.dumps({"operations": [op], "expected_hashes": {"models/sysml/reqs.sysml": "0" * 64}}).encode(), tok_hdr)
                self.assertEqual(st, 409)

                st, _, sdata = _http_req(port, "POST", "/api/save", json.dumps({"operations": [op], "allow_draft": True}).encode(), tok_hdr)
                self.assertEqual(st, 200)
                self.assertEqual(json.loads(sdata)["undo_depth"], 1)

                st, _, udata = _http_req(port, "POST", "/api/undo", b"{}", tok_hdr)
                self.assertEqual(st, 200)
                self.assertEqual(json.loads(udata)["redo_depth"], 1)
                self.assertEqual(_http_req(port, "POST", "/api/redo", b"{}", tok_hdr)[0], 200)
                self.assertEqual(_http_req(port, "POST", "/api/redo", b"{}", tok_hdr)[0], 400)

                req_file = root / "models" / "sysml" / "reqs.sysml"
                req_file.write_text(req_file.read_text(encoding="utf-8") + "\n// ext\n", encoding="utf-8")
                os.utime(req_file, ns=(req_file.stat().st_atime_ns, req_file.stat().st_mtime_ns + 1_000_000))
                rev_after = json.loads(_http_req(port, "GET", "/api/revision")[2])["revision"]
                self.assertNotEqual(rev_before, rev_after)
            finally:
                _stop_bg(server, thread)


class WorkbenchSecurityAndLifecycleTests(unittest.TestCase):
    """Security, read-only mode, lifecycle shutdown, and request fuzz tests."""

    def tearDown(self) -> None:
        clear_snapshot_cache()

    def test_security_boundary_guards(self) -> None:
        self.assertTrue(is_loopback_host("127.0.0.1"))
        self.assertTrue(is_loopback_host("localhost"))
        self.assertTrue(is_loopback_host("::1"))
        self.assertFalse(is_loopback_host("0.0.0.0"))
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            with self.assertRaises(ValueError):
                create_workbench_server(cfg, host="0.0.0.0", port=0)
            server, ctx, thread = _start_bg(cfg)
            try:
                port = ctx["port"]
                tok_hdr = {"X-Vanguard-Token": ctx["session_key"]}
                self.assertEqual(_http_req(port, "GET", "/", headers={"Host": f"evil.example:{port}"})[0], 403)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"{}", {"Host": f"evil.example:{port}"})[0], 403)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"{}", {**tok_hdr, "Origin": "https://evil.example"})[0], 403)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"{}", {"X-Vanguard-Token": "wrong"})[0], 403)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"{}", {})[0], 403)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"not-json", tok_hdr)[0], 400)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"[1, 2]", tok_hdr)[0], 400)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"", {**tok_hdr, "Content-Length": str(MAX_REQUEST_BODY_BYTES + 1)})[0], 413)
                self.assertEqual(_http_req(port, "POST", "/api/undo", b"", {**tok_hdr, "Content-Length": "abc"})[0], 400)
                self.assertEqual(_http_req(port, "GET", "/%2e%2e/vanguard.toml")[0], 404)
                self.assertEqual(_http_req(port, "GET", "/missing.js")[0], 404)
            finally:
                _stop_bg(server, thread)

    def test_read_only_mode_and_clean_shutdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            seen: dict[str, Any] = {}

            def _probe(srv: Any, ctx: dict[str, Any]) -> None:
                port = ctx["port"]
                tok_hdr = {"X-Vanguard-Token": ctx["session_key"]}
                seen["get"] = _http_req(port, "GET", "/api/snapshot")[0]
                seen["ro"] = json.loads(_http_req(port, "GET", "/api/revision")[2])["read_only"]
                seen["post_save"] = _http_req(port, "POST", "/api/save", b"{}", tok_hdr)[0]
                seen["post_undo"] = _http_req(port, "POST", "/api/undo", b"{}", tok_hdr)[0]
                srv.shutdown()

            rc = serve_workbench(cfg, host="127.0.0.1", port=0, options={"read_only": True, "no_browser": True, "ready_callback": _probe})
            self.assertEqual(rc, 0)
            self.assertEqual(seen, {"get": 200, "ro": True, "post_save": 403, "post_undo": 403})

    def test_api_and_security_helpers_in_process(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            state = create_workbench_state(cfg, read_only=False)
            self.assertEqual(dispatch_get_request(state, "/api/snapshot?refresh=1")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/revision")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/model?q=alpha&status=runtime&subsystem=demo")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/source?path=src/alpha.py")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/source?path=../nope.py")[0], 400)
            self.assertEqual(dispatch_get_request(state, "/api/file?path=models/sysml/reqs.sysml")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/file?path=src/alpha.py")[0], 400)
            self.assertEqual(dispatch_get_request(state, "/api/file?path=models/sysml/absent.sysml")[0], 404)
            for fmt in ("json", "csv", "md"):
                self.assertEqual(dispatch_get_request(state, f"/api/export?format={fmt}")[0], 200)
            self.assertEqual(dispatch_get_request(state, "/api/export?format=bad")[0], 400)
            self.assertEqual(dispatch_get_request(state, "/api/missing")[0], 404)
            op = {"op": "update_requirement", "file": "models/sysml/reqs.sysml", "id": "REQ-DM-001-01", "name": "ChildAlpha", "parent_name": "ParentReq", "doc_text": "System shall read packets within 5 ms."}
            self.assertEqual(dispatch_post_request(state, "/api/preview", {"operations": [op]})[0], 200)
            self.assertEqual(dispatch_post_request(state, "/api/validate", {"operations": [op]})[0], 200)
            self.assertEqual(dispatch_post_request(state, "/api/save", {"operations": [op], "expected_hashes": {"models/sysml/reqs.sysml": "0" * 64}})[0], 409)
            self.assertEqual(dispatch_post_request(state, "/api/save", {"operations": [op], "allow_draft": True})[0], 200)
            self.assertEqual(dispatch_post_request(state, "/api/undo", {})[0], 200)
            self.assertEqual(dispatch_post_request(state, "/api/redo", {})[0], 200)
            self.assertEqual(dispatch_post_request(state, "/api/redo", {})[0], 400)
            self.assertEqual(dispatch_post_request(state, "/api/preview", {"operations": []})[0], 400)
            self.assertEqual(dispatch_post_request(state, "/api/unknown", {})[0], 404)
            ro_state = create_workbench_state(cfg, read_only=True)
            self.assertEqual(dispatch_post_request(ro_state, "/api/save", {})[0], 403)
            self.assertTrue(validate_host_header("127.0.0.1:8765", "127.0.0.1", 8765))
            self.assertFalse(validate_host_header("evil.example:8765", "127.0.0.1", 8765))
            self.assertTrue(validate_origin_header("", 8765))
            self.assertFalse(validate_origin_header("https://evil.example", 8765))
            self.assertTrue(validate_session_token("abc", "abc"))
            self.assertFalse(validate_session_token("", "abc"))
            self.assertEqual(read_bounded_body(io.BytesIO(b"{}"), "2"), (200, b"{}"))
            self.assertEqual(read_bounded_body(io.BytesIO(b""), str(MAX_REQUEST_BODY_BYTES + 1))[0], 413)
            self.assertEqual(read_bounded_body(io.BytesIO(b""), "-1")[0], 400)
            self.assertIn("Cache-Control", build_security_headers(True))
            self.assertNotIn("Cache-Control", build_security_headers(False))
            self.assertIsNone(_resolve_static_asset("/../vanguard.toml")[0])
            self.assertEqual(_serve_static_bytes("/", "tok-1")[0], 200)
            self.assertEqual(_serve_static_bytes("/missing.js", "tok-1")[0], 404)

    def test_malformed_request_fuzz_50_inputs(self) -> None:
        rng = random.Random(20261227)
        paths = ["/api/unknown", "/api/save", "/api/preview", "/api/validate", "/api/source?path=../x", "/api/file?path=bad.py"]
        bodies = [b"{", b"null", b"[]", b'{"operations": "bad"}', b'{"file": 123}', b"\xff\xfe"]
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            server, ctx, thread = _start_bg(cfg)
            try:
                port = ctx["port"]
                tok_hdr = {"X-Vanguard-Token": ctx["session_key"]}
                for _ in range(50):
                    p = rng.choice(paths)
                    b = rng.choice(bodies)
                    st, _, _ = _http_req(port, "POST", p, b, tok_hdr)
                    self.assertTrue(400 <= st < 500, f"Unexpected status {st} for {p}")
            finally:
                _stop_bg(server, thread)


if __name__ == "__main__":
    unittest.main()
