"""Zero-orphan file, Python AST symbol, and Doxygen XML traceability audits."""

from __future__ import annotations

import ast
import dataclasses
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any

from .config import VanguardConfig
from .sysml import (
    check_docs_and_wired_defs,
    check_strict_hygiene,
    extract_block,
    mask_sysml_comments,
    strip_sysml_comments,
)
from .traceability_granularity import SATISFIES_CLAUSE_RE, _audit_leaf_fanout
from .vhdl_parser import audit_vhdl_symbols

@dataclasses.dataclass
class _SymbolAuditContext:
    """Shared state and accumulators for Python AST symbol traceability audits.

    @satisfies REQ-VG-003-05
    """

    source_root: pathlib.Path
    known_req_ids: set[str]
    satisfies_re: re.Pattern[str]
    req_to_files: dict[str, set[str]]
    req_to_dirs: dict[str, set[pathlib.Path]]
    strict_component_match: bool
    checked: int = 0
    orphans: list[str] = dataclasses.field(default_factory=list)
    dangling: list[str] = dataclasses.field(default_factory=list)
    mismatches: list[str] = dataclasses.field(default_factory=list)
    symbol_counts: dict[str, int] = dataclasses.field(default_factory=dict)


def _iter_scoped_files(
    source_root: pathlib.Path,
    roots: list[str],
    exts: set[str],
    exclude_under: dict[str, Any],
) -> list[pathlib.Path]:
    """Yield files matching exts under configured directory or single-file roots.

    @satisfies REQ-VG-003-02
    """
    seen: set[pathlib.Path] = set()
    files: list[pathlib.Path] = []
    for root_name in roots:
        base = source_root / root_name
        if not base.exists():
            continue
        excluded_parts = set(exclude_under.get(root_name, []))
        if base.is_file():
            if base.suffix in exts and base not in seen:
                seen.add(base)
                files.append(base)
            continue
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix not in exts:
                continue
            rel_path = f.relative_to(source_root)
            if excluded_parts and any(part in excluded_parts for part in rel_path.parts):
                continue
            if f not in seen:
                seen.add(f)
                files.append(f)
    return files


def _file_matches_req(
    source_root: pathlib.Path,
    rel: str,
    req_id: str,
    req_to_files: dict[str, set[str]],
    req_to_dirs: dict[str, set[pathlib.Path]],
) -> bool:
    """Return True if a file path is covered by req_id's component entries.

    @satisfies REQ-VG-003-02
    """
    if rel in req_to_files.get(req_id, set()):
        return True
    dirs = req_to_dirs.get(req_id, set())
    if not dirs:
        return False
    resolved = (source_root / rel).resolve()
    return any(d == resolved or d in resolved.parents for d in dirs)


def _check_python_symbol_citations(
    qualname: str,
    rel: str,
    lineno: int,
    doc: str,
    ctx: _SymbolAuditContext,
) -> None:
    """Record @satisfies citations, orphans, dangling IDs, and component mismatches for one Python symbol.

    @satisfies REQ-VG-003-05
    """
    cited: list[str] = []
    for clause in SATISFIES_CLAUSE_RE.findall(doc):
        cited.extend(ctx.satisfies_re.findall(clause))
    if not cited:
        ctx.orphans.append(f"{qualname} ({rel}:{lineno})")
    for rid in cited:
        if rid not in ctx.known_req_ids:
            ctx.dangling.append(f"{qualname.split(' ', 1)[1]} ({rel}:{lineno}): {rid}")
            continue
        ctx.symbol_counts[rid] = ctx.symbol_counts.get(rid, 0) + 1
        if ctx.strict_component_match and not _file_matches_req(
            ctx.source_root, rel, rid, ctx.req_to_files, ctx.req_to_dirs
        ):
            short_name = qualname.split(" ", 1)[1]
            ctx.mismatches.append(
                f"{short_name} ({rel}:{lineno}): cites {rid}, whose component does not cover {rel}"
            )
    for rid in ctx.satisfies_re.findall(doc):
        if rid not in ctx.known_req_ids and rid not in cited:
            ctx.dangling.append(f"{qualname.split(' ', 1)[1]} ({rel}:{lineno}): {rid}")


def _visit_python_symbol(
    node: ast.AST,
    rel: str,
    prefix: str,
    ctx: _SymbolAuditContext,
) -> None:
    """Visit one Python AST class, function, or method node and audit its @satisfies docstring.

    @satisfies REQ-VG-003-05
    """
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return
    kind = "class" if isinstance(node, ast.ClassDef) else "function"
    qualname = f"{prefix}{node.name}" if prefix else node.name
    ctx.checked += 1
    doc = ast.get_docstring(node) or ""
    _check_python_symbol_citations(f"{kind} {qualname}", rel, node.lineno, doc, ctx)
    if isinstance(node, ast.ClassDef):
        for child in node.body:
            _visit_python_symbol(child, rel, f"{qualname}.", ctx)


def _audit_python_symbols(
    py_files: list[pathlib.Path],
    ctx: _SymbolAuditContext,
) -> tuple[int, list[str], list[str], list[str], dict[str, int]]:
    """Audit Python AST classes, methods, and functions for @satisfies annotations.

    @satisfies REQ-VG-003-05
    """
    for py_file in py_files:
        rel = py_file.relative_to(ctx.source_root).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
        for item in tree.body:
            _visit_python_symbol(item, rel, "", ctx)
    return ctx.checked, ctx.orphans, ctx.dangling, ctx.mismatches, ctx.symbol_counts


def _collect_traced_targets(
    source_root: pathlib.Path,
    trace_rows: list[dict[str, Any]],
) -> tuple[set[str], set[pathlib.Path], dict[str, set[str]], dict[str, set[pathlib.Path]], set[str]]:
    """Build file, directory, and per-requirement component ownership maps from trace rows.

    @satisfies REQ-VG-003-02
    """
    traced_files: set[str] = set()
    traced_dirs: set[pathlib.Path] = set()
    req_to_files: dict[str, set[str]] = {}
    req_to_dirs: dict[str, set[pathlib.Path]] = {}
    known_req_ids: set[str] = set()
    for row in trace_rows:
        rid = row["id"]
        known_req_ids.add(rid)
        req_to_files.setdefault(rid, set())
        req_to_dirs.setdefault(rid, set())
        for clean in filter(None, map(str.strip, row.get("component", "").split(","))):
            target = source_root / clean
            if target.is_dir():
                resolved_dir = target.resolve()
                traced_dirs.add(resolved_dir)
                req_to_dirs[rid].add(resolved_dir)
            else:
                traced_files.add(clean)
                req_to_files[rid].add(clean)
    return traced_files, traced_dirs, req_to_files, req_to_dirs, known_req_ids


def _collect_tcb_files(source_root: pathlib.Path, trace_cfg: dict[str, Any]) -> tuple[set[str], list[str]]:
    """Collect trusted computing base file paths and flag missing paths when strict mode is enabled.

    @satisfies REQ-VG-003-02
    """
    tcb_candidates: list[pathlib.Path] = [source_root / p for p in trace_cfg.get("tcb_files", [])]
    for pattern in trace_cfg.get("tcb_globs", []):
        tcb_candidates.extend(sorted(source_root.glob(pattern)))
    tcb_regex_raw = trace_cfg.get("tcb_path_regex", "")
    tcb_files: set[str] = set()
    if tcb_regex_raw:
        tcb_re = re.compile(tcb_regex_raw)
        for tcb_path in tcb_candidates:
            if tcb_path.is_file():
                for match in tcb_re.finditer(tcb_path.read_text(encoding="utf-8")):
                    tcb_files.add(match.group(1))
    missing_tcb_files: list[str] = []
    if trace_cfg.get("strict_tcb_paths", False):
        missing_tcb_files = [rel for rel in sorted(tcb_files) if not (source_root / rel).exists()]
    return tcb_files, missing_tcb_files


def _find_orphan_impl_files(
    source_root: pathlib.Path,
    scoped_impl_files: list[pathlib.Path],
    traced_files: set[str],
    traced_dirs: set[pathlib.Path],
    tcb_files: set[str],
) -> list[str]:
    """Return implementation file paths that are not covered by any trace entry or TCB list.

    @satisfies REQ-VG-003-02
    """
    orphans: list[str] = []
    for f in scoped_impl_files:
        rel = f.relative_to(source_root).as_posix()
        if rel in traced_files or rel in tcb_files:
            continue
        resolved = f.resolve()
        if any(d == resolved or d in resolved.parents for d in traced_dirs):
            continue
        orphans.append(rel)
    return orphans


def _find_missing_component_models(
    source_root: pathlib.Path,
    trace_cfg: dict[str, Any],
    exts: set[str],
) -> list[str]:
    """Find component directories containing implementation code but no local SysML model files.

    @satisfies REQ-VG-003-02
    """
    missing: list[str] = []
    for comp_glob in trace_cfg.get("component_model_globs", []):
        for comp_dir in sorted(source_root.glob(comp_glob)):
            if not comp_dir.is_dir():
                continue
            has_code = any(
                f.is_file()
                and f.suffix in exts
                and "verification" not in f.relative_to(comp_dir).parts
                and "tests" not in f.relative_to(comp_dir).parts
                for f in comp_dir.rglob("*")
            )
            if not has_code:
                continue
            local_sysml = comp_dir / "models" / "sysml"
            local_alt = comp_dir / "model"
            has_sysml = (local_sysml.is_dir() and any(local_sysml.rglob("*.sysml"))) or (
                local_alt.is_dir() and any(local_alt.rglob("*.sysml"))
            )
            if not has_sysml:
                missing.append(str(comp_dir.relative_to(source_root)))
    return missing


def _audit_inline_req_citations(
    config: VanguardConfig,
    known_req_ids: set[str],
    req_maps: tuple[dict[str, set[str]], dict[str, set[pathlib.Path]]],
    exts: set[str],
) -> tuple[list[str], list[str], list[str], list[tuple[str, str]]]:
    """Audit configured inline requirement citations across source files.

    @satisfies REQ-VG-003-02
    """
    trace_cfg = config.traceability
    inline_req_raw = trace_cfg.get("inline_req_regex", "")
    if not inline_req_raw:
        return [], [], [], []
    source_root = config.source_root
    req_to_files, req_to_dirs = req_maps
    strict_match = bool(trace_cfg.get("strict_symbol_component_match", False))
    inline_re = re.compile(inline_req_raw)
    inline_files = _iter_scoped_files(
        source_root, list(trace_cfg.get("inline_req_roots", [])), exts, trace_cfg.get("exclude_under", {})
    )
    orphans: list[str] = []
    dangling: list[str] = []
    mismatches: list[str] = []
    citations: list[tuple[str, str]] = []
    for f in inline_files:
        rel = f.relative_to(source_root).as_posix()
        cited = set(inline_re.findall(f.read_text(encoding="utf-8")))
        if not cited:
            orphans.append(f"{rel} (missing inline REQ citation)")
            continue
        unknown = sorted(cited - known_req_ids)
        if unknown:
            dangling.append(f"{rel}: {unknown}")
            continue
        for rid in sorted(cited):
            citations.append((rel, rid))
            if strict_match and not _file_matches_req(source_root, rel, rid, req_to_files, req_to_dirs):
                mismatches.append(f"{rel}: inline citation {rid} does not cover this file")
    return orphans, dangling, mismatches, citations


def _report_zero_orphan_failures(failures: dict[str, list[str]]) -> None:
    """Print every zero-orphan-code failure to stderr and raise RuntimeError if any exist.

    @satisfies REQ-VG-003-02
    """
    if not any(failures.values()):
        return
    labels = (
        ("orphans", "Orphan implementation file (no SysML requirement or TCB entry)"),
        ("missing_component_models", "Component missing local models/sysml/*.sysml"),
        ("missing_tcb_files", "Missing TCB file referenced in TCB list"),
        ("symbol_orphans", "Orphan symbol missing @satisfies"),
        ("dangling_ids", "Dangling @satisfies ID"),
        ("component_mismatches", "Component mismatch in @satisfies"),
        ("non_leaf_hits", "Non-leaf binding"),
        ("fanout_hits", "Leaf fan-out exceeded"),
    )
    for key, prefix in labels:
        for item in failures[key]:
            print(f"[FAIL] {prefix}: {item}", file=sys.stderr)
    raise RuntimeError(
        f"Zero-orphan-code audit failed ({len(failures['orphans'])} orphans, "
        f"{len(failures['missing_component_models'])} missing component models, "
        f"{len(failures['missing_tcb_files'])} missing TCB files, "
        f"{len(failures['symbol_orphans'])} symbol orphans, {len(failures['dangling_ids'])} dangling IDs, "
        f"{len(failures['component_mismatches'])} component mismatches, "
        f"{len(failures['non_leaf_hits'])} non-leaf bindings, {len(failures['fanout_hits'])} fan-out violations)"
    )


def _run_symbol_audits(
    config: VanguardConfig,
    doxygen_xml_dir: pathlib.Path | None,
    known_req_ids: set[str],
    req_maps: tuple[dict[str, set[str]], dict[str, set[pathlib.Path]]],
) -> tuple[int, list[str], list[str], list[str], dict[str, int]]:
    """Run configured Doxygen XML and Python AST symbol audits and merge citation counts.

    @satisfies REQ-VG-003-02
    """
    source_root = config.source_root
    trace_cfg = config.traceability
    exclude_under = trace_cfg.get("exclude_under", {})
    req_to_files, req_to_dirs = req_maps
    symbol_checked = 0
    symbol_orphans: list[str] = []
    dangling_ids: list[str] = []
    component_mismatches: list[str] = []
    symbol_counts: dict[str, int] = {}
    ratcheted = set(trace_cfg.get("ratcheted_modules", []))
    strict_match = bool(trace_cfg.get("strict_symbol_component_match", False))
    satisfies_re = re.compile(trace_cfg.get("satisfies_id_regex", r"\bREQ-[A-Z0-9.\-]+\b"))
    module_re_raw = trace_cfg.get("module_path_regex", "")

    dox_opts = _build_doxygen_audit_opts(config, doxygen_xml_dir, req_maps)
    if dox_opts is not None:
        symbol_checked, symbol_orphans, dangling_ids, component_mismatches, dox_counts = _audit_doxygen_symbols(
            doxygen_xml_dir, known_req_ids, satisfies_re, dox_opts  # type: ignore[arg-type]
        )
        symbol_counts.update(dox_counts)

    for key, exts, auditor in (
        ("python_symbol_roots", {".py"}, _audit_python_symbols),
        ("vhdl_symbol_roots", {".vhd", ".vhdl"}, audit_vhdl_symbols),
    ):
        roots = list(trace_cfg.get(key, []))
        if not roots:
            continue
        ctx = _SymbolAuditContext(source_root, known_req_ids, satisfies_re, req_to_files, req_to_dirs, strict_match)
        checked, orphans, dangling, mismatches, counts = auditor(_iter_scoped_files(source_root, roots, exts, exclude_under), ctx)
        symbol_checked += checked
        symbol_orphans.extend(orphans)
        dangling_ids.extend(dangling)
        component_mismatches.extend(mismatches)
        for rid, count in counts.items():
            symbol_counts[rid] = symbol_counts.get(rid, 0) + count

    return symbol_checked, symbol_orphans, dangling_ids, component_mismatches, symbol_counts


def audit_zero_orphan_code(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
    doxygen_xml_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Audit implementation files, Doxygen/Python AST symbols, and leaf fan-out against traceability.

    @satisfies REQ-VG-003-02
    """
    source_root = config.source_root
    trace_cfg = config.traceability
    impl_roots = list(trace_cfg.get("impl_roots", []))
    if not impl_roots:
        return {"files_checked": 0, "orphans": 0}
    exts = set(trace_cfg.get("extensions", [".hpp", ".cpp", ".h", ".c", ".S"]))
    traced_files, traced_dirs, req_to_files, req_to_dirs, known_req_ids = _collect_traced_targets(source_root, trace_rows)
    tcb_files, missing_tcb_files = _collect_tcb_files(source_root, trace_cfg)
    scoped_impl_files = _iter_scoped_files(source_root, impl_roots, exts, trace_cfg.get("exclude_under", {}))
    total_files = len(scoped_impl_files)
    orphans = _find_orphan_impl_files(source_root, scoped_impl_files, traced_files, traced_dirs, tcb_files)
    missing_component_models = _find_missing_component_models(source_root, trace_cfg, exts)
    symbol_checked, symbol_orphans, dangling_ids, component_mismatches, symbol_counts = _run_symbol_audits(
        config, doxygen_xml_dir, known_req_ids, (req_to_files, req_to_dirs)
    )
    in_orphans, in_dangling, in_mismatches, inline_citations = _audit_inline_req_citations(
        config, known_req_ids, (req_to_files, req_to_dirs), exts
    )
    orphans.extend(in_orphans)
    dangling_ids.extend(in_dangling)
    component_mismatches.extend(in_mismatches)
    parent_ids = {row["id"] for row in trace_rows if row.get("is_parent")}
    non_leaf_hits, fanout_hits, gran_summary = (
        _audit_leaf_fanout(config, trace_rows, symbol_counts, inline_citations, parent_ids)
        if bool(config.granularity.get("enabled", False))
        else ([], [], None)
    )
    _report_zero_orphan_failures({
        "orphans": orphans, "missing_component_models": missing_component_models,
        "missing_tcb_files": missing_tcb_files, "symbol_orphans": symbol_orphans,
        "dangling_ids": dangling_ids, "component_mismatches": component_mismatches,
        "non_leaf_hits": non_leaf_hits, "fanout_hits": fanout_hits,
    })
    result: dict[str, Any] = {"files_checked": total_files, "orphans": 0}
    ratcheted = set(trace_cfg.get("ratcheted_modules", []))
    if ratcheted:
        result.update({"ratcheted_modules": sorted(ratcheted), "dangling_ids": 0})
    if bool(trace_cfg.get("strict_symbol_component_match", False)):
        result.update({"dangling_ids": 0, "component_mismatches": 0})
    if gran_summary is not None:
        result["granularity"] = gran_summary
    if symbol_checked:
        result["symbols_checked"] = symbol_checked
        print(f"[PASS] Zero orphan implementation code verified ({total_files} files checked, {symbol_checked} symbols traced)")
    else:
        print(f"[PASS] Zero orphan implementation code verified ({total_files} files checked)")
    return result


def _extract_satisfies_ids(elem: ET.Element, satisfies_re: re.Pattern[str]) -> list[str]:
    """Extract requirement IDs from Doxygen @satisfies sections.

    @satisfies REQ-VG-003-05
    """
    ids: list[str] = []
    for desc in elem.iter("simplesect"):
        title = desc.find("title")
        if title is not None and title.text and "satisfies" in title.text.lower():
            ids.extend(satisfies_re.findall(" ".join(desc.itertext())))
    return ids


def _build_doxygen_audit_opts(
    config: VanguardConfig,
    doxygen_xml_dir: pathlib.Path | None,
    req_maps: tuple[dict[str, set[str]], dict[str, set[pathlib.Path]]],
) -> dict[str, Any] | None:
    """Resolve Doxygen symbol audit options for ratcheted or full C++ granularity mode.

    @satisfies REQ-VG-003-05
    """
    trace_cfg = config.traceability
    ratcheted = set(trace_cfg.get("ratcheted_modules", []))
    module_re_raw = trace_cfg.get("module_path_regex", "")
    ratcheted_active = bool(ratcheted and module_re_raw)
    exts = set(trace_cfg.get("extensions", [".hpp", ".cpp", ".h", ".c", ".S"]))
    cpp_flags = (
        not ratcheted_active,
        bool(exts & {".hpp", ".h", ".hh", ".hxx", ".cpp", ".cc", ".c"}),
        bool(config.granularity.get("enabled", False)),
        bool(config.granularity.get("require_leaf_symbol_binding", True)),
    )
    cpp_active = all(cpp_flags)
    if not (ratcheted_active or cpp_active):
        return None
    xml_ready = doxygen_xml_dir is not None and doxygen_xml_dir.is_dir()
    if not xml_ready:
        if cpp_active and config.doxygen:
            raise RuntimeError("Doxygen XML directory missing for C++ symbol granularity audit; run doxygen gate first")
        return None
    impl_files = _iter_scoped_files(config.source_root, list(trace_cfg.get("impl_roots", [])), exts, trace_cfg.get("exclude_under", {}))
    return {
        "ratcheted": ratcheted if ratcheted_active else set(),
        "module_re": re.compile(module_re_raw) if module_re_raw else None,
        "source_root": config.source_root,
        "req_to_files": req_maps[0],
        "req_to_dirs": req_maps[1],
        "strict_match": bool(trace_cfg.get("strict_symbol_component_match", False)),
        "scoped_files": set() if ratcheted_active else {p.relative_to(config.source_root).as_posix() for p in impl_files},
    }


def _normalise_doxygen_path(file_path: str, source_root: pathlib.Path) -> str:
    """Convert an absolute Doxygen source path under source_root to relative POSIX form.

    @satisfies REQ-VG-003-05
    """
    raw_norm = file_path.replace("\\", "/")
    cand_path = pathlib.Path(raw_norm)
    root_resolved = source_root.resolve()
    if cand_path.is_absolute() and root_resolved in cand_path.resolve().parents:
        return cand_path.resolve().relative_to(root_resolved).as_posix()
    return raw_norm


def _record_doxygen_symbol(
    kind: str,
    label: str,
    file_path: str,
    desc: ET.Element | None,
    state: dict[str, Any],
) -> None:
    """Record @satisfies IDs, dangling citations, mismatches, and orphans for one Doxygen symbol.

    @satisfies REQ-VG-003-05
    """
    raw_norm = file_path.replace("\\", "/")
    rel_file = _normalise_doxygen_path(file_path, state["source_root"])
    ids = _extract_satisfies_ids(desc, state["satisfies_re"]) if desc is not None else []
    known = state["known_req_ids"]
    state["dangling"].extend(f"{label} ({rel_file}): {rid}" for rid in ids if rid not in known)
    valid_ids = [r for r in ids if r in known]
    for rid in valid_ids:
        state["symbol_counts"][rid] = state["symbol_counts"].get(rid, 0) + 1
    if state["strict_match"]:
        state["mismatches"].extend(
            f"{label} ({rel_file}): cites {rid}, whose component does not cover {rel_file}"
            for rid in valid_ids
            if not _file_matches_req(state["source_root"], rel_file, rid, state["req_to_files"], state["req_to_dirs"])
        )
    match = state["module_re"].search(raw_norm) if state["module_re"] is not None else None
    in_scope = (match is not None and match.group(1) in state["ratcheted"]) if state["ratcheted"] else (rel_file in state["scoped_files"])
    if not in_scope:
        return
    state["checked"] += 1
    require_id = bool(state["ratcheted"]) or kind in {"class", "struct", "enum", "function"}
    if not ids and require_id:
        state["orphans"].append(f"{kind} {label} ({rel_file})")


def _audit_doxygen_compound(comp: ET.Element, state: dict[str, Any]) -> None:
    """Audit one Doxygen compounddef and its member declarations.

    @satisfies REQ-VG-003-05
    """
    kind = comp.attrib.get("kind", "")
    comp_name = (comp.findtext("compoundname") or "").strip()
    loc_el = comp.find("location")
    comp_file = loc_el.attrib.get("file", "") if loc_el is not None else ""
    if kind in {"class", "struct"}:
        _record_doxygen_symbol(kind, comp_name, comp_file, comp.find("detaileddescription"), state)
    is_full_gran = not state["ratcheted"]
    if is_full_gran and kind not in {"namespace", "file"}:
        return
    allowed_members = {"enum", "function", "typedef", "variable"} if is_full_gran else {"enum", "function"}
    for member in comp.findall(".//memberdef"):
        mkind = member.attrib.get("kind", "")
        if mkind not in allowed_members:
            continue
        mname = (member.findtext("name") or "").strip()
        mloc = member.find("location")
        mfile = mloc.attrib.get("file", "") if mloc is not None else ""
        _record_doxygen_symbol(
            mkind, f"{comp_name}::{mname}", mfile, member.find("detaileddescription"), state
        )


def _audit_doxygen_symbols(
    doxygen_xml_dir: pathlib.Path,
    known_req_ids: set[str],
    satisfies_re: re.Pattern[str],
    opts: dict[str, Any],
) -> tuple[int, list[str], list[str], list[str], dict[str, int]]:
    """Audit Doxygen XML compounds and members for @satisfies annotations.

    @satisfies REQ-VG-003-05
    """
    state: dict[str, Any] = {
        "ratcheted": opts["ratcheted"],
        "module_re": opts["module_re"],
        "source_root": opts["source_root"],
        "req_to_files": opts["req_to_files"],
        "req_to_dirs": opts["req_to_dirs"],
        "strict_match": opts["strict_match"],
        "scoped_files": opts["scoped_files"],
        "known_req_ids": known_req_ids,
        "satisfies_re": satisfies_re,
        "checked": 0,
        "orphans": [],
        "dangling": [],
        "mismatches": [],
        "symbol_counts": {},
    }
    for xml_file in sorted(doxygen_xml_dir.glob("*.xml")):
        if xml_file.name == "index.xml":
            continue
        root = ET.parse(xml_file).getroot()
        for comp in root.findall("compounddef"):
            _audit_doxygen_compound(comp, state)
    return state["checked"], state["orphans"], state["dangling"], state["mismatches"], state["symbol_counts"]

