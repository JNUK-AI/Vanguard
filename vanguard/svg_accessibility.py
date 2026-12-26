"""WCAG 2.1 contrast, font, ARIA, CVD, and palette checks for SVG diagrams."""

from __future__ import annotations

import math
import pathlib
import re
import time
from typing import Any
import xml.etree.ElementTree as ET

from .config import VanguardConfig
from .test_matrix_runtime import _validate_gate_budgets

_HEX3_RE = re.compile(r"^#([0-9a-fA-F]{3})$")
_HEX6_RE = re.compile(r"^#([0-9a-fA-F]{6})$")
_RGB_RE = re.compile(r"^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$", re.IGNORECASE)
_URL_ID_RE = re.compile(r"url\(\s*#([^)\s]+)\s*\)")
_CSS_RULE_RE = re.compile(r"\.([A-Za-z0-9_-]+)\s*\{([^}]*)\}")
_HEX_ANY_RE = re.compile(r"#[0-9a-fA-F]{6}\b")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")
_NAMED_COLOURS = {"white": (255, 255, 255), "black": (0, 0, 0)}
_CVD_MATRICES: dict[str, tuple[tuple[float, float, float], ...]] = {
    "protanopia": ((0.567, 0.433, 0.0), (0.558, 0.442, 0.0), (0.0, 0.242, 0.758)),
    "deuteranopia": ((0.625, 0.375, 0.0), (0.7, 0.3, 0.0), (0.0, 0.3, 0.7)),
    "tritanopia": ((0.95, 0.05, 0.0), (0.0, 0.433, 0.567), (0.0, 0.475, 0.525)),
}


def parse_hex_colour(raw: str) -> tuple[int, int, int] | None:
    """Parse hex, rgb(), or basic named colour text into an RGB tuple.

    @satisfies REQ-VG-011-09
    """
    val = raw.strip().lower()
    if not val or val in {"none", "transparent"}:
        return None
    if val in _NAMED_COLOURS:
        return _NAMED_COLOURS[val]
    m6 = _HEX6_RE.match(val)
    if m6:
        hx = m6.group(1)
        return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
    m3 = _HEX3_RE.match(val)
    if m3:
        hx = m3.group(1)
        return int(hx[0] * 2, 16), int(hx[1] * 2, 16), int(hx[2] * 2, 16)
    mr = _RGB_RE.match(val)
    if mr:
        return tuple(min(255, int(mr.group(i))) for i in (1, 2, 3))  # type: ignore[return-value]
    return None


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute WCAG 2.1 relative luminance for an 8-bit sRGB tuple.

    @satisfies REQ-VG-011-09
    """
    channels: list[float] = []
    for chan in rgb:
        s = chan / 255.0
        channels.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def wcag_contrast_ratio(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> float:
    """Compute WCAG 2.1 contrast ratio between two sRGB tuples.

    @satisfies REQ-VG-011-09
    """
    l1, l2 = sorted((relative_luminance(fg), relative_luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def simulate_cvd_rgb(rgb: tuple[int, int, int], mode: str) -> tuple[float, float, float]:
    """Simulate protanopia, deuteranopia, or tritanopia using Viénot 3x3 matrices.

    @satisfies REQ-VG-011-09
    """
    mat = _CVD_MATRICES[mode]
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    return (
        mat[0][0] * r + mat[0][1] * g + mat[0][2] * b,
        mat[1][0] * r + mat[1][1] * g + mat[1][2] * b,
        mat[2][0] * r + mat[2][1] * g + mat[2][2] * b,
    )


def _parse_css_rules(root: ET.Element) -> dict[str, dict[str, str]]:
    """Extract simple class selector declarations from SVG style blocks.

    @satisfies REQ-VG-011-09
    """
    rules: dict[str, dict[str, str]] = {}
    for elem in root.iter():
        if elem.tag.split("}")[-1] != "style" or not elem.text:
            continue
        for match in _CSS_RULE_RE.finditer(elem.text):
            cls_map = rules.setdefault(match.group(1), {})
            for decl in match.group(2).split(";"):
                if ":" in decl:
                    key, val = decl.split(":", 1)
                    cls_map[key.strip().lower()] = val.strip()
    return rules


def _parse_gradients(root: ET.Element) -> dict[str, list[tuple[int, int, int]]]:
    """Collect stop colours for linearGradient and radialGradient definitions.

    @satisfies REQ-VG-011-09
    """
    grads: dict[str, list[tuple[int, int, int]]] = {}
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag not in {"linearGradient", "radialGradient"}:
            continue
        gid = elem.attrib.get("id", "")
        if not gid:
            continue
        stops: list[tuple[int, int, int]] = []
        for child in elem:
            if child.tag.split("}")[-1] != "stop":
                continue
            raw = child.attrib.get("stop-color", "")  # uk-compat
            style = child.attrib.get("style", "")
            for decl in style.split(";"):
                if decl.strip().lower().startswith("stop-color:"):  # uk-compat
                    raw = decl.split(":", 1)[1].strip()
            rgb = parse_hex_colour(raw)
            if rgb is not None:
                stops.append(rgb)
        if stops:
            grads[gid] = stops
    return grads


def _resolve_paint(val: str | None, gradients: dict[str, list[tuple[int, int, int]]]) -> list[tuple[int, int, int]]:
    """Resolve one SVG paint string into concrete RGB stops.

    @satisfies REQ-VG-011-09
    """
    if not val:
        return []
    m = _URL_ID_RE.search(val)
    if m:
        return gradients.get(m.group(1), [])
    rgb = parse_hex_colour(val)
    return [rgb] if rgb is not None else []


def _resolve_elem_style(elem: ET.Element, css: dict[str, dict[str, str]]) -> dict[str, str]:
    """Merge CSS class rules, presentation attributes, and inline style declarations.

    @satisfies REQ-VG-011-09
    """
    resolved: dict[str, str] = {}
    for cls in elem.attrib.get("class", "").split():
        resolved.update(css.get(cls, {}))
    for key in ("fill", "stroke", "stroke-width", "stroke-dasharray", "font-size", "font-weight", "marker-end"):
        if key in elem.attrib:
            resolved[key] = elem.attrib[key].strip()
    for decl in elem.attrib.get("style", "").split(";"):
        if ":" in decl:
            key, val = decl.split(":", 1)
            resolved[key.strip().lower()] = val.strip()
    return resolved


def _parse_num(raw: str | None, default: float = 0.0) -> float:
    """Extract the leading floating-point value from an SVG length string.

    @satisfies REQ-VG-011-09
    """
    if not raw:
        return default
    m = _NUM_RE.search(raw)
    return float(m.group(0)) if m else default


def _check_svg_aria(root: ET.Element, rel: str) -> list[str]:
    """Validate role='img' plus accessible title or label attributes on an SVG root.

    @satisfies REQ-VG-011-10
    """
    issues: list[str] = []
    if root.attrib.get("role", "").strip() != "img":
        issues.append(f"{rel}: missing role='img' on root <svg>")
    aria_label = root.attrib.get("aria-label", "").strip()
    labelled_by = root.attrib.get("aria-labelledby", "").strip()
    if aria_label:
        return issues
    if not labelled_by:
        issues.append(f"{rel}: missing aria-label or aria-labelledby on root <svg>")
        return issues
    by_id = {el.attrib["id"]: (el.text or "").strip() for el in root.iter() if "id" in el.attrib}
    for ref in labelled_by.split():
        if not by_id.get(ref, ""):
            issues.append(f"{rel}: aria-labelledby reference '{ref}' is missing or empty")
    return issues


def _collect_bg_rects(
    root: ET.Element,
    css: dict[str, dict[str, str]],
    gradients: dict[str, list[tuple[int, int, int]]],
) -> list[tuple[ET.Element, tuple[float, float, float, float], list[tuple[int, int, int]]]]:
    """Collect painted axis-aligned background rectangles in paint order.

    @satisfies REQ-VG-011-10
    """
    rects: list[tuple[ET.Element, tuple[float, float, float, float], list[tuple[int, int, int]]]] = []
    for elem in root.iter():
        if elem.tag.split("}")[-1] != "rect":
            continue
        style = _resolve_elem_style(elem, css)
        fills = _resolve_paint(style.get("fill"), gradients)
        if not fills:
            continue
        x = _parse_num(elem.attrib.get("x"), 0.0)
        y = _parse_num(elem.attrib.get("y"), 0.0)
        w = _parse_num(elem.attrib.get("width"), 0.0)
        h = _parse_num(elem.attrib.get("height"), 0.0)
        if w > 8.0 and h > 8.0:
            rects.append((elem, (x, y, x + w, y + h), fills))
    return rects


def _enclosing_bg(
    point: tuple[float, float],
    rects: list[tuple[ET.Element, tuple[float, float, float, float], list[tuple[int, int, int]]]],
    stop_before: ET.Element | None = None,
) -> list[tuple[int, int, int]]:
    """Find the topmost painted rectangle enclosing point in reverse paint order.

    @satisfies REQ-VG-011-10
    """
    px, py = point
    active = stop_before is None
    for elem, (x1, y1, x2, y2), fills in reversed(rects):
        if not active:
            if elem is stop_before:
                active = True
            continue
        if x1 <= px <= x2 and y1 <= py <= y2:
            return fills
    return rects[0][2] if rects else [(255, 255, 255)]


def _check_text_elements(root: ET.Element, ctx: dict[str, Any]) -> list[str]:
    """Enforce minimum font size and worst-case WCAG 2.1 text contrast.

    @satisfies REQ-VG-011-10
    """
    issues: list[str] = []
    rel = ctx["rel"]
    min_font = float(ctx["min_font_px"])
    min_norm = float(ctx["min_text_contrast"])
    min_large = float(ctx["min_large_text_contrast"])
    for elem in root.iter():
        if elem.tag.split("}")[-1] != "text":
            continue
        label = "".join(elem.itertext()).strip()[:28] or "(text)"
        style = _resolve_elem_style(elem, ctx["css"])
        font_px = _parse_num(style.get("font-size"), 12.0)
        if font_px < min_font:
            issues.append(f"{rel}: font-size {font_px:g}px < {min_font:g}px on '{label}'")
        fgs = _resolve_paint(style.get("fill", "#000000"), ctx["grads"])
        if not fgs:
            continue
        pt = (_parse_num(elem.attrib.get("x"), 0.0), _parse_num(elem.attrib.get("y"), 0.0))
        bgs = _enclosing_bg(pt, ctx["rects"])
        is_bold = style.get("font-weight", "").lower() in {"bold", "700", "800", "900"}
        req = min_large if (font_px >= 24.0 or (is_bold and font_px >= 18.67)) else min_norm
        worst = min(wcag_contrast_ratio(fg, bg) for fg in fgs for bg in bgs)
        if worst < req:
            issues.append(f"{rel}: text contrast {worst:.2f}:1 < {req:.2f}:1 on '{label}'")
    return issues


def _stroke_sample_bg(
    elem: ET.Element,
    tag: str,
    rects: list[tuple[ET.Element, tuple[float, float, float, float], list[tuple[int, int, int]]]],
) -> list[tuple[int, int, int]]:
    """Resolve the background paint behind a structural SVG border or connector stroke.

    @satisfies REQ-VG-011-10
    """
    if tag == "rect":
        pt = (_parse_num(elem.attrib.get("x"), 0.0) + 1.0, _parse_num(elem.attrib.get("y"), 0.0) + 1.0)
        return _enclosing_bg(pt, rects, stop_before=elem)
    if tag == "line":
        pt = (_parse_num(elem.attrib.get("x1"), 0.0), _parse_num(elem.attrib.get("y1"), 0.0))
        return _enclosing_bg(pt, rects)
    coords = [float(v) for v in _NUM_RE.findall(elem.attrib.get("d", ""))[:2]]
    pt = (coords[0], coords[1]) if len(coords) == 2 else (0.0, 0.0)
    return _enclosing_bg(pt, rects)


def _check_ui_strokes(root: ET.Element, ctx: dict[str, Any]) -> list[str]:
    """Enforce WCAG 1.4.11 contrast for structural borders and connector arrows.

    @satisfies REQ-VG-011-10
    """
    issues: list[str] = []
    rel = ctx["rel"]
    req = float(ctx["min_ui_contrast"])
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag not in {"rect", "line", "path"}:
            continue
        style = _resolve_elem_style(elem, ctx["css"])
        strokes = _resolve_paint(style.get("stroke"), ctx["grads"])
        if not strokes:
            continue
        sw = _parse_num(style.get("stroke-width"), 1.0)
        if (tag == "rect" and sw < 1.1) or (tag != "rect" and not style.get("marker-end") and sw < 1.4):
            continue
        bgs = _stroke_sample_bg(elem, tag, ctx["rects"])
        worst = min(wcag_contrast_ratio(fg, bg) for fg in strokes for bg in bgs)
        if worst < req:
            issues.append(f"{rel}: UI stroke contrast {worst:.2f}:1 < {req:.2f}:1 on <{tag}>")
    return issues


def _collect_cvd_accents(
    root: ET.Element,
    css: dict[str, dict[str, str]],
    grads: dict[str, list[tuple[int, int, int]]],
) -> list[tuple[str, tuple[int, int, int], bool]]:
    """Collect unique high-chroma categorical accent colours grouped by dash style.

    @satisfies REQ-VG-011-10
    """
    accents: list[tuple[str, tuple[int, int, int], bool]] = []
    seen: set[tuple[tuple[int, int, int], bool]] = set()
    for elem in root.iter():
        if elem.tag.split("}")[-1] not in {"rect", "line", "path"}:
            continue
        style = _resolve_elem_style(elem, css)
        is_dashed = style.get("stroke-dasharray", "").strip() not in {"", "none"}
        for prop in ("fill", "stroke"):
            for rgb in _resolve_paint(style.get(prop), grads):
                if (max(rgb) - min(rgb)) >= 60 and (rgb, is_dashed) not in seen:
                    seen.add((rgb, is_dashed))
                    accents.append((f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}", rgb, is_dashed))
    return accents


def _check_cvd_and_palette(root: ET.Element, ctx: dict[str, Any]) -> list[str]:
    """Check allowed hex palette membership and categorical CVD accent separation.

    @satisfies REQ-VG-011-10
    """
    issues: list[str] = []
    rel = ctx["rel"]
    allowed = {c.lower() for c in ctx["allowed_palette"]}
    if allowed:
        raw_text = ET.tostring(root, encoding="unicode")
        issues.extend(
            f"{rel}: off-palette colour '{hx}'"
            for hx in sorted({m.lower() for m in _HEX_ANY_RE.findall(raw_text)})
            if hx not in allowed
        )
    if not bool(ctx["check_cvd"]):
        return issues
    min_delta = float(ctx["min_cvd_delta"])
    accents = _collect_cvd_accents(root, ctx["css"], ctx["grads"])
    for i, (h1, c1, d1) in enumerate(accents):
        for h2, c2, d2 in accents[i + 1 :]:
            if d1 != d2:
                continue
            for mode in _CVD_MATRICES:
                s1, s2 = simulate_cvd_rgb(c1, mode), simulate_cvd_rgb(c2, mode)
                dist = math.sqrt(sum((a - b) ** 2 for a, b in zip(s1, s2)))
                if dist < min_delta:
                    issues.append(f"{rel}: CVD {mode} collision between {h1} and {h2} (delta={dist:.1f} < {min_delta:g})")
                    break
    return issues


def audit_svg_file(svg_path: pathlib.Path, rel_label: str, policy: dict[str, Any]) -> list[str]:
    """Audit one SVG file for XML safety, ARIA, font floor, contrast, CVD, and palette.

    @satisfies REQ-VG-011-10
    """
    text = svg_path.read_text(encoding="utf-8")
    upper = text.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        return [f"{rel_label}: forbidden XML DOCTYPE or ENTITY declaration"]
    root = ET.fromstring(text)
    css = _parse_css_rules(root)
    grads = _parse_gradients(root)
    ctx: dict[str, Any] = {
        "rel": rel_label,
        "css": css,
        "grads": grads,
        "rects": _collect_bg_rects(root, css, grads),
        "min_font_px": policy.get("min_font_px", 10.5),
        "min_text_contrast": policy.get("min_text_contrast", 4.5),
        "min_large_text_contrast": policy.get("min_large_text_contrast", 3.0),
        "min_ui_contrast": policy.get("min_ui_contrast", 3.0),
        "check_cvd": policy.get("check_cvd", False),
        "min_cvd_delta": policy.get("min_cvd_delta", 30.0),
        "allowed_palette": policy.get("allowed_palette", ()),
    }
    issues: list[str] = []
    if bool(policy.get("require_aria", True)):
        issues.extend(_check_svg_aria(root, rel_label))
    issues.extend(_check_text_elements(root, ctx))
    issues.extend(_check_ui_strokes(root, ctx))
    issues.extend(_check_cvd_and_palette(root, ctx))
    return issues


def _run_svg_accessibility_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Execute the svg_accessibility test-matrix driver across configured SVG paths.

    @satisfies REQ-VG-011-10
    """
    _ = (build_dir, timeout_s)
    gid = str(gate["id"])
    start = time.monotonic()
    found: list[pathlib.Path] = []
    for raw in gate.get("svg_roots", ()):
        target = config.source_root / str(raw)
        if target.is_file() and target.suffix.lower() == ".svg":
            found.append(target)
        elif target.is_dir():
            found.extend(sorted(target.rglob("*.svg")))
    for pat in gate.get("svg_globs", ()):
        found.extend(sorted(p for p in config.source_root.glob(str(pat)) if p.is_file() and p.suffix.lower() == ".svg"))
    unique_paths = list(dict.fromkeys(found))
    if not unique_paths:
        raise RuntimeError(f"Gate '{gid}' (svg_accessibility) matched zero SVG files")
    violations: list[str] = []
    for svg_path in unique_paths:
        rel = svg_path.relative_to(config.source_root).as_posix()
        violations.extend(audit_svg_file(svg_path, rel, gate))
    elapsed = round(time.monotonic() - start, 3)
    if violations:
        raise RuntimeError(f"Gate '{gid}' (svg_accessibility) failed ({len(violations)} issue(s)):\n" + "\n".join(violations))
    _validate_gate_budgets(gate, elapsed, 0)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "svg_accessibility",
        "status": "PASS",
        "tests_run": len(unique_paths),
        "seconds": elapsed,
        "max_rss_kb": 0,
        "details": {"files_checked": len(unique_paths), "violations": 0, "passed": len(unique_paths)},
    }
