"""ASD-STE100, British English, and metric SI unit checker across docs, models, and code."""

from __future__ import annotations

import pathlib
import re
import sys
import tokenize
from typing import Any

from .config import VanguardConfig
from .ste100_prose import (
    ACRONYM_TOKEN,
    CODE_TAGS,
    CONTRACTIONS,
    FORBIDDEN_LATIN,
    FORBIDDEN_MODALS,
    FORBIDDEN_PASSIVE,
    FORBIDDEN_WORDS,
    IMPERATIVE_VERBS,
    ISSUE9_BANNED_PHRASES,
    ISSUE9_BANNED_WORDS,
    PARENTHETICAL_DEF,
    _StyleOptions,
    _check_line_acronyms,
    _check_sentence,
    _frontmatter_end_line,
    _run_doxygen_xml_ste100,
    _scan_build_doxygen_xml,
    _split_sentences,
    load_allowlist,
)
from .ste100_uk_si import (
    NON_METRIC_TO_SI,
    NON_SI_TO_SI,
    SI_COMPAT_MARKER,
    UK_COMPAT_MARKER,
    UK_EXEMPT_TOKENS,
    US_TO_UK_SPELLING,
    _check_british_english_text,
    _check_metric_si_text,
    _iter_uk_targets,
    check_british_english,
    check_metric_si_units,
)

def _is_markdown_break_line(stripped: str) -> bool:
    """Return True when a stripped Markdown line terminates a prose paragraph.

    @satisfies REQ-VG-008-03
    """
    if not stripped:
        return True
    prefixes = ("#", "|", "![", "<!--", "**Date:**", "**Status:**", "**Target:**")
    return stripped.startswith(prefixes)


def _flush_markdown_paragraph(
    rel: str,
    paragraph_lines: list[tuple[int, str, bool]],
    violations: list[str],
) -> int:
    """Validate accumulated Markdown paragraph lines and clear the buffer.

    @satisfies REQ-VG-008-03
    """
    if not paragraph_lines:
        return 0
    start_line = paragraph_lines[0][0]
    is_proc = paragraph_lines[0][2]
    sents = _split_sentences(" ".join(item[1] for item in paragraph_lines))
    if len(sents) > 6:
        violations.append(f"{rel}:{start_line}: paragraph-length ({len(sents)}>6 sentences)")
    for sentence in sents:
        _check_sentence(rel, start_line, sentence, is_proc, violations)
    paragraph_lines.clear()
    return len(sents)


def _update_fence_state(stripped: str, fence_state: str) -> tuple[bool, str]:
    """Return (handled_fence_line, new_fence_marker) for a Markdown code fence boundary.

    @satisfies REQ-VG-008-03
    """
    fence_match = re.match(r"^(`{3,}|~{3,})", stripped)
    if not fence_match:
        return bool(fence_state), fence_state
    marker = fence_match.group(1)
    if not fence_state:
        return True, marker
    if marker[0] == fence_state[0] and len(marker) >= len(fence_state) and not stripped[len(marker) :].strip():
        return True, ""
    return True, fence_state


def _check_markdown_file(
    path: pathlib.Path,
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Validate one Markdown file against ASD-STE100, British English, and metric SI rules.

    @satisfies REQ-VG-008-03
    """
    rel = str(path.relative_to(options.root))
    raw_text = path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
    start_idx = _frontmatter_end_line(lines)
    fence_state = ""
    paragraph_lines: list[tuple[int, str, bool]] = []
    defined: set[str] = set()
    sentences_checked = 0
    for idx, line in enumerate(lines, start=1):
        if idx <= start_idx:
            continue
        stripped = line.strip()
        prev_fence = fence_state
        handled, fence_state = _update_fence_state(stripped, fence_state)
        if handled:
            if not prev_fence and fence_state:
                sentences_checked += _flush_markdown_paragraph(rel, paragraph_lines, violations)
            continue
        if not stripped.startswith(("![", "<!--")):
            _check_line_acronyms((rel, idx), stripped, options, defined, violations)
        if _is_markdown_break_line(stripped):
            sentences_checked += _flush_markdown_paragraph(rel, paragraph_lines, violations)
            continue
        is_bullet, is_numbered = bool(re.match(r"^[-*]\s+", stripped)), bool(re.match(r"^\d+\.\s+", stripped))
        if is_bullet or is_numbered:
            sentences_checked += _flush_markdown_paragraph(rel, paragraph_lines, violations)
            paragraph_lines.append((idx, stripped, is_numbered))
            sentences_checked += _flush_markdown_paragraph(rel, paragraph_lines, violations)
            continue
        paragraph_lines.append((idx, stripped, False))
    sentences_checked += _flush_markdown_paragraph(rel, paragraph_lines, violations)
    if options.enforce_uk:
        violations.extend(check_british_english(rel, raw_text, kind="markdown", exempt_tokens=options.uk_exempt))
    if options.enforce_si:
        violations.extend(check_metric_si_units(rel, raw_text, kind="markdown", exempt_tokens=options.si_exempt))
    return sentences_checked


def _check_cpp_file(
    path: pathlib.Path,
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Validate C++ triple-slash comments against ASD-STE100, British English, and metric SI rules.

    @satisfies REQ-VG-008-03
    """
    rel = str(path.relative_to(options.root))
    lines = path.read_text(encoding="utf-8").splitlines()
    defined: set[str] = set()
    sentences_checked = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped.startswith("///"):
            continue
        text = stripped[3:].strip()
        if re.match(r"^@satisfies\b", text):
            continue
        text = re.sub(r"^@(?:brief|return)\s*", "", text)
        text = re.sub(r"^@(?:param|tparam)\s+\S+\s*", "", text)
        if not text:
            continue
        _check_line_acronyms((rel, idx), text, options, defined, violations)
        for s in _split_sentences(text):
            sentences_checked += 1
            _check_sentence(rel, idx, s, False, violations)
        if options.enforce_uk:
            _check_british_english_text(rel, idx, text, violations, exempt_tokens=options.uk_exempt)
        if options.enforce_si:
            _check_metric_si_text(rel, idx, text, violations, exempt_tokens=options.si_exempt)
    return sentences_checked


def _build_style_options(config: VanguardConfig) -> _StyleOptions:
    """Build shared style scanner options from repository configuration.

    @satisfies REQ-VG-008-03
    """
    ste_cfg = config.ste100
    return _StyleOptions(
        root=config.source_root,
        allowlist=load_allowlist(config),
        project_ids={str(x) for x in ste_cfg.get("project_identifiers", [])},
        enforce_uk=bool(ste_cfg.get("enforce_british_english", True)),
        uk_exempt={str(x).lower() for x in ste_cfg.get("british_english_allowlist", [])},
        enforce_si=bool(ste_cfg.get("enforce_metric_si_units", True)),
        si_exempt={str(x).lower() for x in ste_cfg.get("si_units_allowlist", [])},
    )


def _scan_markdown_and_cpp_targets(
    ste_cfg: dict[str, Any],
    options: _StyleOptions,
    violations: list[str],
) -> tuple[int, int]:
    """Scan configured Markdown files, Markdown directories, and C++ comment targets.

    @satisfies REQ-VG-008-03
    """
    files_checked = 0
    sentences_checked = 0
    for doc_rel in ste_cfg.get("markdown_files", []):
        doc_path = options.root / doc_rel
        if doc_path.exists():
            files_checked += 1
            sentences_checked += _check_markdown_file(doc_path, options, violations)
    for dir_rel in ste_cfg.get("markdown_dirs", []):
        base = options.root / dir_rel
        if base.exists():
            for md in sorted(base.rglob("*.[mM][dD]")):
                files_checked += 1
                sentences_checked += _check_markdown_file(md, options, violations)
    for entry in ste_cfg.get("comment_targets", []):
        base = options.root / entry["dir"]
        if not base.exists():
            continue
        for ext in entry.get("extensions", [".hpp", ".cpp"]):
            glob_pat = f"*{ext}" if ext.startswith(".") else ext
            for cpp in sorted(base.rglob(glob_pat)):
                files_checked += 1
                sentences_checked += _check_cpp_file(cpp, options, violations)
    return files_checked, sentences_checked


def _scan_single_style_file(
    path: pathlib.Path,
    kind: str,
    options: _StyleOptions,
    violations: list[str],
) -> None:
    """Run British English and metric SI checks on one SysML, Python, or plain text file.

    @satisfies REQ-VG-008-03
    """
    rel = path.relative_to(options.root).as_posix()
    content = path.read_text(encoding="utf-8")
    if options.enforce_uk:
        violations.extend(check_british_english(rel, content, kind=kind, exempt_tokens=options.uk_exempt))
    if options.enforce_si:
        violations.extend(check_metric_si_units(rel, content, kind=kind, exempt_tokens=options.si_exempt))


def _scan_style_text_targets(
    ste_cfg: dict[str, Any],
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Scan SysML, Python, and extra text targets for British English and metric SI rules.

    @satisfies REQ-VG-008-03
    """
    files_checked = 0
    target_groups = (
        ("sysml_doc_roots", {".sysml"}, "sysml"),
        ("python_roots", {".py"}, "python"),
        ("extra_text_files", set(), "prose"),
    )
    for cfg_key, suffixes, kind in target_groups:
        for path in _iter_uk_targets(options.root, list(ste_cfg.get(cfg_key, [])), suffixes):
            files_checked += 1
            if kind != "python":
                _scan_single_style_file(path, kind, options, violations)
                continue
            try:
                _scan_single_style_file(path, kind, options, violations)
            except (OSError, tokenize.TokenError) as exc:
                rel = path.relative_to(options.root).as_posix()
                violations.append(f"{rel}:1: style-scan-error: {exc}")
    return files_checked


def run_ste100_check(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    doxygen_xml_dir: pathlib.Path | None = None,
) -> int:
    """Run ASD-STE100 and British English checks across configured repository files.

    @satisfies REQ-VG-008-03
    """
    ste_cfg = config.ste100
    if str(ste_cfg.get("mode", "markdown_comments")) == "doxygen_xml":
        return _run_doxygen_xml_ste100(config, build_dir, doxygen_xml_dir)
    options = _build_style_options(config)
    violations: list[str] = []
    files_checked, sentences_checked = _scan_markdown_and_cpp_targets(ste_cfg, options, violations)
    if options.enforce_uk or options.enforce_si:
        files_checked += _scan_style_text_targets(ste_cfg, options, violations)
    if ste_cfg.get("check_doxygen_xml", False) and build_dir is not None:
        sentences_checked += _scan_build_doxygen_xml(build_dir, options, violations)
    if violations:
        print("ASD-STE100 / British English / SI unit violations found:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1
    print(f"ASD-STE100 check passed ({files_checked} files, {sentences_checked} sentences checked).")
    return 0

