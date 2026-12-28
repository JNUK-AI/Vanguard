"""Loopback-only offline HTTP server and security boundary for the Vanguard workbench."""

from __future__ import annotations

import hmac
import html
import http.server
import ipaddress
import json
import pathlib
import secrets
import signal
import threading
from typing import Any
from urllib.parse import unquote, urlsplit
import webbrowser

from .config import VanguardConfig
from .workbench_api import create_workbench_state, dispatch_get_request, dispatch_post_request

MAX_REQUEST_BODY_BYTES = 4_000_000
_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".wasm": "application/wasm",
    ".mjs": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".json": "application/json; charset=utf-8",
}
_CSP_POLICY = (
    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
)


def is_loopback_host(host: str) -> bool:
    """Return True when host resolves to a local loopback name or IP address.

    @satisfies REQ-VG-015-12
    """
    cleaned = host.strip().strip("[]").lower()
    if cleaned == "localhost":
        return True
    try:
        return ipaddress.ip_address(cleaned).is_loopback
    except ValueError:
        return False


def validate_host_header(host_header: str, bound_host: str, bound_port: int) -> bool:
    """Validate that the HTTP Host header targets the bound loopback interface and port.

    @satisfies REQ-VG-015-12
    """
    del bound_host
    raw = host_header.strip()
    if not raw or "/" in raw or "\\" in raw:
        return False
    parsed = urlsplit(f"//{raw}")
    if not parsed.hostname or not is_loopback_host(parsed.hostname):
        return False
    port = parsed.port if parsed.port is not None else 80
    return port == bound_port


def validate_origin_header(origin_header: str, bound_port: int) -> bool:
    """Allow empty Origin or HTTP loopback Origin matching bound_port.

    @satisfies REQ-VG-015-12
    """
    raw = origin_header.strip()
    if not raw:
        return True
    parsed = urlsplit(raw)
    if parsed.scheme != "http" or not parsed.hostname or not is_loopback_host(parsed.hostname):
        return False
    port = parsed.port if parsed.port is not None else 80
    return port == bound_port


def validate_session_token(provided: str, expected: str) -> bool:
    """Compare per-session request tokens using constant-time digest equality.

    @satisfies REQ-VG-015-12
    """
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def read_bounded_body(
    stream: Any,
    content_length_raw: str,
    max_bytes: int = MAX_REQUEST_BODY_BYTES,
) -> tuple[int, bytes]:
    """Read an HTTP request body enforcing integer Content-Length and a 4 MB ceiling.

    @satisfies REQ-VG-015-12
    """
    try:
        length = int(str(content_length_raw or "0").strip())
    except ValueError:
        return 400, b""
    if length < 0:
        return 400, b""
    if length > max_bytes:
        return 413, b""
    return 200, stream.read(length) if length else b""


def build_security_headers(is_api: bool) -> dict[str, str]:
    """Return strict offline CSP and anti-framing headers for every HTTP response.

    @satisfies REQ-VG-015-12
    """
    headers = {
        "Content-Security-Policy": _CSP_POLICY,
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
    }
    if is_api:
        headers["Cache-Control"] = "no-store"
    return headers


def _send_bytes_response(
    handler: Any,
    status: int,
    body: bytes,
    content_type: str,
    is_api: bool,
) -> None:
    """Write HTTP status, content headers, security headers, and response body bytes.

    @satisfies REQ-VG-015-12
    """
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    for key, val in build_security_headers(is_api).items():
        handler.send_header(key, val)
    handler.end_headers()
    handler.wfile.write(body)


def _assets_dir() -> pathlib.Path:
    """Return the package directory holding offline workbench static assets.

    @satisfies REQ-VG-015-11
    """
    return pathlib.Path(__file__).resolve().parent / "workbench_assets"


def _resolve_static_asset(raw_path: str) -> tuple[pathlib.Path | None, str]:
    """Map a URL path to a safe file inside workbench_assets and its MIME type.

    @satisfies REQ-VG-015-11
    """
    rel_raw = unquote(urlsplit(raw_path).path)
    if rel_raw in ("", "/"):
        rel_raw = "/index.html"
    rel = rel_raw.lstrip("/")
    if not rel or "\\" in rel or "\x00" in rel:
        return None, ""
    pure = pathlib.PurePosixPath(rel)
    if ".." in pure.parts:
        return None, ""
    base = _assets_dir().resolve()
    target = (base / pathlib.Path(*pure.parts)).resolve(strict=False)
    if base not in target.parents:
        return None, ""
    mime = _MIME_TYPES.get(target.suffix.lower(), "application/octet-stream")
    return target, mime


def _serve_static_bytes(raw_path: str, session_token: str) -> tuple[int, bytes, str]:
    """Serve static assets offline and inject the per-session meta token into index.html.

    @satisfies REQ-VG-015-11
    """
    target, mime = _resolve_static_asset(raw_path)
    if target is None:
        return 404, b'{"ok": false, "error": "Not found"}\n', "application/json; charset=utf-8"
    is_index = target.name == "index.html" and target.parent == _assets_dir().resolve()
    safe_tok = html.escape(session_token, quote=True)
    meta_tag = f'<meta name="vanguard-token" content="{safe_tok}">'
    if not target.is_file():
        if not is_index:
            return 404, b'{"ok": false, "error": "Asset not found"}\n', "application/json; charset=utf-8"
        fallback = (
            "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"{meta_tag}<title>Vanguard Workbench</title></head>"
            "<body><main><h1>Vanguard SysML v2 Workbench</h1></main></body></html>\n"
        )
        return 200, fallback.encode("utf-8"), "text/html; charset=utf-8"
    data = target.read_bytes()
    if is_index:
        text = data.decode("utf-8", errors="replace")
        if "vanguard-token" in text:
            text = text.replace("__VANGUARD_TOKEN__", safe_tok)
        elif "</head>" in text:
            text = text.replace("</head>", f"  {meta_tag}\n</head>", 1)
        data = text.encode("utf-8")
    return 200, data, mime


def _handle_http_get(handler: Any, ctx: dict[str, Any]) -> None:
    """Validate Host header and serve GET API or offline static asset requests.

    @satisfies REQ-VG-015-11
    """
    host_hdr = handler.headers.get("Host", "")
    if not validate_host_header(host_hdr, ctx["host"], ctx["port"]):
        _send_bytes_response(handler, 403, b'{"ok": false, "error": "Forbidden host"}\n', "application/json; charset=utf-8", True)
        return
    if handler.path.startswith("/api/"):
        status, body, ctype = dispatch_get_request(ctx["state"], handler.path)
        _send_bytes_response(handler, status, body, ctype, True)
        return
    status, body, ctype = _serve_static_bytes(handler.path, ctx["session_key"])
    _send_bytes_response(handler, status, body, ctype, False)


def _handle_http_post(handler: Any, ctx: dict[str, Any]) -> None:
    """Validate Host, Origin, session token, and bounded JSON body for POST /api/* calls.

    @satisfies REQ-VG-015-11
    """
    ctype_json = "application/json; charset=utf-8"
    if not validate_host_header(handler.headers.get("Host", ""), ctx["host"], ctx["port"]):
        _send_bytes_response(handler, 403, b'{"ok": false, "error": "Forbidden host"}\n', ctype_json, True)
        return
    if not validate_origin_header(handler.headers.get("Origin", ""), ctx["port"]):
        _send_bytes_response(handler, 403, b'{"ok": false, "error": "Forbidden origin"}\n', ctype_json, True)
        return
    if not validate_session_token(handler.headers.get("X-Vanguard-Token", ""), ctx["session_key"]):
        _send_bytes_response(handler, 403, b'{"ok": false, "error": "Invalid session token"}\n', ctype_json, True)
        return
    body_status, raw = read_bounded_body(handler.rfile, handler.headers.get("Content-Length", "0"))
    if body_status != 200:
        msg = b'{"ok": false, "error": "Payload exceeds 4 MB limit"}\n' if body_status == 413 else b'{"ok": false, "error": "Invalid Content-Length"}\n'
        _send_bytes_response(handler, body_status, msg, ctype_json, True)
        return
    try:
        payload = json.loads(raw.decode("utf-8")) if raw else {}
    except (UnicodeDecodeError, json.JSONDecodeError):
        _send_bytes_response(handler, 400, b'{"ok": false, "error": "Malformed JSON body"}\n', ctype_json, True)
        return
    if not isinstance(payload, dict):
        _send_bytes_response(handler, 400, b'{"ok": false, "error": "JSON body must be an object"}\n', ctype_json, True)
        return
    status, body, ctype = dispatch_post_request(ctx["state"], handler.path, payload)
    _send_bytes_response(handler, status, body, ctype, True)


def _make_request_handler(ctx: dict[str, Any]) -> type[http.server.BaseHTTPRequestHandler]:
    """Create a quiet HTTP request handler class bound to workbench context ctx.

    @satisfies REQ-VG-015-11
    """
    class _WorkbenchHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            _handle_http_get(self, ctx)

        def do_POST(self) -> None:
            _handle_http_post(self, ctx)

        def log_message(self, format: str, *args: Any) -> None:
            del format, args

    return _WorkbenchHandler


def create_workbench_server(
    config: VanguardConfig,
    host: str = "127.0.0.1",
    port: int = 8765,
    build_dir: pathlib.Path | None = None,
    read_only: bool = False,
) -> tuple[http.server.ThreadingHTTPServer, dict[str, Any]]:
    """Construct a loopback-guarded ThreadingHTTPServer and its runtime context.

    @satisfies REQ-VG-015-11
    """
    allow_remote = bool(config.section("workbench").get("allow_remote_bind", False))
    if not is_loopback_host(host) and not allow_remote:
        raise ValueError(f"Non-loopback bind host rejected: '{host}'")
    ctx: dict[str, Any] = {
        "host": host,
        "port": port,
        "session_key": secrets.token_urlsafe(32),
        "state": create_workbench_state(config, build_dir, read_only),
    }
    handler = _make_request_handler(ctx)
    server = http.server.ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    server.allow_reuse_address = True
    bound_host, bound_port = server.server_address[:2]
    ctx["host"] = str(bound_host)
    ctx["port"] = int(bound_port)
    disp_host = f"[{bound_host}]" if ":" in str(bound_host) else str(bound_host)
    ctx["url"] = f"http://{disp_host}:{bound_port}/"  # sec-allow
    return server, ctx


def serve_workbench(
    config: VanguardConfig,
    host: str = "127.0.0.1",
    port: int = 8765,
    options: dict[str, Any] | None = None,
) -> int:
    """Start the offline workbench HTTP server and stop cleanly on interrupt signals.

    @satisfies REQ-VG-015-11
    """
    opts = options or {}
    server, ctx = create_workbench_server(
        config,
        host=host,
        port=port,
        build_dir=opts.get("build_dir"),
        read_only=bool(opts.get("read_only", False)),
    )
    print(f"Vanguard workbench listening at {ctx['url']} (read_only={ctx['state']['read_only']})")
    if threading.current_thread() is threading.main_thread():
        def _stop_server(signum: int, frame: Any) -> None:
            del signum, frame
            threading.Thread(target=server.shutdown, daemon=True).start()

        signal.signal(signal.SIGINT, _stop_server)
        signal.signal(signal.SIGTERM, _stop_server)
    if not bool(opts.get("no_browser", False)):
        webbrowser.open(ctx["url"])
    ready_cb = opts.get("ready_callback")
    if callable(ready_cb):
        threading.Thread(target=ready_cb, args=(server, ctx), daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.1)
    finally:
        server.server_close()
    return 0
