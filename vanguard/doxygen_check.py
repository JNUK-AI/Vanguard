"""Doxygen generation and Clang JSON-AST 100% declaration comment coverage."""

from __future__ import annotations

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
import json
import os
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from typing import Any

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


def _extract_explicit_file(node: dict[str, Any]) -> str | None:
    """Extract an explicit source file path from a Clang AST node location.

    @satisfies REQ-VG-009-02
    """
    loc = node.get("loc")
    if isinstance(loc, dict):
        if "file" in loc:
            return loc["file"]
        expansion = loc.get("expansionLoc")
        if isinstance(expansion, dict) and "file" in expansion:
            return expansion["file"]
    rng = node.get("range")
    if isinstance(rng, dict):
        begin = rng.get("begin")
        if isinstance(begin, dict) and "file" in begin:
            return begin["file"]
    return None


def _resolve_node_line(node: dict[str, Any]) -> int:
    """Resolve the source line number for a Clang AST node.

    @satisfies REQ-VG-009-02
    """
    loc = node.get("loc")
    if isinstance(loc, dict) and isinstance(loc.get("line"), int):
        return loc["line"]
    rng = node.get("range")
    if isinstance(rng, dict):
        begin = rng.get("begin")
        if isinstance(begin, dict) and isinstance(begin.get("line"), int):
            return begin["line"]
    return 0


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
    for folder in project_roots:
        base = (root / folder).resolve()
        if resolved == base or base in resolved.parents:
            return True
    return False


def _record_target_decl(
    node: dict[str, Any],
    state: _AstCoverageState,
    current_file: str | None,
) -> bool:
    """Record declaration documentation coverage and report whether to descend.

    @satisfies REQ-VG-009-02
    """
    kind = node.get("kind", "")
    if node.get("isImplicit", False):
        return False
    if kind in ("CXXRecordDecl", "EnumDecl") and not node.get("completeDefinition", False):
        return False
    if kind == "ClassTemplateSpecializationDecl":  # uk-compat
        return False
    if not _is_project_file(current_file, state.root, state.project_roots):
        return True
    name = node.get("name", "<anonymous>")
    line = _resolve_node_line(node)
    if line <= 0 or current_file is None:
        return True
    rel_file = str(pathlib.Path(current_file).resolve().relative_to(state.root))
    key = (rel_file, line, kind, name)
    if key not in state.seen:
        state.seen.add(key)
        state.counts[kind] = state.counts.get(kind, 0) + 1
        if not _has_full_comment(node):
            state.missing.append(f"{rel_file}:{line}: {kind} {name}")
    return True


def _collect_ast_coverage(
    node: dict[str, Any],
    state: _AstCoverageState,
    current_file: str | None,
) -> str | None:
    """Traverse a Clang JSON AST subtree and record declaration comment coverage.

    @satisfies REQ-VG-009-02
    """
    kind = node.get("kind", "")
    explicit = _extract_explicit_file(node)
    if explicit is not None:
        current_file = explicit

    if kind in ("TranslationUnitDecl", "NamespaceDecl", "LinkageSpecDecl"):
        child_file = current_file
        for child in node.get("inner", ()):
            child_file = _collect_ast_coverage(child, state, child_file)
        return child_file

    if kind in TARGET_DECL_KINDS:
        if not _record_target_decl(node, state, current_file):
            return current_file
        children: list[dict[str, Any]] = []
        if kind in ("CXXRecordDecl", "EnumDecl"):
            children = list(node.get("inner", ()))
        elif kind == "ClassTemplateDecl":
            children = [
                member
                for child in node.get("inner", ())
                if child.get("kind") == "CXXRecordDecl"
                for member in child.get("inner", ())
            ]
        child_file = current_file
        for child in children:
            child_file = _collect_ast_coverage(child, state, child_file)
        return child_file

    child_file = current_file
    for child in node.get("inner", ()):
        if child.get("kind") in _CONTAINER_DECL_KINDS:
            child_file = _collect_ast_coverage(child, state, child_file)
    return child_file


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
    for xf in xml_files:
        ET.parse(xf)
    return 0, html_files, xml_files


def _run_ast_profile(
    profile: dict[str, Any],
    build_dir: pathlib.Path,
    clang_bin: str,
    state: _AstCoverageState,
    clang_res_cache: list[str],
) -> int:
    """Dump and inspect Clang JSON ASTs for one configured AST profile.

    @satisfies REQ-VG-009-02
    """
    resolved_flags: list[str] = []
    for flag in profile.get("flags", []):
        if "{clang_resource_dir}" in flag:
            if not clang_res_cache:
                clang_res_cache.append(subprocess.run([clang_bin, "-print-resource-dir"], text=True, capture_output=True, check=True).stdout.strip())
            flag = flag.replace("{clang_resource_dir}", clang_res_cache[0])
        resolved_flags.append(flag.replace("{source_root}", str(state.root)))

    tu_files: list[pathlib.Path] = []
    umbrella_dirs = list(profile.get("umbrella_header_dirs", []))
    if umbrella_dirs:
        headers = [h for hdir in umbrella_dirs for h in sorted((state.root / hdir).rglob("*.hpp"))]
        prof_name = profile.get("name", "core")
        umbrella_path = build_dir / ("doxygen_umbrella.cpp" if prof_name == "core" else f"doxygen_umbrella_{prof_name}.cpp")
        umbrella_path.write_text("".join(f'#include "{h.resolve()}"\n' for h in headers), encoding="utf-8")
        tu_files.append(umbrella_path)
    tu_files.extend(t for tdir in profile.get("tu_dirs", []) for t in sorted((state.root / tdir).rglob("*.cpp")))

    def _dump_tu(tu: pathlib.Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run([clang_bin, *resolved_flags, "-Xclang", "-ast-dump=json", "-fsyntax-only", str(tu)], capture_output=True, text=True)

    it = iter(tu_files)
    limit = max(1, min(state.workers, len(tu_files)))
    pool = ThreadPoolExecutor(max_workers=limit)
    try:
        pending = {pool.submit(_dump_tu, tu): tu for _, tu in zip(range(limit), it)}
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for fut in done:
                tu = pending.pop(fut)
                ast_proc = fut.result()
                if ast_proc.returncode != 0:
                    sys.stderr.write(ast_proc.stderr)
                    return ast_proc.returncode
                _collect_ast_coverage(json.loads(ast_proc.stdout), state, str(tu))
                if (nxt := next(it, None)) is not None:
                    pending[pool.submit(_dump_tu, nxt)] = nxt
        return 0
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def run_doxygen_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Run Doxygen and verify XML validity plus Clang AST comment coverage.

    @satisfies REQ-VG-009-02
    """
    root = config.source_root
    build_dir = build_dir.resolve()
    dox_cfg = config.doxygen
    doxygen_dir = build_dir / "docs" / "doxygen"
    if doxygen_dir.exists():
        shutil.rmtree(doxygen_dir)
    doxygen_dir.mkdir(parents=True, exist_ok=True)

    rc, html_files, xml_files = _run_doxygen_tool(root, build_dir, doxygen_dir, dox_cfg)
    if rc != 0:
        return rc

    raw_workers = int(dox_cfg.get("workers", 0))
    workers = raw_workers if raw_workers > 0 else max(1, min(4, os.cpu_count() or 1))
    state = _AstCoverageState(root, list(dox_cfg.get("project_roots", [])), set(), {}, [], workers)
    clang_bin = str(dox_cfg.get("compiler", "/usr/bin/clang++"))
    clang_res_cache: list[str] = []
    for profile in dox_cfg.get("ast_profiles", []):
        rc = _run_ast_profile(profile, build_dir, clang_bin, state, clang_res_cache)
        if rc != 0:
            return rc

    if state.missing:
        print("Undocumented declarations found:", file=sys.stderr)
        for item in sorted(state.missing):
            print(f"  - {item}", file=sys.stderr)
        return 1

    summary = {
        "html_files": len(html_files),
        "xml_files": len(xml_files),
        "verified_declarations": len(state.seen),
        "by_kind": dict(sorted(state.counts.items())),
    }
    (doxygen_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"Doxygen check passed: {len(html_files)} HTML files, {len(xml_files)} XML files generated, "
        f"{len(state.seen)} declarations 100% documented."
    )
    return 0
