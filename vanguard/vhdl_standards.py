"""Clean Code and synthesisable `RTL` discipline checks for `VHDL` source files."""

from __future__ import annotations

import pathlib
import re
from typing import Any

from .code_standards_const import StandardsFinding, parse_clean_suppression
from .vhdl_external import run_external_vhdl_analysers
from .vhdl_parser import extract_vhdl_processes, extract_vhdl_symbols, strip_vhdl_comments_and_strings
from .vhdl_standards_extra import analyse_vhdl_extra

_LEGACY_ARITH_RE = re.compile(r"\buse\s+ieee\.std_logic_(?:arith|unsigned|signed)\b", re.IGNORECASE)
_WAIT_STMT_RE = re.compile(r"(?<!\w)wait\s+(?:for|until|on)\b|^\s*wait\s*;", re.IGNORECASE)
_AFTER_DELAY_RE = re.compile(r"\bafter\s+\d+(?:\.\d+)?\s*(?:fs|ps|ns|us|ms|sec|min|hr)\b", re.IGNORECASE)
_EVENT_EDGE_RE = re.compile(r"\b[A-Za-z_]\w*\s*'\s*event\b", re.IGNORECASE)
_CASE_OPEN_RE = re.compile(r"\bcase\b[\s\S]*?\bis\b", re.IGNORECASE)
_CASE_CLOSE_RE = re.compile(r"\bend\s+case\s*;", re.IGNORECASE)
_WHEN_OTHERS_RE = re.compile(r"\bwhen\s+others\s*=>", re.IGNORECASE)
_DEAD_VHDL_RE = re.compile(
    r"^\s*--\s*(?:signal\s+\w+\s*:|variable\s+\w+\s*:|if\s+.+\bthen\b|elsif\s+.+\bthen\b|when\s+.+=>|[A-Za-z_]\w*\s*<=.+;|return\s+.+;)",
    re.IGNORECASE,
)


def default_vhdl_standards_config(raw: dict[str, Any]) -> dict[str, Any]:
    """Resolve `VHDL` Clean Code and `RTL` standards defaults from `[code_standards]`.

    @satisfies REQ-VG-040-03
    """
    family = str(raw.get("vhdl_target_family", "")).strip().lower()
    default_sync_rst = family == "spartan3e"
    return {
        "vhdl_roots": list(raw.get("vhdl_roots", [])),
        "vhdl_target_family": family,
        "vhdl_std": str(raw.get("vhdl_std", "08")).strip() or "08",
        "vhdl_max_file_lines": int(raw.get("vhdl_max_file_lines", 800)),
        "vhdl_max_process_lines": int(raw.get("vhdl_max_process_lines", 60)),
        "vhdl_max_ports": int(raw.get("vhdl_max_ports", 24)),
        "vhdl_max_nesting_depth": int(raw.get("vhdl_max_nesting_depth", 4)),
        "vhdl_max_cyclomatic_complexity": int(raw.get("vhdl_max_cyclomatic_complexity", 12)),
        "vhdl_forbid_legacy_arith": bool(raw.get("vhdl_forbid_legacy_arith", True)),
        "vhdl_forbid_rtl_wait": bool(raw.get("vhdl_forbid_rtl_wait", True)),
        "vhdl_forbid_rtl_after": bool(raw.get("vhdl_forbid_rtl_after", True)),
        "vhdl_require_case_others": bool(raw.get("vhdl_require_case_others", True)),
        "vhdl_require_rising_edge": bool(raw.get("vhdl_require_rising_edge", True)),
        "vhdl_require_process_all": bool(raw.get("vhdl_require_process_all", True)),
        "vhdl_forbid_comb_latches": bool(raw.get("vhdl_forbid_comb_latches", True)),
        "vhdl_forbid_nonsynth_constructs": bool(raw.get("vhdl_forbid_nonsynth_constructs", True)),
        "vhdl_require_single_clock_process": bool(raw.get("vhdl_require_single_clock_process", True)),
        "vhdl_forbid_tristate_and_buffer": bool(raw.get("vhdl_forbid_tristate_and_buffer", True)),
        "vhdl_require_one_entity_per_file": bool(raw.get("vhdl_require_one_entity_per_file", True)),
        "vhdl_require_named_associations": bool(raw.get("vhdl_require_named_associations", True)),
        "vhdl_require_sync_active_high_reset": bool(raw.get("vhdl_require_sync_active_high_reset", default_sync_rst)),
        "vhdl_forbid_gated_clocks": bool(raw.get("vhdl_forbid_gated_clocks", True)),
        "vhdl_enforce_style_rules": bool(raw.get("vhdl_enforce_style_rules", True)),
        "vhdl_max_line_length": int(raw.get("vhdl_max_line_length", 120)),
        "vhdl_run_ghdl_lint": bool(raw.get("vhdl_run_ghdl_lint", False)),
        "vhdl_ghdl_bin": str(raw.get("vhdl_ghdl_bin", "ghdl")).strip() or "ghdl",
        "vhdl_run_vsg": bool(raw.get("vhdl_run_vsg", False)),
        "vhdl_vsg_bin": str(raw.get("vhdl_vsg_bin", "vsg")).strip() or "vsg",
        "vhdl_vsg_config": str(raw.get("vhdl_vsg_config", "")).strip(),
        "vhdl_require_external_tools": bool(raw.get("vhdl_require_external_tools", False)),
    }


def _check_vhdl_file_and_ports(
    rel: str,
    raw_lines: list[str],
    raw_text: str,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check file line limit (`CC-009`) and entity port count cap (`VHDL-002`).

    @satisfies REQ-VG-040-03
    """
    findings: list[StandardsFinding] = []
    file_cap = int(cfg["vhdl_max_file_lines"])
    head_one = raw_lines[0] if raw_lines else ""
    head_two = raw_lines[1] if len(raw_lines) > 1 else ""
    if file_cap > 0 and len(raw_lines) > file_cap and not parse_clean_suppression(head_one, head_two, "CC-009"):
        findings.append(StandardsFinding(rel, 1, "CC-009", "clean_code", f"VHDL file length {len(raw_lines)} exceeds limit {file_cap}."))
    port_cap = int(cfg["vhdl_max_ports"])
    for sym in extract_vhdl_symbols(raw_text):
        if sym.kind != "entity" or sym.port_count <= port_cap:
            continue
        cur = raw_lines[sym.line - 1]
        prev = raw_lines[sym.line - 2] if sym.line > 1 else ""
        if not parse_clean_suppression(cur, prev, "VHDL-002"):
            findings.append(
                StandardsFinding(rel, sym.line, "VHDL-002", "clean_code", f"Entity '{sym.name}' port count {sym.port_count} exceeds limit {port_cap}.")
            )
    return findings


def _check_vhdl_process_metrics(
    rel: str,
    raw_lines: list[str],
    raw_text: str,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check `VHDL` process length (`VHDL-001`), nesting depth (`VHDL-003`), and complexity (`VHDL-004`).

    @satisfies REQ-VG-040-03
    """
    findings: list[StandardsFinding] = []
    specs = (
        ("VHDL-001", "length", "vhdl_max_process_lines", "Process length"),
        ("VHDL-003", "nesting", "vhdl_max_nesting_depth", "Nesting depth"),
        ("VHDL-004", "complexity", "vhdl_max_cyclomatic_complexity", "Cyclomatic complexity"),
    )
    for proc in extract_vhdl_processes(raw_text):
        lineno = int(proc["line"])
        cur = raw_lines[lineno - 1]
        prev = raw_lines[lineno - 2] if lineno > 1 else ""
        for rule_id, field, key, label in specs:
            cap, val = int(cfg[key]), int(proc[field])
            if val > cap and not parse_clean_suppression(cur, prev, rule_id):
                findings.append(
                    StandardsFinding(rel, lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{proc['name']}'.")
                )
    return findings


def _check_vhdl_rtl_patterns(
    rel: str,
    raw_lines: list[str],
    masked_lines: list[str],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check forbidden legacy arithmetic, `RTL` wait, after delay, and `'event` clock patterns.

    @satisfies REQ-VG-040-03
    """
    checks = (
        ("VHDL-005", "vhdl_forbid_legacy_arith", _LEGACY_ARITH_RE, "Use ieee.numeric_std instead of legacy non-standard arithmetic packages."),
        ("VHDL-006", "vhdl_forbid_rtl_wait", _WAIT_STMT_RE, "Avoid wait statements in synthesisable RTL files."),
        ("VHDL-007", "vhdl_forbid_rtl_after", _AFTER_DELAY_RE, "Avoid 'after' timing delay clauses in synthesisable RTL files."),
        ("VHDL-010", "vhdl_require_rising_edge", _EVENT_EDGE_RE, "Use rising_edge() or falling_edge() instead of 'event attribute."),
    )
    findings: list[StandardsFinding] = []
    for idx, masked_line in enumerate(masked_lines, start=1):
        cur = raw_lines[idx - 1]
        prev = raw_lines[idx - 2] if idx > 1 else ""
        for rule_id, flag, pattern, message in checks:
            if cfg[flag] and pattern.search(masked_line) and not parse_clean_suppression(cur, prev, rule_id):
                findings.append(StandardsFinding(rel, idx, rule_id, "vhdl_rtl", message))
    return findings


def _check_vhdl_case_others(
    rel: str,
    raw_lines: list[str],
    masked_text: str,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Require a `when others =>` branch in every `VHDL` case statement (`VHDL-008`).

    @satisfies REQ-VG-040-03
    """
    if not cfg["vhdl_require_case_others"]:
        return []
    findings: list[StandardsFinding] = []
    for open_match in _CASE_OPEN_RE.finditer(masked_text):
        close_match = _CASE_CLOSE_RE.search(masked_text[open_match.end() :])
        if close_match is None:
            continue
        body = masked_text[open_match.end() : open_match.end() + close_match.start()]
        lineno = masked_text.count("\n", 0, open_match.start()) + 1
        cur = raw_lines[lineno - 1]
        prev = raw_lines[lineno - 2] if lineno > 1 else ""
        if not _WHEN_OTHERS_RE.search(body) and not parse_clean_suppression(cur, prev, "VHDL-008"):
            findings.append(
                StandardsFinding(rel, lineno, "VHDL-008", "vhdl_rtl", "Case statement is missing required 'when others =>' branch.")
            )
    return findings


def _check_vhdl_dead_code(rel: str, raw_lines: list[str], cfg: dict[str, Any]) -> list[StandardsFinding]:
    """Flag consecutive commented-out `VHDL` code lines (`VHDL-009`).

    @satisfies REQ-VG-040-03
    """
    findings: list[StandardsFinding] = []
    dead_cap = int(cfg.get("max_commented_code_lines", 3))
    run = 0
    for idx, line in enumerate(raw_lines, start=1):
        run = run + 1 if _DEAD_VHDL_RE.match(line) else 0
        prev = raw_lines[idx - 2] if idx > 1 else ""
        if run == dead_cap and not parse_clean_suppression(line, prev, "VHDL-009"):
            findings.append(StandardsFinding(rel, idx, "VHDL-009", "clean_code", "Consecutive commented-out VHDL code lines detected."))
    return findings


def analyse_vhdl_file(
    vhdl_path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Evaluate all configured `VHDL` Clean Code and `RTL` discipline rules on one file.

    @satisfies REQ-VG-040-03
    """
    rel = vhdl_path.relative_to(source_root).as_posix()
    raw_text = vhdl_path.read_text(encoding="utf-8")
    raw_lines = raw_text.splitlines()
    masked_text = strip_vhdl_comments_and_strings(raw_text)
    masked_lines = masked_text.splitlines()
    findings: list[StandardsFinding] = []
    findings.extend(_check_vhdl_file_and_ports(rel, raw_lines, raw_text, cfg))
    findings.extend(_check_vhdl_process_metrics(rel, raw_lines, raw_text, cfg))
    findings.extend(_check_vhdl_rtl_patterns(rel, raw_lines, masked_lines, cfg))
    findings.extend(_check_vhdl_case_others(rel, raw_lines, masked_text, cfg))
    findings.extend(_check_vhdl_dead_code(rel, raw_lines, cfg))
    findings.extend(analyse_vhdl_extra(rel, raw_text, masked_text, cfg))
    return findings


def analyse_vhdl_inventory(
    vhdl_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Run per-file `VHDL` standards checks and configured external `GHDL` and `VSG` analysers.

    @satisfies REQ-VG-040-03
    """
    findings = [f for p in vhdl_files for f in analyse_vhdl_file(p, source_root, cfg)]
    findings.extend(run_external_vhdl_analysers(vhdl_files, source_root, cfg))
    return findings
