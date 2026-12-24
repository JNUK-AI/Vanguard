"""Module include DAG checker and reusable-library isolation checker."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig

INCLUDE_RE = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', flags=re.MULTILINE)
DAG_SPEC_RE = re.compile(r"\bpart\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{(.*?)\n\s*\}", re.DOTALL)
DAG_ATTR_RE = re.compile(r'^\s*attribute\s+([a-z0-9_]+)Deps\s*:\s*String\s*=\s*"([^"]*)"\s*;', re.MULTILINE)


def load_allowed_edges(sysml_path: pathlib.Path, spec_name: str = "ModuleDagSpec") -> dict[str, set[str]]:
    """Parse allowed module dependency edges from a SysML v2 part def.

    @satisfies REQ-VG-007
    """
    if not sysml_path.is_file():
        raise RuntimeError(f"Missing SysML DAG model: {sysml_path}")
    text = sysml_path.read_text(encoding="utf-8")
    for match in DAG_SPEC_RE.finditer(text):
        if match.group(1) == spec_name:
            edges: dict[str, set[str]] = {}
            for m in DAG_ATTR_RE.finditer(match.group(2)):
                deps = {d.strip() for d in m.group(2).split(",") if d.strip()}
                edges[m.group(1)] = deps
            if not edges:
                raise RuntimeError(f"{spec_name} contains no module dependency attributes")
            return edges
    raise RuntimeError(f"Missing 'part def {spec_name}' in {sysml_path}")


def check_library_isolation(
    root: pathlib.Path,
    lib_dir_rel: str,
    forbidden_prefixes: list[str],
    forbidden_substrings: list[str],
    extensions: set[str],
) -> list[str]:
    """Verify reusable sub-libraries do not include forbidden application headers.

    @satisfies REQ-VG-007
    """
    base = root / lib_dir_rel
    if not base.exists():
        return []
    violations: list[str] = []
    for path in sorted(base.rglob("*")):
        if not path.is_file() or path.suffix not in extensions:
            continue
        text = path.read_text(encoding="utf-8")
        for inc in INCLUDE_RE.findall(text):
            norm = inc.replace("\\", "/")
            if norm.startswith(tuple(forbidden_prefixes)) or any(sub in norm for sub in forbidden_substrings):
                violations.append(f"{path.relative_to(root)}: forbidden library include '{inc}'")
    return violations


def _check_file_dependencies(
    path: pathlib.Path,
    rel_str: str,
    src_mod: str,
    allowed: dict[str, set[str]],
    inc_re: re.Pattern[str],
) -> list[str]:
    """Check #include directives in a single source file against allowed module edges.

    @satisfies REQ-VG-007
    """
    violations: list[str] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        im = inc_re.match(line)
        if not im:
            continue
        dst_mod = im.group(1)
        if dst_mod != src_mod and dst_mod not in allowed[src_mod]:
            violations.append(f"{rel_str}:{lineno}: disallowed dependency '{src_mod}' -> '{dst_mod}'")
    return violations


def _check_module_dag(root: pathlib.Path, dag_cfg: dict[str, Any]) -> list[str]:
    """Scan configured source roots for module include DAG violations.

    @satisfies REQ-VG-007
    """
    spec_name = str(dag_cfg.get("spec_name", "ModuleDagSpec"))
    allowed = load_allowed_edges(root / str(dag_cfg["sysml_file"]), spec_name)
    inc_re = re.compile(str(dag_cfg.get("include_regex", r'^\s*#\s*include\s+"([^/]+)/[^"]+"')))
    mod_re = re.compile(str(dag_cfg.get("module_path_regex", r"(?:^|/)(?:include|src)/([a-z0-9_]+)/")))
    violations: list[str] = []
    for scan_root in dag_cfg.get("scan_roots", ["include", "src"]):
        base = root / scan_root
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in {".hpp", ".cpp"}:
                continue
            rel_str = str(path.relative_to(root)).replace("\\", "/")
            mm = mod_re.search(rel_str)
            if not mm:
                continue
            src_mod = mm.group(1)
            if src_mod not in allowed:
                violations.append(f"Unknown module '{src_mod}' in {rel_str}")
                continue
            violations.extend(_check_file_dependencies(path, rel_str, src_mod, allowed, inc_re))
    return violations


def run_dag_check(config: VanguardConfig) -> int:
    """Run configured module DAG and reusable-library isolation checks.

    @satisfies REQ-VG-007
    """
    root = config.source_root
    dag_cfg = config.dag
    violations: list[str] = []

    if dag_cfg.get("sysml_file"):
        violations.extend(_check_module_dag(root, dag_cfg))

    iso_cfg = dag_cfg.get("library_isolation")
    if isinstance(iso_cfg, dict):
        exts = set(iso_cfg.get("extensions", [".h", ".hpp", ".cpp", ".cc", ".cl"]))
        violations.extend(
            check_library_isolation(
                root,
                str(iso_cfg.get("lib_dir", "lib")),
                list(iso_cfg.get("forbidden_prefixes", ["include/", "src/"])),
                list(iso_cfg.get("forbidden_substrings", ["/include/", "/src/"])),
                exts,
            )
        )

    if violations:
        for v in violations:
            print(f"[DAG VIOLATION] {v}", file=sys.stderr)
        return 1

    print("[PASS] DAG and library isolation check passed.")
    return 0
