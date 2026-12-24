"""Per-commit scientific engineering report classifier, validator, and scaffold generator."""

from __future__ import annotations

from dataclasses import dataclass, field
import datetime as dt
import fnmatch
import html
import json
import math
import pathlib
import re
import statistics
import subprocess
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

_CONVENTIONAL_PREFIX_RE = re.compile(r"^([a-z]+(?:\([^)]+\))?)(?:!)?:\s*(.+)$", re.IGNORECASE)
_TOP_LEVEL_PY_SYM_RE = re.compile(r"^(?:async\s+)?(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)\b")
_TOP_LEVEL_CPP_SYM_RE = re.compile(
    r"^(?:template\s*<[^>]*>\s*)?(?:class|struct|enum(?:\s+class)?|namespace)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
_DIFF_FILE_RE = re.compile(r"^\+\+\+\s+b/(.+)$")
_DIFF_DEL_FILE_RE = re.compile(r"^---\s+a/(.+)$")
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
)
_CHART_HINT_RE = re.compile(
    r"\b(chart|graph|plot|profile|histogram|bar|line|scatter|box|heatmap|distribution|latency|throughput|churn|coverage|metric|svg)\b",
    re.IGNORECASE,
)
_ISO_DATE_PREFIX_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-([A-Za-z0-9][A-Za-z0-9._-]*)\.md$")
_TIME_SUFFIX_RE = re.compile(r"^(?:[Tt]\d{2}|\d{2}[:_-]\d{2}(?:[:_-]\d{2})?(?:$|[-_.])|\d{4,6}(?:$|[-_.]))")


@dataclass(frozen=True)
class FileDiffStat:
    """Line and top-level symbol change metrics for one file in a Git diff.

    @satisfies REQ-VG-012-01
    """

    path: str
    added: int
    deleted: int
    is_binary: bool = False
    added_symbols: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CommitClassification:
    """Classification verdict determining whether a commit needs an engineering report.

    @satisfies REQ-VG-012-01
    """

    required: bool
    category: str
    reason: str
    non_report_files: list[str] = field(default_factory=list)
    report_files: list[str] = field(default_factory=list)
    total_changed_lines: int = 0
    has_substantive_trigger: bool = False


def resolve_report_config(config: VanguardConfig) -> dict[str, Any]:
    """Merge [commit_report] manifest settings with fail-closed defaults.

    @satisfies REQ-VG-012-01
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


def _run_git(source_root: pathlib.Path, git_args: list[str], *, timeout_s: float = 15.0) -> str:
    """Execute one bounded Git command without a shell and return stdout text.

    @satisfies REQ-VG-012-05
    """
    proc = subprocess.run(
        ["git", *git_args],
        cwd=source_root,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"git {' '.join(git_args)} failed (exit {proc.returncode}): {detail}")
    return proc.stdout


def _extract_line_symbol(current_file: str, line: str) -> str | None:
    """Extract one top-level Python or C/C++ symbol name from a single unified diff line.

    @satisfies REQ-VG-012-01
    """
    if not line or line[0] not in ("+", "-") or line.startswith(("+++", "---")):
        return None
    content = line[1:]
    if content != content.lstrip():
        return None
    if current_file.endswith(".py"):
        sym = _TOP_LEVEL_PY_SYM_RE.match(content)
    elif current_file.endswith((".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx")):
        sym = _TOP_LEVEL_CPP_SYM_RE.match(content)
    else:
        return None
    return sym.group(1) if sym else None


def _extract_added_symbols(patch_text: str) -> dict[str, list[str]]:
    """Extract added or removed top-level Python and C/C++ declarations from a unified diff.

    @satisfies REQ-VG-012-01
    """
    symbols: dict[str, list[str]] = {}
    current_file: str | None = None
    for line in patch_text.splitlines():
        m_add = _DIFF_FILE_RE.match(line)
        if m_add:
            current_file = m_add.group(1)
            continue
        if line.startswith(("--- /dev/null", "+++ /dev/null")):
            current_file = None
            continue
        if current_file is None:
            continue
        found = _extract_line_symbol(current_file, line)
        if found:
            bucket = symbols.setdefault(current_file, [])
            if found not in bucket:
                bucket.append(found)
    return symbols


def collect_diff_stats(
    source_root: pathlib.Path,
    *,
    staged: bool = False,
    rev: str | None = None,
) -> tuple[list[FileDiffStat], str]:
    """Collect numstat entries, top-level symbol deltas, and commit message text from Git.

    @satisfies REQ-VG-012-01
    """
    if staged:
        numstat_out = _run_git(source_root, ["diff", "--cached", "--numstat", "--find-renames"])
        patch_out = _run_git(source_root, ["diff", "--cached", "--unified=0", "--find-renames"])
        commit_msg = ""
    else:
        target = rev or "HEAD"
        commit_msg = _run_git(source_root, ["show", "--no-patch", "--format=%B", target]).strip()
        numstat_out = _run_git(source_root, ["show", "--root", "--numstat", "--format=", "--find-renames", target])
        patch_out = _run_git(source_root, ["show", "--root", "--unified=0", "--format=", "--find-renames", target])

    sym_map = _extract_added_symbols(patch_out)
    stats: list[FileDiffStat] = []
    for raw_line in numstat_out.splitlines():
        parts = raw_line.split("\t")
        if len(parts) < 3:
            continue
        added_raw, deleted_raw, raw_path = parts[0], parts[1], parts[2]
        if "=>" in raw_path:
            if "{" in raw_path and "}" in raw_path:
                prefix, rest = raw_path.split("{", 1)
                mid, suffix = rest.split("}", 1)
                new_part = mid.split("=>", 1)[1].strip()
                norm_path = f"{prefix}{new_part}{suffix}".replace("//", "/")
            else:
                norm_path = raw_path.split("=>", 1)[1].strip()
        else:
            norm_path = raw_path.strip()
        is_binary = added_raw == "-" or deleted_raw == "-"
        added = 0 if is_binary else int(added_raw)
        deleted = 0 if is_binary else int(deleted_raw)
        stats.append(
            FileDiffStat(
                path=norm_path,
                added=added,
                deleted=deleted,
                is_binary=is_binary,
                added_symbols=sym_map.get(norm_path, []),
            )
        )
    return stats, commit_msg


def parse_exempt_trailer(commit_message: str, trailer_key: str) -> str | None:
    """Return the rationale string for an explicit exemption trailer, or None when absent.

    @satisfies REQ-VG-012-01
    """
    pattern = re.compile(rf"^{re.escape(trailer_key)}:\s*(.*)$", re.IGNORECASE)
    for line in commit_message.splitlines():
        match = pattern.match(line.strip())
        if match:
            return match.group(1).strip()
    return None


def _scan_diff_files(
    file_stats: list[FileDiffStat],
    rc: dict[str, Any],
) -> tuple[list[str], list[str], int, list[str]]:
    """Partition diff stats into report files, non-report files, churn total, and triggers.

    @satisfies REQ-VG-012-01
    """
    report_prefix = rc["report_dir"].rstrip("/") + "/"
    report_files: list[str] = []
    non_report_files: list[str] = []
    total_changed = 0
    substantive_reasons: list[str] = []

    for stat in file_stats:
        norm = stat.path.replace("\\", "/")
        if norm.startswith(report_prefix):
            if norm.endswith(".md"):
                report_files.append(norm)
            continue
        non_report_files.append(norm)
        total_changed += stat.added + stat.deleted
        if any(
            fnmatch.fnmatch(norm, pat) or fnmatch.fnmatch(pathlib.PurePosixPath(norm).name, pat)
            for pat in rc["substantive_path_globs"]
        ):
            substantive_reasons.append(f"substantive path '{norm}'")
        if stat.added_symbols:
            substantive_reasons.append(f"symbol delta in '{norm}' ({', '.join(stat.added_symbols[:3])})")

    return report_files, non_report_files, total_changed, substantive_reasons


def _check_commit_exemptions(
    rc: dict[str, Any],
    scan: tuple[list[str], list[str], int, list[str]],
    commit_message: str,
) -> CommitClassification | None:
    """Evaluate chore path, chore prefix, and trivial edit exemption rules for a commit.

    @satisfies REQ-VG-012-01
    """
    report_files, non_report_files, total_changed, substantive_reasons = scan
    has_trigger = bool(substantive_reasons)

    exempt_globs = rc["exempt_path_globs"]
    all_chore_paths = all(
        any(fnmatch.fnmatch(p, pat) or fnmatch.fnmatch(pathlib.PurePosixPath(p).name, pat) for pat in exempt_globs)
        for p in non_report_files
    )
    if all_chore_paths:
        return CommitClassification(
            False, "chore_paths", "All changed paths match exempt repository chore patterns.",
            non_report_files, report_files, total_changed, has_trigger,
        )

    if has_trigger:
        return None

    msg_lines = commit_message.strip().splitlines()
    conv = _CONVENTIONAL_PREFIX_RE.match(msg_lines[0]) if msg_lines else None
    prefix = conv.group(1).lower() if conv else ""
    is_chore_prefix = any(prefix == ep or prefix.startswith(f"{ep}(") for ep in rc["exempt_prefixes"])
    if is_chore_prefix and total_changed <= rc["max_chore_code_lines"]:
        reason = f"Conventional prefix '{prefix}' with {total_changed} changed lines and no substantive triggers."
        return CommitClassification(
            False, "chore_prefix", reason, non_report_files, report_files, total_changed, False,
        )

    if len(non_report_files) <= rc["max_trivial_changed_files"] and total_changed <= rc["max_trivial_changed_lines"]:
        reason = (
            f"Trivial edit ({len(non_report_files)} file(s), {total_changed} changed line(s), "
            "no substantive triggers)."
        )
        return CommitClassification(
            False, "trivial_fix", reason, non_report_files, report_files, total_changed, False,
        )
    return None


def classify_commit_changes(
    config: VanguardConfig,
    file_stats: list[FileDiffStat],
    commit_message: str = "",
) -> CommitClassification:
    """Classify commit changes as report-only, exempt chore, trivial fix, or substantive.

    @satisfies REQ-VG-012-01
    """
    rc = resolve_report_config(config)
    scan = _scan_diff_files(file_stats, rc)
    report_files, non_report_files, total_changed, substantive_reasons = scan
    has_trigger = bool(substantive_reasons)

    if not non_report_files:
        return CommitClassification(
            required=False,
            category="report_only",
            reason="Commit updates only engineering report artefacts.",
            non_report_files=[],
            report_files=report_files,
            total_changed_lines=0,
            has_substantive_trigger=False,
        )

    trailer_val = parse_exempt_trailer(commit_message, rc["exempt_trailer"])
    if trailer_val is not None:
        words = [w for w in trailer_val.split() if re.search(r"[A-Za-z0-9]", w)]
        if len(words) < rc["min_exempt_rationale_words"]:
            raise ValueError(
                f"{rc['exempt_trailer']} trailer requires at least "
                f"{rc['min_exempt_rationale_words']} rationale words; got '{trailer_val}'"
            )
        return CommitClassification(
            required=False,
            category="exempt_trailer",
            reason=f"Explicit {rc['exempt_trailer']} trailer: {trailer_val}",
            non_report_files=non_report_files,
            report_files=report_files,
            total_changed_lines=total_changed,
            has_substantive_trigger=has_trigger,
        )

    exempt = _check_commit_exemptions(rc, scan, commit_message)
    if exempt is not None:
        return exempt

    detail = "; ".join(substantive_reasons[:3]) if substantive_reasons else (
        f"{len(non_report_files)} non-report file(s), {total_changed} changed line(s)"
    )
    return CommitClassification(
        required=True,
        category="substantive",
        reason=f"Substantive engineering change requires a report ({detail}).",
        non_report_files=non_report_files,
        report_files=report_files,
        total_changed_lines=total_changed,
        has_substantive_trigger=has_trigger,
    )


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


def _emit_report_json(json_out: pathlib.Path | None, payload: dict[str, Any]) -> None:
    """Write a commit report verification JSON payload to disk when requested.

    @satisfies REQ-VG-012-05
    """
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _check_standalone_report_file(
    config: VanguardConfig,
    report_file: pathlib.Path,
    json_out: pathlib.Path | None,
) -> int:
    """Validate one standalone engineering report file and emit diagnostics.

    @satisfies REQ-VG-012-05
    """
    target = report_file if report_file.is_absolute() else (config.source_root / report_file)
    res = validate_report_file(target, config)
    payload = {
        "mode": "report_file",
        "status": "PASS" if res.passed else "FAIL",
        "report": res.__dict__,
    }
    _emit_report_json(json_out, payload)
    if res.passed:
        print(
            f"[PASS] Engineering report '{res.path}' verified "
            f"(summary={res.executive_summary_words} words, visuals={res.visual_count}, math={res.math_block_count})"
        )
        return 0
    print(f"[FAIL] Engineering report '{res.path}' failed validation:")
    for err in res.errors:
        print(f"  - {err}")
    return 1


def _resolve_expected_commit_date(
    source_root: pathlib.Path,
    target_staged: bool,
    target_rev: str | None,
) -> str:
    """Return the expected ISO 8601 date string for staged changes or a target commit.

    @satisfies REQ-VG-012-05
    """
    if target_staged:
        return dt.date.today().isoformat()
    return _run_git(
        source_root,
        ["show", "--no-patch", "--format=%cs", target_rev or "HEAD"],
    ).strip()


def _check_single_commit_report(
    config: VanguardConfig,
    target_staged: bool,
    target_rev: str | None,
    msg_override: str | None,
) -> dict[str, Any]:
    """Classify and validate engineering reports for one staged diff or Git commit.

    @satisfies REQ-VG-012-05
    """
    stats, git_msg = collect_diff_stats(config.source_root, staged=target_staged, rev=target_rev)
    effective_msg = msg_override if msg_override is not None else git_msg
    rev_label = target_rev or "STAGED"
    try:
        cls = classify_commit_changes(config, stats, effective_msg)
    except ValueError as exc:
        return {"rev": rev_label, "status": "FAIL", "error": str(exc)}

    if not cls.required:
        return {"rev": rev_label, "status": "EXEMPT", "classification": cls.__dict__, "reports": []}

    if not cls.report_files:
        return {
            "rev": rev_label,
            "status": "FAIL",
            "classification": cls.__dict__,
            "reports": [],
            "error": (
                "No engineering report file found in this substantive commit. "
                "Generate one with: python3 vanguard.py commit-report . --init --staged --slug <topic>"
            ),
        }

    expected_date = _resolve_expected_commit_date(config.source_root, target_staged, target_rev)
    report_results = [
        validate_report_file(config.source_root / rel_rep, config, expected_date=expected_date)
        for rel_rep in cls.report_files
    ]
    any_pass = any(r.passed for r in report_results)
    return {
        "rev": rev_label,
        "status": "PASS" if any_pass else "FAIL",
        "classification": cls.__dict__,
        "reports": [r.__dict__ for r in report_results],
    }


def _print_commit_report_outcomes(outcomes: list[dict[str, Any]]) -> None:
    """Print human-readable PASS, EXEMPT, or FAIL diagnostics for commit report outcomes.

    @satisfies REQ-VG-012-05
    """
    for out in outcomes:
        rev_val = out["rev"]
        tag = rev_val[:10] if len(rev_val) > 10 and rev_val != "STAGED" else rev_val
        status = out["status"]
        if status == "EXEMPT":
            cls_info = out.get("classification", {})
            print(f"[EXEMPT] {tag} ({cls_info.get('category', 'exempt')}): {cls_info.get('reason', '')}")
            continue
        if status == "PASS":
            print(f"[PASS] {tag}: substantive commit verified with valid engineering report.")
            continue
        print(f"[FAIL] {tag}: {out.get('error', 'Engineering report validation failed.')}")
        for rep in out.get("reports", []):
            if rep.get("passed"):
                continue
            print(f"  Report '{rep.get('path')}':")
            for err in rep.get("errors", []):
                print(f"    - {err}")


# clean-allow: CC-002
def run_commit_report_check(
    config: VanguardConfig,
    *,
    staged: bool = False,
    rev: str | None = None,
    rev_range: str | None = None,
    commit_msg_file: pathlib.Path | None = None,
    commit_msg: str | None = None,
    report_file: pathlib.Path | None = None,
    json_out: pathlib.Path | None = None,
) -> int:
    """Execute fail-closed commit engineering report verification and emit optional JSON output.

    @satisfies REQ-VG-012-05
    """
    if report_file is not None:
        return _check_standalone_report_file(config, report_file, json_out)

    msg_text = commit_msg
    if msg_text is None and commit_msg_file is not None and commit_msg_file.is_file():
        msg_text = commit_msg_file.read_text(encoding="utf-8")

    outcomes: list[dict[str, Any]] = []
    if rev_range:
        revs = [
            r.strip()
            for r in _run_git(config.source_root, ["rev-list", "--reverse", rev_range]).splitlines()
            if r.strip()
        ]
        if not revs:
            outcomes.append({
                "rev": rev_range,
                "status": "EXEMPT",
                "classification": {"category": "empty_range", "reason": "No commits in range."},
            })
        for item_rev in revs:
            outcomes.append(_check_single_commit_report(config, False, item_rev, None))
    else:
        outcomes.append(_check_single_commit_report(config, staged, rev, msg_text))

    overall_pass = all(o["status"] in ("PASS", "EXEMPT") for o in outcomes)
    _emit_report_json(json_out, {"status": "PASS" if overall_pass else "FAIL", "results": outcomes})
    _print_commit_report_outcomes(outcomes)
    return 0 if overall_pass else 1


def _slugify(text: str) -> str:
    """Convert arbitrary title text into a lowercase kebab-case filename slug.

    @satisfies REQ-VG-012-03
    """
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:64] or "engineering-update"


def _group_stats_by_subsystem(file_stats: list[FileDiffStat]) -> list[tuple[str, int, int, int]]:
    """Aggregate changed file counts and line deltas by top-level subsystem directory.

    @satisfies REQ-VG-012-03
    """
    buckets: dict[str, list[int]] = {}
    for stat in file_stats:
        parts = stat.path.replace("\\", "/").split("/")
        subsystem = parts[0] if len(parts) > 1 else "(root)"
        entry = buckets.setdefault(subsystem, [0, 0, 0])
        entry[0] += 1
        entry[1] += stat.added
        entry[2] += stat.deleted
    rows = [(name, vals[0], vals[1], vals[2]) for name, vals in buckets.items()]
    rows.sort(key=lambda item: (item[2] + item[3], item[0]), reverse=True)
    return rows


def _load_verification_telemetry(build_dir: pathlib.Path | None) -> dict[str, Any]:
    """Load optional Vanguard JSON verification reports from a build directory.

    @satisfies REQ-VG-012-03
    """
    telemetry: dict[str, Any] = {}
    if build_dir is None or not build_dir.is_dir():
        return telemetry
    candidates = {
        "sysml_verify": build_dir / "verification" / "sysml_verify_report.json",
        "test_matrix": build_dir / "verification" / "test_matrix_report.json",
        "coverage": build_dir / "coverage" / "coverage_summary.json",
    }
    for key, path in candidates.items():
        if path.is_file():
            try:
                telemetry[key] = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
    return telemetry


def _render_svg_bar_rows(
    rows: list[tuple[str, int, int, int]],
    max_val: int,
    layout: tuple[int, int, int, int],
) -> list[str]:
    """Render SVG bar and label elements for each subsystem row in the diff profile.

    @satisfies REQ-VG-012-03
    """
    top_pad, row_h, left_pad, plot_w = layout
    elements: list[str] = []
    for idx, (name, file_count, added, deleted) in enumerate(rows):
        y_base = top_pad + idx * row_h
        add_w = int(round((added / max_val) * plot_w))
        del_w = int(round((deleted / max_val) * plot_w))
        label = f"{name} ({file_count}f)"
        elements.extend([
            f'  <text x="{left_pad - 10}" y="{y_base + 22}" text-anchor="end" font-family="monospace" font-size="11" fill="#0f172a">{html.escape(label)}</text>',
            f'  <rect x="{left_pad}" y="{y_base + 6}" width="{max(add_w, 1 if added else 0)}" height="12" fill="#15803d" rx="2"/>',
            f'  <text x="{left_pad + add_w + 6}" y="{y_base + 16}" font-family="monospace" font-size="10" fill="#166534">+{added}</text>',
            f'  <rect x="{left_pad}" y="{y_base + 21}" width="{max(del_w, 1 if deleted else 0)}" height="12" fill="#b91c1c" rx="2"/>',
            f'  <text x="{left_pad + del_w + 6}" y="{y_base + 31}" font-family="monospace" font-size="10" fill="#991b1b">-{deleted}</text>',
        ])
    return elements


def render_diff_profile_svg(title: str, subsystem_rows: list[tuple[str, int, int, int]]) -> str:
    """Render a standalone vector SVG horizontal bar chart of line additions and deletions.

    @satisfies REQ-VG-012-03
    """
    rows = subsystem_rows[:10] if subsystem_rows else [("(empty)", 0, 0, 0)]
    row_h, top_pad, bottom_pad, left_pad, right_pad, width = 38, 78, 64, 165, 95, 820
    plot_w = width - left_pad - right_pad
    height = top_pad + len(rows) * row_h + bottom_pad

    totals = [added + deleted for _, _, added, deleted in rows]
    total_added = sum(added for _, _, added, _ in rows)
    total_deleted = sum(deleted for _, _, _, deleted in rows)
    max_val = max(max(max(added, deleted) for _, _, added, deleted in rows), 10)
    mean_churn = statistics.fmean(totals) if totals else 0.0
    stdev_churn = statistics.pstdev(totals) if len(totals) > 1 else 0.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{html.escape(title)}">',  # sec-allow svg-ns
        f'  <title>{html.escape(title)}</title>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#f8fafc" stroke="#cbd5e1" stroke-width="1"/>',
        f'  <text x="{width // 2}" y="28" text-anchor="middle" font-family="sans-serif" font-size="16" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'  <text x="{width // 2}" y="48" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#475569">Total +{total_added} / -{total_deleted} LOC | mean = {mean_churn:.1f} LOC | sigma = {stdev_churn:.1f} LOC</text>',
        f'  <rect x="{left_pad}" y="58" width="12" height="10" fill="#15803d"/>',
        f'  <text x="{left_pad + 18}" y="67" font-family="sans-serif" font-size="11" fill="#1e293b">Added lines</text>',
        f'  <rect x="{left_pad + 108}" y="58" width="12" height="10" fill="#b91c1c"/>',
        f'  <text x="{left_pad + 126}" y="67" font-family="sans-serif" font-size="11" fill="#1e293b">Deleted lines</text>',
    ]

    ticks = 5
    for idx in range(ticks + 1):
        val = int(round(max_val * idx / ticks))
        x = left_pad + int(round(plot_w * idx / ticks))
        parts.append(f'  <line x1="{x}" y1="{top_pad}" x2="{x}" y2="{height - bottom_pad}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(f'  <text x="{x}" y="{height - bottom_pad + 18}" text-anchor="middle" font-family="monospace" font-size="10" fill="#475569">{val}</text>')

    parts.append(f'  <line x1="{left_pad}" y1="{top_pad}" x2="{left_pad}" y2="{height - bottom_pad}" stroke="#334155" stroke-width="1.2"/>')
    parts.append(f'  <text x="{left_pad + plot_w // 2}" y="{height - 18}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="#334155">Lines Changed (LOC)</text>')
    parts.extend(_render_svg_bar_rows(rows, max_val, (top_pad, row_h, left_pad, plot_w)))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_mermaid_charts(
    subsystem_rows: list[tuple[str, int, int, int]],
    file_stats: list[FileDiffStat],
) -> tuple[str, str, str]:
    """Generate Mermaid architecture, sequence, and quantitative churn chart blocks.

    @satisfies REQ-VG-012-03
    """
    nodes = subsystem_rows[:6] if subsystem_rows else [("(root)", 1, 0, 0)]
    arch_lines = ["```mermaid", "flowchart LR", '    Commit["Repository Diff"]']
    for idx, (name, file_count, added, deleted) in enumerate(nodes):
        safe_name = name.replace('"', "'")
        arch_lines.append(f'    S{idx}["{safe_name} ({file_count} files, +{added}/-{deleted})"]')
        arch_lines.append(f"    Commit --> S{idx}")
    arch_lines.append('    Gate["Verification Gates"]')
    for idx in range(len(nodes)):
        arch_lines.append(f"    S{idx} --> Gate")
    arch_lines.append("```")

    seq_lines = [
        "```mermaid",
        "sequenceDiagram",
        "    autonumber",
        "    participant Dev as Developer or Agent",
        "    participant Git as Git Hook or CI",
        "    participant Gate as Vanguard Verification",
        "    Dev->>Git: Stage changes and commit message",
        "    Git->>Gate: Classify diff and validate report",
        "    Gate-->>Git: PASS, EXEMPT, or FAIL verdict",
        "    Git-->>Dev: Accept or block commit",
        "```",
    ]

    labels = ", ".join(f'"{name.replace(chr(34), chr(39))}"' for name, _, _, _ in nodes)
    churn_vals = [added + deleted for _, _, added, deleted in nodes]
    y_max = max(max(churn_vals, default=10), 10)
    y_ceil = int(math.ceil(y_max / 10.0) * 10)
    bar_vals = ", ".join(str(v) for v in churn_vals)
    xy_lines = [
        "```mermaid",
        "xychart-beta",
        '    title "Total Line Churn by Subsystem (LOC)"',
        f"    x-axis [{labels}]",
        f'    y-axis "Changed Lines" 0 --> {y_ceil}',
        f"    bar [{bar_vals}]",
        "```",
    ]
    _ = file_stats
    return "\n".join(arch_lines), "\n".join(seq_lines), "\n".join(xy_lines)


def _format_telemetry_lines(telemetry: dict[str, Any]) -> list[str]:
    """Format loaded Vanguard verification telemetry into Markdown bullet lines.

    @satisfies REQ-VG-012-03
    """
    lines = ["<!-- FILL: Record exact verification commands, exit codes, and timings in SI units (s, kB). -->"]
    if "test_matrix" in telemetry:
        tm = telemetry["test_matrix"]
        lines.append(
            f"- Test matrix status: `{tm.get('status', 'UNKNOWN')}` "
            f"({len(tm.get('gates', []))} gates executed)."
        )
    if "coverage" in telemetry:
        cov = telemetry["coverage"]
        line_val = "n/a" if cov.get("line_pct") is None else f"{cov['line_pct']}%"
        func_val = "n/a" if cov.get("function_pct") is None else f"{cov['function_pct']}%"
        branch_val = "n/a" if cov.get("branch_pct") is None else f"{cov['branch_pct']}%"
        lines.append(
            f"- Coverage: line `{line_val}`, "
            f"function `{func_val}`, "
            f"branch `{branch_val}`."
        )
    if "sysml_verify" in telemetry:
        sv = telemetry["sysml_verify"]
        lines.append(
            f"- `sysml-verify`: `{sv.get('status', 'UNKNOWN')}` "
            f"({sv.get('requirements_count', 0)} requirements)."
        )
    return lines


def _build_scaffold_markdown(
    metadata: dict[str, Any],
    rows: list[tuple[str, int, int, int]],
    charts: tuple[str, str, str],
    telemetry_lines: list[str],
) -> str:
    """Assemble the full Markdown document for a pre-populated engineering report scaffold.

    @satisfies REQ-VG-012-03
    """
    arch_block, seq_block, xy_block = charts
    table_rows = [
        f"| `{name}` | {cnt} | +{add} | -{dele} | {add + dele} |"
        for name, cnt, add, dele in rows
    ] or ["| `(none)` | 0 | +0 | -0 | 0 |"]
    delta_eq = rf"\Delta L = L_{{\text{{added}}}} - L_{{\text{{deleted}}}} = {metadata['total_added']} - {metadata['total_deleted']} = {metadata['net_loc']}"
    stat_eq = rf"\mu_L = {metadata['mean_loc']:.2f}\ \text{{LOC/file}}, \qquad \sigma_L = {metadata['stdev_loc']:.2f}\ \text{{LOC/file}}"
    return "\n\n".join([
        f"# {metadata['title']}",
        (
            f"- **Date:** `{metadata['today']}`\n"
            f"- **Scope:** `{metadata['file_count']}` non-report file(s), "
            f"`+{metadata['total_added']}` / `-{metadata['total_deleted']}` lines (`Delta = {metadata['net_loc']:+d}` LOC)"
        ),
        "## 1. Executive Summary",
        "<!-- FILL: Replace with a concise technical summary (>= 25 words) covering problem statement, engineering solution, key quantitative impact, and verification outcome. -->",
        "## 2. Architectural and Behavioural Analysis",
        arch_block,
        seq_block,
        "## 3. Mathematical and Scientific Formulation",
        "<!-- FILL: Define formal invariants, governing equations, algorithmic complexity bounds, and statistical estimators. -->",
        f"$$\n{delta_eq}\n$$",
        f"$$\n{stat_eq}\n$$",
        "## 4. Quantitative Findings and Visualisations",
        f"![Subsystem diff profile for {metadata['safe_slug']}](figures/{metadata['svg_name']})",
        xy_block,
        "\n".join(["| Subsystem | Files | Added | Deleted | Total Churn |", "| :--- | ---: | ---: | ---: | ---: |", *table_rows]),
        "## 5. Verification Evidence",
        "\n".join(telemetry_lines),
        "## 6. Risks, Limitations, and Trade-Offs",
        "<!-- FILL: Document remaining soundness assumptions, boundary cases, performance trade-offs, and rollback strategy. -->",
    ]) + "\n"


# clean-allow: CC-002
def scaffold_commit_report(
    config: VanguardConfig,
    *,
    build_dir: pathlib.Path | None = None,
    staged: bool = False,
    rev: str | None = None,
    slug: str | None = None,
    force: bool = False,
) -> tuple[pathlib.Path, pathlib.Path]:
    """Generate a pre-populated Markdown engineering report and companion SVG diff profile chart.

    @satisfies REQ-VG-012-03
    """
    rc = resolve_report_config(config)
    stats, commit_msg = collect_diff_stats(config.source_root, staged=staged, rev=rev)
    non_report = [s for s in stats if not s.path.replace("\\", "/").startswith(rc["report_dir"].rstrip("/") + "/")]
    rows = _group_stats_by_subsystem(non_report)
    telemetry = _load_verification_telemetry(build_dir)

    today = dt.date.today().isoformat()
    raw_slug = slug or (commit_msg.splitlines()[0] if commit_msg.splitlines() else "engineering-update")
    safe_slug = _slugify(raw_slug)

    report_dir = config.source_root / rc["report_dir"]
    fig_dir = report_dir / "figures"
    report_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    md_path = report_dir / f"{today}-{safe_slug}.md"
    svg_name = f"{today}-{safe_slug}-diff-profile.svg"
    svg_path = fig_dir / svg_name
    if md_path.exists() and not force:
        raise RuntimeError(f"Report already exists: {md_path} (pass --force to overwrite)")

    total_added = sum(s.added for s in non_report)
    total_deleted = sum(s.deleted for s in non_report)
    totals = [s.added + s.deleted for s in non_report]
    metadata = {
        "title": f"Engineering Report: {safe_slug.replace('-', ' ').title()}",
        "today": today,
        "safe_slug": safe_slug,
        "svg_name": svg_name,
        "file_count": len(non_report),
        "total_added": total_added,
        "total_deleted": total_deleted,
        "net_loc": total_added - total_deleted,
        "mean_loc": statistics.fmean(totals) if totals else 0.0,
        "stdev_loc": statistics.pstdev(totals) if len(totals) > 1 else 0.0,
    }
    svg_path.write_text(render_diff_profile_svg(f"Diff Profile: {safe_slug}", rows), encoding="utf-8")
    charts = render_mermaid_charts(rows, non_report)
    md_content = _build_scaffold_markdown(metadata, rows, charts, _format_telemetry_lines(telemetry))
    md_path.write_text(md_content, encoding="utf-8")
    return md_path, svg_path


def format_classification_summary(classification: CommitClassification) -> str:
    """Format a compact single-line summary for a commit classification verdict.

    @satisfies REQ-VG-012-03
    """
    state = "REPORT_REQUIRED" if classification.required else "EXEMPT"
    return (
        f"[{state}] category={classification.category} "
        f"files={len(classification.non_report_files)} "
        f"lines={classification.total_changed_lines}: {classification.reason}"
    )
