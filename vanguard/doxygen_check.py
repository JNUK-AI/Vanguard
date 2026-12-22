"""Doxygen generation and Clang JSON-AST 100% declaration comment coverage."""

from __future__ import annotations

import json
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


def _extract_explicit_file(node: dict[str, Any]) -> str | None:
    """Implement _extract_explicit_file.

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
    """Implement _resolve_node_line.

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
    """Implement _has_full_comment.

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
    """Implement _is_project_file.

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


def _collect_ast_coverage(
    node: dict[str, Any],
    root: pathlib.Path,
    project_roots: list[str],
    current_file: str | None,
    seen: set[tuple[str, int, str, str]],
    counts: dict[str, int],
    missing: list[str],
) -> str | None:
    """Implement _collect_ast_coverage.

    @satisfies REQ-VG-009-02
    """
    kind = node.get("kind", "")
    explicit = _extract_explicit_file(node)
    if explicit is not None:
        current_file = explicit

    if kind in ("TranslationUnitDecl", "NamespaceDecl", "LinkageSpecDecl"):
        child_file = current_file
        for child in node.get("inner", ()):
            child_file = _collect_ast_coverage(child, root, project_roots, child_file, seen, counts, missing)
        return child_file

    if kind in TARGET_DECL_KINDS:
        if node.get("isImplicit", False):
            return current_file
        if kind in ("CXXRecordDecl", "EnumDecl") and not node.get("completeDefinition", False):
            return current_file
        if kind == "ClassTemplateSpecializationDecl":  # uk-compat
            return current_file

        if _is_project_file(current_file, root, project_roots):
            name = node.get("name", "<anonymous>")
            line = _resolve_node_line(node)
            if line > 0:
                rel_file = str(pathlib.Path(current_file).resolve().relative_to(root))
                key = (rel_file, line, kind, name)
                if key not in seen:
                    seen.add(key)
                    counts[kind] = counts.get(kind, 0) + 1
                    if not _has_full_comment(node):
                        missing.append(f"{rel_file}:{line}: {kind} {name}")

        child_file = current_file
        if kind in ("CXXRecordDecl", "EnumDecl"):
            for child in node.get("inner", ()):
                child_file = _collect_ast_coverage(child, root, project_roots, child_file, seen, counts, missing)
        elif kind == "ClassTemplateDecl":
            for child in node.get("inner", ()):
                if child.get("kind") == "CXXRecordDecl":
                    for member in child.get("inner", ()):
                        child_file = _collect_ast_coverage(
                            member, root, project_roots, child_file, seen, counts, missing
                        )
        return child_file

    child_file = current_file
    for child in node.get("inner", ()):
        if child.get("kind") in (
            "NamespaceDecl",
            "LinkageSpecDecl",
            "CXXRecordDecl",
            "EnumDecl",
            "ClassTemplateDecl",
            "FunctionTemplateDecl",
        ):
            child_file = _collect_ast_coverage(child, root, project_roots, child_file, seen, counts, missing)
    return child_file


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

    doxyfile_name = str(dox_cfg.get("doxyfile", "Doxyfile"))
    doxyfile = build_dir / doxyfile_name
    if not doxyfile.exists():
        alt = root / doxyfile_name
        if alt.exists():
            doxyfile = alt
        else:
            print(f"Missing configured Doxyfile at {doxyfile}", file=sys.stderr)
            return 1

    doxygen_bin = str(dox_cfg.get("doxygen_bin", "/usr/bin/doxygen"))
    dox_proc = subprocess.run([doxygen_bin, str(doxyfile)], capture_output=True, text=True)
    if dox_proc.returncode != 0:
        sys.stderr.write(dox_proc.stdout)
        sys.stderr.write(dox_proc.stderr)
        return dox_proc.returncode

    html_root = doxygen_dir / "html"
    xml_root = doxygen_dir / "xml"
    if not (html_root / "index.html").exists():
        print(f"Missing Doxygen index.html at {html_root / 'index.html'}", file=sys.stderr)
        return 1
    if not (xml_root / "index.xml").exists():
        print(f"Missing Doxygen index.xml at {xml_root / 'index.xml'}", file=sys.stderr)
        return 1

    html_files = sorted(html_root.rglob("*.html"))
    xml_files = sorted(xml_root.rglob("*.xml"))
    if not html_files or not xml_files:
        print("Doxygen generated zero HTML or XML files.", file=sys.stderr)
        return 1

    for xf in xml_files:
        ET.parse(xf)

    project_roots = list(dox_cfg.get("project_roots", []))
    clang_bin = str(dox_cfg.get("compiler", "/usr/bin/clang++"))
    clang_res: str | None = None

    seen: set[tuple[str, int, str, str]] = set()
    counts: dict[str, int] = {}
    missing: list[str] = []

    for profile in dox_cfg.get("ast_profiles", []):
        raw_flags = list(profile.get("flags", []))
        resolved_flags: list[str] = []
        for flag in raw_flags:
            if "{clang_resource_dir}" in flag:
                if clang_res is None:
                    clang_res = subprocess.run(
                        [clang_bin, "-print-resource-dir"], text=True, capture_output=True, check=True
                    ).stdout.strip()
                flag = flag.replace("{clang_resource_dir}", clang_res)
            flag = flag.replace("{source_root}", str(root))
            resolved_flags.append(flag)

        tu_files: list[pathlib.Path] = []
        umbrella_dirs = list(profile.get("umbrella_header_dirs", []))
        if umbrella_dirs:
            headers: list[pathlib.Path] = []
            for hdir in umbrella_dirs:
                base = root / hdir
                if base.exists():
                    headers.extend(sorted(base.rglob("*.hpp")))
            umbrella_name = f"doxygen_umbrella_{profile.get('name', 'default')}.cpp"
            if profile.get("name", "core") == "core":
                umbrella_name = "doxygen_umbrella.cpp"
            umbrella_path = build_dir / umbrella_name
            umbrella_path.write_text("".join(f'#include "{h.resolve()}"\n' for h in headers), encoding="utf-8")
            tu_files.append(umbrella_path)

        for tdir in profile.get("tu_dirs", []):
            base = root / tdir
            if base.exists():
                tu_files.extend(sorted(base.rglob("*.cpp")))

        for tu in tu_files:
            ast_cmd = [clang_bin, *resolved_flags, "-Xclang", "-ast-dump=json", "-fsyntax-only", str(tu)]
            ast_proc = subprocess.run(ast_cmd, capture_output=True, text=True)
            if ast_proc.returncode != 0:
                sys.stderr.write(ast_proc.stderr)
                return ast_proc.returncode
            ast_root = json.loads(ast_proc.stdout)
            _collect_ast_coverage(ast_root, root, project_roots, str(tu), seen, counts, missing)

    if missing:
        print("Undocumented declarations found:", file=sys.stderr)
        for item in sorted(missing):
            print(f"  - {item}", file=sys.stderr)
        return 1

    summary = {
        "html_files": len(html_files),
        "xml_files": len(xml_files),
        "verified_declarations": len(seen),
        "by_kind": dict(sorted(counts.items())),
    }
    (doxygen_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"Doxygen check passed: {len(html_files)} HTML files, {len(xml_files)} XML files generated, "
        f"{len(seen)} declarations 100% documented."
    )
    return 0
