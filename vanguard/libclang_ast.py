"""Native libclang ctypes AST worker with source-provenance attribution and bounded execution."""

from __future__ import annotations

import ctypes
import ctypes.util
from dataclasses import dataclass
import json
import os
import pathlib
import resource
import sys
from typing import Any, Callable

CXChildVisit_Break = 0
CXChildVisit_Continue = 1
CXChildVisit_Recurse = 2

CXDiagnostic_Error = 3
CXDiagnostic_Fatal = 4

CXCursor_StructDecl = 2
CXCursor_ClassDecl = 4
CXCursor_Namespace = 22
CXCursor_LinkageSpec = 23
CXCursor_TranslationUnit = 350

_CX_UNEXPOSED_EXPR = 100
_EXPLICIT_CAST_CURSORS = frozenset({117, 124, 125, 126, 127, 128})

_PRUNABLE_SCOPES = frozenset({
    CXCursor_TranslationUnit,
    CXCursor_Namespace,
    CXCursor_LinkageSpec,
})
_LIB_CANDIDATE_NAMES = (
    "libclang-20.so.1",
    "libclang-19.so.1",
    "libclang-18.so.1",
    "libclang-17.so.1",
    "libclang-16.so.1",
    "libclang.so.1",
    "libclang.so",
    "libclang.dylib",
    "libclang.dll",
)
_LIB_SEARCH_DIRS = (
    "/usr/lib/x86_64-linux-gnu",
    "/usr/lib/aarch64-linux-gnu",
    "/usr/lib64",
    "/usr/lib",
    "/usr/local/lib",
    "/opt/homebrew/opt/llvm/lib",
    "/usr/local/opt/llvm/lib",
)


class CXString(ctypes.Structure):
    """libclang CXString ABI struct.

    @satisfies REQ-VG-013-19
    """

    _fields_ = [("data", ctypes.c_void_p), ("private_flags", ctypes.c_uint)]


class CXCursor(ctypes.Structure):
    """libclang CXCursor ABI struct.

    @satisfies REQ-VG-013-19
    """

    _fields_ = [("kind", ctypes.c_int), ("xdata", ctypes.c_int), ("data", ctypes.c_void_p * 3)]


class CXType(ctypes.Structure):
    """libclang CXType ABI struct.

    @satisfies REQ-VG-013-19
    """

    _fields_ = [("kind", ctypes.c_int), ("data", ctypes.c_void_p * 2)]


class CXSourceLocation(ctypes.Structure):
    """libclang CXSourceLocation ABI struct.

    @satisfies REQ-VG-013-19
    """

    _fields_ = [("ptr_data", ctypes.c_void_p * 2), ("int_data", ctypes.c_uint)]


class CXSourceRange(ctypes.Structure):
    """libclang CXSourceRange ABI struct.

    @satisfies REQ-VG-013-19
    """

    _fields_ = [
        ("ptr_data", ctypes.c_void_p * 2),
        ("begin_int_data", ctypes.c_uint),
        ("end_int_data", ctypes.c_uint),
    ]


_VISITOR_CALLBACK = ctypes.CFUNCTYPE(ctypes.c_int, CXCursor, CXCursor, ctypes.c_void_p)


@dataclass(frozen=True)
class CursorProvenance:
    """Resolved spelling and expansion source provenance for one libclang cursor.

    @satisfies REQ-VG-013-14
    """

    spell_file: str
    spell_line: int
    spell_offset: int
    spell_in_system: bool
    exp_file: str
    exp_line: int
    exp_offset: int
    spell_in_project: bool
    exp_in_project: bool

    @property
    def report_file(self) -> str:
        """Return the project file where a project-authored finding should be reported.

        @satisfies REQ-VG-013-14
        """
        return self.exp_file if self.exp_in_project else self.spell_file

    @property
    def report_line(self) -> int:
        """Return the line number paired with report_file.

        @satisfies REQ-VG-013-14
        """
        return self.exp_line if self.exp_in_project else self.spell_line


def find_libclang_path(configured_path: str = "", clang_bin: str = "") -> str | None:
    """Locate a usable libclang shared library without external packages.

    @satisfies REQ-VG-013-13
    """
    if configured_path:
        cand = pathlib.Path(configured_path)
        return str(cand) if cand.is_file() else None
    search_dirs: list[pathlib.Path] = []
    if clang_bin:
        clang_path = pathlib.Path(clang_bin).resolve()
        search_dirs.extend((clang_path.parent.parent / "lib", clang_path.parent))
    llvm_root = pathlib.Path("/usr/lib")
    if llvm_root.is_dir():
        llvm_dirs = sorted(llvm_root.glob("llvm-*/lib"), reverse=True)
        search_dirs.extend(llvm_dirs)
    search_dirs.extend(pathlib.Path(d) for d in _LIB_SEARCH_DIRS)
    for directory in search_dirs:
        if not directory.is_dir():
            continue
        for name in _LIB_CANDIDATE_NAMES:
            cand = directory / name
            if cand.is_file():
                return str(cand)
    found = ctypes.util.find_library("clang")
    return found if found else None


def _bind_symbol(lib: ctypes.CDLL, name: str, argtypes: list[Any], restype: Any) -> Any | None:
    """Bind one libclang symbol signature when exported by the loaded library.

    @satisfies REQ-VG-013-19
    """
    func = getattr(lib, name, None)
    if func is None:
        return None
    func.argtypes = argtypes
    func.restype = restype
    return func


class LibClangApi:
    """Thin ctypes wrapper exposing the libclang C API needed for AST rule analysis.

    @satisfies REQ-VG-013-13
    """

    def __init__(self, library_path: str) -> None:
        """Load library_path and bind required and optional libclang C API symbols.

        @satisfies REQ-VG-013-13
        """
        lib = ctypes.CDLL(library_path)
        self.lib = lib
        self._bind_core(lib)
        self._bind_queries(lib)

    def _bind_core(self, lib: ctypes.CDLL) -> None:
        """Bind TU lifecycle, diagnostics, string, location, and traversal symbols.

        @satisfies REQ-VG-013-13
        """
        c_vp, c_u, c_i, c_cp = ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_char_p
        p_vp, p_u = ctypes.POINTER(c_vp), ctypes.POINTER(c_u)
        self.create_index = _bind_symbol(lib, "clang_createIndex", [c_i, c_i], c_vp)
        self.dispose_index = _bind_symbol(lib, "clang_disposeIndex", [c_vp], None)
        self.parse_tu2 = _bind_symbol(
            lib,
            "clang_parseTranslationUnit2",
            [c_vp, c_cp, ctypes.POINTER(c_cp), c_i, c_vp, c_u, c_u, p_vp],
            c_i,
        )
        self.dispose_tu = _bind_symbol(lib, "clang_disposeTranslationUnit", [c_vp], None)
        self.get_tu_cursor = _bind_symbol(lib, "clang_getTranslationUnitCursor", [c_vp], CXCursor)
        self.visit_children = _bind_symbol(lib, "clang_visitChildren", [CXCursor, _VISITOR_CALLBACK, c_vp], c_u)
        self.get_c_string = _bind_symbol(lib, "clang_getCString", [CXString], c_cp)
        self.dispose_string = _bind_symbol(lib, "clang_disposeString", [CXString], None)
        self.get_file_name = _bind_symbol(lib, "clang_getFileName", [c_vp], CXString)
        self.get_cursor_loc = _bind_symbol(lib, "clang_getCursorLocation", [CXCursor], CXSourceLocation)
        self.get_cursor_extent = _bind_symbol(lib, "clang_getCursorExtent", [CXCursor], CXSourceRange)
        self.get_range_start = _bind_symbol(lib, "clang_getRangeStart", [CXSourceRange], CXSourceLocation)
        self.get_range_end = _bind_symbol(lib, "clang_getRangeEnd", [CXSourceRange], CXSourceLocation)
        self.get_spelling_loc = _bind_symbol(lib, "clang_getSpellingLocation", [CXSourceLocation, p_vp, p_u, p_u, p_u], None)
        self.get_expansion_loc = _bind_symbol(lib, "clang_getExpansionLocation", [CXSourceLocation, p_vp, p_u, p_u, p_u], None)
        self.is_in_system_header = _bind_symbol(lib, "clang_Location_isInSystemHeader", [CXSourceLocation], c_i)
        self.num_diagnostics = _bind_symbol(lib, "clang_getNumDiagnostics", [c_vp], c_u)
        self.get_diagnostic = _bind_symbol(lib, "clang_getDiagnostic", [c_vp, c_u], c_vp)
        self.diag_severity = _bind_symbol(lib, "clang_getDiagnosticSeverity", [c_vp], c_i)
        self.format_diagnostic = _bind_symbol(lib, "clang_formatDiagnostic", [c_vp, c_u], CXString)
        self.dispose_diagnostic = _bind_symbol(lib, "clang_disposeDiagnostic", [c_vp], None)

    def _bind_queries(self, lib: ctypes.CDLL) -> None:
        """Bind cursor, type, operator, and C++ method predicate symbols.

        @satisfies REQ-VG-013-13
        """
        c_u, c_i = ctypes.c_uint, ctypes.c_int
        self.get_cursor_spelling = _bind_symbol(lib, "clang_getCursorSpelling", [CXCursor], CXString)
        self.get_cursor_kind_spelling = _bind_symbol(lib, "clang_getCursorKindSpelling", [c_i], CXString)
        self.get_cursor_type = _bind_symbol(lib, "clang_getCursorType", [CXCursor], CXType)
        self.get_canonical_type = _bind_symbol(lib, "clang_getCanonicalType", [CXType], CXType)
        self.get_type_spelling = _bind_symbol(lib, "clang_getTypeSpelling", [CXType], CXString)
        self.get_result_type = _bind_symbol(lib, "clang_getCursorResultType", [CXCursor], CXType)
        self.get_pointee_type = _bind_symbol(lib, "clang_getPointeeType", [CXType], CXType)
        self.get_num_arg_types = _bind_symbol(lib, "clang_getNumArgTypes", [CXType], c_i)
        self.get_arg_type = _bind_symbol(lib, "clang_getArgType", [CXType, c_u], CXType)
        self.is_const_type = _bind_symbol(lib, "clang_isConstQualifiedType", [CXType], c_u)
        self.get_semantic_parent = _bind_symbol(lib, "clang_getCursorSemanticParent", [CXCursor], CXCursor)
        self.get_referenced = _bind_symbol(lib, "clang_getCursorReferenced", [CXCursor], CXCursor)
        self.equal_cursors = _bind_symbol(lib, "clang_equalCursors", [CXCursor, CXCursor], c_u)
        self.is_definition = _bind_symbol(lib, "clang_isCursorDefinition", [CXCursor], c_u)
        self.get_storage_class = _bind_symbol(lib, "clang_Cursor_getStorageClass", [CXCursor], c_i)
        self.is_copy_ctor = _bind_symbol(lib, "clang_CXXConstructor_isCopyConstructor", [CXCursor], c_u)
        self.is_move_ctor = _bind_symbol(lib, "clang_CXXConstructor_isMoveConstructor", [CXCursor], c_u)
        self.is_static_method = _bind_symbol(lib, "clang_CXXMethod_isStatic", [CXCursor], c_u)
        self.is_const_method = _bind_symbol(lib, "clang_CXXMethod_isConst", [CXCursor], c_u)
        self.is_virtual_method = _bind_symbol(lib, "clang_CXXMethod_isVirtual", [CXCursor], c_u)
        self.is_defaulted = _bind_symbol(lib, "clang_CXXMethod_isDefaulted", [CXCursor], c_u)
        self.is_deleted = _bind_symbol(lib, "clang_CXXMethod_isDeleted", [CXCursor], c_u)
        self.is_explicit_method = _bind_symbol(lib, "clang_CXXMethod_isExplicit", [CXCursor], c_u)
        self.is_copy_assign = _bind_symbol(lib, "clang_CXXMethod_isCopyAssignmentOperator", [CXCursor], c_u)
        self.is_move_assign = _bind_symbol(lib, "clang_CXXMethod_isMoveAssignmentOperator", [CXCursor], c_u)
        self.get_binop_kind = _bind_symbol(lib, "clang_getCursorBinaryOperatorKind", [CXCursor], c_i)
        self.get_unop_kind = _bind_symbol(lib, "clang_getCursorUnaryOperatorKind", [CXCursor], c_i)
        self.get_exception_spec = _bind_symbol(lib, "clang_getCursorExceptionSpecificationType", [CXCursor], c_i)

    def to_str(self, cx_str: CXString) -> str:
        """Convert and dispose a libclang CXString into a Python string.

        @satisfies REQ-VG-013-13
        """
        raw = self.get_c_string(cx_str)
        text = raw.decode("utf-8", errors="replace") if raw else ""
        self.dispose_string(cx_str)
        return text

    def children(self, cursor: CXCursor) -> list[CXCursor]:
        """Collect immediate child cursors of one libclang cursor.

        @satisfies REQ-VG-013-14
        """
        items: list[CXCursor] = []

        def _collect(child: CXCursor, _parent: CXCursor, _data: int) -> int:
            items.append(child)
            return CXChildVisit_Continue

        self.visit_children(cursor, _VISITOR_CALLBACK(_collect), None)
        return items

    def descendants(self, cursor: CXCursor) -> list[CXCursor]:
        """Collect all descendant cursors via an iterative depth-first walk.

        @satisfies REQ-VG-013-14
        """
        stack = list(reversed(self.children(cursor)))
        out: list[CXCursor] = []
        while stack:
            cur = stack.pop()
            out.append(cur)
            stack.extend(reversed(self.children(cur)))
        return out


def _resolve_cached_path(raw_file: str, source_root: pathlib.Path, cache: dict[str, str]) -> str:
    """Resolve and cache a file path reported by libclang SourceManager.

    @satisfies REQ-VG-013-14
    """
    if not raw_file:
        return ""
    cached = cache.get(raw_file)
    if cached is not None:
        return cached
    cand = pathlib.Path(raw_file)
    resolved = str((cand if cand.is_absolute() else source_root / cand).resolve())
    cache[raw_file] = resolved
    return resolved


def resolve_cursor_provenance(
    api: LibClangApi,
    loc: CXSourceLocation,
    ctx: dict[str, Any],
) -> CursorProvenance:
    """Resolve exact spelling and expansion source provenance for a CXSourceLocation.

    @satisfies REQ-VG-013-14
    """
    sf, sl, sc, so = ctypes.c_void_p(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
    ef, el, ec, eo = ctypes.c_void_p(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
    api.get_spelling_loc(loc, ctypes.byref(sf), ctypes.byref(sl), ctypes.byref(sc), ctypes.byref(so))
    api.get_expansion_loc(loc, ctypes.byref(ef), ctypes.byref(el), ctypes.byref(ec), ctypes.byref(eo))
    raw_spell = api.to_str(api.get_file_name(sf)) if sf.value else ""
    raw_exp = api.to_str(api.get_file_name(ef)) if ef.value else ""
    cache: dict[str, str] = ctx["path_cache"]
    root: pathlib.Path = ctx["source_root"]
    project_files: dict[str, str] = ctx["project_files"]
    spell_file = _resolve_cached_path(raw_spell, root, cache)
    exp_file = _resolve_cached_path(raw_exp, root, cache)
    in_sys = bool(api.is_in_system_header(loc)) if api.is_in_system_header else False
    spell_in_proj = bool(spell_file) and (spell_file in project_files) and not in_sys
    exp_in_proj = bool(exp_file) and (exp_file in project_files)
    return CursorProvenance(
        spell_file=spell_file,
        spell_line=int(sl.value),
        spell_offset=int(so.value),
        spell_in_system=in_sys,
        exp_file=exp_file,
        exp_line=int(el.value),
        exp_offset=int(eo.value),
        spell_in_project=spell_in_proj,
        exp_in_project=exp_in_proj,
    )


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
        exemptions = ctx["exemptions_by_file"].get(report_rel, ctx["exemptions_by_file"].get(ctx["project_files"][prov.spell_file], {}))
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
        next_explicit = (cursor.kind in _EXPLICIT_CAST_CURSORS) or (in_explicit_cast and cursor.kind == _CX_UNEXPOSED_EXPR)
        stack.extend((c, next_ns, next_explicit) for c in reversed(api.children(cursor)))


def _resolve_tu_flags(job: dict[str, Any]) -> list[str]:
    """Resolve translation-unit compiler flags including clang's resource directory.

    @satisfies REQ-VG-013-13
    """
    flags = list(job.get("flags", ()))
    if "-resource-dir" not in flags:
        from .clang_ast import _probe_resource_dir

        clang_bin = str(job.get("clang_bin") or "clang++")
        res_dir, _ = _probe_resource_dir(clang_bin, 5.0)
        if res_dir:
            flags.extend(["-resource-dir", res_dir])
    if bool(job.get("is_header", False)):
        flags = ["-x", "c++-header", *flags]
    return flags


def analyse_tu_with_libclang(job: dict[str, Any]) -> dict[str, Any]:
    """Parse one C++23 translation unit with libclang and return compact structured findings.

    @satisfies REQ-VG-013-14
    """
    from .libclang_rules import evaluate_cursor_rules

    lib_path = find_libclang_path(str(job.get("libclang_path", "")), str(job.get("clang_bin", "")))
    if not lib_path:
        return {"visited": [], "findings": [], "error": "libclang shared library not found.", "nodes_visited": 0, "peak_rss_kb": 0}
    api = LibClangApi(lib_path)
    idx = api.create_index(0, 0)
    if not idx:
        return {"visited": [], "findings": [], "error": "clang_createIndex returned null.", "nodes_visited": 0, "peak_rss_kb": 0}
    flags = _resolve_tu_flags(job)
    encoded_flags = [f.encode("utf-8") for f in flags]
    argv = (ctypes.c_char_p * len(encoded_flags))(*encoded_flags)
    tu = ctypes.c_void_p()
    target = str(job["target"]).encode("utf-8")
    try:
        err_code = int(api.parse_tu2(idx, target, argv, len(encoded_flags), None, 0, 0, ctypes.byref(tu)))
        if err_code != 0 or not tu.value:
            return {"visited": [], "findings": [], "error": f"libclang parse failed (code {err_code}).", "nodes_visited": 0, "peak_rss_kb": 0}
        diag_err = _extract_first_error(api, tu)
        if diag_err is not None:
            return {"visited": [], "findings": [], "error": diag_err, "nodes_visited": 0, "peak_rss_kb": 0}
        exempt_raw = job.get("exemptions_by_file", {})
        exemptions = {rel: {int(k): set(v) for k, v in mapping.items()} for rel, mapping in exempt_raw.items()}
        ctx: dict[str, Any] = {
            "source_root": pathlib.Path(str(job["source_root"])),
            "project_files": dict(job["project_files"]),
            "exemptions_by_file": exemptions,
            "path_cache": {},
            "text_cache": {},
            "visited": set(),
            "findings": set(),
            "nodes_visited": 0,
        }
        _walk_project_cursors(api, api.get_tu_cursor(tu), ctx, evaluate_cursor_rules)
        rss_kb = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return {
            "visited": sorted(ctx["visited"]),
            "findings": sorted(ctx["findings"], key=lambda item: (item[0], item[1], item[2], item[4])),
            "error": None,
            "nodes_visited": int(ctx["nodes_visited"]),
            "peak_rss_kb": rss_kb,
        }
    finally:
        if tu.value:
            api.dispose_tu(tu)
        api.dispose_index(idx)


def run_libclang_worker_main() -> int:
    """Execute one isolated memory-bounded libclang analysis job from stdin to stdout.

    @satisfies REQ-VG-013-13
    """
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
