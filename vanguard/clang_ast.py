"""Compilation-database-aware, bounded Clang C++23 AST analyser (native libclang and JSON fallback)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any, Callable

from .libclang_abi import find_libclang_path, probe_resource_dir as _probe_resource_dir

_VALUE_FLAGS = frozenset({
    "-I",
    "-isystem",
    "-iquote",
    "-idirafter",
    "-D",
    "-U",
    "-include",
    "-isysroot",
    "-F",
    "-iframework",
    "-target",
})
_PATH_VALUE_FLAGS = frozenset({"-I", "-isystem", "-iquote", "-idirafter", "-include", "-isysroot", "-F", "-iframework"})
_PREFIX_VALUE_FLAGS = ("-std=", "--sysroot=", "-stdlib=", "--target=", "-fmodules", "-fno-exceptions", "-fno-rtti")
_HEADER_EXTS = (".h", ".hh", ".hpp", ".hxx")
_NON_PROJECT_DROP_LINES = 40
_NO_DROP_LIMIT = 10**9
_DROPPED_INTEREST_RE = re.compile(
    rb'^    \},?\r?\n$|^  \]\r?\n$|"(?:file|includedFrom|previousDecl|storageClass)":|"kind": "(?:CXXMethodDecl|FunctionTemplateDecl|CXXRecordDecl|FunctionDecl|VarDecl)"'
).search


@dataclass(frozen=True)
class ClangAstOptions:
    """Configuration options and resource limits for Clang C++23 AST analysis.

    @satisfies REQ-VG-013-07
    """

    clang_bin: str = "clang++"
    cpp_standard: str = "c++23"
    include_dirs: tuple[str, ...] = ("include",)
    system_include_dirs: tuple[str, ...] = ()
    cpp_defines: tuple[str, ...] = ()
    extra_clang_args: tuple[str, ...] = ()
    compile_commands: str = ""
    timeout_s: float = 30.0
    workers: int = 0
    max_json_mb: int = 1024
    require_clang_ast: bool = True
    ast_backend: str = "auto"
    libclang_path: str = ""
    max_memory_mb: int = 0
    check_header_self_containment: bool = False


@dataclass
class ClangTuOutcome:
    """Per-translation-unit result returned by the bounded Clang AST pipeline.

    @satisfies REQ-VG-013-08
    """

    rel: str
    visited: set[str] = field(default_factory=set)
    findings: list[tuple[str, int, str, str, str]] = field(default_factory=list)
    bytes_streamed: int = 0
    bytes_parsed: int = 0
    output_bytes: int = 0
    peak_rss_kb: int = 0
    error: str | None = None
    timed_out: bool = False
    limit_hit: bool = False


def _normalise_flag_path(raw: str, base_dir: pathlib.Path) -> str:
    """Resolve relative include or sysroot paths against a compilation entry directory.

    @satisfies REQ-VG-013-07
    """
    candidate = pathlib.Path(raw)
    return str(candidate if candidate.is_absolute() else (base_dir / candidate).resolve())


def _extract_safe_clang_flags(argv: list[str], base_dir: pathlib.Path) -> list[str]:
    """Filter a compiler command vector down to safe preprocessing and language flags.

    @satisfies REQ-VG-013-07
    """
    kept: list[str] = []
    idx = 1 if argv else 0
    while idx < len(argv):
        tok = argv[idx]
        if tok in _VALUE_FLAGS and idx + 1 < len(argv):
            val = _normalise_flag_path(argv[idx + 1], base_dir) if tok in _PATH_VALUE_FLAGS else argv[idx + 1]
            kept.extend((tok, val))
            idx += 2
            continue
        if tok.startswith(("-I", "-D", "-U")) and len(tok) > 2:
            kept.append("-I" + _normalise_flag_path(tok[2:], base_dir) if tok.startswith("-I") else tok)
        elif tok.startswith("--sysroot="):
            kept.append("--sysroot=" + _normalise_flag_path(tok[len("--sysroot=") :], base_dir))
        elif tok.startswith(_PREFIX_VALUE_FLAGS) or tok == "-pthread":
            kept.append(tok)
        idx += 1
    return kept


def load_compile_commands(
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
    configured_path: str,
) -> dict[str, list[str]]:
    """Load compile_commands.json and return resolved per-file Clang flag lists.

    @satisfies REQ-VG-013-07
    """
    candidates: list[pathlib.Path] = []
    if configured_path:
        cfg_p = pathlib.Path(configured_path)
        candidates.append(cfg_p if cfg_p.is_absolute() else source_root / cfg_p)
    if build_dir is not None:
        candidates.append(build_dir / "compile_commands.json")
    db_path = next((p for p in candidates if p.is_file()), None)
    if db_path is None:
        return {}
    entries = json.loads(db_path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        return {}
    result: dict[str, list[str]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("file"):
            continue
        base_dir = pathlib.Path(str(entry.get("directory", source_root)))
        raw_file = pathlib.Path(str(entry["file"]))
        resolved = str((raw_file if raw_file.is_absolute() else base_dir / raw_file).resolve())
        args = entry.get("arguments")
        argv = [str(a) for a in args] if isinstance(args, list) else shlex.split(str(entry.get("command", "")))
        result[resolved] = _extract_safe_clang_flags(argv, base_dir)
    return result


def build_base_clang_flags(source_root: pathlib.Path, opts: ClangAstOptions) -> list[str]:
    """Build baseline C++23 Clang flags from manifest options.

    @satisfies REQ-VG-013-07
    """
    flags = [f"-std={opts.cpp_standard}"]
    flags.extend(f"-I{_normalise_flag_path(inc, source_root)}" for inc in opts.include_dirs)
    for sys_inc in opts.system_include_dirs:
        flags.extend(("-isystem", _normalise_flag_path(sys_inc, source_root)))
    flags.extend(f"-D{define}" for define in opts.cpp_defines)
    flags.extend(opts.extra_clang_args)
    return flags


def resolve_tu_clang_flags(
    path: pathlib.Path,
    is_header: bool,
    base_flags: list[str],
    db: dict[str, list[str]],
) -> list[str]:
    """Resolve effective Clang flags for one source TU or standalone header.

    @satisfies REQ-VG-013-07
    """
    resolved = str(path.resolve())
    if resolved in db:
        flags = list(db[resolved])
        if not any(f.startswith("-std=") for f in flags):
            flags.insert(0, base_flags[0])
        flags.extend(extra for extra in base_flags[1:] if extra not in flags)
        return flags
    merged = list(base_flags)
    if not is_header or not db:
        return merged
    hdr_parts = path.resolve().parts
    best_flags = max(
        db.items(),
        key=lambda item: len(os.path.commonprefix([hdr_parts, pathlib.Path(item[0]).parts])),
    )[1]
    merged.extend(flag for flag in best_flags if not flag.startswith("-std=") and flag not in merged)
    return merged


def _resolve_clang_loc(
    loc: Any,
    path_cache: dict[str, str],
    source_root: pathlib.Path,
) -> tuple[str | None, int | None]:
    """Resolve a Clang AST location dict including macro expansion and spelling origins.

    @satisfies REQ-VG-013-08
    """
    if not isinstance(loc, dict):
        return None, None
    chosen_file = loc.get("file")
    chosen_line = loc.get("line")
    for key in ("expansionLoc", "spellingLoc"):
        sub = loc.get(key)
        if not isinstance(sub, dict):
            continue
        chosen_file = chosen_file or sub.get("file")
        chosen_line = chosen_line if chosen_line is not None else sub.get("line")
    resolved: str | None = None
    if isinstance(chosen_file, str) and chosen_file:
        resolved = path_cache.get(chosen_file)
        if resolved is None:
            cand = pathlib.Path(chosen_file)
            resolved = str((cand if cand.is_absolute() else source_root / cand).resolve())
            path_cache[chosen_file] = resolved
    return resolved, int(chosen_line) if isinstance(chosen_line, int) else None


def _track_ast_stream_file(raw_line: bytes, state: dict[str, Any]) -> None:
    """Update the active delta-encoded Clang AST file while ignoring includedFrom lines.

    @satisfies REQ-VG-013-08
    """
    if b'"includedFrom":' in raw_line or state["in_inc"]:
        state["in_inc"] = b"}" not in raw_line
        return
    idx = raw_line.find(b'"file": "')
    if idx == -1:
        return
    end = raw_line.find(b'"', idx + 9)
    if end == -1:
        return
    raw_f = raw_line[idx + 9 : end].decode("utf-8", errors="replace")
    cached = state["cache"].get(raw_f)
    if cached is None:
        cand = pathlib.Path(raw_f)
        cached = str((cand if cand.is_absolute() else state["root"] / cand).resolve())
        state["cache"][raw_f] = cached
    state["last_file"] = cached


def _update_stream_state(raw_line: bytes, state: dict[str, Any], kept: list[tuple[str, dict[str, Any]]]) -> None:
    """Process one JSON-AST stdout line and retain only top-level project declarations.

    @satisfies REQ-VG-013-08
    """
    if not state["in_inner"] or raw_line == b"  ]\n":
        state["done"] = state["in_inner"]
        state["in_inner"] = raw_line == b'  "inner": [\n'
        return
    _track_ast_stream_file(raw_line, state)
    if raw_line == b"    {\n":
        state.update(buf=[raw_line], collecting=True, start_file=state["last_file"], has_proj=state["last_file"] in state["proj"], lines=1)
        return
    if not state["collecting"]:
        return
    state["lines"] += 1
    in_proj = state["last_file"] in state["proj"]
    state["has_proj"] |= in_proj
    state["dropped_hit"] |= in_proj and state["buf"] is None
    if raw_line in (b"    },\n", b"    }\n"):
        if state["has_proj"] and state["buf"] is not None:
            state["buf"].append(b"    }\n")
            chunk = b"".join(state["buf"])
            state["bytes_parsed"] += len(chunk)
            kept.append((state["start_file"], json.loads(chunk)))
        state.update(buf=None, collecting=False)
    elif state["buf"] is not None:
        state["buf"].append(raw_line)
        state["buf"] = None if (not state["has_proj"] and state["lines"] > state["drop_limit"]) else state["buf"]


def _stream_project_ast_nodes(
    cmd: list[str],
    project_files: set[str],
    shared: dict[str, Any],
    drop_limit: int = _NON_PROJECT_DROP_LINES,
) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, Any]]:
    """Stream Clang JSON-AST stdout and decode only top-level project declarations.

    @satisfies REQ-VG-013-08
    """
    source_root, opts, observer, obs_filter = shared["source_root"], shared["opts"], shared.get("stream_observer"), shared.get("stream_filter")
    state: dict[str, Any] = {
        "root": source_root, "proj": project_files, "cache": {},
        "in_inner": False, "done": False, "in_inc": False, "last_file": "",
        "collecting": False, "buf": None, "start_file": "", "has_proj": False,
        "lines": 0, "bytes_streamed": 0, "bytes_parsed": 0,
        "dropped_hit": False, "limit_hit": False, "drop_limit": drop_limit,
    }
    obs_state: dict[str, Any] = {}
    kept: list[tuple[str, dict[str, Any]]] = []
    prev_line = b""
    proc = subprocess.Popen(cmd, cwd=source_root, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    timed_out = threading.Event()
    timer = threading.Timer(max(0.01, opts.timeout_s), lambda: (timed_out.set(), proc.kill()))
    timer.start()
    max_bytes = max(1, opts.max_json_mb) * 1024 * 1024
    try:
        assert proc.stdout is not None
        for raw_line in proc.stdout:
            state["bytes_streamed"] += len(raw_line)
            if state["bytes_streamed"] > max_bytes:
                state["limit_hit"] = True
                proc.kill()
                break
            if state["buf"] is None and state["collecting"] and not state["in_inc"] and not _DROPPED_INTEREST_RE(raw_line):
                prev_line = raw_line
                continue
            _update_stream_state(raw_line, state, kept)
            if obs_filter is not None and obs_filter(raw_line):
                observer(raw_line, prev_line, obs_state)
            prev_line = raw_line
            if state["done"]:
                break
    finally:
        timer.cancel()
        stderr_bytes = proc.stderr.read() if proc.stderr is not None else b""
        for stream in filter(None, (proc.stdout, proc.stderr)):
            stream.close()
        rc = proc.wait()
    meta = {
        "returncode": rc, "stderr": stderr_bytes.decode("utf-8", errors="replace"),
        "timed_out": timed_out.is_set(), "limit_hit": state["limit_hit"],
        "bytes_streamed": state["bytes_streamed"], "bytes_parsed": state["bytes_parsed"],
        "dropped_hit": state["dropped_hit"], "stream_state": obs_state,
    }
    return kept, meta


def _update_spelling_file(node: dict[str, Any], ctx: dict[str, Any], last_sp_file: str) -> str:
    """Track Clang JSON delta-encoded spellingLoc files across AST traversal.

    @satisfies REQ-VG-013-18
    """
    sp_loc = node.get("range", {}).get("begin", {}).get("spellingLoc")
    if not isinstance(sp_loc, dict):
        ctx["last_spelling_file"] = ""
        return last_sp_file
    sp_file = sp_loc.get("file")
    updated = sp_file if isinstance(sp_file, str) and sp_file else last_sp_file
    ctx["last_spelling_file"] = updated
    return updated


def _walk_clang_ast_iterative(
    root_node: dict[str, Any],
    initial_file: str,
    ctx: dict[str, Any],
    evaluator: Callable[[dict[str, Any], dict[str, Any], bool], list[tuple[int, str, str]]],
) -> None:
    """Walk one Clang JSON-AST subtree iteratively and emit project-file findings.

    @satisfies REQ-VG-013-08
    """
    stack: list[tuple[dict[str, Any], str, int, str]] = [(root_node, initial_file, 0, "namespace")]
    project_files: dict[str, tuple[str, pathlib.Path]] = ctx["project_files"]
    last_sp_file = ""
    while stack:
        node, cur_file, cur_line, scope = stack.pop()
        loc = node.get("loc", node.get("range", {}).get("begin", {}))
        res_file, res_line = _resolve_clang_loc(loc, ctx["path_cache"], ctx["source_root"])
        last_sp_file = _update_spelling_file(node, ctx, last_sp_file)
        active_file, active_line = res_file or cur_file, res_line if res_line is not None else cur_line
        entry = project_files.get(active_file)
        if entry is not None:
            rel, file_path = entry
            ctx["visited"].add(active_file)
            ctx["raw_text"] = ctx["text_cache"].setdefault(active_file, file_path.read_text(encoding="utf-8"))
            exemptions = ctx["exemptions_by_file"].get(rel, {})
            for hit_line, rule_id, message in evaluator(node, ctx, scope == "namespace"):
                emit_line = hit_line or active_line
                if emit_line > 0 and not ctx["is_exempt"](emit_line, rule_id, exemptions):
                    ctx["findings"].append((rel, emit_line, rule_id, "misra_cpp23_ast", message))
        elif node.get("kind") not in ("NamespaceDecl", "TranslationUnitDecl"):
            continue
        next_scope = "local" if node.get("kind") in ("CXXRecordDecl", "CXXMethodDecl", "FunctionDecl") else scope
        stack.extend((c, active_file, active_line, next_scope) for c in reversed(node.get("inner", ())) if isinstance(c, dict))


def _run_libclang_subprocess(
    shared: dict[str, Any],
    payload_in: bytes,
    timeout_s: float,
) -> tuple[bytes, bytes, bool, int]:
    """Invoke the isolated libclang worker subprocess with a hard wall-clock timeout.

    @satisfies REQ-VG-013-18
    """
    vanguard_root = str(pathlib.Path(__file__).resolve().parent.parent)
    worker_env = dict(os.environ)
    existing_pp = worker_env.get("PYTHONPATH", "")
    worker_env["PYTHONPATH"] = f"{vanguard_root}{os.pathsep}{existing_pp}" if existing_pp else vanguard_root
    proc = subprocess.Popen(
        [sys.executable, "-m", "vanguard.libclang_ast"],
        cwd=shared["source_root"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=worker_env,
    )
    timed_out = threading.Event()
    timer = threading.Timer(max(0.01, timeout_s), lambda: (timed_out.set(), proc.kill()))
    timer.start()
    try:
        stdout_b, stderr_b = proc.communicate(payload_in)
    finally:
        timer.cancel()
    return stdout_b, stderr_b, timed_out.is_set(), int(proc.returncode or 0)


def _analyse_tu_libclang_worker(
    target: pathlib.Path,
    is_header: bool,
    flags: list[str],
    shared: dict[str, Any],
) -> ClangTuOutcome:
    """Run one native libclang analysis job inside an isolated worker subprocess.

    @satisfies REQ-VG-013-18
    """
    opts: ClangAstOptions = shared["opts"]
    project_files: dict[str, tuple[str, pathlib.Path]] = shared["project_files"]
    resolved = str(target.resolve())
    rel = project_files[resolved][0] if resolved in project_files else target.name
    outcome = ClangTuOutcome(rel=rel)
    res_dir = shared.get("resource_dir")
    eff_flags = [*flags, "-resource-dir", res_dir] if (res_dir and "-resource-dir" not in flags) else list(flags)
    exempt_ser = {r: {str(ln): sorted(ids) for ln, ids in mp.items()} for r, mp in shared["exemptions_by_file"].items()}
    job = {
        "target": resolved, "is_header": is_header, "flags": eff_flags,
        "source_root": str(shared["source_root"]), "project_files": {k: v[0] for k, v in project_files.items()},
        "exemptions_by_file": exempt_ser, "libclang_path": opts.libclang_path,
        "clang_bin": shared["clang_bin"], "max_memory_mb": opts.max_memory_mb,
    }
    stdout_b, stderr_b, timed_out, rc = _run_libclang_subprocess(shared, json.dumps(job).encode("utf-8"), opts.timeout_s)
    outcome.output_bytes = len(stdout_b)
    if timed_out:
        outcome.timed_out = True
        outcome.error = f"Clang AST analysis exceeded {opts.timeout_s:.1f} s timeout."
        outcome.findings.append((rel, 1, "MISRA-AST-TIMEOUT", "misra_cpp23_ast", outcome.error))
        return outcome
    if rc != 0 or not stdout_b:
        detail = stderr_b.decode("utf-8", errors="replace").strip().splitlines()
        outcome.error = detail[-1][:160] if detail else f"libclang worker exited with code {rc}."
        outcome.findings.append((rel, 1, "MISRA-AST-ERROR", "misra_cpp23_ast", f"Clang C++23 AST analysis failed: {outcome.error}"))
        return outcome
    data = json.loads(stdout_b.decode("utf-8"))
    outcome.peak_rss_kb = int(data.get("peak_rss_kb", 0))
    if data.get("error"):
        outcome.error = str(data["error"])[:160]
        outcome.findings.append((rel, 1, "MISRA-AST-ERROR", "misra_cpp23_ast", f"Clang C++23 AST analysis failed: {outcome.error}"))
        return outcome
    outcome.visited.update(str(v) for v in data.get("visited", ()))
    outcome.findings.extend(tuple(item) for item in data.get("findings", ()))
    return outcome


def _analyse_single_clang_tu(
    target: pathlib.Path,
    is_header: bool,
    flags: list[str],
    shared: dict[str, Any],
) -> ClangTuOutcome:
    """Execute Clang AST analysis on one translation unit using the selected backend.

    @satisfies REQ-VG-013-08
    """
    if shared.get("backend") == "libclang":
        return _analyse_tu_libclang_worker(target, is_header, flags, shared)
    opts: ClangAstOptions = shared["opts"]
    project_files: dict[str, tuple[str, pathlib.Path]] = shared["project_files"]
    resolved = str(target.resolve())
    rel = project_files[resolved][0] if resolved in project_files else target.name
    outcome = ClangTuOutcome(rel=rel)
    cmd = [shared["clang_bin"], *(["-x", "c++-header"] if is_header else []), *flags, "-fsyntax-only", "-Xclang", "-ast-dump=json", str(target)]
    kept, meta = _stream_project_ast_nodes(cmd, set(project_files), shared)
    outcome.bytes_streamed = int(meta["bytes_streamed"])
    outcome.bytes_parsed = int(meta["bytes_parsed"])
    outcome.output_bytes = outcome.bytes_streamed
    if meta["timed_out"]:
        outcome.timed_out = True
        outcome.error = f"Clang AST dump exceeded {opts.timeout_s:.1f} s timeout."
        outcome.findings.append((rel, 1, "MISRA-AST-TIMEOUT", "misra_cpp23_ast", outcome.error))
        return outcome
    if meta["limit_hit"]:
        outcome.limit_hit = True
        outcome.error = f"Clang AST JSON output exceeded {opts.max_json_mb} MB limit."
        outcome.findings.append((rel, 1, "MISRA-AST-LIMIT", "misra_cpp23_ast", outcome.error))
        return outcome
    if meta["returncode"] != 0 or meta["bytes_streamed"] == 0:
        detail = next((ln.strip() for ln in str(meta["stderr"]).splitlines() if ln.strip()), "Clang C++23 AST dump failed.")
        outcome.error = detail[:160]
        outcome.findings.append((rel, 1, "MISRA-AST-ERROR", "misra_cpp23_ast", f"Clang C++23 AST dump failed: {outcome.error}"))
        return outcome
    if meta["dropped_hit"]:
        kept, meta = _stream_project_ast_nodes(cmd, set(project_files), shared, drop_limit=_NO_DROP_LIMIT)
        outcome.bytes_streamed += int(meta["bytes_streamed"])
        outcome.bytes_parsed += int(meta["bytes_parsed"])
    ctx: dict[str, Any] = {
        "source_root": shared["source_root"],
        "project_files": project_files,
        "path_cache": {},
        "text_cache": {},
        "visited": outcome.visited,
        "exemptions_by_file": shared["exemptions_by_file"],
        "findings": outcome.findings,
        "raw_text": "",
        "is_exempt": shared["is_exempt"],
        "static_method_ids": set(meta["stream_state"].get("static_method_ids", ())),
    }
    for start_file, node in kept:
        _walk_clang_ast_iterative(node, start_file, ctx, shared["evaluator"])
    return outcome


def _analyse_umbrella_headers(
    headers: list[pathlib.Path],
    base_flags: list[str],
    db: dict[str, list[str]],
    shared: dict[str, Any],
) -> tuple[list[ClangTuOutcome], list[pathlib.Path]]:
    """Batch unvisited standalone headers into umbrella TUs grouped by resolved flags.

    @satisfies REQ-VG-013-08
    """
    groups: dict[tuple[str, ...], list[pathlib.Path]] = {}
    for hdr in headers:
        groups.setdefault(tuple(resolve_tu_clang_flags(hdr, True, base_flags, db)), []).append(hdr)
    outcomes: list[ClangTuOutcome] = []
    fallback: list[pathlib.Path] = []
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = pathlib.Path(tmp_dir)
        for idx, (flag_key, group_headers) in enumerate(groups.items()):
            if len(group_headers) < 2:
                fallback.extend(group_headers)
                continue
            umbrella = tmp_path / f"vanguard_umbrella_{idx}.cpp"
            umbrella.write_text("".join(f'#include "{h.resolve()}"\n' for h in group_headers), encoding="utf-8")
            result = _analyse_single_clang_tu(umbrella, False, list(flag_key), shared)
            if result.error is not None:
                fallback.extend(group_headers)
                continue
            outcomes.append(result)
            fallback.extend(h for h in group_headers if str(h.resolve()) not in result.visited)
    return outcomes, fallback


def _aggregate_clang_outcomes(outcomes: list[ClangTuOutcome], stats: dict[str, Any]) -> list[tuple[str, int, str, str, str]]:
    """Aggregate resource stats and deterministically deduplicate Clang AST findings.

    @satisfies REQ-VG-013-08
    """
    dedup: set[tuple[str, int, str, str, str]] = set()
    for out in outcomes:
        stats["json_bytes_streamed"] += out.bytes_streamed
        stats["json_bytes_parsed"] += out.bytes_parsed
        stats["output_bytes"] += out.output_bytes
        stats["peak_rss_kb"] = max(int(stats["peak_rss_kb"]), out.peak_rss_kb)
        stats["ast_timeouts"] += int(out.timed_out)
        stats["ast_limits"] += int(out.limit_hit)
        stats["ast_errors"] += int(out.error is not None and not out.timed_out and not out.limit_hit)
        dedup.update(out.findings)
    return sorted(dedup, key=lambda item: (item[0], item[1], item[2], item[4]))


def _select_ast_backend(opts: ClangAstOptions, clang_bin: str) -> tuple[str, str | None]:
    """Select the AST analysis backend ('libclang' or 'json') fail closed.

    @satisfies REQ-VG-013-07
    """
    requested = opts.ast_backend.strip().lower() or "auto"
    if requested not in ("auto", "libclang", "json"):
        return "invalid", f"Unknown clang_ast_backend '{opts.ast_backend}'."
    if requested == "json":
        return "json", None
    lib_path = find_libclang_path(opts.libclang_path, clang_bin)
    if lib_path:
        return "libclang", None
    if requested == "libclang":
        return "invalid", "Requested 'libclang' backend, but libclang shared library was not found."
    return "json", None


def _check_standalone_headers(
    headers: list[pathlib.Path],
    base_flags: list[str],
    db: dict[str, Any],
    ctx_shared: dict[str, Any],
    workers: int,
) -> list[tuple[str, int, str, str, str]]:
    """Syntax-check headers standalone so TU-order dependencies cannot hide missing includes.

    @satisfies REQ-VG-013-07
    """
    opts: ClangAstOptions = ctx_shared["opts"]
    clang_bin = str(ctx_shared["clang_bin"])
    root: pathlib.Path = ctx_shared["source_root"]

    def _probe(header: pathlib.Path) -> tuple[str, int, str, str, str] | None:
        rel = header.relative_to(root).as_posix()
        flags = resolve_tu_clang_flags(header, True, base_flags, db)
        try:
            proc = subprocess.run([clang_bin, "-fsyntax-only", *flags, str(header)], capture_output=True, text=True, timeout=opts.timeout_s)
        except subprocess.TimeoutExpired:
            return (rel, 1, "HEADER_SELF_CONTAINMENT", "misra_cpp23_ast", f"Header '{rel}' standalone syntax check exceeded {opts.timeout_s:.1f} s.")
        if proc.returncode == 0:
            return None
        first_err = next((ln.strip() for ln in proc.stderr.splitlines() if ln.strip()), "syntax check failed")
        return (rel, 1, "HEADER_SELF_CONTAINMENT", "misra_cpp23_ast", f"Header '{rel}' is not self-contained: {first_err}")

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return [item for item in pool.map(_probe, headers) if item is not None]


def run_clang_ast_analysis(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
    shared: dict[str, Any],
) -> tuple[list[tuple[str, int, str, str, str]], dict[str, Any]]:
    """Run parallel, bounded, header-complete Clang AST analysis with explicit stats.

    @satisfies REQ-VG-013-08
    """
    opts: ClangAstOptions = shared["opts"]
    stats: dict[str, Any] = {
        "backend": "none", "sources_analysed": 0, "headers_covered_by_tu": 0, "headers_umbrella": 0,
        "headers_standalone": 0, "ast_errors": 0, "ast_timeouts": 0, "ast_limits": 0,
        "json_bytes_streamed": 0, "json_bytes_parsed": 0, "output_bytes": 0, "peak_rss_kb": 0,
    }
    if not cpp_files:
        return [], stats
    clang_bin = shutil.which(opts.clang_bin)
    if not clang_bin:
        missing = [(opts.clang_bin, 1, "MISRA-TOOL-MISSING", "misra_cpp23_ast", f"Required Clang binary '{opts.clang_bin}' not found.")]
        return (missing if opts.require_clang_ast else []), stats
    backend, backend_err = _select_ast_backend(opts, clang_bin)
    if backend_err is not None:
        stats["ast_errors"] = 1
        return [(opts.clang_bin, 1, "MISRA-AST-ERROR", "misra_cpp23_ast", backend_err)], stats
    stats["backend"] = backend
    res_dir: str | None = None
    if backend == "libclang":
        res_dir, timed_out = _probe_resource_dir(clang_bin, opts.timeout_s)
        if timed_out:
            stats["ast_timeouts"] = 1
            return [(opts.clang_bin, 1, "MISRA-AST-TIMEOUT", "misra_cpp23_ast", f"Clang AST analysis exceeded {opts.timeout_s:.1f} s timeout.")], stats
    db = load_compile_commands(source_root, build_dir, opts.compile_commands)
    base_flags = build_base_clang_flags(source_root, opts)
    project_files = {str(p.resolve()): (p.relative_to(source_root).as_posix(), p) for p in cpp_files}
    ctx_shared = dict(shared, clang_bin=clang_bin, backend=backend, resource_dir=res_dir, source_root=source_root, project_files=project_files)
    sources = [p for p in cpp_files if p.suffix not in _HEADER_EXTS]
    headers = [p for p in cpp_files if p.suffix in _HEADER_EXTS]
    workers = opts.workers if opts.workers > 0 else max(1, min(4, os.cpu_count() or 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes = list(pool.map(lambda p: _analyse_single_clang_tu(p, False, resolve_tu_clang_flags(p, False, base_flags, db), ctx_shared), sources))
    stats["sources_analysed"] = len(sources)
    visited = {f for out in outcomes for f in out.visited}
    remaining = [h for h in headers if str(h.resolve()) not in visited]
    stats["headers_covered_by_tu"] = len(headers) - len(remaining)
    umb_outcomes, fallback = _analyse_umbrella_headers(remaining, base_flags, db, ctx_shared)
    outcomes.extend(umb_outcomes)
    umb_visited = {f for out in umb_outcomes for f in out.visited}
    stats["headers_umbrella"] = sum(1 for h in remaining if str(h.resolve()) in umb_visited)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes.extend(pool.map(lambda h: _analyse_single_clang_tu(h, True, resolve_tu_clang_flags(h, True, base_flags, db), ctx_shared), fallback))
    stats["headers_standalone"] = len(fallback)
    findings = _aggregate_clang_outcomes(outcomes, stats)
    if opts.check_header_self_containment and headers:
        extra = _check_standalone_headers(headers, base_flags, db, ctx_shared, workers)
        stats["ast_errors"] += len(extra)
        findings = sorted({*findings, *extra}, key=lambda item: (item[0], item[1], item[2], item[4]))
    return findings, stats
