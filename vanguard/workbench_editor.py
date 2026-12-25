"""Formatting-preserving SysML v2 editing, write containment, transactions, and undo history."""

from __future__ import annotations

import hashlib
import os
import pathlib
import re
import tempfile
from typing import Any

from .config import VanguardConfig
from .sysml import discover_component_sysml_dirs, extract_block, mask_sysml_comments

_MAX_UNDO_FRAMES = 50
_DAG_BLOCK_RE = re.compile(r"\bpart\s+def\s+ModuleDagSpec\s*\{")


def _find_block_bounds(text: str, masked: str, pattern: re.Pattern[str]) -> tuple[int, int] | None:
    """Return [start, end) character bounds of the first block matching pattern, or None.

    @satisfies REQ-VG-015-05
    """
    match = pattern.search(masked)
    if not match:
        return None
    open_idx = match.end() - 1
    body = extract_block(masked, open_idx)
    end_idx = open_idx + len(body) + 2
    if end_idx > len(text) or text[open_idx] != "{":
        return None
    start = match.start()
    while start > 0 and text[start - 1] in (" ", "\t"):
        start -= 1
    if end_idx < len(text) and text[end_idx] == "\n":
        end_idx += 1
    return start, end_idx


def _insert_in_package(text: str, snippet: str) -> str:
    """Insert snippet immediately before the final closing brace of the SysML package.

    @satisfies REQ-VG-015-05
    """
    stripped = text.rstrip()
    if not stripped.endswith("}"):
        return f"{stripped}\n\n{snippet.strip()}\n" if stripped else f"{snippet.strip()}\n"
    head = stripped[:-1].rstrip()
    return f"{head}\n\n{snippet.rstrip()}\n}}\n"


def _format_requirement_block(op: dict[str, Any]) -> str:
    """Format a SysML v2 requirement def block with doc text and @NormativeRef metadata.

    @satisfies REQ-VG-015-05
    """
    req_id = str(op["id"]).strip()
    name = str(op.get("name") or re.sub(r"[^A-Za-z0-9_]", "", req_id.title()))
    parent = str(op.get("parent_name", "")).strip()
    header = f"    requirement def <'{req_id}'> {name} :> {parent} {{" if parent else f"    requirement def <'{req_id}'> {name} {{"
    doc_text = " ".join(str(op.get("doc_text", "")).replace("*/", "* /").split())
    nref = op.get("normative_ref") if isinstance(op.get("normative_ref"), dict) else {}
    std = str(nref.get("standard", "Vanguard Rules"))
    vol = str(nref.get("volume", "1"))
    clause = str(nref.get("clause", name))
    norm_type = str(nref.get("normType", "shall"))
    uri = str(nref.get("uri", "rules/VERIFICATION_RULES.md"))
    return (
        f"{header}\n"
        f"        doc /* {doc_text} */\n"
        f"        @NormativeRef {{\n"
        f"            'standard' = \"{std}\";\n"
        f"            volume = \"{vol}\";\n"
        f"            clause = \"{clause}\";\n"
        f"            normType = \"{norm_type}\";\n"
        f"            uri = \"{uri}\";\n"
        f"        }}\n"
        f"    }}\n"
    )


def _format_trace_block(op: dict[str, Any]) -> str:
    """Format a SysML v2 verification def block with @VerificationTrace metadata.

    @satisfies REQ-VG-015-05
    """
    req_id = str(op["id"]).strip()
    vname = str(op.get("verification_name") or f"Verify{re.sub(r'[^A-Za-z0-9_]', '', req_id.title())}")
    doc_text = " ".join(str(op.get("trace_doc") or f"Traces {req_id}.").replace("*/", "* /").split())
    trace = op.get("trace") if isinstance(op.get("trace"), dict) else {}
    fields = [
        ("requirementId", req_id),
        ("parentRequirementId", str(trace.get("parentRequirementId", op.get("parent_id", "")))),
        ("subsystem", str(trace.get("subsystem", "Core"))),
        ("status", str(trace.get("status", "runtime"))),
        ("targetPhase", str(trace.get("targetPhase", "Phase 1"))),
        ("component", str(trace.get("component", ""))),
        ("smtProof", str(trace.get("smtProof", ""))),
        ("bmcProof", str(trace.get("bmcProof", ""))),
        ("tlaModel", str(trace.get("tlaModel", ""))),
        ("runtimeTest", str(trace.get("runtimeTest", ""))),
        ("testCategories", str(trace.get("testCategories", "unit"))),
        ("testTargets", str(trace.get("testTargets", "unit_core"))),
    ]
    body_lines = [f'            {k} = "{v}";' for k, v in fields if k != "parentRequirementId" or v]
    return f"    verification def {vname} {{\n        doc /* {doc_text} */\n        @VerificationTrace {{\n" + "\n".join(body_lines) + "\n        }\n    }\n"


def _patch_requirement_op(buffers: dict[str, str], op: dict[str, Any]) -> None:
    """Apply create, update, or delete requirement operations and optional trace bijection edits.

    @satisfies REQ-VG-015-05
    """
    action = str(op["op"])
    rel = str(op["file"])
    req_id = str(op["id"]).strip()
    text = buffers[rel]
    pat = re.compile(rf"\brequirement\s+def\s+<'?{re.escape(req_id)}'?\s*>\s*[A-Za-z_][A-Za-z0-9_]*(?:\s*(?::>|\bspecializes\b)\s*[A-Za-z_][A-Za-z0-9_:]*)?\s*\{{")  # uk-compat
    bounds = _find_block_bounds(text, mask_sysml_comments(text), pat)
    if action == "create_requirement":
        buffers[rel] = _insert_in_package(text, _format_requirement_block(op))
        trace_rel = op.get("trace_file")
        if trace_rel and trace_rel in buffers:
            buffers[str(trace_rel)] = _insert_in_package(buffers[str(trace_rel)], _format_trace_block(op))
        return
    if bounds is None:
        raise ValueError(f"Requirement '{req_id}' not found in '{rel}'")
    start, end = bounds
    replacement = _format_requirement_block(op) if action == "update_requirement" else ""
    buffers[rel] = f"{text[:start]}{replacement}{text[end:].lstrip('\n') if not replacement else text[end:]}"
    trace_rel = op.get("trace_file")
    if action == "delete_requirement" and trace_rel and trace_rel in buffers:
        _patch_trace_or_raw_op(buffers, {"op": "delete_trace", "file": str(trace_rel), "id": req_id})


def _patch_architecture_op(buffers: dict[str, str], op: dict[str, Any]) -> None:
    """Apply part definition and ModuleDagSpec dependency updates while preserving siblings.

    @satisfies REQ-VG-015-05
    """
    action = str(op["op"])
    rel = str(op["file"])
    text = buffers[rel]
    masked = mask_sysml_comments(text)
    if action == "create_part":
        kind = str(op.get("kind", "part"))
        name = str(op["name"])
        doc = " ".join(str(op.get("doc_text", "")).replace("*/", "* /").split())
        buffers[rel] = _insert_in_package(text, f"    {kind} def {name} {{\n        doc /* {doc} */\n    }}\n")
        return
    if action in ("update_part_doc", "delete_part"):
        name = str(op["name"])
        pat = re.compile(rf"\b(?:part|port|action)\s+def\s+{re.escape(name)}\s*\{{")
        bounds = _find_block_bounds(text, masked, pat)
        if bounds is None:
            raise ValueError(f"Definition '{name}' not found in '{rel}'")
        start, end = bounds
        if action == "delete_part":
            buffers[rel] = f"{text[:start]}{text[end:].lstrip('\n')}"
            return
        doc = " ".join(str(op.get("doc_text", "")).replace("*/", "* /").split())
        new_block = re.sub(r"doc\s*/\*.*?\*/", f"doc /* {doc} */", text[start:end], count=1, flags=re.DOTALL)
        buffers[rel] = f"{text[:start]}{new_block}{text[end:]}"
        return
    mod = str(op["module"]).strip()
    deps_val = ", ".join(sorted({str(d).strip() for d in op.get("deps", []) if str(d).strip()}))
    dag_bounds = _find_block_bounds(text, masked, _DAG_BLOCK_RE)
    if dag_bounds is None:
        raise ValueError(f"ModuleDagSpec not found in '{rel}'")
    ds, de = dag_bounds
    dag_block = text[ds:de]
    attr_re = re.compile(rf'(\s*attribute\s+{re.escape(mod)}Deps\s*:\s*String\s*=\s*)"[^"]*"(\s*;)')
    if attr_re.search(dag_block):
        dag_block = attr_re.sub(rf'\1"{deps_val}"\2', dag_block, count=1)
    else:
        dag_block = _insert_in_package(dag_block, f'        attribute {mod}Deps : String = "{deps_val}";')
    buffers[rel] = f"{text[:ds]}{dag_block}{text[de:]}"


def _patch_trace_or_raw_op(buffers: dict[str, str], op: dict[str, Any]) -> None:
    """Apply verification trace updates, deletions, or full raw SysML file replacements.

    @satisfies REQ-VG-015-05
    """
    action = str(op["op"])
    rel = str(op["file"])
    if action == "replace_raw":
        buffers[rel] = str(op["content"])
        return
    req_id = str(op["id"]).strip()
    text = buffers[rel]
    masked = mask_sysml_comments(text)
    pat = re.compile(r"\bverification\s+def\s+[A-Za-z_][A-Za-z0-9_]*\s*\{")
    for match in pat.finditer(masked):
        body = extract_block(masked, match.end() - 1)
        if re.search(rf'requirementId\s*=\s*"{re.escape(req_id)}"', body):
            start = match.start()
            while start > 0 and text[start - 1] in (" ", "\t"):
                start -= 1
            end = match.end() + len(body) + 1
            if end < len(text) and text[end] == "\n":
                end += 1
            rep = _format_trace_block(op) if action == "update_trace" else ""
            buffers[rel] = f"{text[:start]}{rep}{text[end:].lstrip('\n') if not rep else text[end:]}"
            return
    if action == "update_trace":
        buffers[rel] = _insert_in_package(text, _format_trace_block(op))
        return
    raise ValueError(f"Verification trace for '{req_id}' not found in '{rel}'")


def apply_structured_edits(config: VanguardConfig, operations: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Apply ordered SysML edit operations in memory and return before/after content and hashes.

    @satisfies REQ-VG-015-05
    """
    buffers: dict[str, str] = {}
    originals: dict[str, str] = {}
    for op in operations:
        for key in ("file", "trace_file"):
            rel = op.get(key)
            if not rel or str(rel) in buffers:
                continue
            resolved = resolve_writable_sysml_path(config, str(rel))
            content = resolved.read_text(encoding="utf-8") if resolved.is_file() else ""
            rel_norm = resolved.relative_to(config.source_root.resolve()).as_posix()
            buffers[rel_norm] = content
            originals[rel_norm] = content
            op[key] = rel_norm
    for op in operations:
        action = str(op.get("op", ""))
        if action in ("create_requirement", "update_requirement", "delete_requirement"):
            _patch_requirement_op(buffers, op)
        elif action in ("create_part", "update_part_doc", "delete_part", "update_dag_deps"):
            _patch_architecture_op(buffers, op)
        elif action in ("update_trace", "delete_trace", "replace_raw"):
            _patch_trace_or_raw_op(buffers, op)
        else:
            raise ValueError(f"Unsupported workbench edit operation: '{action}'")
    return {
        rel: {
            "before": originals[rel],
            "after": buffers[rel],
            "before_sha256": hashlib.sha256(originals[rel].encode("utf-8")).hexdigest(),
            "after_sha256": hashlib.sha256(buffers[rel].encode("utf-8")).hexdigest(),
        }
        for rel in sorted(buffers)
    }


def _resolved_sysml_roots(config: VanguardConfig) -> list[pathlib.Path]:
    """Return resolved writable SysML root directories from config and component globs.

    @satisfies REQ-VG-015-06
    """
    roots: list[pathlib.Path] = []
    for root_rel in config.sysml.get("roots", ["models/sysml"]):
        roots.append((config.source_root / str(root_rel)).resolve())
    for comp_dir in discover_component_sysml_dirs(config):
        roots.append(comp_dir.resolve())
    return roots


def resolve_writable_sysml_path(config: VanguardConfig, rel_path: str) -> pathlib.Path:
    """Validate that rel_path is a .sysml file strictly inside configured SysML roots.

    @satisfies REQ-VG-015-06
    """
    raw = str(rel_path).strip().replace("\\", "/")
    if not raw or "\x00" in raw or raw.startswith("/"):
        raise ValueError(f"Disallowed SysML path: '{rel_path}'")
    cand_rel = pathlib.PurePosixPath(raw)
    if ".." in cand_rel.parts or cand_rel.suffix != ".sysml":
        raise ValueError(f"Write target must be a relative .sysml path without '..': '{rel_path}'")
    source_root = config.source_root.resolve()
    joined = source_root / pathlib.Path(*cand_rel.parts)
    for probe in (joined, *joined.parents):
        if probe == source_root:
            break
        if probe.is_symlink():
            target = probe.resolve(strict=False)
            if source_root not in target.parents and target != source_root:
                raise ValueError(f"Symlink escape rejected for '{rel_path}'")
    resolved = joined.resolve(strict=False)
    allowed_roots = _resolved_sysml_roots(config)
    if not any(root in resolved.parents for root in allowed_roots):
        raise ValueError(f"Write target '{rel_path}' is outside configured SysML roots")
    return resolved


def _verify_expected_hashes(
    config: VanguardConfig,
    planned: dict[str, dict[str, Any]],
    expected_hashes: dict[str, str],
) -> list[str]:
    """Compare current on-disk SHA256 digests against expected optimistic-lock hashes.

    @satisfies REQ-VG-015-06
    """
    conflicts: list[str] = []
    for rel in sorted(planned):
        path = resolve_writable_sysml_path(config, rel)
        current_bytes = path.read_bytes() if path.is_file() else b""
        actual = hashlib.sha256(current_bytes).hexdigest()
        expected = expected_hashes.get(rel, planned[rel]["before_sha256"])
        if actual != expected:
            conflicts.append(f"SHA256 conflict for '{rel}': expected {expected[:12]}, found {actual[:12]}")
    return conflicts


def _atomic_write_text(path: pathlib.Path, content: str) -> None:
    """Write UTF-8 text to a temporary sibling file and atomically replace path.

    @satisfies REQ-VG-015-06
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".vg_wb_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _rollback_files(backups: list[tuple[pathlib.Path, bytes | None]]) -> None:
    """Restore previous file contents or remove newly created files in reverse write order.

    @satisfies REQ-VG-015-06
    """
    for path, prev_bytes in reversed(backups):
        if prev_bytes is None:
            if path.exists():
                path.unlink()
            continue
        _atomic_write_text(path, prev_bytes.decode("utf-8"))


def commit_sysml_transaction(
    config: VanguardConfig,
    planned: dict[str, dict[str, Any]],
    expected_hashes: dict[str, str] | None = None,
    allow_draft: bool = False,
    validation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Commit planned .sysml edits atomically with containment, SHA256, gate, and rollback guards.

    @satisfies REQ-VG-015-06
    """
    resolved_map = {rel: resolve_writable_sysml_path(config, rel) for rel in sorted(planned)}
    conflicts = _verify_expected_hashes(config, planned, expected_hashes or {})
    if conflicts:
        return {"ok": False, "written": [], "hashes": {}, "undo_frame": None, "conflicts": conflicts, "errors": conflicts}
    val_errors = list((validation or {}).get("errors", []))
    if val_errors and not allow_draft:
        return {"ok": False, "written": [], "hashes": {}, "undo_frame": None, "conflicts": [], "errors": val_errors}
    backups: list[tuple[pathlib.Path, bytes | None]] = []
    written: list[str] = []
    hashes: dict[str, str] = {}
    try:
        for rel, path in resolved_map.items():
            entry = planned[rel]
            if entry["before"] == entry["after"]:
                hashes[rel] = entry["after_sha256"]
                continue
            prev = path.read_bytes() if path.is_file() else None
            backups.append((path, prev))
            _atomic_write_text(path, entry["after"])
            written.append(rel)
            hashes[rel] = hashlib.sha256(entry["after"].encode("utf-8")).hexdigest()
    except OSError as exc:
        _rollback_files(backups)
        return {"ok": False, "written": [], "hashes": {}, "undo_frame": None, "conflicts": [], "errors": [f"Write failed and rolled back: {exc}"]}
    frame = {rel: {"before": planned[rel]["before"], "after": planned[rel]["after"], "before_sha256": planned[rel]["before_sha256"], "after_sha256": hashes.get(rel, planned[rel]["after_sha256"])} for rel in written}
    return {"ok": True, "written": written, "hashes": hashes, "undo_frame": frame if written else None, "conflicts": [], "errors": []}


def push_undo_frame(history: dict[str, list[dict[str, Any]]], frame: dict[str, Any]) -> None:
    """Push one committed transaction frame onto the in-memory undo stack and clear redo.

    @satisfies REQ-VG-015-06
    """
    undo_stack = history.setdefault("undo", [])
    redo_stack = history.setdefault("redo", [])
    undo_stack.append(frame)
    if len(undo_stack) > _MAX_UNDO_FRAMES:
        del undo_stack[0]
    redo_stack.clear()


def apply_undo_or_redo(
    config: VanguardConfig,
    history: dict[str, list[dict[str, Any]]],
    direction: str = "undo",
) -> dict[str, Any]:
    """Pop one frame from undo or redo history and commit the reverse file state atomically.

    @satisfies REQ-VG-015-06
    """
    src_key, dst_key = ("undo", "redo") if direction == "undo" else ("redo", "undo")
    src = history.setdefault(src_key, [])
    dst = history.setdefault(dst_key, [])
    if not src:
        return {"ok": False, "written": [], "hashes": {}, "conflicts": [], "errors": [f"Nothing to {direction}"]}
    frame = src.pop()
    planned = {
        rel: {
            "before": data["after"] if direction == "undo" else data["before"],
            "after": data["before"] if direction == "undo" else data["after"],
            "before_sha256": data["after_sha256"] if direction == "undo" else data["before_sha256"],
            "after_sha256": data["before_sha256"] if direction == "undo" else data["after_sha256"],
        }
        for rel, data in frame.items()
    }
    res = commit_sysml_transaction(config, planned, allow_draft=True)
    if res["ok"]:
        dst.append(frame)
    else:
        src.append(frame)
    return res
