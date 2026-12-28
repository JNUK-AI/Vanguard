"""`IEEE` 1076.6, `DO-254`, `RMM`, Spartan-3E, and built-in `VSG` checks for `VHDL` files."""

from __future__ import annotations

import pathlib
import re
from typing import Any

from .code_standards_const import StandardsFinding, parse_clean_suppression
from .vhdl_parser import extract_vhdl_processes, extract_vhdl_symbols

_EDGE_CALL_RE = re.compile(r"\b(rising_edge|falling_edge)\s*\(([^)]*)\)", re.IGNORECASE)
_PLAIN_IDENT_RE = re.compile(r"^[A-Za-z_]\w*$")
_PROCESS_HDR_ALL_RE = re.compile(r"\bprocess\s*\(\s*all\s*\)", re.IGNORECASE)
_IF_OPEN_RE = re.compile(r"\bif\b", re.IGNORECASE)
_ELSE_RE = re.compile(r"\belse\b", re.IGNORECASE)
_NONSYNTH_RE = re.compile(r"\b(?:shared\s+variable|is\s+file\s+of|is\s+access|transport|reject|guarded|disconnect)\b", re.IGNORECASE)
_BUFFER_PORT_RE = re.compile(r":\s*buffer\b", re.IGNORECASE)
_TRISTATE_Z_RE = re.compile(r"<=\s*(?:\(others\s*=>\s*'Z'\)|'Z'|\"[01Zz]*Z[01Zz]*\")", re.IGNORECASE)
_MAP_RE = re.compile(r"\b(?:port|generic)\s+map\s*\(", re.IGNORECASE)
_ACTIVE_LOW_RST_RE = re.compile(r"\b(?:rst_n|reset_n|arst_n|nreset|nrst)\s*=\s*'0'", re.IGNORECASE)
_ASYNC_RST_RE = re.compile(r"\bif\b[^;]{0,80}\bthen\b[\s\S]*?\belsif\s+(?:rising_edge|falling_edge)\s*\(", re.IGNORECASE)
_END_LABEL_MISSING_RE = re.compile(r"^\s*end\s*;", re.IGNORECASE)
_UNLABELLED_PROC_RE = re.compile(r"^\s*(?:postponed\s+)?process\b", re.IGNORECASE)


def _is_suppressed(raw_lines: list[str], lineno: int, rule_id: str) -> bool:
    """Return `True` when `rule_id` is suppressed on `lineno` or the preceding line.

    @satisfies REQ-VG-040-04
    """
    cur = raw_lines[lineno - 1] if 0 < lineno <= len(raw_lines) else ""
    prev = raw_lines[lineno - 2] if 1 < lineno <= len(raw_lines) else ""
    return parse_clean_suppression(cur, prev, rule_id)


def _check_comb_process_safety(
    rel: str,
    raw_lines: list[str],
    masked_lines: list[str],
    proc: dict[str, Any],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Enforce `VHDL`-2008 `process (all)` and latch-free `else` coverage in combinational processes.

    @satisfies REQ-VG-040-04
    """
    findings: list[StandardsFinding] = []
    start = int(proc["line"])
    body = "\n".join(masked_lines[start - 1 : int(proc["end_line"])])
    if cfg["vhdl_require_process_all"] and not _PROCESS_HDR_ALL_RE.search(body) and not _is_suppressed(raw_lines, start, "VHDL-011"):
        findings.append(StandardsFinding(rel, start, "VHDL-011", "vhdl_ieee1076_6", f"Combinational process '{proc['name']}' requires VHDL-2008 'process (all)'."))
    if cfg["vhdl_forbid_comb_latches"] and _IF_OPEN_RE.search(body) and not _ELSE_RE.search(body):
        if not _is_suppressed(raw_lines, start, "VHDL-012"):
            findings.append(StandardsFinding(rel, start, "VHDL-012", "vhdl_do254", f"Combinational process '{proc['name']}' has 'if' without 'else' (latch risk)."))
    return findings


def _check_sync_clock_and_reset(
    rel: str,
    raw_lines: list[str],
    masked_lines: list[str],
    proc: dict[str, Any],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Enforce single-clock edge, Spartan-3E sync active-high reset, and ungated clock checks.

    @satisfies REQ-VG-040-04
    """
    findings: list[StandardsFinding] = []
    start = int(proc["line"])
    body = "\n".join(masked_lines[start - 1 : int(proc["end_line"])])
    edges = _EDGE_CALL_RE.findall(body)
    edge_kinds = {kind.lower() for kind, _ in edges}
    clocks = {sig.strip().lower() for _, sig in edges}
    if cfg["vhdl_require_single_clock_process"] and (len(edge_kinds) > 1 or len(clocks) > 1):
        if not _is_suppressed(raw_lines, start, "VHDL-014"):
            findings.append(StandardsFinding(rel, start, "VHDL-014", "vhdl_do254", f"Process '{proc['name']}' uses multiple clock edges or clock signals."))
    if cfg["vhdl_forbid_gated_clocks"] and any(not _PLAIN_IDENT_RE.match(sig.strip()) for _, sig in edges):
        if not _is_suppressed(raw_lines, start, "VHDL-019"):
            findings.append(StandardsFinding(rel, start, "VHDL-019", "vhdl_spartan3e", f"Process '{proc['name']}' uses a gated or derived clock expression."))
    if cfg["vhdl_require_sync_active_high_reset"] and (_ASYNC_RST_RE.search(body) or _ACTIVE_LOW_RST_RE.search(body)):
        if not _is_suppressed(raw_lines, start, "VHDL-018"):
            findings.append(StandardsFinding(rel, start, "VHDL-018", "vhdl_spartan3e", f"Process '{proc['name']}' requires synchronous active-high reset for Spartan-3E."))
    return findings


def _check_nonsynth_and_ports(
    rel: str,
    raw_lines: list[str],
    masked_lines: list[str],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Flag non-synthesisable `RTL` constructs, buffer ports, and internal tri-state assignments.

    @satisfies REQ-VG-040-04
    """
    findings: list[StandardsFinding] = []
    for idx, line in enumerate(masked_lines, start=1):
        if cfg["vhdl_forbid_nonsynth_constructs"] and _NONSYNTH_RE.search(line) and not _is_suppressed(raw_lines, idx, "VHDL-013"):
            findings.append(StandardsFinding(rel, idx, "VHDL-013", "vhdl_ieee1076_6", "Non-synthesisable VHDL construct detected in RTL source."))
        if cfg["vhdl_forbid_tristate_and_buffer"] and (_BUFFER_PORT_RE.search(line) or _TRISTATE_Z_RE.search(line)):
            if not _is_suppressed(raw_lines, idx, "VHDL-015"):
                findings.append(StandardsFinding(rel, idx, "VHDL-015", "vhdl_do254", "Avoid 'buffer' ports and high-impedance 'Z' literals in internal RTL."))
    return findings


def _check_map_associations(
    rel: str,
    raw_lines: list[str],
    masked_text: str,
) -> list[StandardsFinding]:
    """Require named `=>` associations in port and generic map clauses (`VHDL-017`).

    @satisfies REQ-VG-040-04
    """
    findings: list[StandardsFinding] = []
    for match in _MAP_RE.finditer(masked_text):
        depth, pos = 1, match.end()
        while pos < len(masked_text) and depth > 0:
            depth += int(masked_text[pos] == "(") - int(masked_text[pos] == ")")
            pos += 1
        items = [part.strip() for part in masked_text[match.end() : pos - 1].split(",") if part.strip()]
        lineno = masked_text.count("\n", 0, match.start()) + 1
        if any("=>" not in item for item in items) and not _is_suppressed(raw_lines, lineno, "VHDL-017"):
            findings.append(StandardsFinding(rel, lineno, "VHDL-017", "vhdl_rmm", "Use named '=>' associations in port and generic maps."))
    return findings


def _check_reuse_rules(
    rel: str,
    raw_lines: list[str],
    masked_text: str,
    raw_text: str,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Enforce `RMM` one-entity-per-file naming and named port/generic map associations.

    @satisfies REQ-VG-040-04
    """
    findings: list[StandardsFinding] = []
    if cfg["vhdl_require_one_entity_per_file"]:
        entities = [sym for sym in extract_vhdl_symbols(raw_text) if sym.kind == "entity"]
        stem = pathlib.PurePosixPath(rel).stem.lower()
        if len(entities) > 1 and not _is_suppressed(raw_lines, entities[1].line, "VHDL-016"):
            findings.append(StandardsFinding(rel, entities[1].line, "VHDL-016", "vhdl_rmm", "Define at most one VHDL entity per source file."))
        elif len(entities) == 1 and entities[0].name.lower() != stem and not _is_suppressed(raw_lines, entities[0].line, "VHDL-016"):
            findings.append(StandardsFinding(rel, entities[0].line, "VHDL-016", "vhdl_rmm", f"Entity '{entities[0].name}' does not match filename stem '{stem}'."))
    if cfg["vhdl_require_named_associations"]:
        findings.extend(_check_map_associations(rel, raw_lines, masked_text))
    return findings


def _check_style_rules(
    rel: str,
    raw_lines: list[str],
    masked_lines: list[str],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Enforce built-in `VSG`-aligned style rules (tabs, trailing spaces, width, labels, end clauses).

    @satisfies REQ-VG-040-04
    """
    if not cfg["vhdl_enforce_style_rules"]:
        return []
    findings: list[StandardsFinding] = []
    max_len = int(cfg["vhdl_max_line_length"])
    for idx, raw_line in enumerate(raw_lines, start=1):
        masked = masked_lines[idx - 1]
        checks = (
            ("\t" in raw_line, "Replace hard tab characters with spaces."),
            (raw_line.endswith((" ", "\r")), "Remove trailing whitespace."),
            (len(raw_line) > max_len, f"Line length {len(raw_line)} exceeds limit {max_len}."),
            (bool(_UNLABELLED_PROC_RE.match(masked)), "Add an explicit label to every process declaration."),
            (bool(_END_LABEL_MISSING_RE.match(masked)), "Use explicit closing keywords on VHDL end statements."),
        )
        msg = next((text for hit, text in checks if hit), "")
        if msg and not _is_suppressed(raw_lines, idx, "VHDL-020"):
            findings.append(StandardsFinding(rel, idx, "VHDL-020", "vhdl_vsg", msg))
    return findings


def analyse_vhdl_extra(
    rel: str,
    raw_text: str,
    masked_text: str,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Run `IEEE` 1076.6, `DO-254`, `RMM`, Spartan-3E, and built-in `VSG` checks on one `VHDL` file.

    @satisfies REQ-VG-040-04
    """
    raw_lines = raw_text.splitlines()
    masked_lines = masked_text.splitlines()
    findings: list[StandardsFinding] = []
    for proc in extract_vhdl_processes(raw_text):
        body = "\n".join(masked_lines[int(proc["line"]) - 1 : int(proc["end_line"])])
        if _EDGE_CALL_RE.search(body):
            findings.extend(_check_sync_clock_and_reset(rel, raw_lines, masked_lines, proc, cfg))
        else:
            findings.extend(_check_comb_process_safety(rel, raw_lines, masked_lines, proc, cfg))
    findings.extend(_check_nonsynth_and_ports(rel, raw_lines, masked_lines, cfg))
    findings.extend(_check_reuse_rules(rel, raw_lines, masked_text, raw_text, cfg))
    findings.extend(_check_style_rules(rel, raw_lines, masked_lines, cfg))
    return findings
