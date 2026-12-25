"""SysML v2 parsing, source-span indexing, and deterministic model-graph extraction."""

from __future__ import annotations

import bisect
import hashlib
import os
import pathlib
import re
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .dag_check import DAG_ATTR_RE, _find_dag_cycles
from .sysml import (
    DEF_DECL_RE,
    PKG_DECL_RE,
    discover_component_sysml_dirs,
    extract_block,
    extract_direct_doc,
    mask_sysml_comments,
)
from .traceability_granularity import (
    NORM_REF_RE,
    REQ_DECL_RE,
    SUB_REQ_USAGE_RE,
    VERIFY_TRACE_RE,
    parse_attrs,
)

_USAGE_DECL_RE = re.compile(
    r"\b(part|port|action|item|attribute|interface|connection)\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*~?([A-Za-z_][A-Za-z0-9_:]*)"
)
_CONNECT_RE = re.compile(r"\bconnect\s+([A-Za-z0-9_.]+)\s+to\s+([A-Za-z0-9_.]+)")
_SATISFY_BY_RE = re.compile(r"\bsatisfy\s+(?:requirement\s+)?([A-Za-z_][A-Za-z0-9_]*)\s+by\s+([A-Za-z0-9_.]+)")
_SPECIALISES_RE = re.compile(
    r"\b(?:part|port|action|item|attribute|requirement|state|interface|connection)\s+def\s+"
    r"(?:<'([^']+)'>\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*(?::>|\bspecializes\b)\s*([A-Za-z_][A-Za-z0-9_:]*)"  # uk-compat
)
_VERIF_DEF_RE = re.compile(r"\bverification\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
_REQ_SHORT_RE = re.compile(r"<'([^']+)'>")
_NORM_FIELD_DEFAULT = ("standard", "volume", "clause", "normType")


def _line_starts(text: str) -> list[int]:
    """Return zero-based character offsets for the start of each line in text.

    @satisfies REQ-VG-015-01
    """
    starts = [0]
    idx = text.find("\n")
    while idx != -1:
        starts.append(idx + 1)
        idx = text.find("\n", idx + 1)
    return starts


def _make_span(rel: str, starts: list[int], start: int, end: int) -> dict[str, Any]:
    """Build a 1-indexed line and column source span record for [start, end).

    @satisfies REQ-VG-015-01
    """
    s_line = bisect.bisect_right(starts, start)
    e_pos = max(start, end - 1) if end > start else start
    e_line = bisect.bisect_right(starts, e_pos)
    return {
        "file": rel,
        "start_offset": start,
        "end_offset": end,
        "start_line": s_line,
        "start_col": start - starts[s_line - 1] + 1,
        "end_line": e_line,
        "end_col": end - starts[e_line - 1] + 1,
    }


def _discover_sysml_files(config: VanguardConfig) -> tuple[list[pathlib.Path], list[dict[str, Any]]]:
    """Collect sorted unique SysML files across configured roots and emit missing-root diagnostics.

    @satisfies REQ-VG-015-01
    """
    source_root = config.source_root
    roots = list(config.sysml.get("roots", ["models/sysml"]))
    if config.sysml.get("include_vanguard_normative", False):
        roots.append(os.path.relpath(VANGUARD_ROOT / "sysml", source_root))
    found: set[pathlib.Path] = set()
    diagnostics: list[dict[str, Any]] = []
    for root_rel in roots:
        mdir = source_root / str(root_rel)
        if not mdir.is_dir():
            diagnostics.append({"severity": "error", "category": "model", "file": str(root_rel), "line": 0, "message": f"SysML model root not found: {root_rel}", "requirement_id": ""})
            continue
        found.update(p for p in mdir.rglob("*.sysml") if p.is_file())
    if not found:
        diagnostics.append({"severity": "warning", "category": "model", "file": "", "line": 0, "message": f"No .sysml files found under {roots}", "requirement_id": ""})
    for comp_dir in discover_component_sysml_dirs(config):
        found.update(p for p in comp_dir.rglob("*.sysml") if p.is_file())
    return sorted(found), diagnostics


def _check_brace_balance(rel: str, text: str, masked: str, starts: list[int]) -> list[dict[str, Any]]:
    """Detect unclosed block comments and unbalanced braces without raising exceptions.

    @satisfies REQ-VG-015-01
    """
    diags: list[dict[str, Any]] = []
    c_pos = text.find("/*")
    while c_pos != -1:
        c_end = text.find("*/", c_pos + 2)
        if c_end == -1:
            line = bisect.bisect_right(starts, c_pos)
            diags.append({"severity": "error", "category": "syntax", "file": rel, "line": line, "message": "Unclosed block comment '/*'", "requirement_id": ""})
            break
        c_pos = text.find("/*", c_end + 2)
    stack: list[int] = []
    for brace_m in re.finditer(r"[{}]", masked):
        idx = brace_m.start()
        if brace_m.group(0) == "{":
            stack.append(idx)
        elif not stack:
            line = bisect.bisect_right(starts, idx)
            diags.append({"severity": "error", "category": "syntax", "file": rel, "line": line, "message": "Unmatched closing brace '}'", "requirement_id": ""})
        else:
            stack.pop()
    for open_idx in stack:
        line = bisect.bisect_right(starts, open_idx)
        diags.append({"severity": "error", "category": "syntax", "file": rel, "line": line, "message": "Unclosed opening brace '{'", "requirement_id": ""})
    return diags


def _decl_node(rel: str, match: re.Match[str], text: str, starts: list[int]) -> dict[str, Any]:
    """Build a declaration node dict from a matched SysML definition regex.

    @satisfies REQ-VG-015-01
    """
    kind = match.group(1)
    name = match.group(2)
    header = match.group(0)
    short_m = _REQ_SHORT_RE.search(header)
    short_name = short_m.group(1) if short_m else ""
    spec_m = _SPECIALISES_RE.search(header)
    specialises = spec_m.group(3) if spec_m else ""
    doc = ""
    if match.group(3) == "{":
        body = extract_block(text, match.end() - 1)
        doc = extract_direct_doc(body) or ""
    return {
        "id": f"{rel}:{kind}:{name}",
        "kind": f"{kind}_def",
        "name": name,
        "short_name": short_name,
        "specialises": specialises,
        "doc": doc,
        "file": rel,
        "span": _make_span(rel, starts, match.start(), match.end()),
    }


def _parse_declarations(rel: str, text: str, masked: str, starts: list[int]) -> list[dict[str, Any]]:
    """Parse SysML packages, definitions, and typed usages with source spans.

    @satisfies REQ-VG-015-01
    """
    nodes: list[dict[str, Any]] = []
    for match in PKG_DECL_RE.finditer(masked):
        body = extract_block(text, match.end() - 1)
        nodes.append({"id": f"{rel}:package:{match.group(1)}", "kind": "package", "name": match.group(1), "short_name": "", "specialises": "", "doc": extract_direct_doc(body) or "", "file": rel, "span": _make_span(rel, starts, match.start(), match.end())})
    for match in DEF_DECL_RE.finditer(masked):
        nodes.append(_decl_node(rel, match, text, starts))
    for match in _USAGE_DECL_RE.finditer(masked):
        prefix = masked[max(0, match.start() - 12) : match.start()]
        if "def " in prefix:
            continue
        ukind, uname, utype = match.group(1), match.group(2), match.group(3)
        nodes.append({"id": f"{rel}:usage:{ukind}:{uname}:{match.start()}", "kind": f"{ukind}_usage", "name": uname, "short_name": "", "specialises": utype, "doc": "", "file": rel, "span": _make_span(rel, starts, match.start(), match.end())})
    nodes.sort(key=lambda item: (item["span"]["start_offset"], item["id"]))
    return nodes


def _parse_relations(rel: str, masked: str, starts: list[int]) -> list[dict[str, Any]]:
    """Parse specialisation, connect, and satisfy-by relations with source spans.

    @satisfies REQ-VG-015-01
    """
    edges: list[dict[str, Any]] = []
    for match in _SPECIALISES_RE.finditer(masked):
        edges.append({"kind": "specialises", "source": match.group(2), "target": match.group(3), "file": rel, "span": _make_span(rel, starts, match.start(), match.end())})
    for match in _CONNECT_RE.finditer(masked):
        edges.append({"kind": "connect", "source": match.group(1), "target": match.group(2), "file": rel, "span": _make_span(rel, starts, match.start(), match.end())})
    for match in _SATISFY_BY_RE.finditer(masked):
        edges.append({"kind": "satisfy", "source": match.group(2), "target": match.group(1), "file": rel, "span": _make_span(rel, starts, match.start(), match.end())})
    edges.sort(key=lambda item: (item["span"]["start_offset"], item["kind"], item["source"], item["target"]))
    return edges


def index_sysml_file(source_root: pathlib.Path, path: pathlib.Path) -> dict[str, Any]:
    """Read one SysML v2 file read-only and extract nodes, relations, hashes, and syntax diagnostics.

    @satisfies REQ-VG-015-01
    """
    rel = path.relative_to(source_root).as_posix()
    stat = path.stat()
    raw_bytes = path.read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    masked = mask_sysml_comments(text)
    starts = _line_starts(text)
    diagnostics = _check_brace_balance(rel, text, masked, starts)
    return {
        "file": rel,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "mtime_ns": stat.st_mtime_ns,
        "size_bytes": stat.st_size,
        "text": text,
        "masked": masked,
        "nodes": _parse_declarations(rel, text, masked, starts),
        "edges": _parse_relations(rel, masked, starts),
        "diagnostics": diagnostics,
    }


def index_sysml_roots(config: VanguardConfig) -> dict[str, Any]:
    """Index all discovered SysML v2 files under configured roots with graceful error capture.

    @satisfies REQ-VG-015-01
    """
    files, diagnostics = _discover_sysml_files(config)
    indexed_files: list[dict[str, Any]] = []
    for path in files:
        try:
            entry = index_sysml_file(config.source_root, path)
        except OSError as exc:
            rel = path.relative_to(config.source_root).as_posix()
            diagnostics.append({"severity": "error", "category": "io", "file": rel, "line": 0, "message": f"Read failed: {exc}", "requirement_id": ""})
            continue
        indexed_files.append(entry)
        diagnostics.extend(entry["diagnostics"])
    return {"files": indexed_files, "diagnostics": diagnostics}


def _extract_file_requirements(file_idx: dict[str, Any], norm_fields: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract requirement definitions, direct doc blocks, and @NormativeRef metadata from one index entry.

    @satisfies REQ-VG-015-02
    """
    rel, text, masked = file_idx["file"], file_idx["text"], file_idx["masked"]
    starts = _line_starts(text)
    reqs: list[dict[str, Any]] = []
    diags: list[dict[str, Any]] = []
    for match in REQ_DECL_RE.finditer(masked):
        req_name = match.group(3)
        req_id = match.group(1) or match.group(2) or req_name
        raw_body = extract_block(text, match.end() - 1)
        masked_body = extract_block(masked, match.end() - 1)
        doc_text = extract_direct_doc(raw_body) or ""
        span = _make_span(rel, starts, match.start(), match.end())
        norm_match = NORM_REF_RE.search(masked_body)
        attrs: dict[str, str] = {}
        if not norm_match:
            diags.append({"severity": "error", "category": "normative_ref", "file": rel, "line": span["start_line"], "message": f"Requirement '{req_id}' is missing @NormativeRef", "requirement_id": req_id})
        else:
            attrs = parse_attrs(extract_block(raw_body, norm_match.end() - 1))
            missing = [f for f in norm_fields if not attrs.get(f)]
            if missing:
                diags.append({"severity": "error", "category": "normative_ref", "file": rel, "line": span["start_line"], "message": f"Requirement '{req_id}' @NormativeRef missing {missing}", "requirement_id": req_id})
        reqs.append({
            "id": req_id, "name": req_name, "file": rel, "parent_ref": match.group(4) or "",
            "sub_req_types": SUB_REQ_USAGE_RE.findall(masked_body), "doc_text": doc_text,
            "normative_ref": attrs, "span": span,
        })
    return reqs, diags


def _extract_file_traces(file_idx: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract @VerificationTrace entries and enclosing verification names from one indexed file.

    @satisfies REQ-VG-015-02
    """
    rel, text, masked = file_idx["file"], file_idx["text"], file_idx["masked"]
    starts = _line_starts(text)
    enclosing: list[tuple[int, int, str]] = []
    for def_m in _VERIF_DEF_RE.finditer(masked):
        body = extract_block(masked, def_m.end() - 1)
        enclosing.append((def_m.start(), def_m.end() + len(body), def_m.group(1)))
    traces: list[dict[str, Any]] = []
    diags: list[dict[str, Any]] = []
    for match in VERIFY_TRACE_RE.finditer(masked):
        span = _make_span(rel, starts, match.start(), match.end())
        attrs = parse_attrs(extract_block(text, match.end() - 1))
        req_id = attrs.get("requirementId", "").strip()
        if not req_id:
            diags.append({"severity": "error", "category": "trace", "file": rel, "line": span["start_line"], "message": "@VerificationTrace is missing requirementId", "requirement_id": ""})
            continue
        verif_name = next((name for s, e, name in enclosing if s <= match.start() <= e), "")
        traces.append({"file": rel, "verification_name": verif_name, "span": span, **attrs})
    return traces, diags


def _extract_file_dag(file_idx: dict[str, Any]) -> tuple[dict[str, list[str]], list[dict[str, Any]]]:
    """Parse ModuleDagSpec dependency attributes and detect cycles for one indexed file.

    @satisfies REQ-VG-015-02
    """
    rel, masked = file_idx["file"], file_idx["masked"]
    dag_map: dict[str, list[str]] = {}
    for match in re.finditer(r"\bpart\s+def\s+ModuleDagSpec\s*\{", masked):
        body = extract_block(masked, match.end() - 1)
        for attr_m in DAG_ATTR_RE.finditer(body):
            deps = sorted({d.strip() for d in attr_m.group(2).split(",") if d.strip()})
            dag_map[attr_m.group(1)] = deps
    diags: list[dict[str, Any]] = []
    if dag_map:
        for msg in _find_dag_cycles({k: set(v) for k, v in dag_map.items()}):
            diags.append({"severity": "error", "category": "dag", "file": rel, "line": 0, "message": msg, "requirement_id": ""})
    return dag_map, diags


def _detect_hierarchy_cycles(parent_to_children: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Detect directed cycles in the requirement parent-child decomposition graph.

    @satisfies REQ-VG-015-02
    """
    colour: dict[str, int] = {}
    diags: list[dict[str, Any]] = []

    def _visit(node: str, stack: list[str]) -> None:
        colour[node] = 1
        for child in parent_to_children.get(node, ()):
            if colour.get(child, 0) == 1:
                cycle = " -> ".join([*stack[stack.index(child) :], child])
                diags.append({"severity": "error", "category": "hierarchy", "file": "", "line": 0, "message": f"Requirement hierarchy cycle: {cycle}", "requirement_id": child})
            elif colour.get(child, 0) == 0:
                _visit(child, [*stack, child])
        colour[node] = 2

    for rid in sorted(parent_to_children):
        if colour.get(rid, 0) == 0:
            _visit(rid, [rid])
    return diags


def _resolve_hierarchy(
    requirements: list[dict[str, Any]],
    traces_by_id: dict[str, dict[str, Any]],
) -> tuple[dict[str, list[str]], dict[str, str], list[dict[str, Any]]]:
    """Resolve deterministic parent-child requirement maps from model references and traces.

    @satisfies REQ-VG-015-02
    """
    name_to_id = {r["name"]: r["id"] for r in requirements}
    id_set = {r["id"] for r in requirements}
    parents: dict[str, set[str]] = {}
    child_to_parent: dict[str, str] = {}
    for req in requirements:
        rid = req["id"]
        if req["parent_ref"] in name_to_id:
            pid = name_to_id[req["parent_ref"]]
            if pid != rid:
                parents.setdefault(pid, set()).add(rid)
                child_to_parent[rid] = pid
        for sub_name in req["sub_req_types"]:
            if sub_name in name_to_id and name_to_id[sub_name] != rid:
                cid = name_to_id[sub_name]
                parents.setdefault(rid, set()).add(cid)
                child_to_parent.setdefault(cid, rid)
        trace_pid = traces_by_id.get(rid, {}).get("parentRequirementId", "").strip()
        if trace_pid in id_set and trace_pid != rid:
            parents.setdefault(trace_pid, set()).add(rid)
            child_to_parent[rid] = trace_pid
    parent_to_children = {k: sorted(v) for k, v in sorted(parents.items())}
    return parent_to_children, child_to_parent, _detect_hierarchy_cycles(parent_to_children)


def _build_requirement_records(
    requirements: list[dict[str, Any]],
    traces_by_id: dict[str, dict[str, Any]],
    hierarchy: tuple[dict[str, list[str]], dict[str, str]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Join requirements with verification traces and return records, hierarchy edges, and diagnostics.

    @satisfies REQ-VG-015-02
    """
    parent_to_children, child_to_parent = hierarchy
    records: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    diags: list[dict[str, Any]] = []
    for req in sorted(requirements, key=lambda r: r["id"]):
        rid = req["id"]
        trace = traces_by_id.get(rid, {})
        if not trace:
            diags.append({"severity": "warning", "category": "trace", "file": req["file"], "line": req["span"]["start_line"], "message": f"Requirement '{rid}' has no @VerificationTrace entry", "requirement_id": rid})
        parent_id = child_to_parent.get(rid, "")
        if parent_id:
            edges.append({"kind": "req_child", "source": parent_id, "target": rid, "file": req["file"], "span": req["span"]})
        children = parent_to_children.get(rid, [])
        records.append({
            "id": rid, "name": req["name"], "file": req["file"], "span": req["span"],
            "doc_text": req["doc_text"], "normative_ref": req["normative_ref"],
            "parent_id": parent_id, "children": children, "is_parent": bool(children),
            "status": trace.get("status", "untraced"), "subsystem": trace.get("subsystem", ""),
            "target_phase": trace.get("targetPhase", ""), "component": trace.get("component", ""),
            "proofs": [trace[k] for k in ("smtProof", "bmcProof", "tlaModel") if trace.get(k)],
            "runtime_test": trace.get("runtimeTest", ""),
            "test_categories": [c.strip() for c in trace.get("testCategories", "").split(",") if c.strip()],
            "test_targets": [t.strip() for t in trace.get("testTargets", "").split(",") if t.strip()],
            "verification_name": trace.get("verification_name", ""),
            "trace_file": trace.get("file", ""), "trace_span": trace.get("span"),
        })
    return records, edges, diags


def _build_dag_edges(dag_map: dict[str, list[str]]) -> list[dict[str, Any]]:
    """Build deterministic sorted module dependency edges from ModuleDagSpec attributes.

    @satisfies REQ-VG-015-02
    """
    edges: list[dict[str, Any]] = []
    for mod in sorted(dag_map):
        for dep in dag_map[mod]:
            edges.append({"kind": "module_dep", "source": mod, "target": dep, "file": "", "span": None})
    return edges


def build_model_graph(config: VanguardConfig, indexed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Assemble a deterministic SysML v2 graph with requirements, traces, DAG edges, and diagnostics.

    @satisfies REQ-VG-015-02
    """
    data = indexed if indexed is not None else index_sysml_roots(config)
    norm_fields = list(config.traceability.get("normative_ref_fields", list(_NORM_FIELD_DEFAULT)))
    requirements: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    dag_map: dict[str, list[str]] = {}
    diagnostics: list[dict[str, Any]] = list(data["diagnostics"])
    files_meta: list[dict[str, Any]] = []
    for fidx in data["files"]:
        files_meta.append({"file": fidx["file"], "sha256": fidx["sha256"], "mtime_ns": fidx["mtime_ns"], "size_bytes": fidx["size_bytes"], "text": fidx["text"], "node_count": len(fidx["nodes"]), "diagnostic_count": len(fidx["diagnostics"])})
        nodes.extend(fidx["nodes"])
        edges.extend(fidx["edges"])
        f_reqs, r_diags = _extract_file_requirements(fidx, norm_fields)
        f_traces, t_diags = _extract_file_traces(fidx)
        f_dag, d_diags = _extract_file_dag(fidx)
        requirements.extend(f_reqs)
        traces.extend(f_traces)
        dag_map.update(f_dag)
        diagnostics.extend((*r_diags, *t_diags, *d_diags))
    traces_by_id = {t["requirementId"]: t for t in traces if t.get("requirementId")}
    parent_to_children, child_to_parent, h_diags = _resolve_hierarchy(requirements, traces_by_id)
    records, h_edges, j_diags = _build_requirement_records(requirements, traces_by_id, (parent_to_children, child_to_parent))
    edges.extend(h_edges)
    edges.extend(_build_dag_edges(dag_map))
    diagnostics.extend((*h_diags, *j_diags))
    return {"files": files_meta, "nodes": nodes, "edges": edges, "requirements": records, "traces": sorted(traces, key=lambda t: t.get("requirementId", "")), "dag": {k: dag_map[k] for k in sorted(dag_map)}, "diagnostics": diagnostics}
