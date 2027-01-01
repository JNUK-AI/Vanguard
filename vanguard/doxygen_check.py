"""Doxygen generation and Clang JSON-AST 100% declaration comment coverage."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
import pathlib
import shutil
import subprocess
import sys
from xml.parsers import expat
from typing import Any

from .ast_cache import (
    collect_transitive_includes,
    extract_include_dirs,
    file_identity_token,
    hash_ast_cache_key,
    is_ast_cache_enabled,
    load_ast_cache,
    lookup_ast_entry,
    save_ast_cache,
    store_ast_entry,
)
from .config import VanguardConfig

TARGET_DECL_KINDS = {
    "CXXRecordDecl",
    "EnumDecl",
    "EnumConstantDecl",
    "FieldDecl",
    "CXXMethodDecl",
    "FunctionDecl",
    "FunctionTemplateDecl",
    "ClassTemplateDecl",
    "VarDecl",
    "ConceptDecl",
    "TypeAliasDecl",
    "TypedefDecl",
}

_CONTAINER_DECL_KINDS = (
    "NamespaceDecl",
    "LinkageSpecDecl",
    "CXXRecordDecl",
    "EnumDecl",
    "ClassTemplateDecl",
    "FunctionTemplateDecl",
)


@dataclass
class _AstCoverageState:
    """Mutable accumulator for Clang AST declaration comment coverage.

    @satisfies REQ-VG-009-02
    """

    root: pathlib.Path
    project_roots: list[str]
    seen: set[tuple[str, int, str, str]]
    counts: dict[str, int]
    missing: list[str]
    workers: int = 1


def _has_full_comment(node: dict[str, Any]) -> bool:
    """Return True when a Clang AST declaration node carries a FullComment.

    @satisfies REQ-VG-009-02
    """
    for child in node.get("inner", ()):
        if child.get("kind") == "FullComment":
            return True
    if node.get("kind") in ("FunctionTemplateDecl", "ClassTemplateDecl"):
        for child in node.get("inner", ()):
            if child.get("kind") in ("FunctionDecl", "CXXMethodDecl", "CXXRecordDecl"):
                if any(c.get("kind") == "FullComment" for c in child.get("inner", ())):
                    return True
    return False


def _is_project_file(path_str: str | None, root: pathlib.Path, project_roots: list[str]) -> bool:
    """Return True when path_str resolves inside one of the configured project roots.

    @satisfies REQ-VG-009-02
    """
    if not path_str:
        return False
    try:
        resolved = pathlib.Path(path_str).resolve()
    except OSError:
        return False
    return any(resolved == (root / folder).resolve() or (root / folder).resolve() in resolved.parents for folder in project_roots)


def _record_target_decl(
    node: dict[str, Any],
    state: _AstCoverageState,
    current_file: str | None,
) -> bool:
    """Record declaration documentation coverage and report whether to descend.

    @satisfies REQ-VG-009-02
    """
    kind = node.get("kind", "")
    if node.get("isImplicit", False) or kind == "ClassTemplateSpecializationDecl":  # uk-compat
        return False
    if kind in ("CXXRecordDecl", "EnumDecl") and not node.get("completeDefinition", False):
        return False
    if not _is_project_file(current_file, state.root, state.project_roots):
        return True
    rng = node.get("range")
    beg = rng.get("begin") if isinstance(rng, dict) else None
    line = next((src["line"] for src in (node.get("loc"), beg) if isinstance(src, dict) and isinstance(src.get("line"), int)), 0)
    if line <= 0 or current_file is None:
        return True
    name = node.get("name", "<anonymous>")
    key = (str(pathlib.Path(current_file).resolve().relative_to(state.root)), line, kind, name)
    if key not in state.seen:
        state.seen.add(key)
        state.counts[kind] = state.counts.get(kind, 0) + 1
        if not _has_full_comment(node):
            state.missing.append(f"{key[0]}:{line}: {kind} {name}")
    return True


def _collect_ast_coverage(
    node: dict[str, Any],
    state: _AstCoverageState,
    current_file: str | None,
) -> str | None:
    """Traverse a Clang JSON AST subtree and record declaration comment coverage.

    @satisfies REQ-VG-009-02
    """
    kind, inner = node.get("kind", ""), node.get("inner", ())
    loc, rng = node.get("loc", {}), node.get("range", {})
    exp = loc.get("expansionLoc", {}) if isinstance(loc, dict) else {}
    beg = rng.get("begin", {}) if isinstance(rng, dict) else {}
    for src in (loc, exp, beg):
        if isinstance(src, dict) and "file" in src:
            current_file = src["file"]
            break
    if kind in ("TranslationUnitDecl", "NamespaceDecl", "LinkageSpecDecl"):
        children = inner
    elif kind in TARGET_DECL_KINDS:
        if not _record_target_decl(node, state, current_file):
            return current_file
        children = [m for c in inner if c.get("kind") == "CXXRecordDecl" for m in c.get("inner", ())] if kind == "ClassTemplateDecl" else (inner if kind in ("CXXRecordDecl", "EnumDecl") else ())
    else:
        children = [c for c in inner if c.get("kind") in _CONTAINER_DECL_KINDS]
    for child in children:
        current_file = _collect_ast_coverage(child, state, current_file)
    return current_file


def _run_doxygen_tool(
    root: pathlib.Path,
    build_dir: pathlib.Path,
    doxygen_dir: pathlib.Path,
    dox_cfg: dict[str, Any],
) -> tuple[int, list[pathlib.Path], list[pathlib.Path]]:
    """Run Doxygen and validate generated HTML and XML documentation outputs.

    @satisfies REQ-VG-009-02
    """
    doxyfile_name = str(dox_cfg.get("doxyfile", "Doxyfile"))
    doxyfile = build_dir / doxyfile_name
    if not doxyfile.exists():
        alt = root / doxyfile_name
        if alt.exists():
            doxyfile = alt
        else:
            print(f"Missing configured Doxyfile at {doxyfile}", file=sys.stderr)
            return 1, [], []

    doxygen_bin = str(dox_cfg.get("doxygen_bin", "/usr/bin/doxygen"))
    dox_proc = subprocess.run([doxygen_bin, str(doxyfile)], capture_output=True, text=True)
    if dox_proc.returncode != 0:
        sys.stderr.write(dox_proc.stdout)
        sys.stderr.write(dox_proc.stderr)
        return dox_proc.returncode, [], []

    html_root = doxygen_dir / "html"
    xml_root = doxygen_dir / "xml"
    if not (html_root / "index.html").exists():
        print(f"Missing Doxygen index.html at {html_root / 'index.html'}", file=sys.stderr)
        return 1, [], []
    if not (xml_root / "index.xml").exists():
        print(f"Missing Doxygen index.xml at {xml_root / 'index.xml'}", file=sys.stderr)
        return 1, [], []

    html_files = sorted(html_root.rglob("*.html"))
    xml_files = sorted(xml_root.rglob("*.xml"))
    if not html_files or not xml_files:
        print("Doxygen generated zero HTML or XML files.", file=sys.stderr)
        return 1, [], []
    for xml_file in xml_files:
        parser = expat.ParserCreate()
        with xml_file.open("rb") as fh:
            parser.ParseFile(fh)
    return 0, html_files, xml_files


def _run_ast_profile(
    profile: dict[str, Any],
    build_dir: pathlib.Path,
    clang_bin: str,
    state: _AstCoverageState,
    clang_res_cache: list[str],
) -> list[tuple[pathlib.Path, list[str]]]:
    """Collect translation-unit jobs and resolved compiler flags for one AST profile.

    @satisfies REQ-VG-009-02
    """
    resolved_flags: list[str] = []
    for flag in profile.get("flags", []):
        if "{clang_resource_dir}" in flag:
            if not clang_res_cache:
                res = subprocess.run([clang_bin, "-print-resource-dir"], text=True, capture_output=True, check=True)
                clang_res_cache.append(res.stdout.strip())
            flag = flag.replace("{clang_resource_dir}", clang_res_cache[0])
        resolved_flags.append(flag.replace("{source_root}", str(state.root)))

    tu_files: list[pathlib.Path] = []
    umbrella_dirs = list(profile.get("umbrella_header_dirs", []))
    if umbrella_dirs:
        headers = [h for hdir in umbrella_dirs for h in sorted((state.root / hdir).rglob("*.hpp"))]
        prof_name = profile.get("name", "core")
        umbrella_path = build_dir / ("doxygen_umbrella.cpp" if prof_name == "core" else f"doxygen_umbrella_{prof_name}.cpp")
        content = "".join(f'#include "{h.resolve()}"\n' for h in headers)
        if not umbrella_path.is_file() or umbrella_path.read_text(encoding="utf-8") != content:
            umbrella_path.write_text(content, encoding="utf-8")
        tu_files.append(umbrella_path)
    tu_files.extend(t for tdir in profile.get("tu_dirs", []) for t in sorted((state.root / tdir).rglob("*.cpp")))
    return [(tu, resolved_flags) for tu in tu_files]


def _finalise_doxygen_results(
    results: list[tuple[int, int, str, list[list[Any]], list[str]]],
    jobs: list[tuple[pathlib.Path, list[str]]],
    keys: list[str | None],
    meta: tuple[bool, bool, dict[str, Any], pathlib.Path, pathlib.Path, list[pathlib.Path], list[pathlib.Path]],
    state: _AstCoverageState,
) -> int:
    """Merge per-TU AST coverage results, persist cache, and write summary JSON.

    @satisfies REQ-VG-009-02
    """
    use_cache, dirty, cache, build_dir, doxygen_dir, html_files, xml_files = meta
    for idx, tu_rc, err, seen_rows, missing_rows in results:
        if tu_rc != 0:
            sys.stderr.write(err)
            return tu_rc
        if use_cache and dirty:
            store_ast_entry(cache, str(jobs[idx][0]), keys[idx], {"seen": seen_rows, "missing": missing_rows})
        for rel, ln, kind, name in seen_rows:
            if (key := (str(rel), int(ln), str(kind), str(name))) not in state.seen:
                state.seen.add(key)
                state.counts[str(kind)] = state.counts.get(str(kind), 0) + 1
        state.missing.extend(missing_rows)
    if use_cache and dirty:
        save_ast_cache(build_dir, "doxygen_ast_cache.json", cache)
    if state.missing:
        print("Undocumented declarations found:\n" + "\n".join(f"  - {i}" for i in sorted(set(state.missing))), file=sys.stderr)
        return 1
    summary = {"html_files": len(html_files), "xml_files": len(xml_files), "verified_declarations": len(state.seen), "by_kind": dict(sorted(state.counts.items()))}
    (doxygen_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Doxygen check passed: {len(html_files)} HTML files, {len(xml_files)} XML files generated, {len(state.seen)} declarations 100% documented.")
    return 0


def _eval_doxygen_tu(
    args: tuple[int, pathlib.Path, list[str], str, pathlib.Path, list[str]],
) -> tuple[int, int, str, list[list[Any]], list[str]]:
    """Run Clang JSON-AST dump and comment extraction for one TU inside a worker process.

    @satisfies REQ-VG-009-02
    """
    idx, tu, flags, clang_bin, root, project_roots = args
    proc = subprocess.run([clang_bin, *flags, "-Xclang", "-ast-dump=json", "-fsyntax-only", str(tu)], capture_output=True, text=True)
    if proc.returncode != 0:
        return idx, proc.returncode, proc.stderr, [], []
    local = _AstCoverageState(root, project_roots, set(), {}, [], 1)
    _collect_ast_coverage(json.loads(proc.stdout), local, str(tu))
    return idx, 0, "", [[r, ln, k, n] for r, ln, k, n in local.seen], local.missing


def run_doxygen_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Run Doxygen and verify XML validity plus cached parallel Clang AST comment coverage.

    @satisfies REQ-VG-009-02
    """
    root, build_dir, dox_cfg = config.source_root, build_dir.resolve(), config.doxygen
    doxygen_dir = build_dir / "docs" / "doxygen"
    shutil.rmtree(doxygen_dir, ignore_errors=True)
    doxygen_dir.mkdir(parents=True, exist_ok=True)
    rc, html_files, xml_files = _run_doxygen_tool(root, build_dir, doxygen_dir, dox_cfg)
    if rc != 0:
        return rc
    workers = int(dox_cfg.get("workers", 0)) or max(1, min(4, os.cpu_count() or 1))
    project_roots, clang_bin, res_cache = list(dox_cfg.get("project_roots", [])), str(dox_cfg.get("compiler", "/usr/bin/clang++")), []
    state = _AstCoverageState(root, project_roots, set(), {}, [], workers)
    jobs = [j for p in dox_cfg.get("ast_profiles", []) for j in _run_ast_profile(p, build_dir, clang_bin, state, res_cache)]
    use_cache = is_ast_cache_enabled(dox_cfg)
    cache = load_ast_cache(build_dir, "doxygen_ast_cache.json") if use_cache else {}
    memo: dict[pathlib.Path, tuple[str, list[str]]] = {}
    rmemo: dict[tuple[pathlib.Path, str, tuple[pathlib.Path, ...]], pathlib.Path | None] = {}
    extra = {"source_root": str(root), "compiler": file_identity_token(shutil.which(clang_bin) or clang_bin), "project_roots": project_roots}
    keys: list[str | None] = []
    results: list[tuple[int, int, str, list[list[Any]], list[str]]] = []
    uncached: list[tuple[int, pathlib.Path, list[str], str, pathlib.Path, list[str]]] = []
    for idx, (tu, fl) in enumerate(jobs):
        files = collect_transitive_includes(tu, extract_include_dirs(fl, root), memo, rmemo) if use_cache else None
        key = hash_ast_cache_key("doxygen", fl, extra, files, memo)
        keys.append(key)
        hit = lookup_ast_entry(cache, str(tu), key)
        if hit is not None:
            results.append((idx, 0, "", list(hit.get("seen", [])), list(hit.get("missing", []))))
        else:
            uncached.append((idx, tu, fl, clang_bin, root, project_roots))
    if uncached:
        limit = max(1, min(workers, 8, len(uncached)))
        try:
            with ProcessPoolExecutor(max_workers=limit) as pool:
                results.extend(pool.map(_eval_doxygen_tu, uncached))
        except (OSError, PermissionError):
            with ThreadPoolExecutor(max_workers=min(limit, 4)) as pool:
                results.extend(pool.map(_eval_doxygen_tu, uncached))
    return _finalise_doxygen_results(results, jobs, keys, (use_cache, bool(uncached), cache, build_dir, doxygen_dir, html_files, xml_files), state)
