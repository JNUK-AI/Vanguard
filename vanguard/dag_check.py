"""Module include DAG checker and reusable-library isolation checker."""

from __future__ import annotations

import ast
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

    @satisfies REQ-VG-007-01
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

    @satisfies REQ-VG-007-01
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

    @satisfies REQ-VG-007-01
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


_PART_DEF_BLOCK_RE = re.compile(r"\bpart\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{([^{}]*)\}", re.DOTALL)
_PART_PORT_RE = re.compile(r"\bport\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(~?[A-Za-z_][A-Za-z0-9_]*)\s*;")
_PART_INST_RE = re.compile(r"\bpart\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*;")
_PORT_LINK_RE = re.compile(
    r"\b(?:connect|flow|interface)\s+([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)"
    r"\s+(?:to|from)\s+([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)\s*;"
)


def _strip_sysml_comments(text: str) -> str:
    """Strip SysML line and block comments before structural port parsing.

    @satisfies REQ-VG-007-02
    """
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.DOTALL)


def _check_composition_bindings(
    sysml_rel: str,
    comp_name: str,
    body: str,
    part_ports: dict[str, dict[str, str]],
) -> list[str]:
    """Check one composition block for undefined, mismatched, or unconnected ports.

    @satisfies REQ-VG-007-02
    """
    inst_types = {m.group(1): m.group(2) for m in _PART_INST_RE.finditer(body)}
    bound: set[str] = set()
    findings: list[str] = []
    for link in _PORT_LINK_RE.finditer(body):
        ep_a, ep_b = link.group(1), link.group(2)
        bound.update((ep_a, ep_b))
        inst_a, port_a = ep_a.split(".", 1)
        inst_b, port_b = ep_b.split(".", 1)
        type_a = part_ports.get(inst_types.get(inst_a, ""), {}).get(port_a)
        type_b = part_ports.get(inst_types.get(inst_b, ""), {}).get(port_b)
        if type_a is None or type_b is None:
            findings.append(f"UNCONNECTED_PORTS: {sysml_rel}: {comp_name} binds unknown port '{ep_a}' -> '{ep_b}'")
        elif type_a.lstrip("~") != type_b.lstrip("~"):
            findings.append(
                f"UNCONNECTED_PORTS: {sysml_rel}: {comp_name} port type mismatch "
                f"'{ep_a}' ({type_a}) vs '{ep_b}' ({type_b})"
            )
    for inst, def_name in sorted(inst_types.items()):
        for port_name in sorted(part_ports.get(def_name, {})):
            ep = f"{inst}.{port_name}"
            if ep not in bound:
                findings.append(f"UNCONNECTED_PORTS: {sysml_rel}: {comp_name} leaves port '{ep}' unconnected")
    return findings


def _validate_port_bindings(sysml_rel: str, text: str) -> list[str]:
    """Validate that every composed module port is bound with matching base port types.

    @satisfies REQ-VG-007-02
    """
    clean = _strip_sysml_comments(text)
    part_ports: dict[str, dict[str, str]] = {}
    compositions: list[tuple[str, str]] = []
    for match in _PART_DEF_BLOCK_RE.finditer(clean):
        def_name, body = match.group(1), match.group(2)
        ports = {m.group(1): m.group(2) for m in _PART_PORT_RE.finditer(body)}
        if ports:
            part_ports[def_name] = ports
        if _PORT_LINK_RE.search(body):
            compositions.append((def_name, body))
    if not part_ports:
        if not re.search(r"\b(?:connect|flow|interface)\b", clean):
            return [f"UNCONNECTED_PORTS: {sysml_rel} declares port defs with zero connect/flow/interface bindings"]
        return []
    if not compositions:
        return [f"UNCONNECTED_PORTS: {sysml_rel} declares port defs with zero connect/flow/interface bindings"]
    findings: list[str] = []
    for comp_name, body in compositions:
        findings.extend(_check_composition_bindings(sysml_rel, comp_name, body, part_ports))
    return findings


def _check_dag_completeness(
    root: pathlib.Path,
    dag_cfg: dict[str, Any],
    allowed: dict[str, set[str]],
    observed: dict[str, set[str]],
) -> list[str]:
    """Flag unused declared DAG edges and unconnected or mismatched SysML ports when opted in.

    @satisfies REQ-VG-007-02
    """
    findings: list[str] = []
    if bool(dag_cfg.get("forbid_unused_dag_edges", False)):
        for src in sorted(allowed):
            for dep in sorted(allowed[src]):
                if dep not in observed.get(src, set()):
                    findings.append(f"UNUSED_DAG_EDGE: declared edge '{src}' -> '{dep}' has zero matching includes")
    if bool(dag_cfg.get("forbid_unconnected_ports", False)):
        sysml_rel = str(dag_cfg["sysml_file"])
        text = (root / sysml_rel).read_text(encoding="utf-8")
        has_ports = bool(re.search(r"\bport\s+def\s+", text))
        if has_ports:
            findings.extend(_validate_port_bindings(sysml_rel, text))
    return findings


def _check_module_dag(root: pathlib.Path, dag_cfg: dict[str, Any]) -> list[str]:
    """Scan configured source roots for module include DAG violations.

    @satisfies REQ-VG-007-01
    """
    spec_name = str(dag_cfg.get("spec_name", "ModuleDagSpec"))
    allowed = load_allowed_edges(root / str(dag_cfg["sysml_file"]), spec_name)
    inc_re = re.compile(str(dag_cfg.get("include_regex", r'^\s*#\s*include\s+"([^/]+)/[^"]+"')))
    mod_re = re.compile(str(dag_cfg.get("module_path_regex", r"(?:^|/)(?:include|src)/([a-z0-9_]+)/")))
    exts = set(dag_cfg.get("extensions", [".hpp", ".cpp"]))
    violations = _find_dag_cycles(allowed)
    observed: dict[str, set[str]] = {}
    for scan_root in dag_cfg.get("scan_roots", ["include", "src"]):
        base = root / scan_root
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix not in exts:
                continue
            rel_str = str(path.relative_to(root)).replace("\\", "/")
            mm = mod_re.search(rel_str)
            if not mm:
                continue
            src_mod = mm.group(1)
            if src_mod not in allowed:
                violations.append(f"Unknown module '{src_mod}' in {rel_str}")
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                im = inc_re.match(line)
                if im and im.group(1) != src_mod and im.group(1) in allowed[src_mod]:
                    observed.setdefault(src_mod, set()).add(im.group(1))
            violations.extend(_check_file_dependencies(path, rel_str, src_mod, allowed, inc_re))
    violations.extend(_check_dag_completeness(root, dag_cfg, allowed, observed))
    return violations


def _find_dag_cycles(allowed: dict[str, set[str]]) -> list[str]:
    """Detect cycles in the declared module dependency graph.

    @satisfies REQ-VG-007-01
    """
    colour: dict[str, int] = {}
    violations: list[str] = []

    def _visit(node: str, stack: list[str]) -> None:
        colour[node] = 1
        for dep in sorted(allowed.get(node, ())):
            if colour.get(dep, 0) == 1:
                cycle = " -> ".join([*stack[stack.index(dep) :], dep])
                violations.append(f"Cycle in ModuleDagSpec: {cycle}")
            elif colour.get(dep, 0) == 0 and dep in allowed:
                _visit(dep, [*stack, dep])
        colour[node] = 2

    for mod in sorted(allowed):
        if colour.get(mod, 0) == 0:
            _visit(mod, [mod])
    return violations


def _extract_python_imports(path: pathlib.Path, pkg_name: str) -> list[tuple[int, str]]:
    """Return intra-package (lineno, module) imports from a Python source file.

    @satisfies REQ-VG-007-02
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imports: list[tuple[int, str]] = []
    prefix = f"{pkg_name}."
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.level == 1:
                imports.append((node.lineno, node.module.split(".", 1)[0]))
            elif node.level == 0 and node.module.startswith(prefix):
                imports.append((node.lineno, node.module[len(prefix) :].split(".", 1)[0]))
            continue
        if not isinstance(node, ast.Import):
            continue
        for alias in node.names:
            if alias.name.startswith(prefix):
                imports.append((node.lineno, alias.name[len(prefix) :].split(".", 1)[0]))
    return imports


def _check_python_import_dag(root: pathlib.Path, dag_cfg: dict[str, Any]) -> list[str]:
    """Scan a configured Python package for intra-package import DAG violations.

    @satisfies REQ-VG-007-02
    """
    pkg_rel = str(dag_cfg["python_package"]).strip().strip("/")
    spec_name = str(dag_cfg.get("spec_name", "ModuleDagSpec"))
    allowed = load_allowed_edges(root / str(dag_cfg["sysml_file"]), spec_name)
    violations = _find_dag_cycles(allowed)
    pkg_dir = root / pkg_rel
    if not pkg_dir.is_dir():
        return [*violations, f"Missing Python package directory: {pkg_rel}"]
    pkg_name = pkg_dir.name
    for path in sorted(pkg_dir.rglob("*.py")):
        if "__pycache__" in path.parts or path.stem == "__init__":
            continue
        rel_str = path.relative_to(root).as_posix()
        src_mod = path.stem
        if src_mod not in allowed:
            violations.append(f"Unknown Python module '{src_mod}' in {rel_str}")
            continue
        for lineno, dst_mod in _extract_python_imports(path, pkg_name):
            if dst_mod != src_mod and dst_mod not in allowed[src_mod]:
                violations.append(f"{rel_str}:{lineno}: disallowed Python import '{src_mod}' -> '{dst_mod}'")
    return violations


def run_dag_check(config: VanguardConfig) -> int:
    """Run configured module DAG and reusable-library isolation checks.

    @satisfies REQ-VG-007-01
    """
    root = config.source_root
    dag_cfg = config.dag
    violations: list[str] = []

    if dag_cfg.get("sysml_file") and dag_cfg.get("python_package"):
        violations.extend(_check_python_import_dag(root, dag_cfg))
    elif dag_cfg.get("sysml_file"):
        violations.extend(_check_module_dag(root, dag_cfg))

    raw_iso = dag_cfg.get("library_isolation")
    iso_entries = [raw_iso] if isinstance(raw_iso, dict) else (raw_iso if isinstance(raw_iso, list) else [])
    for iso_cfg in iso_entries:
        if not isinstance(iso_cfg, dict):
            continue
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
