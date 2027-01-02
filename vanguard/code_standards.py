"""Clean Code and MISRA C++:2023 (with C++23 exemptions) checker for Python and C++23 projects."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import ast
import fnmatch
import json
import os
import pathlib
import re
import time
from typing import Any

from .clang_ast import run_clang_ast_analysis
from .code_standards_const import (
    _STATIC_STREAM_FILTER,
    StandardsFinding,
    _track_static_method_line,
    parse_clean_suppression,
)
from .code_standards_misra import (
    _build_clang_ast_options,
    _evaluate_clang_semantic_rules,
    _is_rule_exempt,
    _load_architecture_modules,
    analyse_cpp_misra_clang_ast,
    analyse_cpp_misra_lexical,
    analyse_cpp_namespaces_and_architecture,
    check_standalone_headers,
    discover_encapsulated_member_names,
    get_cpp23_exemption_catalogue,
    parse_cpp23_exemption,
    run_external_cpp_analysers,
    validate_cpp23_exemptions,
)
from .config import VanguardConfig
from .cpp_parser import (
    CppParsedUnit,
    extract_cpp_functions as _extract_cpp_functions,
    parse_cpp_source,
    strip_cpp_comments_and_strings as _strip_cpp_comments_and_strings,
)

_PY_DEAD_CODE_RE = re.compile(
    r"^\s*#\s*(?:def |class |return\b|if |elif |else:|for |while |try:|except\b|import |from \S+ import |[A-Za-z_][A-Za-z0-9_.]*\s*=[^=])"
)


_CPP_DEAD_CODE_RE = re.compile(
    r"^\s*//\s*(?:return\b|if\s*\(|for\s*\(|while\s*\(|switch\s*\(|std::|auto\s+\w+\s*=|\w[\w:<>]*\s+\w+\s*[=(].*;)"
)


_CPP_ASSIGN_EQ_RE = re.compile(r"(?<![=!<>+\-*/%&|^])=(?!=)")


_CPP_NON_ASSIGN_PREFIX_RE = re.compile(r"^\s*(?:#|if\s*\(|for\s*\(|while\s*\(|switch\s*\(|catch\s*\(|return\b|template\s*<|using\b|typedef\b)")


_CPP_DEFAULT_DELETE_RE = re.compile(r"=\s*(?:default|delete)\s*;")


_PY_NEST_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try, ast.Match)


_PY_BRANCH_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp)


_EXEMPT_PATH_DEFAULTS = ("**/build/**", "**/__pycache__/**", "**/.cache/**", "**/tests/**")


def _check_file_length(rel: str, lines: list[str], cap: int) -> list[StandardsFinding]:
    """Emit CC-009 when a source file exceeds its configured line limit without suppression.

    @satisfies REQ-VG-013-01
    """
    if cap <= 0 or len(lines) <= cap:
        return []
    head_first = lines[0] if lines else ""
    head_second = lines[1] if len(lines) > 1 else ""
    if parse_clean_suppression(head_first, head_second, "CC-009"):
        return []
    return [StandardsFinding(rel, 1, "CC-009", "clean_code", f"File length {len(lines)} exceeds limit {cap}.")]


def _python_cyclomatic_complexity(node: ast.AST) -> int:
    """Compute McCabe cyclomatic complexity for a Python function AST node.

    @satisfies REQ-VG-013-01
    """
    score = 1
    for child in ast.walk(node):
        if isinstance(child, _PY_BRANCH_NODES):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
        elif (
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name)
            and child.func.id in ("all", "any")
            and len(child.args) == 1
            and isinstance(child.args[0], (ast.Tuple, ast.List))
        ):
            score += max(0, len(child.args[0].elts) - 1)
    return score


def _python_max_nesting(node: ast.AST, depth: int = 0) -> int:
    """Compute maximum control-flow nesting depth inside a Python AST subtree.

    @satisfies REQ-VG-013-01
    """
    peak = depth
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        next_depth = depth + 1 if isinstance(child, _PY_NEST_NODES) else depth
        peak = max(peak, _python_max_nesting(child, next_depth))
    return peak


def _is_python_docstring_expr(stmt: ast.stmt | None) -> bool:
    """Return True when stmt is a standalone string literal docstring expression.

    @satisfies REQ-VG-013-01
    """
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _check_python_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    rel: str,
    lines: list[str],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check Clean Code limits and mutable defaults for one Python function AST node.

    @satisfies REQ-VG-013-01
    """
    findings: list[StandardsFinding] = []
    first = node.body[0] if node.body else None
    has_doc = _is_python_docstring_expr(first)
    body_start = node.body[1].lineno if has_doc and len(node.body) > 1 else getattr(first, "lineno", node.lineno)
    fn_len = max(0, (node.end_lineno or node.lineno) - body_start + 1)
    first_arg = node.args.args[0].arg if node.args.args else ""
    params = len(node.args.posonlyargs) + len(node.args.args) + len(node.args.kwonlyargs) - int(first_arg in ("self", "cls"))
    cur = lines[node.lineno - 1]
    prev = lines[node.lineno - 2] if node.lineno > 1 else ""
    specs = (
        ("CC-001", "py_max_function_lines", "Function length", fn_len),
        ("CC-002", "py_max_parameters", "Parameter count", params),
        ("CC-003", "py_max_nesting_depth", "Nesting depth", _python_max_nesting(node)),
        ("CC-004", "py_max_cyclomatic_complexity", "Cyclomatic complexity", _python_cyclomatic_complexity(node)),
    )
    for rule_id, key, label, val in specs:
        cap = int(cfg[key])
        if val > cap and not parse_clean_suppression(cur, prev, rule_id):
            findings.append(StandardsFinding(rel, node.lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{node.name}'."))
    defaults = (*node.args.defaults, *node.args.kw_defaults)
    has_mutable = any(isinstance(d, (ast.List, ast.Dict, ast.Set)) for d in defaults)
    if has_mutable and not parse_clean_suppression(cur, prev, "CC-007"):
        findings.append(StandardsFinding(rel, node.lineno, "CC-007", "clean_code", f"Mutable default argument in '{node.name}'."))
    return findings


def _check_python_except_handler(node: ast.ExceptHandler, rel: str, lines: list[str]) -> list[StandardsFinding]:
    """Flag bare except or silent pass exception handlers when unsuppressed.

    @satisfies REQ-VG-013-01
    """
    is_silent = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
    if node.type is not None and not is_silent:
        return []
    prev = lines[node.lineno - 2] if node.lineno > 1 else ""
    if parse_clean_suppression(lines[node.lineno - 1], prev, "CC-005"):
        return []
    return [StandardsFinding(rel, node.lineno, "CC-005", "clean_code", "Bare except or silent pass handler.")]


def _py_call_name(node: ast.Call) -> tuple[str, str]:
    """Return (qualifier, name) for a Python AST call expression.

    @satisfies REQ-VG-013-29
    """
    func = node.func
    if isinstance(func, ast.Name):
        return "", func.id
    if isinstance(func, ast.Attribute):
        qual = ast.unparse(func.value) if isinstance(func.value, (ast.Name, ast.Attribute)) else ""
        return qual, func.attr
    return "", ""


def _iter_python_scope_calls(scope: ast.AST) -> list[ast.Call]:
    """Collect Call nodes within one Python scope without descending into nested scopes.

    @satisfies REQ-VG-013-29
    """
    calls: list[ast.Call] = []
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(cur, ast.Call):
            calls.append(cur)
        stack.extend(ast.iter_child_nodes(cur))
    calls.sort(key=lambda c: (c.lineno, c.col_offset))
    return calls


def _check_python_network_call(node: ast.Call, rel: str, lines: list[str]) -> list[StandardsFinding]:
    """Flag unbounded Python urllib/http.client calls missing an explicit timeout.

    @satisfies REQ-VG-013-29
    """
    _, name = _py_call_name(node)
    if name not in {"urlretrieve", "urlopen", "HTTPConnection", "HTTPSConnection"}:
        return []
    prev = lines[node.lineno - 2] if node.lineno > 1 else ""
    if parse_clean_suppression(lines[node.lineno - 1], prev, "PY_UNBOUNDED_NETWORK_CALL"):
        return []
    if name == "urlretrieve":
        return [StandardsFinding(rel, node.lineno, "PY_UNBOUNDED_NETWORK_CALL", "security", "urlretrieve() has no timeout; use urlopen(..., timeout=...).")]
    pos_cap = 5 if name == "HTTPSConnection" else 3
    kw_timeout = next((kw.value for kw in node.keywords if kw.arg == "timeout"), None)
    has_kw = kw_timeout is not None and not (isinstance(kw_timeout, ast.Constant) and kw_timeout.value is None)
    if has_kw or len(node.args) >= pos_cap:
        return []
    return [StandardsFinding(rel, node.lineno, "PY_UNBOUNDED_NETWORK_CALL", "security", f"Network call '{name}()' requires an explicit non-None timeout.")]


def _module_imports_archive(tree: ast.Module) -> bool:
    """Return True when a Python module imports tarfile or zipfile.

    @satisfies REQ-VG-013-29
    """
    archive_mods = {"tarfile", "zipfile"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name.split(".", 1)[0] in archive_mods for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".", 1)[0] in archive_mods:
            return True
    return False


def _check_python_archive_scope(
    scope: ast.AST,
    rel: str,
    lines: list[str],
    uses_archive: bool = True,
) -> list[StandardsFinding]:
    """Flag archive extraction calls lacking path-traversal containment or safe data filter.

    @satisfies REQ-VG-013-29
    """
    if not uses_archive:
        return []
    calls = _iter_python_scope_calls(scope)
    names = {_py_call_name(c)[1] for c in calls}
    has_containment = bool(names & {"is_relative_to", "commonpath"})
    has_disk_write = bool(names & {"write_bytes", "write_text", "open", "copyfileobj"})
    findings: list[StandardsFinding] = []
    for call in (c for c in calls if isinstance(c.func, ast.Attribute)):
        _, name = _py_call_name(call)
        prev = lines[call.lineno - 2] if call.lineno > 1 else ""
        if parse_clean_suppression(lines[call.lineno - 1], prev, "PY_ARCHIVE_PATH_TRAVERSAL"):
            continue
        if name in {"extractall", "extract"}:
            flt_val = next((getattr(kw.value, "value", "custom") for kw in call.keywords if kw.arg == "filter"), None)
            if flt_val in {None, "fully_trusted"} and not has_containment:
                findings.append(StandardsFinding(rel, call.lineno, "PY_ARCHIVE_PATH_TRAVERSAL", "security", f"Archive '{name}()' lacks filter='data' or path containment check."))
        elif name == "extractfile" and has_disk_write and not has_containment:
            findings.append(StandardsFinding(rel, call.lineno, "PY_ARCHIVE_PATH_TRAVERSAL", "security", "Archive 'extractfile()' writes to disk without path containment check."))
    return findings


def analyse_python_clean_code(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check Python Clean Code metrics, error hygiene, mutable defaults, and dead code.

    @satisfies REQ-VG-013-01
    """
    rel = path.relative_to(source_root).as_posix()
    lines = path.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=rel)
    uses_arc = _module_imports_archive(tree)
    findings = _check_file_length(rel, lines, int(cfg.get("py_max_file_lines", 800)))
    findings.extend(_check_python_archive_scope(tree, rel, lines, uses_arc))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            findings.extend(_check_python_function(node, rel, lines, cfg))
            findings.extend(_check_python_archive_scope(node, rel, lines, uses_arc))
        if isinstance(node, ast.ClassDef):
            findings.extend(_check_python_archive_scope(node, rel, lines, uses_arc))
        if isinstance(node, ast.ExceptHandler):
            findings.extend(_check_python_except_handler(node, rel, lines))
        if isinstance(node, ast.Call):
            findings.extend(_check_python_network_call(node, rel, lines))
    run = 0
    dead_cap = int(cfg["max_commented_code_lines"])
    for idx, line in enumerate(lines, start=1):
        run = run + 1 if _PY_DEAD_CODE_RE.match(line) else 0
        prev = lines[idx - 2] if idx > 1 else ""
        if run == dead_cap and not parse_clean_suppression(line, prev, "CC-006"):
            findings.append(StandardsFinding(rel, idx, "CC-006", "clean_code", "Consecutive commented-out Python code lines detected."))
    return findings


def _extract_cpp_assignment_line(masked_line: str) -> tuple[int, int, str] | None:
    """Return (indent, eq_col, lhs_stripped) for a single C++23 assignment or declaration line.

    @satisfies REQ-VG-013-01
    """
    stripped = masked_line.strip()
    if not stripped or stripped.endswith(("{", "}", ":")) or "operator=" in stripped:
        return None
    if _CPP_NON_ASSIGN_PREFIX_RE.match(masked_line) or _CPP_DEFAULT_DELETE_RE.search(masked_line):
        return None
    match = _CPP_ASSIGN_EQ_RE.search(masked_line)
    if match is None:
        return None
    lhs = masked_line[: match.start()]
    lhs_stripped = lhs.rstrip()
    if not lhs_stripped or lhs.count("(") != lhs.count(")") or lhs.count("<") != lhs.count(">"):
        return None
    return len(masked_line) - len(masked_line.lstrip()), match.start(), lhs_stripped


def _check_cpp_assignment_alignment(
    rel: str,
    masked_lines: list[str],
    raw_lines: list[str],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Flag consecutive C++23 assignment runs whose '=' tokens do not align vertically.

    @satisfies REQ-VG-013-01
    """
    if not bool(cfg.get("enforce_assignment_alignment", True)):
        return []
    min_run = max(2, int(cfg.get("cpp_assignment_align_min_run", 3)))
    runs: list[list[tuple[int, int, str]]] = [[]]
    current_indent = -1
    for lineno, masked_line in enumerate(masked_lines, start=1):
        parsed = _extract_cpp_assignment_line(masked_line)
        if parsed is None:
            runs.append([])
            current_indent = -1
            continue
        if runs[-1] and parsed[0] != current_indent:
            runs.append([])
        current_indent = parsed[0]
        runs[-1].append((lineno, parsed[1], parsed[2]))

    findings: list[StandardsFinding] = []
    padded = ["", *raw_lines]
    for run in runs:
        if len(run) < min_run or len({eq_col for _, eq_col, _ in run}) == 1:
            continue
        expected_col = max(len(lhs_stripped) + 1 for _, _, lhs_stripped in run)
        for lineno, eq_col, _ in run:
            if eq_col != expected_col and not parse_clean_suppression(raw_lines[lineno - 1], padded[lineno - 1], "CC-008"):
                findings.append(
                    StandardsFinding(
                        rel,
                        lineno,
                        "CC-008",
                        "clean_code",
                        f"Align '=' at column {expected_col + 1} (found column {eq_col + 1}) in assignment sequence.",
                    )
                )
    return findings


def _check_cpp_function_metrics(
    rel: str,
    lines: list[str],
    functions: list[dict[str, Any]],
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check Clean Code caps for each extracted C++23 function metric entry.

    @satisfies REQ-VG-013-03
    """
    checks = (
        ("CC-001", "length", "cpp_max_function_lines", "Function length"),
        ("CC-002", "params", "cpp_max_parameters", "Parameter count"),
        ("CC-003", "nesting", "cpp_max_nesting_depth", "Nesting depth"),
        ("CC-004", "complexity", "cpp_max_cyclomatic_complexity", "Cyclomatic complexity"),
    )
    findings: list[StandardsFinding] = []
    line_count = len(lines)
    for fn in functions:
        lineno = int(fn["line"])
        cur = lines[lineno - 1] if 0 < lineno <= line_count else ""
        prev = lines[lineno - 2] if 1 < lineno <= line_count else ""
        for rule_id, field, key, label in checks:
            cap, val = int(cfg[key]), int(fn[field])
            if val > cap and not parse_clean_suppression(cur, prev, rule_id):
                findings.append(StandardsFinding(rel, lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{fn['name']}'."))
    return findings


def analyse_cpp_clean_code(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    *,
    parsed_unit: CppParsedUnit | None = None,
    raw_lines: list[str] | None = None,
) -> list[StandardsFinding]:
    """Check Clean Code metrics and commented-out code blocks in one C++23 file.

    @satisfies REQ-VG-013-01
    """
    rel = path.relative_to(source_root).as_posix()
    lines = raw_lines if raw_lines is not None else path.read_text(encoding="utf-8").splitlines()
    unit = parsed_unit if parsed_unit is not None else parse_cpp_source("\n".join(lines))
    findings = _check_file_length(rel, lines, int(cfg.get("cpp_max_file_lines", 800)))
    findings.extend(_check_cpp_function_metrics(rel, lines, _extract_cpp_functions(unit), cfg))
    run = 0
    dead_cap = int(cfg["max_commented_code_lines"])
    for idx, line in enumerate(lines, start=1):
        run = run + 1 if _CPP_DEAD_CODE_RE.match(line) else 0
        prev = lines[idx - 2] if idx > 1 else ""
        if run == dead_cap and not parse_clean_suppression(line, prev, "CC-006"):
            findings.append(StandardsFinding(rel, idx, "CC-006", "clean_code", "Consecutive commented-out C++ code lines detected."))
    findings.extend(_check_cpp_assignment_alignment(rel, list(unit.masked_lines), lines, cfg))
    return findings


def _resolve_misra_extra_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Extract opt-in MISRA correctness and waiver-cap configuration values.

    @satisfies REQ-VG-013-03
    """
    return {
        "forbid_void_cast_calls": bool(cfg.get("forbid_void_cast_calls", False)),
        "forbid_maybe_unused_call_discard": bool(cfg.get("forbid_maybe_unused_call_discard", False)),
        "forbid_sentinel_only_enum_check": bool(cfg.get("forbid_sentinel_only_enum_check", False)),
        "enforce_clang_thread_safety": bool(cfg.get("enforce_clang_thread_safety", False)),
        "forbid_overflow_prone_ceil_div": bool(cfg.get("forbid_overflow_prone_ceil_div", False)),
        "forbid_lossy_status_collapse": bool(cfg.get("forbid_lossy_status_collapse", False)),
        "status_collapse_enums": [str(e).strip() for e in cfg.get("status_collapse_enums", ()) if str(e).strip()],
        "forbid_inclusive_span_overflow": bool(cfg.get("forbid_inclusive_span_overflow", False)),
        "max_clean_allow_per_rule": {str(k).upper(): int(v) for k, v in dict(cfg.get("max_clean_allow_per_rule", {})).items()},
        "forbid_cross_module_field_mutation": bool(cfg.get("forbid_cross_module_field_mutation", False)),
        "encapsulated_types": [str(t).strip() for t in cfg.get("encapsulated_types", ()) if str(t).strip()],
    }


def resolve_code_standards_config(config: VanguardConfig) -> dict[str, Any]:
    """Merge [code_standards] manifest values with Vanguard's Clean Code and MISRA defaults.

    @satisfies REQ-VG-013-03
    """
    cfg = config.code_standards
    return {
        **_resolve_misra_extra_config(cfg),
        "python_roots": list(cfg.get("python_roots", [])),
        "cpp_roots": list(cfg.get("cpp_roots", [])),
        "include_dirs": list(cfg.get("include_dirs", ["include"])),
        "system_include_dirs": list(cfg.get("system_include_dirs", [])),
        "cpp_defines": list(cfg.get("cpp_defines", [])),
        "extra_clang_args": list(cfg.get("extra_clang_args", [])),
        "compile_commands": str(cfg.get("compile_commands", "")).strip(),
        "exclude_globs": tuple(str(g) for g in cfg.get("exclude_globs", _EXEMPT_PATH_DEFAULTS)),
        "py_max_file_lines": int(cfg.get("py_max_file_lines", 800)),
        "py_max_function_lines": int(cfg.get("py_max_function_lines", 50)),
        "py_max_parameters": int(cfg.get("py_max_parameters", 5)),
        "py_max_nesting_depth": int(cfg.get("py_max_nesting_depth", 4)),
        "py_max_cyclomatic_complexity": int(cfg.get("py_max_cyclomatic_complexity", 12)),
        "cpp_max_file_lines": int(cfg.get("cpp_max_file_lines", 800)),
        "cpp_max_function_lines": int(cfg.get("cpp_max_function_lines", 50)),
        "cpp_max_parameters": int(cfg.get("cpp_max_parameters", 5)),
        "cpp_max_nesting_depth": int(cfg.get("cpp_max_nesting_depth", 4)),
        "cpp_max_cyclomatic_complexity": int(cfg.get("cpp_max_cyclomatic_complexity", 12)),
        "max_commented_code_lines": int(cfg.get("max_commented_code_lines", 3)),
        "enforce_assignment_alignment": bool(cfg.get("enforce_assignment_alignment", True)),
        "cpp_assignment_align_min_run": int(cfg.get("cpp_assignment_align_min_run", 3)),
        "cpp_standard": str(cfg.get("cpp_standard", "c++23")),
        "clang_bin": str(cfg.get("clang_bin", "clang++")),
        "clang_timeout_s": float(cfg.get("clang_timeout_s", 30.0)),
        "clang_workers": int(cfg.get("clang_workers", 0)),
        "clang_max_json_mb": int(cfg.get("clang_max_json_mb", 1024)),
        "cache": bool(cfg.get("cache", False)),
        "clang_ast_backend": str(cfg.get("clang_ast_backend", "auto")).strip().lower() or "auto",
        "libclang_path": str(cfg.get("libclang_path", "")).strip(),
        "clang_max_memory_mb": int(cfg.get("clang_max_memory_mb", 0)),
        "require_clang_ast": bool(cfg.get("require_clang_ast", True)),
        "check_header_self_containment": bool(cfg.get("check_header_self_containment", False)),
        "fail_on_empty_inventory": bool(cfg.get("fail_on_empty_inventory", True)),
        "external_timeout_s": float(cfg.get("external_timeout_s", 60.0)),
        "use_clang_ast": bool(cfg.get("use_clang_ast", True)),
        "run_clang_tidy": bool(cfg.get("run_clang_tidy", False)),
        "run_cppcheck": bool(cfg.get("run_cppcheck", False)),
        "require_external_tools": bool(cfg.get("require_external_tools", False)),
        "extra_cpp23_features": list(cfg.get("extra_cpp23_features", [])),
        "enforce_in_sysml_verify": bool(cfg.get("enforce_in_sysml_verify", False)),
        "enforce_namespace_matches_directory": bool(cfg.get("enforce_namespace_matches_directory", True)),
        "namespace_root_prefix": str(cfg.get("namespace_root_prefix", "")).strip(": "),
        "namespace_strip_prefix": str(cfg.get("namespace_strip_prefix", "")).strip("/"),
        "forbid_unscanned_src_entrypoints": bool(cfg.get("forbid_unscanned_src_entrypoints", False)),
        "architecture_sysml": str(cfg.get("architecture_sysml", config.dag.get("sysml_file", ""))).strip(),
        "architecture_modules": [str(m).strip() for m in cfg.get("architecture_modules", ()) if str(m).strip()],
    }


def _collect_standards_files(
    source_root: pathlib.Path,
    roots: list[str],
    extensions: tuple[str, ...],
    exclude_globs: tuple[str, ...],
) -> list[pathlib.Path]:
    """Collect deduplicated source files under roots matching extensions and exclude globs.

    @satisfies REQ-VG-013-03
    """
    seen: set[pathlib.Path] = set()
    collected: list[pathlib.Path] = []
    for entry in roots:
        base = source_root / entry
        candidates = [base] if base.is_file() else (sorted(base.rglob("*")) if base.is_dir() else [])
        for path in candidates:
            if not path.is_file() or path.suffix not in extensions or path in seen:
                continue
            rel = path.relative_to(source_root).as_posix()
            if any(fnmatch.fnmatch(rel, pat) for pat in exclude_globs):
                continue
            seen.add(path)
            collected.append(path)
    return collected


def _check_clean_allow_caps(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    caps: dict[str, int],
) -> list[StandardsFinding]:
    """Enforce per-rule `clean-allow` suppression count ceilings across C++ files.

    @satisfies REQ-VG-013-03
    """
    if not caps:
        return []
    pat = re.compile(r"//\s*clean-allow\s*:\s*([^\n]+)", re.IGNORECASE)
    counts: dict[str, int] = {}
    for cpp_path in cpp_files:
        for line in cpp_path.read_text(encoding="utf-8").splitlines():
            match = pat.search(line)
            if match is None:
                continue
            for tok in re.split(r"[,;\s]+", match.group(1)):
                rule = tok.strip().upper()
                if rule:
                    counts[rule] = counts.get(rule, 0) + 1
    root_label = source_root.name or "."
    return [
        StandardsFinding(root_label, 1, "CC-WAIVER-CAP", "clean_code", f"clean-allow count for {rule} is {counts.get(rule, 0)}, exceeding cap {limit}.")
        for rule, limit in sorted(caps.items())
        if counts.get(rule, 0) > limit
    ]


def _path_in_configured_roots(path: pathlib.Path, source_root: pathlib.Path, roots: list[str]) -> bool:
    """Return True when path resides inside at least one configured relative root directory.

    @satisfies REQ-VG-042
    """
    resolved = path.resolve()
    for root_rel in roots:
        base = (source_root / str(root_rel)).resolve()
        if resolved == base or base in resolved.parents:
            return True
    return False


def _missing_src_gate_names(path: pathlib.Path, config: VanguardConfig) -> list[str]:
    """Return configured verification gates that omit a src/ entrypoint file.

    @satisfies REQ-VG-042
    """
    missing: list[str] = []
    fmt_targets = [str(t.get("dir", "")) for t in config.format.get("targets", []) if isinstance(t, dict)]
    if fmt_targets and not _path_in_configured_roots(path, config.source_root, fmt_targets):
        missing.append("format.targets")
    ste_targets = [str(t.get("dir", "")) for t in config.ste100.get("comment_targets", []) if isinstance(t, dict)]
    if ste_targets and not _path_in_configured_roots(path, config.source_root, ste_targets):
        missing.append("ste100.comment_targets")
    dox_roots = [str(r) for r in config.section("doxygen").get("project_roots", [])]
    if dox_roots and not _path_in_configured_roots(path, config.source_root, dox_roots):
        missing.append("doxygen.project_roots")
    return missing


def _check_unscanned_src_entrypoints(
    source_root: pathlib.Path,
    scanned_cpp: list[pathlib.Path],
    cfg: dict[str, Any],
    config: VanguardConfig | None = None,
) -> list[StandardsFinding]:
    """Flag C and C++ entrypoints under src/ excluded from code_standards or sibling gates.

    @satisfies REQ-VG-042
    """
    if not bool(cfg.get("forbid_unscanned_src_entrypoints", False)):
        return []
    src_dir = source_root / "src"
    if not src_dir.is_dir():
        return []
    scanned_set = {p.resolve() for p in scanned_cpp}
    exclude_globs: tuple[str, ...] = cfg["exclude_globs"]
    findings: list[StandardsFinding] = []
    for path in sorted(src_dir.rglob("*")):
        if not path.is_file() or path.suffix not in (".c", ".cc", ".cpp", ".cxx"):
            continue
        rel = path.relative_to(source_root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) for pat in exclude_globs):
            continue
        if path.resolve() not in scanned_set:
            findings.append(
                StandardsFinding(
                    rel,
                    1,
                    "UNSCANNED_SRC_ENTRYPOINTS",
                    "inventory",
                    f"Source entrypoint '{rel}' under src/ is excluded from code_standards cpp_roots.",
                )
            )
        if config is not None:
            for gate_name in _missing_src_gate_names(path, config):
                findings.append(
                    StandardsFinding(
                        rel,
                        1,
                        "UNSCANNED_SRC_ENTRYPOINTS",
                        "inventory",
                        f"Source entrypoint '{rel}' under src/ is excluded from {gate_name}.",
                    )
                )
    return findings


def _analyse_single_cpp_lexical(
    args: tuple[pathlib.Path, pathlib.Path, dict[str, Any], set[str]],
) -> tuple[str, list[StandardsFinding], dict[int, set[str]], int]:
    """Run Clean Code, namespace, and lexical MISRA analysis for one C++ file.

    @satisfies REQ-VG-013-03
    """
    cpp_path, source_root, cfg, arch_modules = args
    raw_text = cpp_path.read_text(encoding="utf-8")
    raw_lines, unit = raw_text.splitlines(), parse_cpp_source(raw_text)
    file_findings = analyse_cpp_clean_code(cpp_path, source_root, cfg, parsed_unit=unit, raw_lines=raw_lines)
    if cfg["enforce_namespace_matches_directory"]:
        file_findings.extend(analyse_cpp_namespaces_and_architecture(cpp_path, source_root, cfg, arch_modules, parsed_unit=unit))
    misra_hits, exempt_map, count = analyse_cpp_misra_lexical(cpp_path, source_root, cfg, parsed_unit=unit, raw_lines=raw_lines)
    file_findings.extend(misra_hits)
    return cpp_path.relative_to(source_root).as_posix(), file_findings, exempt_map, count


def _run_cpp_lexical_batch(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    arch_modules: set[str],
) -> tuple[list[StandardsFinding], dict[str, dict[int, set[str]]], int]:
    """Execute C++ Clean Code and lexical MISRA checks across a bounded worker pool.

    @satisfies REQ-VG-013-03
    """
    cpp_jobs = [(p, source_root, cfg, arch_modules) for p in cpp_files]
    lex_workers = min(8, int(cfg["clang_workers"]) or (os.cpu_count() or 1))
    results = []
    if len(cpp_jobs) >= 32 and lex_workers > 1:
        try:
            with ProcessPoolExecutor(max_workers=lex_workers) as pool:
                results = list(pool.map(_analyse_single_cpp_lexical, cpp_jobs, chunksize=8))
        except (OSError, PermissionError):
            results = []
    if not results:
        results = [_analyse_single_cpp_lexical(j) for j in cpp_jobs]
    findings: list[StandardsFinding] = []
    exemptions: dict[str, dict[int, set[str]]] = {}
    exempt_count = 0
    for rel, file_hits, exempt_map, count in results:
        findings.extend(file_hits)
        exemptions[rel] = exempt_map
        exempt_count += count
    return findings, exemptions, exempt_count


def evaluate_code_standards(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Evaluate Python Clean Code and C++23 Clean Code/MISRA rules across configured roots.

    @satisfies REQ-VG-013-03
    """
    t_total = time.perf_counter()
    cfg = resolve_code_standards_config(config)
    py_files = _collect_standards_files(config.source_root, cfg["python_roots"], (".py",), cfg["exclude_globs"])
    cpp_files = _collect_standards_files(config.source_root, cfg["cpp_roots"], (".h", ".hh", ".hpp", ".hxx", ".c", ".cc", ".cpp", ".cxx"), cfg["exclude_globs"])
    if cfg.get("forbid_cross_module_field_mutation") and cfg.get("encapsulated_types"):
        cfg["encapsulated_member_names"] = discover_encapsulated_member_names(cpp_files, tuple(cfg["encapsulated_types"]))
    findings: list[StandardsFinding] = _check_unscanned_src_entrypoints(config.source_root, cpp_files, cfg, config)
    if cfg["fail_on_empty_inventory"]:
        for key, files, label in (("python_roots", py_files, "Python"), ("cpp_roots", cpp_files, "C++")):
            if cfg[key] and not files:
                findings.append(StandardsFinding(".", 1, "INVENTORY-EMPTY", "inventory", f"Configured {key} resolved to zero {label} files."))
    t_py = time.perf_counter()
    for py_path in py_files:
        findings.extend(analyse_python_clean_code(py_path, config.source_root, cfg))
    py_s, t_cpp = time.perf_counter() - t_py, time.perf_counter()
    cpp_hits, exemptions_by_file, exempt_count = _run_cpp_lexical_batch(cpp_files, config.source_root, cfg, _load_architecture_modules(config.source_root, cfg))
    findings.extend(cpp_hits)
    cpp_s, t_ast, ast_coverage = time.perf_counter() - t_cpp, time.perf_counter(), {}
    if cfg["use_clang_ast"]:
        shared = {
            "opts": _build_clang_ast_options(cfg), "exemptions_by_file": exemptions_by_file,
            "evaluator": _evaluate_clang_semantic_rules, "stream_observer": _track_static_method_line,
            "stream_filter": _STATIC_STREAM_FILTER, "is_exempt": _is_rule_exempt,
        }
        raw_ast, ast_coverage = run_clang_ast_analysis(cpp_files, config.source_root, build_dir, shared)
        if bool(cfg.get("check_header_self_containment", False)):
            extra_hdr = check_standalone_headers(cpp_files, config.source_root, build_dir, cfg)
            ast_coverage["ast_errors"] = int(ast_coverage.get("ast_errors", 0)) + len(extra_hdr)
            raw_ast = sorted({*raw_ast, *extra_hdr}, key=lambda item: (item[0], item[1], item[2], item[4]))
        findings.extend(StandardsFinding(*item) for item in raw_ast)
    ast_s, t_ext = time.perf_counter() - t_ast, time.perf_counter()
    findings.extend(_check_clean_allow_caps(cpp_files, config.source_root, cfg["max_clean_allow_per_rule"]))
    findings.extend(run_external_cpp_analysers(cpp_files, config.source_root, build_dir, cfg))
    timings = {"python_s": round(py_s, 4), "cpp_parse_and_lexical_s": round(cpp_s, 4), "clang_ast_s": round(ast_s, 4), "external_s": round(time.perf_counter() - t_ext, 4), "total_s": round(time.perf_counter() - t_total, 4)}
    return {"status": "PASS" if not findings else "FAIL", "python_files": len(py_files), "cpp_files": len(cpp_files), "cpp23_exemptions_audited": exempt_count, "findings": [f.__dict__ for f in findings], "ast_coverage": ast_coverage, "phase_timings_s": timings}


def run_code_standards_check(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    *,
    json_out: pathlib.Path | None = None,
) -> int:
    """Execute Clean Code and MISRA C++:2023 checks with fail-closed exit status.

    @satisfies REQ-VG-013-03
    """
    report = evaluate_code_standards(config, build_dir)
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(format_standards_summary(report))
    for item in report["findings"]:
        print(f"  [{item['rule_id']}] {item['file']}:{item['line']}: {item['message']}")
    return 0 if report["status"] == "PASS" else 1


def format_standards_summary(report: dict[str, Any]) -> str:
    """Format a concise single-line summary for a code standards verdict.

    @satisfies REQ-VG-013-03
    """
    return (
        f"[{report['status']}] Code standards check: "
        f"python={report['python_files']}, cpp={report['cpp_files']}, "
        f"cpp23_exemptions={report['cpp23_exemptions_audited']}, "
        f"findings={len(report['findings'])}"
    )

