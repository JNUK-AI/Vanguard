"""Native libclang ctypes AST worker with source-provenance attribution and bounded execution."""

from __future__ import annotations

import ctypes
import json
import pathlib
import resource
import sys
from typing import Any, Callable

from .libclang_abi import (
    CXChildVisit_Break,
    CXChildVisit_Continue,
    CXChildVisit_Recurse,
    CXCursor,
    CXCursor_ClassDecl,
    CXCursor_LinkageSpec,
    CXCursor_Namespace,
    CXCursor_StructDecl,
    CXCursor_TranslationUnit,
    CXDiagnostic_Error,
    CXDiagnostic_Fatal,
    CXDiagnostic_Warning,
    CXSourceLocation,
    CXSourceRange,
    CXString,
    CXType,
    CursorProvenance,
    LibClangApi,
    find_libclang_path,
    probe_resource_dir,
    resolve_cursor_provenance,
)
from .libclang_rules import evaluate_cursor_rules

_CX_UNEXPOSED_EXPR = 100
_EXPLICIT_CAST_CURSORS = frozenset({117, 124, 125, 126, 127, 128})
_PRUNABLE_SCOPES = frozenset({
    CXCursor_TranslationUnit,
    CXCursor_Namespace,
    CXCursor_LinkageSpec,
})

__all__ = [
    "CXChildVisit_Break",
    "CXChildVisit_Continue",
    "CXChildVisit_Recurse",
    "CXCursor",
    "CXCursor_ClassDecl",
    "CXCursor_LinkageSpec",
    "CXCursor_Namespace",
    "CXCursor_StructDecl",
    "CXCursor_TranslationUnit",
    "CXDiagnostic_Error",
    "CXDiagnostic_Fatal",
    "CXSourceLocation",
    "CXSourceRange",
    "CXString",
    "CXType",
    "CursorProvenance",
    "LibClangApi",
    "analyse_tu_with_libclang",
    "find_libclang_path",
    "resolve_cursor_provenance",
    "run_libclang_worker_main",
]


def _extract_first_error(api: LibClangApi, tu: ctypes.c_void_p) -> str | None:
    """Return the first Error or Fatal diagnostic reported for a parsed TU.

    @satisfies REQ-VG-013-13
    """
    count = int(api.num_diagnostics(tu))
    for idx in range(count):
        diag = api.get_diagnostic(tu, idx)
        sev = int(api.diag_severity(diag))
        if sev >= CXDiagnostic_Error:
            text = api.to_str(api.format_diagnostic(diag, 0))
            api.dispose_diagnostic(diag)
            return text[:200]
        api.dispose_diagnostic(diag)
    return None


def _collect_thread_safety_diagnostics(api: LibClangApi, tu: ctypes.c_void_p, ctx: dict[str, Any]) -> None:
    """Collect Clang -Wthread-safety diagnostics mapped to project source locations.

    @satisfies REQ-VG-013-27
    """
    if api.get_diag_option is None or api.get_diag_location is None:
        return
    count = int(api.num_diagnostics(tu))
    for idx in range(count):
        diag = api.get_diagnostic(tu, idx)
        try:
            if int(api.diag_severity(diag)) < CXDiagnostic_Warning:
                continue
            opt = api.to_str(api.get_diag_option(diag, None))
            if not opt.startswith("-Wthread-safety"):
                continue
            prov = resolve_cursor_provenance(api, api.get_diag_location(diag), ctx)
            if not prov.exp_in_project and not prov.spell_in_project:
                continue
            report_rel = ctx["project_files"][prov.report_file]
            exemptions = ctx["exemptions_by_file"].get(report_rel, {})
            if prov.report_line > 0 and not _is_exempt_line(prov.report_line, "CPP-TS-001", exemptions):
                msg = api.to_str(api.format_diagnostic(diag, 0))[:240]
                ctx["findings"].add((report_rel, prov.report_line, "CPP-TS-001", "thread_safety", msg))
        finally:
            api.dispose_diagnostic(diag)


def check_clang_thread_safety_file(
    target: pathlib.Path,
    clang_bin: str = "clang++",
    libclang_path: str = "",
) -> list[dict[str, Any]]:
    """Run CPP-TS-001 Clang thread-safety analysis against one standalone C++ file.

    @satisfies REQ-VG-013-27
    """
    resolved = target.resolve()
    job: dict[str, Any] = {
        "target": str(resolved),
        "is_header": resolved.suffix in (".h", ".hh", ".hpp", ".hxx"),
        "flags": ["-std=c++23", "-Wthread-safety"],
        "source_root": str(resolved.parent),
        "project_files": {str(resolved): resolved.name},
        "exemptions_by_file": {},
        "libclang_path": libclang_path,
        "clang_bin": clang_bin,
        "max_memory_mb": 0,
        "enforce_thread_safety": True,
    }
    result = analyse_tu_with_libclang(job)
    return [
        {"rule_id": item[2], "file": item[0], "line": int(item[1]), "message": item[4]}
        for item in result.get("findings", [])
        if item[2] == "CPP-TS-001"
    ]


def _is_exempt_line(line_no: int, rule_id: str, exemptions: dict[int, set[str]]) -> bool:
    """Return True when rule_id is validly exempted on line_no or the preceding line.

    @satisfies REQ-VG-013-13
    """
    target = rule_id.upper()
    return target in exemptions.get(line_no, set()) or target in exemptions.get(line_no - 1, set())


def _visit_project_node(
    api: LibClangApi,
    cursor: CXCursor,
    ctx: dict[str, Any],
    in_ns_scope: bool,
    evaluator: Callable[[LibClangApi, CXCursor, CursorProvenance, dict[str, Any], bool], list[tuple[int, str, str]]],
) -> bool:
    """Process one cursor, returning True when traversal should descend into its children.

    @satisfies REQ-VG-013-14
    """
    prov = resolve_cursor_provenance(api, api.get_cursor_loc(cursor), ctx)
    if not prov.exp_in_project and not prov.spell_in_project:
        return cursor.kind in _PRUNABLE_SCOPES and not prov.exp_file
    ctx["nodes_visited"] += 1
    if prov.exp_in_project:
        ctx["visited"].add(prov.exp_file)
    if prov.spell_in_project:
        ctx["visited"].add(prov.spell_file)
        report_rel = ctx["project_files"][prov.report_file]
        exemptions = ctx["exemptions_by_file"].get(
            report_rel,
            ctx["exemptions_by_file"].get(ctx["project_files"][prov.spell_file], {}),
        )
        for hit_line, rule_id, message in evaluator(api, cursor, prov, ctx, in_ns_scope):
            emit_line = hit_line if hit_line > 0 else prov.report_line
            if emit_line > 0 and not _is_exempt_line(emit_line, rule_id, exemptions):
                ctx["findings"].add((report_rel, emit_line, rule_id, "misra_cpp23_ast", message))
    return True


def _walk_project_cursors(
    api: LibClangApi,
    tu_cursor: CXCursor,
    ctx: dict[str, Any],
    evaluator: Callable[[LibClangApi, CXCursor, CursorProvenance, dict[str, Any], bool], list[tuple[int, str, str]]],
) -> None:
    """Traverse a libclang TU cursor while pruning non-project subtrees at scope boundaries.

    @satisfies REQ-VG-013-14
    """
    stack: list[tuple[CXCursor, bool, bool]] = [(c, True, False) for c in reversed(api.children(tu_cursor))]
    while stack:
        cursor, in_ns_scope, in_explicit_cast = stack.pop()
        ctx["in_explicit_cast"] = in_explicit_cast
        if not _visit_project_node(api, cursor, ctx, in_ns_scope, evaluator):
            continue
        next_ns = in_ns_scope and cursor.kind in _PRUNABLE_SCOPES
        next_explicit = (cursor.kind in _EXPLICIT_CAST_CURSORS) or (
            in_explicit_cast and cursor.kind == _CX_UNEXPOSED_EXPR
        )
        stack.extend((c, next_ns, next_explicit) for c in reversed(api.children(cursor)))


def _resolve_tu_flags(job: dict[str, Any]) -> list[str]:
    """Resolve translation-unit compiler flags including clang's resource directory.

    @satisfies REQ-VG-013-13
    """
    flags = list(job.get("flags", ()))
    if "-resource-dir" not in flags:
        clang_bin = str(job.get("clang_bin") or "clang++")
        res_dir, _ = probe_resource_dir(clang_bin, 5.0)
        if res_dir:
            flags.extend(["-resource-dir", res_dir])
    if bool(job.get("is_header", False)):
        flags = ["-x", "c++-header", *flags]
    return flags


def _acquire_libclang_handle(
    job: dict[str, Any],
    api_cache: dict[str, tuple[LibClangApi, Any]] | None,
) -> tuple[LibClangApi | None, Any, str | None]:
    """Load or reuse a libclang API handle and index for the configured library path.

    @satisfies REQ-VG-013-14
    """
    lib_path = find_libclang_path(str(job.get("libclang_path", "")), str(job.get("clang_bin", "")))
    if not lib_path:
        return None, None, "libclang shared library not found."
    cached_pair = api_cache.get(lib_path) if api_cache is not None else None
    if cached_pair is not None:
        return cached_pair[0], cached_pair[1], None
    api = LibClangApi(lib_path)
    idx = api.create_index(0, 0)
    if not idx:
        return None, None, "clang_createIndex returned null."
    if api_cache is not None:
        api_cache[lib_path] = (api, idx)
    return api, idx, None


def analyse_tu_with_libclang(
    job: dict[str, Any],
    api_cache: dict[str, tuple[LibClangApi, Any]] | None = None,
) -> dict[str, Any]:
    """Parse one C++23 translation unit with libclang and return compact structured findings.

    @satisfies REQ-VG-013-14
    """
    api, idx, init_err = _acquire_libclang_handle(job, api_cache)
    if api is None or init_err is not None:
        return {"visited": [], "findings": [], "error": init_err, "nodes_visited": 0, "peak_rss_kb": 0}
    encoded_flags = [f.encode("utf-8") for f in _resolve_tu_flags(job)]
    argv = (ctypes.c_char_p * len(encoded_flags))(*encoded_flags)
    tu = ctypes.c_void_p()
    try:
        err_code = int(api.parse_tu2(idx, str(job["target"]).encode("utf-8"), argv, len(encoded_flags), None, 0, 0, ctypes.byref(tu)))
        if err_code != 0 or not tu.value:
            return {"visited": [], "findings": [], "error": f"libclang parse failed (code {err_code}).", "nodes_visited": 0, "peak_rss_kb": 0}
        diag_err = _extract_first_error(api, tu)
        if diag_err is not None:
            return {"visited": [], "findings": [], "error": diag_err, "nodes_visited": 0, "peak_rss_kb": 0}
        exempt_raw = job.get("exemptions_by_file", {})
        exemptions = {rel: {int(k): set(v) for k, v in mapping.items()} for rel, mapping in exempt_raw.items()}
        ctx: dict[str, Any] = {
            "source_root": pathlib.Path(str(job["source_root"])), "project_files": dict(job["project_files"]),
            "exemptions_by_file": exemptions, "path_cache": {}, "text_cache": {},
            "visited": set(), "findings": set(), "nodes_visited": 0,
        }
        _walk_project_cursors(api, api.get_tu_cursor(tu), ctx, evaluate_cursor_rules)
        if bool(job.get("enforce_thread_safety", False)):
            _collect_thread_safety_diagnostics(api, tu, ctx)
        rss_kb = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return {"visited": sorted(ctx["visited"]), "findings": sorted(ctx["findings"], key=lambda item: (item[0], item[1], item[2], item[4])), "error": None, "nodes_visited": int(ctx["nodes_visited"]), "peak_rss_kb": rss_kb}
    finally:
        if tu.value:
            api.dispose_tu(tu)
        if api_cache is None:
            api.dispose_index(idx)


def _run_libclang_stream_loop() -> int:
    """Serve repeated NDJSON libclang analysis jobs using one cached library and index.

    @satisfies REQ-VG-013-13
    """
    api_cache: dict[str, tuple[LibClangApi, Any]] = {}
    mem_applied = False
    try:
        for line in sys.stdin:
            stripped = line.strip()
            if not stripped:
                continue
            job = json.loads(stripped)
            max_mem_mb = int(job.get("max_memory_mb", 0))
            if not mem_applied and max_mem_mb > 0:
                limit_bytes = max_mem_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
                mem_applied = True
            result = analyse_tu_with_libclang(job, api_cache=api_cache)
            sys.stdout.write(json.dumps(result) + "\n")
            sys.stdout.flush()
    finally:
        for api, idx in api_cache.values():
            api.dispose_index(idx)
    return 0


def run_libclang_worker_main() -> int:
    """Execute one or streamed memory-bounded libclang analysis jobs from stdin to stdout.

    @satisfies REQ-VG-013-13
    """
    if "--stream" in sys.argv[1:]:
        return _run_libclang_stream_loop()
    payload = sys.stdin.read()
    job = json.loads(payload)
    max_mem_mb = int(job.get("max_memory_mb", 0))
    if max_mem_mb > 0:
        limit_bytes = max_mem_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
    result = analyse_tu_with_libclang(job)
    sys.stdout.write(json.dumps(result))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(run_libclang_worker_main())
