"""Offline isolation, security, WCAG contrast, API contract, and serving tests for workbench UI assets."""

from __future__ import annotations

import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_workbench_model import _write_demo_workspace
from tests.test_workbench_server import _http_req, _start_bg, _stop_bg

ASSETS_DIR = ROOT / "vanguard" / "workbench_assets"
EXPECTED_ASSETS = ("index.html", "styles.css", "app.js", "graph.js", "matrix.js", "editor.js", "explorer.mjs", "rules.mjs", "projects.json")
ALLOWED_API_ROUTES = frozenset({
    "/api/explorer",
    "/api/snapshot",
    "/api/revision",
    "/api/model",
    "/api/source",
    "/api/file",
    "/api/export",
    "/api/preview",
    "/api/validate",
    "/api/save",
    "/api/undo",
    "/api/redo",
})


def _hex_to_rgb(hex_colour: str) -> tuple[float, float, float]:
    """Convert a six-digit CSS hex colour string to normalised RGB floats."""
    cleaned = hex_colour.lstrip("#")
    return tuple(int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _relative_luminance(hex_colour: str) -> float:
    """Compute W3C relative luminance for a CSS hex colour."""
    channels = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in _hex_to_rgb(hex_colour)]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Return the WCAG contrast ratio between two hex colours."""
    l1, l2 = _relative_luminance(fg_hex), _relative_luminance(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _extract_css_vars(block: str) -> dict[str, str]:
    """Extract hex custom properties from one CSS rule block."""
    return {k: v for k, v in re.findall(r"(--[a-z-]+)\s*:\s*(#[0-9a-fA-F]{6})", block)}


class WorkbenchUiAssetsTests(unittest.TestCase):
    """Static verification of offline isolation, safety, accessibility, contrast, and API parity."""

    def test_all_assets_exist_within_size_budget_and_offline_policy(self) -> None:
        total_bytes = (ASSETS_DIR / "scene.wasm").stat().st_size
        for name in EXPECTED_ASSETS:
            path = ASSETS_DIR / name
            self.assertTrue(path.is_file(), f"Missing asset: {name}")
            text = path.read_text(encoding="utf-8")
            total_bytes += len(text.encode("utf-8"))
            self.assertLessEqual(len(text.splitlines()), 800, f"Asset exceeds 800 lines: {name}")
            sanitised = text.replace("http://www.w3.org/2000/svg", "")
            self.assertIsNone(re.search(r"https?://", sanitised), f"External URL found in {name}")
            self.assertNotIn("@import", sanitised, f"CSS @import found in {name}")
            self.assertIsNone(re.search(r"\beval\s*\(|new\s+Function\b", text), f"Dynamic eval in {name}")
            self.assertIsNone(re.search(r"\.(?:innerHTML|outerHTML)\b|document\.write\b", text), f"Unsafe DOM sink in {name}")
        self.assertLessEqual(total_bytes, 150_000, f"Combined assets exceed 150 kB: {total_bytes} B")

    def test_html_landmarks_skip_link_and_local_modules(self) -> None:
        html_text = (ASSETS_DIR / "index.html").read_text(encoding="utf-8")
        for token in (
            'class="skip-link"',
            "<header",
            "<nav",
            "<main",
            "<aside",
            'role="status"',
            'aria-live="polite"',
            'meta name="vanguard-token"',
            'href="/styles.css"',
            'type="module" src="/app.js"',
            'id="view-overview"',
            'id="view-graph"',
            'id="view-matrix"',
            'id="view-editor"',
        ):
            self.assertIn(token, html_text)

    def test_stylesheet_meets_wcag_aa_contrast_in_both_themes(self) -> None:
        css = (ASSETS_DIR / "styles.css").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", css)
        root_block = re.search(r":root\s*\{([^}]+)\}", css)
        light_block = re.search(r'\[data-theme="light"\]\s*\{([^}]+)\}', css)
        self.assertIsNotNone(root_block)
        self.assertIsNotNone(light_block)
        for label, vars_map in (
            ("dark", _extract_css_vars(root_block.group(1))),
            ("light", _extract_css_vars(light_block.group(1))),
        ):
            for fg_k, bg_k in (("--fg", "--bg"), ("--fg", "--panel"), ("--muted", "--bg"), ("--muted", "--panel")):
                ratio = _contrast_ratio(vars_map[fg_k], vars_map[bg_k])
                self.assertGreaterEqual(ratio, 4.5, f"{label} {fg_k}/{bg_k} contrast {ratio:.2f} < 4.5")

    def test_js_api_routes_and_workflows_match_backend(self) -> None:
        combined = "\n".join((ASSETS_DIR / n).read_text(encoding="utf-8") for n in ("app.js", "graph.js", "matrix.js", "editor.js"))
        used_routes = set(re.findall(r"(/api/[a-z]+)", combined))
        self.assertTrue(used_routes, "Expected JS modules to reference /api/* routes")
        self.assertTrue(used_routes.issubset(ALLOWED_API_ROUTES), f"Unknown routes: {used_routes - ALLOWED_API_ROUTES}")
        for marker in ("X-Vanguard-Token", "/api/revision", "localStorage", "allow_draft", "READ-ONLY SOURCE", "XMLSerializer", "Escape", "ctrlKey"):
            self.assertIn(marker, combined)

    def test_live_server_serves_all_six_offline_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            server, ctx, thread = _start_bg(cfg)
            try:
                port = ctx["port"]
                st, hdrs, index_body = _http_req(port, "GET", "/")
                self.assertEqual(st, 200)
                self.assertIn(ctx["session_key"].encode("utf-8"), index_body)
                self.assertNotIn(b"__VANGUARD_TOKEN__", index_body)
                self.assertIn("default-src 'self'", hdrs["content-security-policy"])
                for asset, mime in (
                    ("/styles.css", "text/css"),
                    ("/app.js", "text/javascript"),
                    ("/graph.js", "text/javascript"),
                    ("/matrix.js", "text/javascript"),
                    ("/editor.js", "text/javascript"),
                    ("/projects.json", "application/json"),
                    ("/scene.wasm", "application/wasm"),
                    ("/rules.mjs", "text/javascript"),
                    ("/explorer.mjs", "text/javascript"),
                ):
                    ast_status, ast_hdrs, ast_body = _http_req(port, "GET", asset)
                    self.assertEqual(ast_status, 200, asset)
                    self.assertIn(mime, ast_hdrs["content-type"], asset)
                    self.assertGreater(len(ast_body), 100, asset)
            finally:
                _stop_bg(server, thread)


if __name__ == "__main__":
    unittest.main()
