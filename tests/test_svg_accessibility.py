"""Unit tests for the Vanguard SVG accessibility driver and colour helpers."""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from vanguard.commit_report_scaffold import render_diff_profile_svg
from vanguard.config import VanguardConfig
from vanguard.svg_accessibility import (
    _run_svg_accessibility_driver,
    audit_svg_file,
    parse_hex_colour,
    relative_luminance,
    simulate_cvd_rgb,
    wcag_contrast_ratio,
)

_GOOD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="400" height="200" role="img" aria-labelledby="t d">
  <title id="t">Good Diagram</title>
  <desc id="d">Accessible dark cyber-nautical test card.</desc>
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#080d14"/>  <!-- uk-compat -->
      <stop offset="100%" stop-color="#0b111b"/>  <!-- uk-compat -->
    </linearGradient>
    <style>
      .ttl { font-size: 14px; font-weight: 700; fill: #ffffff; }
      .sub { font-size: 11px; fill: #e2e8f0; }
    </style>
  </defs>
  <rect x="0" y="0" width="400" height="200" fill="url(#g)"/>
  <rect x="10" y="10" width="380" height="180" rx="8" fill="#0f1621" stroke="#506c8a" stroke-width="1.2"/>
  <rect x="24" y="40" width="160" height="80" rx="6" fill="#151f2e" stroke="#6685a6" stroke-width="1.3"/>
  <text x="40" y="72" class="ttl">Module A</text>
  <text x="40" y="96" class="sub">Details here</text>
  <line x1="184" y1="80" x2="260" y2="80" stroke="#67e8f9" stroke-width="1.8" marker-end="url(#a)"/>
  <rect x="260" y="40" width="110" height="80" rx="6" fill="#151f2e" stroke="#fcd34d" stroke-width="1.5"/>
</svg>
"""


class TestSvgAccessibility(unittest.TestCase):
    """Verify WCAG contrast, ARIA, font, CVD, palette, and driver behaviour."""

    def test_colour_math_and_cvd_helpers(self) -> None:
        self.assertEqual(parse_hex_colour("#fff"), (255, 255, 255))
        self.assertEqual(parse_hex_colour("rgb(15, 22, 33)"), (15, 22, 33))
        self.assertIsNone(parse_hex_colour("none"))
        self.assertAlmostEqual(relative_luminance((0, 0, 0)), 0.0, places=5)
        self.assertAlmostEqual(wcag_contrast_ratio((255, 255, 255), (0, 0, 0)), 21.0, places=2)
        self.assertEqual(len(simulate_cvd_rgb((255, 0, 0), "deuteranopia")), 3)

    def test_accessible_svg_and_scaffold_pass(self) -> None:
        policy = {
            "min_text_contrast": 7.0,
            "min_ui_contrast": 3.0,
            "min_font_px": 10.5,
            "require_aria": True,
            "check_cvd": True,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p_good = root / "good.svg"
            p_good.write_text(_GOOD_SVG, encoding="utf-8")
            self.assertEqual(audit_svg_file(p_good, "good.svg", policy), [])

            p_scaf = root / "diff.svg"
            p_scaf.write_text(render_diff_profile_svg("Demo", [("src", 2, 12, 5)]), encoding="utf-8")
            self.assertEqual(audit_svg_file(p_scaf, "diff.svg", policy), [])

    def test_detects_contrast_font_aria_cvd_palette_and_doctype(self) -> None:
        policy = {
            "min_text_contrast": 7.0,
            "min_ui_contrast": 3.0,
            "min_font_px": 10.5,
            "require_aria": True,
            "check_cvd": True,
            "allowed_palette": ["#0f1621", "#17324b", "#8cb0cc", "#2b5876"],
        }
        bad = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
            '<rect x="0" y="0" width="200" height="100" fill="#132539"/>'
            '<rect x="10" y="10" width="80" height="80" fill="#17324b" stroke="#2b5876" stroke-width="1.5"/>'
            '<text x="20" y="30" font-size="9.5px" fill="#8cb0cc">Dim</text>'
            '<rect x="100" y="10" width="40" height="40" fill="#15803d"/>'
            '<rect x="145" y="10" width="40" height="40" fill="#b91c1c"/>'
            "</svg>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p_bad = root / "bad.svg"
            p_bad.write_text(bad, encoding="utf-8")
            issues = "\n".join(audit_svg_file(p_bad, "bad.svg", policy))
            self.assertIn("role='img'", issues)
            self.assertIn("aria-label", issues)
            self.assertIn("font-size", issues)
            self.assertIn("text contrast", issues)
            self.assertIn("UI stroke contrast", issues)
            self.assertIn("CVD", issues)
            self.assertIn("off-palette", issues)

            p_xxe = root / "xxe.svg"
            p_xxe.write_text('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
            self.assertIn("DOCTYPE", audit_svg_file(p_xxe, "xxe.svg", policy)[0])

    def test_driver_end_to_end_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            assets = root / "docs" / "assets"
            assets.mkdir(parents=True)
            (assets / "ok.svg").write_text(_GOOD_SVG, encoding="utf-8")
            cfg = VanguardConfig(source_root=root, config_path=root / "vanguard.toml", raw={})
            gate = {
                "id": "a11y_svg",
                "category": "accessibility",
                "svg_roots": ["docs/assets"],
                "min_text_contrast": 7.0,
                "min_ui_contrast": 3.0,
                "min_font_px": 10.5,
                "require_aria": True,
                "check_cvd": True,
            }
            res = _run_svg_accessibility_driver(cfg, gate, None, 10.0)
            self.assertEqual(res["status"], "PASS")
            self.assertEqual(res["tests_run"], 1)

            with self.assertRaises(RuntimeError):
                _run_svg_accessibility_driver(cfg, {**gate, "svg_roots": ["missing"]}, None, 10.0)
