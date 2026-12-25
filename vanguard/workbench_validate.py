"""Candidate SysML v2 unified diff previews, impact analysis, and overlay gate validation."""

from __future__ import annotations

import difflib
import pathlib
import tempfile
import time
from typing import Any

from .config import VanguardConfig
from .sysml import check_docs_and_wired_defs, check_strict_hygiene, validate_sysml_models
from .toolchain import verify_toolchain_lock
from .traceability_granularity import _audit_requirement_prose
from .workbench_editor import apply_structured_edits
from .workbench_model import build_model_graph, index_sysml_roots
from .workbench_trace import scan_source_traceability


def _unified_diff_entry(rel: str, before: str, after: str) -> dict[str, Any]:
    """Compute a unified diff string and line delta counters for one candidate file.

    @satisfies REQ-VG-015-07
    """
    lines = list(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
            lineterm="",
        )
    )
    added = sum(1 for ln in lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in lines if ln.startswith("-") and not ln.startswith("---"))
    return {
        "file": rel,
        "changed": before != after,
        "lines_added": added,
        "lines_removed": removed,
        "diff": "\n".join(lines),
    }


def _compute_graph_delta(before_graph: dict[str, Any], after_graph: dict[str, Any]) -> dict[str, Any]:
    """Compute added, modified, and removed requirements, traces, and architecture definitions.

    @satisfies REQ-VG-015-07
    """
    b_reqs = {r["id"]: r for r in before_graph["requirements"]}
    a_reqs = {r["id"]: r for r in after_graph["requirements"]}
    added_r = sorted(set(a_reqs) - set(b_reqs))
    removed_r = sorted(set(b_reqs) - set(a_reqs))
    modified_r = sorted(
        rid for rid in set(a_reqs) & set(b_reqs)
        if (a_reqs[rid]["doc_text"], a_reqs[rid]["normative_ref"], a_reqs[rid]["parent_id"])
        != (b_reqs[rid]["doc_text"], b_reqs[rid]["normative_ref"], b_reqs[rid]["parent_id"])
    )
    b_defs = {n["name"] for n in before_graph["nodes"] if n["kind"].endswith("_def")}
    a_defs = {n["name"] for n in after_graph["nodes"] if n["kind"].endswith("_def")}
    return {
        "requirements_added": added_r,
        "requirements_modified": modified_r,
        "requirements_removed": removed_r,
        "defs_added": sorted(a_defs - b_defs),
        "defs_removed": sorted(b_defs - a_defs),
    }


def _compute_impact_summary(
    delta: dict[str, Any],
    source_trace: dict[str, Any],
    after_graph: dict[str, Any],
) -> dict[str, Any]:
    """List downstream child requirements, source satisfies references, and trace bijection gaps.

    @satisfies REQ-VG-015-07
    """
    touched = set(delta["requirements_modified"]) | set(delta["requirements_removed"])
    affected_children = sorted(
        r["id"] for r in after_graph["requirements"]
        if r.get("parent_id") in touched
    )
    affected_bindings = [
        {"file": b["file"], "symbol": b["symbol"], "line": b["line"], "requirement_id": rid}
        for rid in sorted(touched)
        for b in source_trace["by_requirement"].get(rid, [])
    ]
    req_ids = {r["id"] for r in after_graph["requirements"]}
    trace_ids = {t.get("requirementId", "") for t in after_graph["traces"] if t.get("requirementId")}
    return {
        **delta,
        "affected_children": affected_children,
        "affected_source_bindings": affected_bindings,
        "requirements_missing_trace": sorted(req_ids - trace_ids),
        "orphaned_traces": sorted(trace_ids - req_ids),
    }


def preview_candidate_edits(
    config: VanguardConfig,
    operations: list[dict[str, Any]],
    build_dir: pathlib.Path | None = None,
    run_validation: bool = True,
) -> dict[str, Any]:
    """Preview unified diffs, downstream impact, and optional validation without writing workspace files.

    @satisfies REQ-VG-015-07
    """
    planned = apply_structured_edits(config, operations)
    diffs = [_unified_diff_entry(rel, data["before"], data["after"]) for rel, data in sorted(planned.items())]
    overlay = {rel: data["after"] for rel, data in planned.items()}
    before_graph = build_model_graph(config)
    source_trace = scan_source_traceability(config, before_graph, build_dir)
    with tempfile.TemporaryDirectory(prefix="vg_preview_") as tmp:
        overlay_cfg, _ = _materialise_overlay(config, overlay, pathlib.Path(tmp))
        after_graph = build_model_graph(overlay_cfg)
    delta = _compute_graph_delta(before_graph, after_graph)
    impact = _compute_impact_summary(delta, source_trace, after_graph)
    validation = validate_candidate_edits(config, overlay) if run_validation else None
    return {
        "planned": planned,
        "diffs": diffs,
        "impact": impact,
        "validation": validation,
    }


def _materialise_overlay(
    config: VanguardConfig,
    overlay_files: dict[str, str],
    tmp_root: pathlib.Path,
) -> tuple[VanguardConfig, list[pathlib.Path]]:
    """Copy workspace SysML files with overlay replacements into an isolated temporary root.

    @satisfies REQ-VG-015-08
    """
    indexed = index_sysml_roots(config)
    written: list[pathlib.Path] = []
    seen: set[str] = set()
    for fidx in indexed["files"]:
        rel = fidx["file"]
        seen.add(rel)
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(overlay_files.get(rel, fidx["text"]), encoding="utf-8")
        written.append(dst)
    for rel, content in sorted(overlay_files.items()):
        if rel in seen:
            continue
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(content, encoding="utf-8")
        written.append(dst)
    overlay_cfg = VanguardConfig(tmp_root.resolve(), config.config_path, config.raw)
    return overlay_cfg, sorted(written)


def _check_overlay_syntax_and_hygiene(
    overlay_cfg: VanguardConfig,
    sysml_files: list[pathlib.Path],
    use_syster: bool,
) -> list[dict[str, Any]]:
    """Run brace checks, direct-doc checks, wired-def checks, strict hygiene, and optional syster.

    @satisfies REQ-VG-015-08
    """
    findings: list[dict[str, Any]] = []
    indexed = index_sysml_roots(overlay_cfg)
    findings.extend(indexed["diagnostics"])
    req_doc = bool(overlay_cfg.sysml.get("require_direct_doc", True))
    req_wired = bool(overlay_cfg.sysml.get("require_wired_defs", True))
    for msg in check_docs_and_wired_defs(overlay_cfg.source_root, sysml_files, req_doc, req_wired):
        findings.append({"severity": "error", "category": "hygiene", "file": "", "line": 0, "message": msg, "requirement_id": ""})
    if bool(overlay_cfg.sysml.get("strict_hygiene", False)):
        for msg in check_strict_hygiene(overlay_cfg.source_root, sysml_files):
            findings.append({"severity": "error", "category": "hygiene", "file": "", "line": 0, "message": msg, "requirement_id": ""})
    if use_syster:
        try:
            tools = verify_toolchain_lock(overlay_cfg)
            validate_sysml_models(overlay_cfg, tools)
        except RuntimeError as exc:
            findings.append({"severity": "error", "category": "syntax", "file": "", "line": 0, "message": str(exc), "requirement_id": ""})
    return findings


def _check_overlay_granularity(overlay_cfg: VanguardConfig, after_graph: dict[str, Any]) -> list[dict[str, Any]]:
    """Check requirement prose atomicity, parent child-count floors, and leaf component caps.

    @satisfies REQ-VG-015-08
    """
    if not bool(overlay_cfg.granularity.get("enabled", False)):
        return []
    findings: list[dict[str, Any]] = []
    min_children = int(overlay_cfg.granularity.get("min_children_per_parent", 2))
    max_comp = int(overlay_cfg.granularity.get("max_components_per_leaf", 1))
    for req in after_graph["requirements"]:
        prose_errs: list[str] = []
        _audit_requirement_prose(req, overlay_cfg.granularity, prose_errs)
        for msg in prose_errs:
            findings.append({"severity": "error", "category": "granularity", "file": req["file"], "line": req["span"]["start_line"], "message": msg, "requirement_id": req["id"]})
        if req["is_parent"] and len(req["children"]) < min_children:
            findings.append({"severity": "error", "category": "granularity", "file": req["file"], "line": req["span"]["start_line"], "message": f"Parent '{req['id']}' has {len(req['children'])} child(ren) (min {min_children})", "requirement_id": req["id"]})
        comps = [c.strip() for c in req.get("component", "").split(",") if c.strip()]
        if not req["is_parent"] and len(comps) > max_comp:
            findings.append({"severity": "error", "category": "granularity", "file": req["file"], "line": req["span"]["start_line"], "message": f"Leaf '{req['id']}' owns {len(comps)} components (max {max_comp})", "requirement_id": req["id"]})
    return findings


def _check_overlay_dag_and_bijection(after_graph: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect DAG cycles, hierarchy cycles, missing traces, and dangling verification traces.

    @satisfies REQ-VG-015-08
    """
    findings = [
        d for d in after_graph["diagnostics"]
        if d["category"] in ("dag", "hierarchy", "normative_ref", "trace")
    ]
    req_ids = {r["id"] for r in after_graph["requirements"]}
    for trace in after_graph["traces"]:
        rid = trace.get("requirementId", "")
        if rid and rid not in req_ids:
            findings.append({"severity": "error", "category": "traceability", "file": trace.get("file", ""), "line": 0, "message": f"Orphaned @VerificationTrace references unknown requirement '{rid}'", "requirement_id": rid})
    return findings


def validate_candidate_edits(
    config: VanguardConfig,
    overlay_files: dict[str, str],
    use_syster: bool = False,
) -> dict[str, Any]:
    """Validate candidate SysML edits against syntax, hygiene, granularity, DAG, and trace gates.

    @satisfies REQ-VG-015-08
    """
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="vg_validate_") as tmp:
        overlay_cfg, sysml_files = _materialise_overlay(config, overlay_files, pathlib.Path(tmp))
        after_graph = build_model_graph(overlay_cfg)
        syntax_hygiene = _check_overlay_syntax_and_hygiene(overlay_cfg, sysml_files, use_syster)
        granularity = _check_overlay_granularity(overlay_cfg, after_graph)
        dag_trace = _check_overlay_dag_and_bijection(after_graph)
    all_findings = [*syntax_hygiene, *granularity, *dag_trace]
    errors = [f["message"] for f in all_findings if f["severity"] == "error"]
    warnings = [f["message"] for f in all_findings if f["severity"] != "error"]
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    return {
        "ok": not errors,
        "elapsed_ms": elapsed_ms,
        "errors": errors,
        "warnings": warnings,
        "findings": all_findings,
        "gates": {
            "syntax": not any(f["category"] == "syntax" and f["severity"] == "error" for f in all_findings),
            "hygiene": not any(f["category"] == "hygiene" and f["severity"] == "error" for f in all_findings),
            "granularity": not any(f["category"] == "granularity" and f["severity"] == "error" for f in all_findings),
            "dag": not any(f["category"] in ("dag", "hierarchy") and f["severity"] == "error" for f in all_findings),
            "traceability": not any(f["category"] in ("normative_ref", "trace", "traceability") and f["severity"] == "error" for f in all_findings),
        },
    }
