"""Validation of commit engineering report prose, diagrams, figures, and mathematics."""

from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
import math
import pathlib
import re
import statistics
from typing import Any

from .config import VanguardConfig
from .ste100_check import check_british_english, check_metric_si_units

_DEFAULT_EXEMPT_PREFIXES = (
    "chore",
    "style",
    "ci",
    "build",
    "docs(typo)",
    "revert",
)


_DEFAULT_EXEMPT_PATH_GLOBS = (
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    ".clang-format",
    "*.lock",
    "LICENSE*",
    ".github/*",
    ".gitlab-ci.yml",
    "docs/reports/commits/*",
)


_DEFAULT_SUBSTANTIVE_PATH_GLOBS = (
    "*.sysml",
    "cmake/*",
    "CMakeLists.txt",
    "vanguard.toml",
    "include/*",
    "models/*",
    "verification/smt/*",
    "verification/tla/*",
    "verification/bmc/*",
)


_DEFAULT_REQUIRED_SECTIONS: dict[str, tuple[str, ...]] = {
    "executive_summary": ("executive summary",),
    "architecture_or_behaviour": ("architecture", "architectural", "behaviour", "design", "flow", "sequence"),
    "mathematical_or_scientific": ("mathematical", "scientific", "formal", "model", "theory", "analysis", "equation"),
    "quantitative_or_visualisations": ("quantitative", "findings", "visualisation", "visual", "chart", "metric", "result"),
    "verification_or_evidence": ("verification", "evidence", "test", "validation", "proof", "benchmark"),
}


_ARCH_OR_SEQ_DIAGRAMS = frozenset({
    "flowchart",
    "graph",
    "block-beta",
    "architecture-beta",
    "sequenceDiagram",
    "classDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "erDiagram",
    "C4Context",
    "C4Container",
    "C4Component",
    "mindmap",
})


_CHART_DIAGRAMS = frozenset({
    "xychart-beta",
    "pie",
    "quadrantChart",
    "sankey-beta",
    "gantt",
    "timeline",
})


_KNOWN_MERMAID_TYPES = _ARCH_OR_SEQ_DIAGRAMS | _CHART_DIAGRAMS


_H2_RE = re.compile(r"^##\s+(.+?)\s*$")


_FENCE_OPEN_RE = re.compile(r"^(`{3,}|~{3,})([^\s`~]*)")


_MD_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


_HTML_IMG_RE = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"'][^>]*>", re.IGNORECASE)


_INLINE_SVG_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)


_DISPLAY_MATH_DOLLAR_RE = re.compile(r"\$\$.+?\$\$", re.DOTALL)


_DISPLAY_MATH_BRACKET_RE = re.compile(r"\\\[.+?\\\]", re.DOTALL)


_INLINE_MATH_RE = re.compile(r"(?<!\\)(?<!\$)\$(?!\$)([^$\n]+?)(?<!\\)\$(?!\$)")


_MATH_OPERATOR_RE = re.compile(
    r"[=<>+\-*/^_]|\\(?:le|ge|leq|geq|in|notin|to|rightarrow|Rightarrow|sum|prod|int|"
    r"forall|exists|land|lor|neg|frac|Delta|delta|sigma|mu|lambda|alpha|beta|gamma|"
    r"theta|Omega|Theta|approx|equiv|neq|times|cdot|sqrt|mathbb|mathcal|text)\b"
)


_PLACEHOLDER_PATTERNS = (
    ("html-fill-comment", re.compile(r"<!--\s*FILL\b", re.IGNORECASE)),
    ("todo-bracket", re.compile(r"\[TODO\b", re.IGNORECASE)),
    ("tbd-token", re.compile(r"\bTBD\b")),
    ("replace-me", re.compile(r"<replace-me>", re.IGNORECASE)),
    ("placeholder-word", re.compile(r"\bPLACEHOLDER\b")),
    ("template-title", re.compile(r"(?m)^#\s+Engineering Report:\s*<Title>\s*$")),
)


_CHART_HINT_RE = re.compile(
    r"\b(chart|graph|plot|profile|histogram|bar|line|scatter|box|heatmap|distribution|latency|throughput|churn|coverage|metric|svg)\b",
    re.IGNORECASE,
)


_ISO_DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([A-Za-z0-9][A-Za-z0-9._-]*)\.md$")


_TIME_SUFFIX_RE = re.compile(r"^(?:[Tt]\d{2}|\d{2}[:_-]\d{2}(?:[:_-]\d{2})?(?:$|[-_.])|\d{4,6}(?:$|[-_.]))")


@dataclass(frozen=True)
class ReportValidationResult:
    """Validation outcome for one Markdown commit engineering report.

    @satisfies REQ-VG-012-02
    """

    path: str
    passed: bool
    executive_summary_first: bool
    executive_summary_words: int
    sections_found: list[str]
    visual_count: int
    diagram_kinds: list[str]
    figure_paths: list[str]
    math_block_count: int
    errors: list[str]


def resolve_report_config(config: VanguardConfig) -> dict[str, Any]:
    """Merge [commit_report] manifest settings with fail-closed defaults.

    @satisfies REQ-VG-012-02
    """
    cfg = config.commit_report
    report_dir = str(cfg.get("report_dir", "docs/reports/commits")).strip().strip("/")
    return {
        "report_dir": report_dir or "docs/reports/commits",
        "exempt_prefixes": tuple(str(x).lower() for x in cfg.get("exempt_prefixes", _DEFAULT_EXEMPT_PREFIXES)),
        "exempt_path_globs": tuple(str(x) for x in cfg.get("exempt_path_globs", _DEFAULT_EXEMPT_PATH_GLOBS)),
        "substantive_path_globs": tuple(
            str(x) for x in cfg.get("substantive_path_globs", _DEFAULT_SUBSTANTIVE_PATH_GLOBS)
        ),
        "max_trivial_changed_lines": int(cfg.get("max_trivial_changed_lines", 15)),
        "max_trivial_changed_files": int(cfg.get("max_trivial_changed_files", 2)),
        "max_chore_code_lines": int(cfg.get("max_chore_code_lines", 40)),
        "exempt_trailer": str(cfg.get("exempt_trailer", "Report-Exempt")).strip() or "Report-Exempt",
        "min_exempt_rationale_words": int(cfg.get("min_exempt_rationale_words", 3)),
        "require_executive_summary_first": bool(cfg.get("require_executive_summary_first", True)),
        "min_executive_summary_words": int(cfg.get("min_executive_summary_words", 25)),
        "required_sections": cfg.get("required_sections", _DEFAULT_REQUIRED_SECTIONS),
        "min_visual_aides": int(cfg.get("min_visual_aides", 2)),
        "require_diagram_types": tuple(
            str(x) for x in cfg.get("require_diagram_types", ("architecture_or_sequence", "quantitative_chart"))
        ),
        "require_math_expressions": bool(cfg.get("require_math_expressions", True)),
        "reject_placeholders": bool(cfg.get("reject_placeholders", True)),
        "enforce_british_english": bool(cfg.get("enforce_british_english", True)),
        "enforce_metric_si_units": bool(cfg.get("enforce_metric_si_units", True)),
        "enforce_in_sysml_verify": bool(cfg.get("enforce_in_sysml_verify", False)),
        "require_iso_date_prefix": bool(cfg.get("require_iso_date_prefix", True)),
        "require_commit_date_match": bool(cfg.get("require_commit_date_match", True)),
    }


def _strip_fences_and_math(text: str) -> str:
    """Blank fenced code blocks, inline SVG, and LaTeX math while preserving line numbers.

    @satisfies REQ-VG-012-02
    """
    out_lines: list[str] = []
    fence_marker: str | None = None
    for line in text.splitlines():
        stripped = line.lstrip()
        if fence_marker is None:
            match = _FENCE_OPEN_RE.match(stripped)
            if match:
                fence_marker = match.group(1)[0] * len(match.group(1))
                out_lines.append("")
                continue
            out_lines.append(line)
        else:
            if stripped.startswith(fence_marker):
                fence_marker = None
            out_lines.append("")

    joined = "\n".join(out_lines)

    def _blank_keep_newlines(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    joined = _INLINE_SVG_RE.sub(_blank_keep_newlines, joined)
    joined = _DISPLAY_MATH_DOLLAR_RE.sub(_blank_keep_newlines, joined)
    joined = _DISPLAY_MATH_BRACKET_RE.sub(_blank_keep_newlines, joined)
    joined = _INLINE_MATH_RE.sub(" ", joined)
    return joined


def _parse_markdown_sections(text: str) -> list[tuple[str, int, str]]:
    """Extract level-2 Markdown headings and their body text outside fenced code blocks.

    @satisfies REQ-VG-012-02
    """
    sections: list[tuple[str, int, list[str]]] = []
    fence_marker: str | None = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if fence_marker is None:
            f_match = _FENCE_OPEN_RE.match(stripped)
            if f_match:
                fence_marker = f_match.group(1)[0] * len(f_match.group(1))
                if sections:
                    sections[-1][2].append(line)
                continue
            h_match = _H2_RE.match(stripped)
            if h_match:
                sections.append((h_match.group(1).strip(), lineno, []))
                continue
        else:
            if stripped.startswith(fence_marker):
                fence_marker = None
        if sections:
            sections[-1][2].append(line)
    return [(title, ln, "\n".join(body).strip()) for title, ln, body in sections]


def _clean_mermaid_lines(body: list[str], start_line: int) -> tuple[tuple[int, str, list[str]] | None, str | None]:
    """Strip comments and frontmatter from one Mermaid block and validate its header.

    @satisfies REQ-VG-012-04
    """
    clean_lines: list[str] = []
    in_frontmatter = False
    for b_line in body:
        b_strip = b_line.strip()
        if not b_strip or b_strip.startswith("%%"):
            continue
        if b_strip == "---":
            in_frontmatter = not in_frontmatter
            continue
        if not in_frontmatter:
            clean_lines.append(b_strip)
    if not clean_lines:
        return None, f"line {start_line}: empty Mermaid diagram block"
    header_tok = clean_lines[0].split()[0].rstrip("{:")
    if header_tok not in _KNOWN_MERMAID_TYPES:
        return None, f"line {start_line}: unrecognised Mermaid diagram type '{header_tok}'"
    if len(clean_lines) < 2:
        return None, f"line {start_line}: Mermaid '{header_tok}' diagram has fewer than 2 content lines"
    return (start_line, header_tok, clean_lines), None


def _extract_mermaid_blocks(text: str) -> tuple[list[tuple[int, str, list[str]]], list[str]]:
    """Extract and syntax-check fenced Mermaid diagram headers from Markdown text.

    @satisfies REQ-VG-012-04
    """
    blocks: list[tuple[int, str, list[str]]] = []
    errors: list[str] = []
    lines = text.splitlines()
    idx = 0
    while idx < len(lines):
        f_match = _FENCE_OPEN_RE.match(lines[idx].lstrip())
        if not f_match:
            idx += 1
            continue
        fence_close = f_match.group(1)[0] * len(f_match.group(1))
        lang = f_match.group(2).strip().lower()
        start_line = idx + 1
        idx += 1
        body: list[str] = []
        while idx < len(lines):
            if lines[idx].lstrip().startswith(fence_close):
                idx += 1
                break
            body.append(lines[idx])
            idx += 1
        if lang != "mermaid":
            continue
        block, err = _clean_mermaid_lines(body, start_line)
        if err is not None:
            errors.append(err)
        elif block is not None:
            blocks.append(block)
    return blocks, errors


def _strip_code_fences(text: str) -> str:
    """Blank fenced code blocks so snippets are excluded from figure and SVG scans.

    @satisfies REQ-VG-012-04
    """
    fence_marker: str | None = None
    filtered_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if fence_marker is None:
            match = _FENCE_OPEN_RE.match(stripped)
            if match:
                fence_marker = match.group(1)[0] * len(match.group(1))
                filtered_lines.append("")
                continue
            filtered_lines.append(line)
        else:
            if stripped.startswith(fence_marker):
                fence_marker = None
            filtered_lines.append("")
    return "\n".join(filtered_lines)


def _validate_figure_target(
    target: str,
    hint_text: str,
    base_dir: pathlib.Path,
    root_resolved: pathlib.Path,
    kind_label: str,
) -> tuple[str | None, bool, str | None]:
    """Validate one Markdown or HTML figure target path and detect quantitative charts.

    @satisfies REQ-VG-012-04
    """
    if target.startswith(("https://", "http://", "data:")):  # sec-allow scheme-check
        return target, bool(_CHART_HINT_RE.search(hint_text)), None
    candidate = (base_dir / target).resolve()
    try:
        rel_target = candidate.relative_to(root_resolved).as_posix()
    except ValueError:
        return None, False, f"{kind_label} path escapes repository root: '{target}'"
    if not candidate.is_file():
        return None, False, f"missing local {kind_label} file: '{target}'"
    is_chart = candidate.suffix.lower() == ".svg" or bool(_CHART_HINT_RE.search(hint_text))
    return rel_target, is_chart, None


def _extract_figures_and_svgs(
    text: str,
    report_path: pathlib.Path,
    source_root: pathlib.Path,
) -> tuple[list[str], list[str], list[str]]:
    """Validate linked local figure files and detect inline SVG visualisations.

    @satisfies REQ-VG-012-04
    """
    valid_figures: list[str] = []
    chart_figures: list[str] = []
    errors: list[str] = []
    root_resolved = source_root.resolve()
    base_dir = report_path.resolve().parent
    scannable = _strip_code_fences(text)

    targets = [
        (target, f"{alt} {target}", "figure") for alt, target in _MD_IMAGE_RE.findall(scannable)
    ] + [
        (src, src, "HTML image") for src in _HTML_IMG_RE.findall(scannable)
    ]
    for target, hint_text, kind_label in targets:
        fig_ref, is_chart, err = _validate_figure_target(target, hint_text, base_dir, root_resolved, kind_label)
        if err is not None:
            errors.append(err)
            continue
        if fig_ref is not None:
            valid_figures.append(fig_ref)
            if is_chart:
                chart_figures.append(fig_ref)

    svg_primitives = ("<rect", "<path", "<circle", "<line", "<polyline", "<polygon")
    for idx, svg_block in enumerate(_INLINE_SVG_RE.findall(scannable), start=1):
        label = f"inline-svg-{idx}"
        if any(tag in svg_block.lower() for tag in svg_primitives):
            valid_figures.append(label)
            chart_figures.append(label)
        else:
            errors.append(f"{label}: inline SVG contains no geometric plot primitives")

    return valid_figures, chart_figures, errors


def _count_math_expressions(text: str) -> int:
    """Count LaTeX display math blocks and non-trivial inline equations outside code fences.

    @satisfies REQ-VG-012-04
    """
    count = 0
    lines = text.splitlines()
    idx = 0
    prose_lines: list[str] = []
    while idx < len(lines):
        stripped = lines[idx].lstrip()
        f_match = _FENCE_OPEN_RE.match(stripped)
        if f_match:
            fence_str = f_match.group(1)[0] * len(f_match.group(1))
            lang = f_match.group(2).strip().lower()
            idx += 1
            block_body: list[str] = []
            while idx < len(lines):
                if lines[idx].lstrip().startswith(fence_str):
                    idx += 1
                    break
                block_body.append(lines[idx])
                idx += 1
            if lang == "math" and any(ln.strip() for ln in block_body):
                count += 1
            continue
        prose_lines.append(lines[idx])
        idx += 1

    prose = "\n".join(prose_lines)
    display_dollar = _DISPLAY_MATH_DOLLAR_RE.findall(prose)
    count += len(display_dollar)
    prose = _DISPLAY_MATH_DOLLAR_RE.sub(" ", prose)

    display_bracket = _DISPLAY_MATH_BRACKET_RE.findall(prose)
    count += len(display_bracket)
    prose = _DISPLAY_MATH_BRACKET_RE.sub(" ", prose)

    for expr in _INLINE_MATH_RE.findall(prose):
        if _MATH_OPERATOR_RE.search(expr):
            count += 1
    return count


def _validate_visuals_and_math(
    text: str,
    report_path: pathlib.Path,
    source_root: pathlib.Path,
    rc: dict[str, Any],
) -> tuple[int, list[str], list[str], int, list[str]]:
    """Verify Mermaid diagrams, figure links, inline SVGs, and LaTeX mathematical blocks.

    @satisfies REQ-VG-012-04
    """
    errors: list[str] = []
    mermaid_blocks, mermaid_errors = _extract_mermaid_blocks(text)
    errors.extend(mermaid_errors)
    diagram_kinds = [kind for _, kind, _ in mermaid_blocks]

    valid_figures, chart_figures, fig_errors = _extract_figures_and_svgs(text, report_path, source_root)
    errors.extend(fig_errors)

    visual_count = len(mermaid_blocks) + len(valid_figures)
    if visual_count < rc["min_visual_aides"]:
        errors.append(
            f"Report provides {visual_count} visual aide(s) (minimum {rc['min_visual_aides']})."
        )

    req_types = set(rc["require_diagram_types"])
    has_arch_or_seq = any(k in _ARCH_OR_SEQ_DIAGRAMS for k in diagram_kinds)
    has_chart = any(k in _CHART_DIAGRAMS for k in diagram_kinds) or bool(chart_figures)
    if "architecture_or_sequence" in req_types and not has_arch_or_seq:
        errors.append(
            "Report requires at least one architectural, block, flowchart, or sequence Mermaid diagram."
        )
    if "quantitative_chart" in req_types and not has_chart:
        errors.append(
            "Report requires at least one quantitative chart (Mermaid xychart-beta/pie or SVG/chart figure)."
        )

    math_count = _count_math_expressions(text)
    if rc["require_math_expressions"] and math_count < 1:
        errors.append("Report requires at least one LaTeX mathematical formulation or equation.")

    return visual_count, diagram_kinds, valid_figures, math_count, errors


def _validate_report_filename(
    filename: str,
    rc: dict[str, Any],
    expected_date: str | None,
) -> list[str]:
    """Validate the ISO 8601 date prefix and absence of time components in a report filename.

    @satisfies REQ-VG-012-02
    """
    if not rc["require_iso_date_prefix"]:
        return []
    date_match = _ISO_DATE_PREFIX_RE.match(filename)
    if not date_match:
        return [
            f"Report filename '{filename}' must start with an ISO 8601 date prefix 'YYYY-MM-DD-' without a time component."
        ]
    date_str, slug_part = date_match.group(1), date_match.group(2)
    try:
        dt.date.fromisoformat(date_str)
    except ValueError:
        return [f"Report filename '{filename}' contains invalid ISO calendar date '{date_str}'."]

    errors: list[str] = []
    if _TIME_SUFFIX_RE.match(slug_part):
        errors.append(f"Report filename '{filename}' must exclude time components after '{date_str}-'.")
    if expected_date is not None and rc["require_commit_date_match"] and date_str != expected_date:
        errors.append(f"Report filename date '{date_str}' does not match expected ISO date '{expected_date}'.")
    return errors


def _validate_report_sections(
    sections: list[tuple[str, int, str]],
    rc: dict[str, Any],
) -> tuple[bool, int, list[str]]:
    """Validate Executive Summary placement, word count, and required report headings.

    @satisfies REQ-VG-012-02
    """
    errors: list[str] = []
    exec_first = False
    exec_words = 0
    if not sections:
        errors.append("Report contains no level-2 ('##') headings.")
    else:
        first_title, _, first_body = sections[0]
        if "executive summary" in first_title.lower():
            exec_first = True
            clean_body = _strip_fences_and_math(first_body)
            exec_words = len(re.findall(r"[A-Za-z0-9]+", clean_body))
            if exec_words < rc["min_executive_summary_words"]:
                errors.append(
                    f"Executive Summary has {exec_words} words (minimum {rc['min_executive_summary_words']})."
                )
        else:
            errors.append(f"First section must be Executive Summary; found '## {first_title}'.")

    if rc["require_executive_summary_first"] and not exec_first and not any("Executive Summary" in e for e in errors):
        errors.append("Executive Summary must appear as the first level-2 section.")

    lower_headings = [title.lower() for title, _, _ in sections]
    required_map = rc["required_sections"]
    if isinstance(required_map, dict):
        for req_name, keywords in required_map.items():
            kw_tuple = (keywords,) if isinstance(keywords, str) else tuple(str(k).lower() for k in keywords)
            if not any(any(kw in heading for kw in kw_tuple) for heading in lower_headings):
                errors.append(f"Missing required report section '{req_name}' (expected one of: {', '.join(kw_tuple)}).")
    return exec_first, exec_words, errors


def _validate_report_style_and_placeholders(
    rel: str,
    text: str,
    rc: dict[str, Any],
) -> list[str]:
    """Validate placeholder removal, British English spelling, and metric SI units in report prose.

    @satisfies REQ-VG-012-02
    """
    errors: list[str] = []
    if rc["reject_placeholders"]:
        for label, pat in _PLACEHOLDER_PATTERNS:
            if pat.search(text):
                errors.append(f"Report contains unresolved placeholder ({label}).")

    prose_only = _strip_fences_and_math(text)
    if rc["enforce_british_english"]:
        errors.extend(check_british_english(rel, prose_only, kind="markdown"))
    if rc["enforce_metric_si_units"]:
        errors.extend(check_metric_si_units(rel, prose_only, kind="markdown"))
    return errors


def validate_report_text(
    text: str,
    report_path: pathlib.Path,
    config: VanguardConfig,
    *,
    expected_date: str | None = None,
) -> ReportValidationResult:
    """Validate structure, Executive Summary, visualisations, math, and style in one report.

    @satisfies REQ-VG-012-02
    """
    rc = resolve_report_config(config)
    try:
        rel = report_path.resolve().relative_to(config.source_root.resolve()).as_posix()
    except ValueError:
        rel = str(report_path)

    errors = _validate_report_filename(report_path.name, rc, expected_date)
    sections = _parse_markdown_sections(text)
    sections_found = [title for title, _, _ in sections]

    exec_first, exec_words, section_errors = _validate_report_sections(sections, rc)
    errors.extend(section_errors)

    visual_count, diagram_kinds, valid_figures, math_count, vis_errors = _validate_visuals_and_math(
        text, report_path, config.source_root, rc
    )
    errors.extend(vis_errors)
    errors.extend(_validate_report_style_and_placeholders(rel, text, rc))

    return ReportValidationResult(
        path=rel,
        passed=not errors,
        executive_summary_first=exec_first,
        executive_summary_words=exec_words,
        sections_found=sections_found,
        visual_count=visual_count,
        diagram_kinds=diagram_kinds,
        figure_paths=valid_figures,
        math_block_count=math_count,
        errors=errors,
    )


def validate_report_file(
    report_path: pathlib.Path,
    config: VanguardConfig,
    *,
    expected_date: str | None = None,
) -> ReportValidationResult:
    """Load and validate one Markdown engineering report file on disk.

    @satisfies REQ-VG-012-02
    """
    resolved = report_path.resolve()
    if not resolved.is_file():
        return ReportValidationResult(
            path=str(report_path),
            passed=False,
            executive_summary_first=False,
            executive_summary_words=0,
            sections_found=[],
            visual_count=0,
            diagram_kinds=[],
            figure_paths=[],
            math_block_count=0,
            errors=[f"Report file not found: {report_path}"],
        )
    return validate_report_text(
        resolved.read_text(encoding="utf-8"),
        resolved,
        config,
        expected_date=expected_date,
    )

