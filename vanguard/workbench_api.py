"""Read-only and mutating JSON API routing for the offline Vanguard SysML v2 workbench."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import pathlib
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .config import VanguardConfig
from .workbench_editor import (
    apply_structured_edits,
    apply_undo_or_redo,
    commit_sysml_transaction,
    push_undo_frame,
    resolve_writable_sysml_path,
)
from .workbench_export import portable_graph
from .workbench_evidence import with_evidence
from .workbench_trace import _compute_workspace_fingerprint, clear_snapshot_cache, get_cached_snapshot
from .workbench_validate import preview_candidate_edits, validate_candidate_edits


def _json_response(status: int, payload: dict[str, Any]) -> tuple[int, bytes, str]:
    """Serialise payload to UTF-8 JSON with standard API content type.

    @satisfies REQ-VG-015-10
    """
    return status, (json.dumps(payload, indent=2) + "\n").encode("utf-8"), "application/json; charset=utf-8"


def create_workbench_state(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    read_only: bool = False,
) -> dict[str, Any]:
    """Initialise in-memory workbench session state and undo history stacks.

    @satisfies REQ-VG-015-09
    """
    return {
        "config": config,
        "build_dir": build_dir,
        "read_only": read_only,
        "history": {"undo": [], "redo": []},
    }


def _resolve_readable_path(config: VanguardConfig, rel_path: str) -> pathlib.Path:
    """Validate that rel_path points to a readable file strictly inside source_root.

    @satisfies REQ-VG-015-09
    """
    raw = str(rel_path).strip().replace("\\", "/")
    if not raw or "\x00" in raw or raw.startswith("/"):
        raise ValueError(f"Disallowed source path: '{rel_path}'")
    cand = pathlib.PurePosixPath(raw)
    if ".." in cand.parts:
        raise ValueError(f"Path traversal rejected: '{rel_path}'")
    root = config.source_root.resolve()
    joined = root / pathlib.Path(*cand.parts)
    resolved = joined.resolve(strict=False)
    if root not in resolved.parents or not resolved.is_file():
        raise ValueError(f"Source file not found or outside workspace: '{rel_path}'")
    return resolved


def _route_source_file(state: dict[str, Any], rel_path: str) -> tuple[int, bytes, str]:
    """Serve one source file strictly read-only alongside its mapped satisfies bindings.

    @satisfies REQ-VG-015-09
    """
    cfg = state["config"]
    try:
        path = _resolve_readable_path(cfg, rel_path)
    except ValueError as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})
    rel = path.relative_to(cfg.source_root.resolve()).as_posix()
    content = path.read_text(encoding="utf-8", errors="replace")
    snapshot = get_cached_snapshot(cfg, state["build_dir"])
    bindings = snapshot["traceability"]["by_file"].get(rel, [])
    return _json_response(200, {
        "ok": True,
        "file": rel,
        "content": content,
        "line_count": len(content.splitlines()),
        "bindings": bindings,
        "read_only": True,
    })


def _route_model_file(state: dict[str, Any], rel_path: str) -> tuple[int, bytes, str]:
    """Serve one SysML model file with its SHA256 digest and writability status.

    @satisfies REQ-VG-015-09
    """
    cfg = state["config"]
    try:
        path = resolve_writable_sysml_path(cfg, rel_path)
    except ValueError as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})
    if not path.is_file():
        return _json_response(404, {"ok": False, "error": f"SysML file not found: '{rel_path}'"})
    raw = path.read_bytes()
    rel = path.relative_to(cfg.source_root.resolve()).as_posix()
    return _json_response(200, {
        "ok": True,
        "file": rel,
        "content": raw.decode("utf-8", errors="replace"),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "writable": not state["read_only"],
    })


def _route_model_query(state: dict[str, Any], params: dict[str, list[str]]) -> tuple[int, bytes, str]:
    """Filter cached model requirements, nodes, edges, and DAG attributes by query parameters.

    @satisfies REQ-VG-015-09
    """
    snap = get_cached_snapshot(state["config"], state["build_dir"])
    model = snap["model"]
    q_text = params.get("q", [""])[0].strip().lower()
    status_f = params.get("status", [""])[0].strip().lower()
    subsys_f = params.get("subsystem", [""])[0].strip().lower()
    kind_f = params.get("kind", [""])[0].strip().lower()
    reqs = [
        r for r in model["requirements"]
        if (not q_text or q_text in r["id"].lower() or q_text in r["name"].lower() or q_text in r["doc_text"].lower())
        and (not status_f or r.get("status", "").lower() == status_f)
        and (not subsys_f or r.get("subsystem", "").lower() == subsys_f)
    ]
    nodes = [
        n for n in model["nodes"]
        if (not q_text or q_text in n["name"].lower() or q_text in n.get("short_name", "").lower())
        and (not kind_f or n["kind"] == kind_f)
    ]
    return _json_response(200, {"ok": True, "revision": snap["revision"], "requirements": reqs, "nodes": nodes, "edges": model["edges"], "dag": model["dag"]})


def _format_export_payload(snapshot: dict[str, Any], fmt: str) -> tuple[int, bytes, str]:
    """Export workspace requirements traceability as JSON, CSV, or Markdown.

    @satisfies REQ-VG-015-09
    """
    reqs = snapshot["model"]["requirements"]
    if fmt == "json":
        return _json_response(200, {"project": snapshot["project"], "revision": snapshot["revision"], "summary": snapshot["summary"], "requirements": reqs})
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["id", "parent_id", "name", "status", "subsystem", "component", "file", "doc_text"])
        for r in reqs:
            writer.writerow([r["id"], r["parent_id"], r["name"], r["status"], r["subsystem"], r["component"], r["file"], r["doc_text"]])
        return 200, buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8"
    if fmt == "md":
        lines = [f"# Traceability Export: {snapshot['project']}", "", "| ID | Status | Component | Statement |", "| :--- | :--- | :--- | :--- |"]
        for r in reqs:
            lines.append(f"| `{r['id']}` | `{r['status']}` | `{r['component']}` | {r['doc_text']} |")
        return 200, ("\n".join(lines) + "\n").encode("utf-8"), "text/markdown; charset=utf-8"
    return _json_response(400, {"ok": False, "error": f"Unsupported export format: '{fmt}'"})


def _explorer(state: dict[str, Any]) -> tuple[int, bytes, str]:
    """Serve declared links and independently recorded observations for this snapshot.

    @satisfies REQ-VG-034-04
    """
    build = state["build_dir"]
    snap = get_cached_snapshot(state["config"], build)
    try:
        graph = portable_graph(snap["model"], snap["revision"])
        path = build / "workbench-evidence.json" if build else None
        runs = json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else []
        if not isinstance(runs, list) or not all(isinstance(row, dict) for row in runs):
            raise ValueError("Expected an evidence array")
        return _json_response(200, with_evidence(graph, runs))
    except (ValueError, TypeError, OSError) as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})


def dispatch_get_request(state: dict[str, Any], raw_path: str) -> tuple[int, bytes, str]:
    """Dispatch read-only GET /api/* routes for snapshots, revisions, models, sources, and exports.

    @satisfies REQ-VG-015-09
    """
    parsed = urlsplit(raw_path)
    route = parsed.path
    params = parse_qs(parsed.query)
    undo_depth = len(state["history"]["undo"])
    redo_depth = len(state["history"]["redo"])
    if route == "/api/explorer":
        return _explorer(state)
    if route == "/api/revision":
        rev = _compute_workspace_fingerprint(state["config"], state["build_dir"])
        return _json_response(200, {"ok": True, "revision": rev, "read_only": state["read_only"], "undo_depth": undo_depth, "redo_depth": redo_depth})
    if route == "/api/snapshot":
        force = params.get("refresh", ["0"])[0] == "1"
        snap = get_cached_snapshot(state["config"], state["build_dir"], force_refresh=force)
        return _json_response(200, {**snap, "read_only": state["read_only"], "undo_depth": undo_depth, "redo_depth": redo_depth})
    if route == "/api/model":
        return _route_model_query(state, params)
    if route == "/api/source":
        return _route_source_file(state, params.get("path", [""])[0])
    if route == "/api/file":
        return _route_model_file(state, params.get("path", [""])[0])
    if route == "/api/export":
        snap = get_cached_snapshot(state["config"], state["build_dir"])
        return _format_export_payload(snap, params.get("format", ["json"])[0].strip().lower())
    return _json_response(404, {"ok": False, "error": f"Unknown API route: {route}"})


def _extract_operations(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalise structured edit operations or raw file replacement shorthand from JSON input.

    @satisfies REQ-VG-015-10
    """
    ops = payload.get("operations")
    if isinstance(ops, list) and ops and all(isinstance(item, dict) for item in ops):
        return ops
    if isinstance(payload.get("file"), str) and isinstance(payload.get("content"), str):
        return [{"op": "replace_raw", "file": payload["file"], "content": payload["content"]}]
    raise ValueError("Payload requires non-empty 'operations' list or 'file' and 'content'")


def _route_preview(state: dict[str, Any], payload: dict[str, Any]) -> tuple[int, bytes, str]:
    """Return dry-run unified diffs, impact summaries, and optional validation for candidate edits.

    @satisfies REQ-VG-015-10
    """
    try:
        ops = _extract_operations(payload)
        report = preview_candidate_edits(state["config"], ops, state["build_dir"], bool(payload.get("validate", True)))
    except ValueError as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})
    return _json_response(200, {"ok": True, **report})


def _route_validate(state: dict[str, Any], payload: dict[str, Any]) -> tuple[int, bytes, str]:
    """Validate an explicit overlay mapping or structured operations against candidate gates.

    @satisfies REQ-VG-015-10
    """
    try:
        overlay = payload.get("overlay")
        if not isinstance(overlay, dict):
            planned = apply_structured_edits(state["config"], _extract_operations(payload))
            overlay = {rel: data["after"] for rel, data in planned.items()}
        report = validate_candidate_edits(state["config"], overlay, bool(payload.get("use_syster", False)))
    except ValueError as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})
    return _json_response(200, report)


def _route_save(state: dict[str, Any], payload: dict[str, Any]) -> tuple[int, bytes, str]:
    """Validate and atomically commit candidate SysML edits with SHA256 and draft-gate checks.

    @satisfies REQ-VG-015-10
    """
    cfg = state["config"]
    try:
        ops = _extract_operations(payload)
        planned = apply_structured_edits(cfg, ops)
        overlay = {rel: data["after"] for rel, data in planned.items()}
        validation = validate_candidate_edits(cfg, overlay, bool(payload.get("use_syster", False)))
        expected = payload.get("expected_hashes") if isinstance(payload.get("expected_hashes"), dict) else None
        allow_draft = bool(payload.get("allow_draft", False))
        res = commit_sysml_transaction(cfg, planned, expected, allow_draft, validation)
    except ValueError as exc:
        return _json_response(400, {"ok": False, "error": str(exc)})
    if res["conflicts"]:
        return _json_response(409, {**res, "validation": validation})
    if not res["ok"]:
        return _json_response(422, {**res, "validation": validation})
    if res["undo_frame"]:
        push_undo_frame(state["history"], res["undo_frame"])
    clear_snapshot_cache()
    return _json_response(200, {**res, "validation": validation, "undo_depth": len(state["history"]["undo"]), "redo_depth": len(state["history"]["redo"])})


def _route_undo_redo(state: dict[str, Any], direction: str) -> tuple[int, bytes, str]:
    """Apply an in-memory session undo or redo transaction and refresh cache state.

    @satisfies REQ-VG-015-10
    """
    res = apply_undo_or_redo(state["config"], state["history"], direction)
    if res["conflicts"]:
        return _json_response(409, res)
    if not res["ok"]:
        return _json_response(400, res)
    clear_snapshot_cache()
    return _json_response(200, {**res, "undo_depth": len(state["history"]["undo"]), "redo_depth": len(state["history"]["redo"])})


def dispatch_post_request(state: dict[str, Any], raw_path: str, payload: dict[str, Any]) -> tuple[int, bytes, str]:
    """Dispatch mutating POST /api/* endpoints while enforcing read-only mode rejection.

    @satisfies REQ-VG-015-10
    """
    route = urlsplit(raw_path).path
    if state["read_only"]:
        return _json_response(403, {"ok": False, "error": "Workbench is running in read-only mode"})
    if route == "/api/preview":
        return _route_preview(state, payload)
    if route == "/api/validate":
        return _route_validate(state, payload)
    if route == "/api/save":
        return _route_save(state, payload)
    if route == "/api/undo":
        return _route_undo_redo(state, "undo")
    if route == "/api/redo":
        return _route_undo_redo(state, "redo")
    return _json_response(404, {"ok": False, "error": f"Unknown API route: {route}"})
