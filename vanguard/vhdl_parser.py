"""`VHDL` declaration parser, process metric extractor, and `@satisfies` traceability auditor."""

from __future__ import annotations

from dataclasses import dataclass
import pathlib
import re
from typing import Any

_SATISFIES_CLAUSE_RE = re.compile(r"@satisfies\s+([^\n]+)", re.IGNORECASE)
_DECL_RE = re.compile(
    r"^\s*(?:(?P<kind_pkg>package\s+body|package)\s+(?P<name_pkg>[A-Za-z_]\w*)\s+is\b"
    r"|entity\s+(?P<name_ent>[A-Za-z_]\w*)\s+is\b"
    r"|architecture\s+(?P<name_arch>[A-Za-z_]\w*)\s+of\s+(?P<arch_ent>[A-Za-z_]\w*)\s+is\b"
    r"|(?:pure\s+|impure\s+)?(?P<kind_sub>function|procedure)\s+(?P<name_sub>[A-Za-z_]\w*)\b)",
    re.IGNORECASE | re.MULTILINE,
)
_PROCESS_START_RE = re.compile(
    r"^\s*(?:(?P<label>[A-Za-z_]\w*)\s*:\s*)?(?:postponed\s+)?process\b",
    re.IGNORECASE | re.MULTILINE,
)
_PROCESS_END_RE = re.compile(r"\bend\s+(?:postponed\s+)?process\b", re.IGNORECASE)
_NEST_OPEN_RE = re.compile(r"^\s*(?:if\b|case\b|(?:[A-Za-z_]\w*\s*:\s*)?(?:for\b|while\b|loop\b))", re.IGNORECASE)
_NEST_CLOSE_RE = re.compile(r"\bend\s+(?:if|case|loop)\b", re.IGNORECASE)
_BRANCH_TOKEN_RE = re.compile(r"\b(?:elsif|when|and|or)\b", re.IGNORECASE)
_PORT_BLOCK_RE = re.compile(r"\bport\s*\(", re.IGNORECASE)
_MASK_RE = re.compile(r'--[^\n]*|"[^"]*"|\'.\'')


@dataclass(frozen=True)
class VhdlSymbol:
    """Extracted `VHDL` declaration with source span, comment doc, and optional port count.

    @satisfies REQ-VG-040-02
    """

    kind: str
    name: str
    line: int
    end_line: int
    doc_comment: str
    port_count: int = 0


def strip_vhdl_comments_and_strings(text: str) -> str:
    """Mask `VHDL` line comments, strings, and character literals while preserving newlines.

    @satisfies REQ-VG-040-02
    """
    return _MASK_RE.sub(lambda m: "".join("\n" if ch == "\n" else " " for ch in m.group(0)), text)


def _extract_preceding_doc(raw_lines: list[str], decl_line: int) -> str:
    """Collect the contiguous `--` comment block above `decl_line`, tolerating `VSG` blank lines.

    @satisfies REQ-VG-040-02
    """
    collected: list[str] = []
    cursor = decl_line - 2
    while cursor >= 0 and not raw_lines[cursor].strip():
        cursor -= 1
    while cursor >= 0:
        stripped = raw_lines[cursor].strip()
        if not stripped.startswith("--"):
            break
        collected.append(stripped[2:].strip())
        cursor -= 1
    collected.reverse()
    return "\n".join(collected)


def _count_entity_ports(masked_text: str, start_offset: int) -> int:
    """Count declared port entries inside an entity `port(...)` clause.

    @satisfies REQ-VG-040-02
    """
    entity_end = re.search(r"\bend\s+(?:entity\b|[A-Za-z_]\w*\s*;)", masked_text[start_offset:], re.IGNORECASE)
    segment = masked_text[start_offset : start_offset + entity_end.start()] if entity_end else masked_text[start_offset:]
    port_match = _PORT_BLOCK_RE.search(segment)
    if port_match is None:
        return 0
    depth, pos = 1, port_match.end()
    while pos < len(segment) and depth > 0:
        if segment[pos] == "(":
            depth += 1
        elif segment[pos] == ")":
            depth -= 1
        pos += 1
    body = segment[port_match.end() : pos - 1]
    total = 0
    for decl in body.split(";"):
        if ":" in decl:
            lhs = decl.split(":", 1)[0]
            total += len([name for name in lhs.split(",") if name.strip()])
    return total


def _find_block_end(masked_text: str, start_offset: int, kind: str, name: str) -> int:
    """Find the 1-indexed closing line for a `VHDL` declaration block.

    @satisfies REQ-VG-040-02
    """
    tail = masked_text[start_offset:]
    if kind == "entity":
        pat = re.compile(rf"\bend\s+(?:entity\s+)?{re.escape(name)}\s*;", re.IGNORECASE)
    elif kind == "architecture":
        arch_name = name.split("(", 1)[0]
        pat = re.compile(rf"\bend\s+(?:architecture\s+)?{re.escape(arch_name)}\s*;", re.IGNORECASE)
    elif kind in {"package", "package body"}:
        pat = re.compile(rf"\bend\s+(?:package\s+body\s+|package\s+)?{re.escape(name)}\s*;", re.IGNORECASE)
    else:
        pat = re.compile(rf"\bend\s+(?:{kind}\s+)?{re.escape(name)}\s*;", re.IGNORECASE)
    match = pat.search(tail)
    offset = start_offset + match.end() if match else start_offset
    return masked_text.count("\n", 0, offset) + 1


def extract_vhdl_symbols(text: str) -> list[VhdlSymbol]:
    """Extract entities, architectures, packages, functions, and procedures from `VHDL` source.

    @satisfies REQ-VG-040-02
    """
    raw_lines = text.splitlines()
    masked = strip_vhdl_comments_and_strings(text)
    symbols: list[VhdlSymbol] = []
    for match in _DECL_RE.finditer(masked):
        raw_match = match.group(0)
        decl_offset = match.start() + (len(raw_match) - len(raw_match.lstrip()))
        line_no = masked.count("\n", 0, decl_offset) + 1
        if match.group("name_ent"):
            kind, name = "entity", match.group("name_ent")
            ports = _count_entity_ports(masked, match.end())
        elif match.group("name_arch"):
            kind, name, ports = "architecture", f"{match.group('name_arch')}({match.group('arch_ent')})", 0
        elif match.group("name_pkg"):
            kind = re.sub(r"\s+", " ", match.group("kind_pkg").lower())
            name, ports = match.group("name_pkg"), 0
        else:
            kind, name, ports = match.group("kind_sub").lower(), match.group("name_sub"), 0
        end_line = _find_block_end(masked, match.end(), kind, name)
        symbols.append(VhdlSymbol(kind, name, line_no, end_line, _extract_preceding_doc(raw_lines, line_no), ports))
    return symbols


def extract_vhdl_processes(text: str) -> list[dict[str, Any]]:
    """Extract `VHDL` process blocks with body length, nesting depth, and cyclomatic complexity.

    @satisfies REQ-VG-040-02
    """
    masked = strip_vhdl_comments_and_strings(text)
    masked_lines = masked.splitlines()
    processes: list[dict[str, Any]] = []
    for match in _PROCESS_START_RE.finditer(masked):
        raw_match = match.group(0)
        proc_offset = match.start() + (len(raw_match) - len(raw_match.lstrip()))
        start_line = masked.count("\n", 0, proc_offset) + 1
        end_match = _PROCESS_END_RE.search(masked[match.end() :])
        if end_match is None:
            continue
        end_line = masked.count("\n", 0, match.end() + end_match.end()) + 1
        body_lines = masked_lines[start_line - 1 : end_line]
        depth, max_depth, complexity = 0, 0, 1
        for line in body_lines:
            if _NEST_OPEN_RE.search(line):
                depth += 1
                max_depth = max(max_depth, depth)
                complexity += 1
            complexity += len(_BRANCH_TOKEN_RE.findall(line))
            if _NEST_CLOSE_RE.search(line):
                depth = max(0, depth - 1)
        label = match.group("label") or f"process_L{start_line}"
        processes.append(
            {
                "name": label,
                "line": start_line,
                "end_line": end_line,
                "length": max(1, end_line - start_line + 1),
                "nesting": max_depth,
                "complexity": complexity,
            }
        )
    return processes


def audit_vhdl_symbols(
    vhdl_files: list[pathlib.Path],
    ctx: Any,
) -> tuple[int, list[str], list[str], list[str], dict[str, int]]:
    """Audit `VHDL` declarations for `@satisfies` citations, orphans, dangling IDs, and mismatches.

    @satisfies REQ-VG-040-02
    """
    for vhdl_file in vhdl_files:
        rel = vhdl_file.relative_to(ctx.source_root).as_posix()
        resolved = vhdl_file.resolve()
        for sym in extract_vhdl_symbols(vhdl_file.read_text(encoding="utf-8")):
            ctx.checked += 1
            cited = [rid for c in _SATISFIES_CLAUSE_RE.findall(sym.doc_comment) for rid in ctx.satisfies_re.findall(c)]
            if not cited:
                ctx.orphans.append(f"{sym.kind} {sym.name} ({rel}:{sym.line})")
            for rid in cited:
                if rid not in ctx.known_req_ids:
                    ctx.dangling.append(f"{sym.name} ({rel}:{sym.line}): {rid}")
                    continue
                ctx.symbol_counts[rid] = ctx.symbol_counts.get(rid, 0) + 1
                file_ok = rel in ctx.req_to_files.get(rid, set())
                dir_ok = any(d == resolved or d in resolved.parents for d in ctx.req_to_dirs.get(rid, set()))
                if ctx.strict_component_match and rid in ctx.req_to_files and not (file_ok or dir_ok):
                    ctx.mismatches.append(f"{sym.name} ({rel}:{sym.line}): cites {rid}, whose component does not cover {rel}")
    return ctx.checked, ctx.orphans, ctx.dangling, ctx.mismatches, ctx.symbol_counts
