"""Read-only source satisfies scanning, workspace diagnostics, and cached snapshots."""

from __future__ import annotations

import ast
import hashlib
import pathlib
import re
import time
from typing import Any
import xml.etree.ElementTree as ET

from .config import VanguardConfig
from .sysml import discover_component_sysml_dirs
from .traceability_audit import _collect_tcb_files
from .traceability_granularity import _audit_requirement_prose
from .workbench_model import build_model_graph

_EXCLUDED_DIRS = frozenset({"__pycache__", "build", ".cache", ".git", ".venv", "node_modules"})
_PY_INLINE_RE = re.compile(r"#.*?\b@?satisfies\b([^\n]*)", re.IGNORECASE)
_CPP_COMMENT_RE = re.compile(r"(?://|/\*+|\*)\s*[@\\]satisfies\b([^\n*]*)")
_CPP_DECL_RE = re.compile(r"^\s*(?:class|struct|enum(?:\s+class)?|namespace|[A-Za-z_][A-Za-z0-9_:<>&*\s]+?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\(|[:;{=])")
_CPP_EXTS = frozenset({".h", ".hpp", ".cpp", ".cc", ".c"})
_SNAPSHOT_CACHE: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}


def _iter_root_sources(source_root: pathlib.Path, entry: str, exclude_map: dict[str, set[str]], exts: set[str]) -> list[pathlib.Path]:
    """Collect sorted source files under one configured root path while skipping excluded directories.

    @satisfies REQ-VG-015-03
    """
    target = source_root / entry
    if target.is_file():
        return [target] if target.suffix in exts else []
    if not target.is_dir():
        return []
    excluded = exclude_map.get(entry.rstrip("/"), set())
    found: list[pathlib.Path] = []
    for path in sorted(target.rglob("*")):
        if not path.is_file() or path.suffix not in exts:
            continue
        if any(part in _EXCLUDED_DIRS for part in path.relative_to(source_root).parts):
            continue
        rel_sub = path.relative_to(target).as_posix()
        if any(rel_sub == ex or rel_sub.startswith(f"{ex.rstrip('/')}/") for ex in excluded):
            continue
        found.append(path)
    return found


def _collect_source_scope(config: VanguardConfig) -> tuple[list[pathlib.Path], set[str], list[dict[str, Any]]]:
    """Gather unique scoped source files and TCB file paths strictly read-only.

    @satisfies REQ-VG-015-03
    """
    trace_cfg = config.traceability
    roots = list(dict.fromkeys([*trace_cfg.get("impl_roots", []), *trace_cfg.get("python_symbol_roots", [])]))
    exts = set(trace_cfg.get("extensions", [".py"])) | _CPP_EXTS
    raw_excl = trace_cfg.get("exclude_under", {})
    excl_map = {str(k).rstrip("/"): {str(v).strip("/") for v in vals} for k, vals in raw_excl.items() if isinstance(vals, list)}
    found: set[pathlib.Path] = set()
    for root_entry in roots:
        found.update(_iter_root_sources(config.source_root, str(root_entry), excl_map, exts))
    tcb_files, tcb_errors = _collect_tcb_files(config.source_root, trace_cfg)
    diags = [{"severity": "warning", "category": "tcb", "file": "", "line": 0, "message": err, "requirement_id": ""} for err in tcb_errors]
    return sorted(found), tcb_files, diags


def _scan_python_source(
    source_root: pathlib.Path,
    path: pathlib.Path,
    id_re: re.Pattern[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Scan one Python file read-only for AST symbol docstrings and inline satisfies tags.

    @satisfies REQ-VG-015-03
    """
    rel = path.relative_to(source_root).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    bindings: list[dict[str, Any]] = []
    diags: list[dict[str, Any]] = []
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        diags.append({"severity": "error", "category": "python_syntax", "file": rel, "line": exc.lineno or 0, "message": f"Python syntax error: {exc.msg}", "requirement_id": ""})
        tree = None
    if tree is not None:
        _walk_python_nodes(tree.body, "", rel, id_re, bindings)
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = _PY_INLINE_RE.search(line)
        ids = sorted(set(id_re.findall(match.group(1)))) if match else []
        if ids:
            bindings.append({"file": rel, "symbol": f"<inline:{lineno}>", "kind": "inline", "line": lineno, "end_line": lineno, "req_ids": ids, "source": "python_inline"})
    return bindings, diags


def _walk_python_nodes(
    nodes: list[ast.stmt],
    prefix: str,
    rel: str,
    id_re: re.Pattern[str],
    bindings: list[dict[str, Any]],
) -> None:
    """Walk Python AST declarations recursively and append symbol satisfies bindings.

    @satisfies REQ-VG-015-03
    """
    for node in nodes:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        qual = f"{prefix}{node.name}" if prefix else node.name
        kind = "class" if isinstance(node, ast.ClassDef) else "function"
        doc = ast.get_docstring(node) or ""
        ids = sorted(set(id_re.findall(doc))) if "@satisfies" in doc else []
        bindings.append({"file": rel, "symbol": qual, "kind": kind, "line": node.lineno, "end_line": node.end_lineno or node.lineno, "req_ids": ids, "source": "python_ast"})
        if isinstance(node, ast.ClassDef):
            _walk_python_nodes(node.body, f"{qual}.", rel, id_re, bindings)


def _scan_cpp_source(source_root: pathlib.Path, path: pathlib.Path, id_re: re.Pattern[str]) -> list[dict[str, Any]]:
    """Scan one C or C++ file read-only for comment satisfies tags and nearby declarations.

    @satisfies REQ-VG-015-03
    """
    rel = path.relative_to(source_root).as_posix()
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    bindings: list[dict[str, Any]] = []
    for idx, line in enumerate(lines):
        match = _CPP_COMMENT_RE.search(line)
        if not match:
            continue
        ids = sorted(set(id_re.findall(match.group(1))))
        if not ids:
            continue
        sym_name = f"<line:{idx + 1}>"
        for probe in lines[idx + 1 : idx + 12]:
            decl_m = _CPP_DECL_RE.match(probe)
            if decl_m:
                sym_name = decl_m.group(1)
                break
        bindings.append({"file": rel, "symbol": sym_name, "kind": "cpp_comment", "line": idx + 1, "end_line": idx + 1, "req_ids": ids, "source": "cpp_comment"})
    return bindings


def _doxygen_member_binding(
    member: ET.Element,
    source_root: pathlib.Path,
    id_re: re.Pattern[str],
) -> dict[str, Any] | None:
    """Extract one satisfies binding record from a Doxygen memberdef XML element.

    @satisfies REQ-VG-015-03
    """
    loc = member.find("location")
    if loc is None or "file" not in loc.attrib:
        return None
    try:
        rel = pathlib.Path(loc.attrib["file"]).resolve().relative_to(source_root).as_posix()
    except ValueError:
        return None
    text = " ".join(member.itertext())
    ids = sorted(set(id_re.findall(text))) if "satisfies" in text.lower() else []
    if not ids:
        return None
    line = int(loc.attrib.get("line", "0") or 0)
    return {"file": rel, "symbol": member.findtext("name") or "<member>", "kind": "doxygen", "line": line, "end_line": line, "req_ids": ids, "source": "doxygen_xml"}


def _scan_doxygen_xml(config: VanguardConfig, id_re: re.Pattern[str], build_dir: pathlib.Path | None) -> list[dict[str, Any]]:
    """Parse Doxygen XML compounds read-only when present to capture C++ satisfies links.

    @satisfies REQ-VG-015-03
    """
    xml_dir = build_dir / "docs" / "doxygen" / "xml" if build_dir is not None else None
    if xml_dir is None or not xml_dir.is_dir():
        return []
    bindings: list[dict[str, Any]] = []
    for xml_path in sorted(xml_dir.glob("*.xml")):
        if xml_path.name == "index.xml":
            continue
        try:
            root = ET.parse(xml_path).getroot()
        except ET.ParseError:
            continue
        for member in root.findall(".//memberdef"):
            entry = _doxygen_member_binding(member, config.source_root, id_re)
            if entry is not None:
                bindings.append(entry)
    return bindings


def _match_binding_to_component(rel: str, req_rec: dict[str, Any], source_root: pathlib.Path) -> bool:
    """Return True when rel matches or lies beneath one component declared on req_rec.

    @satisfies REQ-VG-015-03
    """
    comps = [c.strip() for c in req_rec.get("component", "").split(",") if c.strip()]
    if not comps:
        return True
    if rel in comps:
        return True
    resolved = (source_root / rel).resolve()
    for comp in comps:
        cpath = source_root / comp
        if cpath.is_dir():
            rcomp = cpath.resolve()
            if rcomp == resolved or rcomp in resolved.parents:
                return True
    return False


def _classify_traceability(
    bindings: list[dict[str, Any]],
    reqs_by_id: dict[str, dict[str, Any]],
    tcb_files: set[str],
    scoped_rels: list[str],
    source_root: pathlib.Path,
) -> dict[str, Any]:
    """Classify bindings into per-requirement maps, TCB files, orphans, dangling IDs, and mismatches.

    @satisfies REQ-VG-015-03
    """
    by_req: dict[str, list[dict[str, Any]]] = {rid: [] for rid in sorted(reqs_by_id)}
    by_file: dict[str, list[dict[str, Any]]] = {}
    orphan_symbols: list[dict[str, Any]] = []
    dangling: list[dict[str, Any]] = []
    mismatches: list[dict[str, Any]] = []
    traced_files = {c.strip() for r in reqs_by_id.values() for c in r.get("component", "").split(",") if c.strip()}
    for item in bindings:
        rel = item["file"]
        by_file.setdefault(rel, []).append(item)
        req_ids = item["req_ids"]
        if not req_ids and rel not in tcb_files and item["source"] == "python_ast":
            orphan_symbols.append(item)
        for rid in req_ids:
            if rid not in reqs_by_id:
                dangling.append({**item, "requirement_id": rid})
                continue
            by_req[rid].append(item)
            traced_files.add(rel)
            if not _match_binding_to_component(rel, reqs_by_id[rid], source_root):
                mismatches.append({**item, "requirement_id": rid})
    orphan_files = sorted(r for r in scoped_rels if r not in tcb_files and r not in traced_files)
    return {
        "bindings": bindings,
        "by_requirement": by_req,
        "by_file": by_file,
        "tcb_files": sorted(tcb_files),
        "orphan_files": orphan_files,
        "orphan_symbols": orphan_symbols,
        "dangling_citations": dangling,
        "component_mismatches": mismatches,
    }


def scan_source_traceability(
    config: VanguardConfig,
    model_graph: dict[str, Any],
    build_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Scan Python, C/C++, and optional Doxygen XML sources read-only for satisfies traceability.

    @satisfies REQ-VG-015-03
    """
    raw_pat = str(config.traceability.get("satisfies_id_regex", r"\bREQ-[A-Z0-9]+-\d+(?:-\d+)?\b"))
    id_re = re.compile(raw_pat)
    files, tcb_files, diagnostics = _collect_source_scope(config)
    bindings: list[dict[str, Any]] = []
    for path in files:
        if path.suffix == ".py":
            py_binds, py_diags = _scan_python_source(config.source_root, path, id_re)
            bindings.extend(py_binds)
            diagnostics.extend(py_diags)
        elif path.suffix in _CPP_EXTS:
            bindings.extend(_scan_cpp_source(config.source_root, path, id_re))
    bindings.extend(_scan_doxygen_xml(config, id_re, build_dir))
    reqs_by_id = {r["id"]: r for r in model_graph["requirements"]}
    scoped_rels = [p.relative_to(config.source_root).as_posix() for p in files]
    result = _classify_traceability(bindings, reqs_by_id, tcb_files, scoped_rels, config.source_root)
    result["diagnostics"] = diagnostics
    return result


def _compute_workspace_fingerprint(config: VanguardConfig, build_dir: pathlib.Path | None) -> str:
    """Compute a fast metadata SHA256 fingerprint across manifest, TCB, models, and scoped sources.

    @satisfies REQ-VG-015-04
    """
    digest = hashlib.sha256()
    paths: list[pathlib.Path] = [config.config_path]
    for tcb_rel in config.traceability.get("tcb_files", []):
        paths.append(config.source_root / str(tcb_rel))
    for root_rel in config.sysml.get("roots", ["models/sysml"]):
        mdir = config.source_root / str(root_rel)
        if mdir.is_dir():
            paths.extend(sorted(mdir.rglob("*.sysml")))
    for comp_dir in discover_component_sysml_dirs(config):
        paths.extend(sorted(comp_dir.rglob("*.sysml")))
    src_files, _, _ = _collect_source_scope(config)
    paths.extend(src_files)
    if build_dir is not None and (build_dir / "docs" / "doxygen" / "xml").is_dir():
        paths.extend(sorted((build_dir / "docs" / "doxygen" / "xml").glob("*.xml")))
    for path in sorted(set(paths)):
        try:
            st = path.stat()
            entry = f"{path}:{st.st_mtime_ns}:{st.st_size}\n"
        except OSError:
            entry = f"{path}:missing\n"
        digest.update(entry.encode("utf-8"))
    return digest.hexdigest()


def _evaluate_granularity_entry(config: VanguardConfig, req: dict[str, Any], symbol_count: int) -> dict[str, Any]:
    """Evaluate granularity prose rules and leaf fan-out metrics for one requirement record.

    @satisfies REQ-VG-015-04
    """
    errors: list[str] = []
    _audit_requirement_prose(req, config.granularity, errors)
    comps = [c.strip() for c in req.get("component", "").split(",") if c.strip()]
    max_comp = int(config.granularity.get("max_components_per_leaf", 1))
    max_sym = int(config.granularity.get("max_symbols_per_leaf", 10))
    if not req["is_parent"] and len(comps) > max_comp:
        errors.append(f"{req['id']}: owns {len(comps)} components (max {max_comp})")
    if not req["is_parent"] and symbol_count > max_sym:
        errors.append(f"{req['id']}: binds {symbol_count} symbols (max {max_sym})")
    doc_text = req.get("doc_text", "").strip()
    word_count = len(re.findall(r"[A-Za-z0-9_'/+-]+", doc_text))
    return {
        "requirement_id": req["id"],
        "is_parent": req["is_parent"],
        "word_count": word_count,
        "component_count": len(comps),
        "symbol_count": symbol_count,
        "ok": not errors,
        "errors": errors,
    }


def _build_workspace_summary(
    model_graph: dict[str, Any],
    source_trace: dict[str, Any],
    granularity: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Aggregate requirement counts, status histograms, traceability gaps, and granularity totals.

    @satisfies REQ-VG-015-04
    """
    reqs = model_graph["requirements"]
    status_counts: dict[str, int] = {}
    for req in reqs:
        st = req.get("status", "untraced")
        status_counts[st] = status_counts.get(st, 0) + 1
    gran_ok = sum(1 for item in granularity.values() if item["ok"])
    return {
        "sysml_files": len(model_graph["files"]),
        "nodes": len(model_graph["nodes"]),
        "edges": len(model_graph["edges"]),
        "requirements_total": len(reqs),
        "parents": sum(1 for r in reqs if r["is_parent"]),
        "leaves": sum(1 for r in reqs if not r["is_parent"]),
        "status_counts": {k: status_counts[k] for k in sorted(status_counts)},
        "source_bindings": len(source_trace["bindings"]),
        "tcb_files": len(source_trace["tcb_files"]),
        "orphan_files": len(source_trace["orphan_files"]),
        "orphan_symbols": len(source_trace["orphan_symbols"]),
        "dangling_citations": len(source_trace["dangling_citations"]),
        "component_mismatches": len(source_trace["component_mismatches"]),
        "granularity_pass": gran_ok,
        "granularity_fail": len(granularity) - gran_ok,
    }


def _merge_diagnostics(
    model_graph: dict[str, Any],
    source_trace: dict[str, Any],
    granularity: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Combine model, source, orphan, dangling, and granularity diagnostics deterministically.

    @satisfies REQ-VG-015-04
    """
    merged: list[dict[str, Any]] = [*model_graph["diagnostics"], *source_trace["diagnostics"]]
    for item in source_trace["dangling_citations"]:
        merged.append({"severity": "error", "category": "dangling", "file": item["file"], "line": item["line"], "message": f"Dangling satisfies ID '{item['requirement_id']}' on {item['symbol']}", "requirement_id": item["requirement_id"]})
    for item in source_trace["component_mismatches"]:
        merged.append({"severity": "warning", "category": "mismatch", "file": item["file"], "line": item["line"], "message": f"Component mismatch for '{item['requirement_id']}' in {item['file']}", "requirement_id": item["requirement_id"]})
    for rel in source_trace["orphan_files"]:
        merged.append({"severity": "warning", "category": "orphan", "file": rel, "line": 0, "message": f"Orphan source file not traced to a requirement: {rel}", "requirement_id": ""})
    for rid, gitem in granularity.items():
        for msg in gitem["errors"]:
            merged.append({"severity": "warning", "category": "granularity", "file": "", "line": 0, "message": msg, "requirement_id": rid})
    merged.sort(key=lambda d: (d["severity"], d["category"], d["file"], d["line"], d["requirement_id"], d["message"]))
    return merged


def build_workspace_snapshot(config: VanguardConfig, build_dir: pathlib.Path | None = None) -> dict[str, Any]:
    """Build a complete JSON-ready workspace snapshot with timing, summary, model, and diagnostics.

    @satisfies REQ-VG-015-04
    """
    t0 = time.monotonic()
    revision = _compute_workspace_fingerprint(config, build_dir)
    model_graph = build_model_graph(config)
    source_trace = scan_source_traceability(config, model_graph, build_dir)
    granularity: dict[str, dict[str, Any]] = {}
    for req in model_graph["requirements"]:
        rid = req["id"]
        sym_count = sum(1 for b in source_trace["by_requirement"].get(rid, []) if b["source"] == "python_ast")
        granularity[rid] = _evaluate_granularity_entry(config, req, sym_count)
    summary = _build_workspace_summary(model_graph, source_trace, granularity)
    diagnostics = _merge_diagnostics(model_graph, source_trace, granularity)
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    return {
        "project": config.project_name,
        "source_root": str(config.source_root),
        "revision": revision,
        "elapsed_ms": elapsed_ms,
        "cached": False,
        "summary": summary,
        "model": model_graph,
        "traceability": source_trace,
        "granularity": granularity,
        "diagnostics": diagnostics,
    }


def get_cached_snapshot(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Return a cached workspace snapshot when the revision fingerprint matches, else rebuild.

    @satisfies REQ-VG-015-04
    """
    key = (str(config.source_root), str(build_dir or ""))
    if not force_refresh and key in _SNAPSHOT_CACHE:
        revision = _compute_workspace_fingerprint(config, build_dir)
        cached_rev, cached_snap = _SNAPSHOT_CACHE[key]
        if revision == cached_rev:
            return {**cached_snap, "cached": True}
    snapshot = build_workspace_snapshot(config, build_dir)
    _SNAPSHOT_CACHE[key] = (snapshot["revision"], snapshot)
    return snapshot


def clear_snapshot_cache() -> None:
    """Clear all cached workspace snapshots from memory.

    @satisfies REQ-VG-015-04
    """
    _SNAPSHOT_CACHE.clear()
