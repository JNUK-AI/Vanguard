"""Commit diff classification, SVG chart rendering, and engineering report scaffolding."""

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

from .commit_report_validate import resolve_report_config
from .config import VanguardConfig

_CONVENTIONAL_PREFIX_RE = re.compile(r"^([a-z]+(?:\([^)]+\))?)(?:!)?:\s*(.+)$", re.IGNORECASE)


_TOP_LEVEL_PY_SYM_RE = re.compile(r"^(?:async\s+)?(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)\b")


_TOP_LEVEL_CPP_SYM_RE = re.compile(
    r"^(?:template\s*<[^>]*>\s*)?(?:class|struct|enum(?:\s+class)?|namespace)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)


_DIFF_FILE_RE = re.compile(r"^\+\+\+\s+b/(.+)$")


_DIFF_DEL_FILE_RE = re.compile(r"^---\s+a/(.+)$")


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


def _run_git(source_root: pathlib.Path, git_args: list[str], *, timeout_s: float = 15.0) -> str:
    """Execute one bounded Git command without a shell and return stdout text.

    @satisfies REQ-VG-012-01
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
            f'  <text x="{left_pad - 12}" y="{y_base + 23}" text-anchor="end" font-family="monospace" font-size="11.5" font-weight="700" fill="#ffffff">{html.escape(label)}</text>',
            f'  <rect x="{left_pad}" y="{y_base + 6}" width="{max(add_w, 2 if added else 0)}" height="12" fill="#67e8f9" rx="2"/>',
            f'  <text x="{left_pad + add_w + 8}" y="{y_base + 16}" font-family="monospace" font-size="11" font-weight="700" fill="#67e8f9">+{added}</text>',
            f'  <rect x="{left_pad}" y="{y_base + 22}" width="{max(del_w, 2 if deleted else 0)}" height="12" fill="#fcd34d" rx="2"/>',
            f'  <text x="{left_pad + del_w + 8}" y="{y_base + 32}" font-family="monospace" font-size="11" font-weight="700" fill="#fcd34d">-{deleted}</text>',
        ])
    return elements


def render_diff_profile_svg(title: str, subsystem_rows: list[tuple[str, int, int, int]]) -> str:
    """Render an accessible cyber-nautical SVG bar chart of additions and deletions.

    @satisfies REQ-VG-012-03
    """
    rows = subsystem_rows[:10] if subsystem_rows else [("(empty)", 0, 0, 0)]
    row_h, top_pad, bottom_pad, left_pad, right_pad, width = 40, 96, 66, 178, 98, 900
    plot_w = width - left_pad - right_pad
    height = top_pad + len(rows) * row_h + bottom_pad

    totals = [added + deleted for _, _, added, deleted in rows]
    total_added = sum(added for _, _, added, _ in rows)
    total_deleted = sum(deleted for _, _, _, deleted in rows)
    max_val = max(max(max(added, deleted) for _, _, added, deleted in rows), 10)
    mean_churn = statistics.fmean(totals) if totals else 0.0
    stdev_churn = statistics.pstdev(totals) if len(totals) > 1 else 0.0
    safe_title = html.escape(title)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="dp-title dp-desc">',  # sec-allow svg-ns
        f'  <title id="dp-title">{safe_title}</title>',
        f'  <desc id="dp-desc">Accessible diff profile chart showing +{total_added} added and -{total_deleted} deleted lines.</desc>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" rx="14" fill="#080d14"/>',
        f'  <rect x="8" y="8" width="{width - 16}" height="{height - 16}" rx="10" fill="none" stroke="#4f6d8c" stroke-width="1.5"/>',
        f'  <path d="M 8 34 L 8 18 Q 8 8 18 8 L 40 8" fill="none" stroke="#67e8f9" stroke-width="3" stroke-linecap="round"/>',
        f'  <path d="M {width - 40} 8 L {width - 18} 8 Q {width - 8} 8 {width - 8} 18 L {width - 8} 34" fill="none" stroke="#67e8f9" stroke-width="3" stroke-linecap="round"/>',
        f'  <text x="26" y="34" font-family="sans-serif" font-size="17" font-weight="700" fill="#ffffff">{safe_title}</text>',
        f'  <text x="26" y="54" font-family="monospace" font-size="11" fill="#cbd5e1">Total +{total_added} / -{total_deleted} LOC · mean = {mean_churn:.1f} · sigma = {stdev_churn:.1f}</text>',
        f'  <rect x="{width - 230}" y="25" width="12" height="10" rx="2" fill="#67e8f9"/>',
        f'  <text x="{width - 212}" y="34" font-family="sans-serif" font-size="11" fill="#e2e8f0">Added</text>',
        f'  <rect x="{width - 140}" y="25" width="12" height="10" rx="2" fill="#fcd34d"/>',
        f'  <text x="{width - 122}" y="34" font-family="sans-serif" font-size="11" fill="#e2e8f0">Deleted</text>',
        f'  <rect x="20" y="68" width="{width - 40}" height="{height - 88}" rx="8" fill="#0f1621" stroke="#506c8a" stroke-width="1.2"/>',
    ]

    for idx in range(6):
        val = int(round(max_val * idx / 5))
        x = left_pad + int(round(plot_w * idx / 5))
        parts.append(f'  <line x1="{x}" y1="{top_pad}" x2="{x}" y2="{height - bottom_pad}" stroke="#3b526b" stroke-width="1" stroke-dasharray="4,4"/>')
        parts.append(f'  <text x="{x}" y="{height - bottom_pad + 18}" text-anchor="middle" font-family="monospace" font-size="11" fill="#cbd5e1">{val}</text>')

    parts.append(f'  <line x1="{left_pad}" y1="{top_pad}" x2="{left_pad}" y2="{height - bottom_pad}" stroke="#6685a6" stroke-width="1.4"/>')
    parts.append(f'  <text x="{left_pad + plot_w // 2}" y="{height - 26}" text-anchor="middle" font-family="sans-serif" font-size="11.5" fill="#e2e8f0">Lines Changed (LOC)</text>')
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

