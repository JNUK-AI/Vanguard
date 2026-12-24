"""Clean Code and MISRA C++:2023 (with C++23 exemptions) checker for Python and C++23 projects."""

from __future__ import annotations

import ast
from dataclasses import dataclass
import fnmatch
import json
import pathlib
import re
import shutil
import subprocess
import time
from typing import Any

from .clang_ast import ClangAstOptions, run_clang_ast_analysis
from .config import VanguardConfig
from .cpp_parser import (
    CppParsedUnit,
    extract_cpp_functions as _extract_cpp_functions,
    extract_cpp_namespaces,
    parse_cpp_source,
    strip_cpp_comments_and_strings as _strip_cpp_comments_and_strings,
)
from .misra_extra import check_misra_extra_lexical, evaluate_misra_extra_ast

_CPP23_EXEMPTIONS: dict[str, str] = {
    "std-expected": "Monadic error return values with std::expected and std::unexpected.",
    "std-print": "Type-safe formatted output with <print>.",
    "std-mdspan": "Non-owning multidimensional array views with std::mdspan.",
    "std-flat-containers": "Contiguous associative containers std::flat_map and std::flat_set.",
    "deducing-this": "Explicit object parameter syntax for member functions.",
    "if-consteval": "Compile-time branch selection using if consteval.",
    "static-call-operator": "Stateless static operator() and static operator[] definitions.",
    "ranges-cpp23": "C++23 <ranges> adaptors, zip, enumerate, and std::ranges::to.",
    "std-move-only-function": "Move-only callable wrapper std::move_only_function.",
    "std-byteswap-unreachable": "std::byteswap, std::unreachable, and std::to_underlying utilities.",
    "auto-decay-copy": "Explicit decay-copy expression auto(expr).",
    "size-t-literals": "Signed and unsigned size literals z and uz.",
    "assume-attribute": "Optimiser assumption attribute [[assume(...)]].",
    "constexpr-cpp23": "Expanded constexpr control flow, <cmath>, and <bitset> operations.",
    "import-std": "Standard library module imports (import std;).",
}

_MISRA_EXEMPT_RE = re.compile(
    r"misra-cpp23-exempt\s*:\s*([A-Z0-9-]+)\s*\(([a-z0-9-]+)\)\s*-\s*(.+)",
    re.IGNORECASE,
)
_CLEAN_ALLOW_RE = re.compile(r"(?:#|//)\s*clean-allow\s*:\s*([^\n]+)", re.IGNORECASE)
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

_MISRA_LEXICAL_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("MISRA-M23-002", re.compile(r"\breinterpret_cast\s*<"), "Disallow reinterpret_cast."),
    ("MISRA-M23-003", re.compile(r"\bconst_cast\s*<"), "Disallow const_cast."),
    ("MISRA-M23-004", re.compile(r"(?<!=\s)\b(?:new|delete|malloc|calloc|realloc|free)\b(?!\s*;)"), "Disallow raw manual heap allocation or deallocation."),
    ("MISRA-M23-005", re.compile(r"\bgoto\s+[A-Za-z_]"), "Disallow goto statements."),
    ("MISRA-M23-006", re.compile(r"\busing\s+namespace\s+"), "Disallow using namespace directives."),
    ("MISRA-M23-007", re.compile(r"^\s*#\s*define\s+[A-Za-z_][A-Za-z0-9_]*\("), "Disallow function-like #define macros."),
    ("MISRA-M23-008", re.compile(r"\bcatch\s*\([^)]*\)\s*\{\s*\}"), "Disallow empty catch blocks."),
    ("MISRA-M23-009", re.compile(r"\b(?:strcpy|strcat|sprintf|gets)\s*\("), "Disallow unsafe C string functions."),
    ("MISRA-M23-010", re.compile(r"\bNULL\b"), "Use nullptr instead of NULL."),
    ("MISRA-M23-011", re.compile(r"^\s*#\s*undef\b"), "Disallow #undef directives."),
    ("MISRA-M23-012", re.compile(r"#\s*include\s*<c?stdarg(?:\.h)?>|\bva_list\b"), "Disallow variadic <cstdarg> and va_list."),
    ("MISRA-M23-013", re.compile(r"^\s*(?:if|for|while)\s*\([^\n]*\)\s*[^{\s/][^\n]*;\s*$"), "Require braces on single-line control statements."),
)
_EXEMPT_PATH_DEFAULTS = ("**/build/**", "**/__pycache__/**", "**/.cache/**", "**/tests/**")
_CPP_HEADER_EXTS = (".h", ".hh", ".hpp", ".hxx")
_ASSIGN_OPCODES = frozenset({"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="})
_INC_OPCODES = frozenset({"++", "--"})
_INT_TYPE_INFO: dict[str, tuple[int, bool]] = {
    "bool": (1, False),
    "char": (8, True),
    "signed char": (8, True),
    "unsigned char": (8, False),
    "short": (16, True),
    "short int": (16, True),
    "signed short": (16, True),
    "unsigned short": (16, False),
    "unsigned short int": (16, False),
    "int": (32, True),
    "signed": (32, True),
    "signed int": (32, True),
    "unsigned": (32, False),
    "unsigned int": (32, False),
    "long": (64, True),
    "long int": (64, True),
    "signed long": (64, True),
    "unsigned long": (64, False),
    "unsigned long int": (64, False),
    "long long": (64, True),
    "long long int": (64, True),
    "signed long long": (64, True),
    "unsigned long long": (64, False),
    "unsigned long long int": (64, False),
}
_FLOAT_TYPE_BITS: dict[str, int] = {
    "float": 32,
    "double": 64,
    "long double": 128,
}
_UNSAFE_IMPLICIT_CAST_KINDS = frozenset({
    "FloatingToIntegral",
    "FloatingToBoolean",
    "IntegralToBoolean",
    "PointerToBoolean",
})
_LOGICAL_OPCODES = frozenset({"&&", "||"})
_PAREN_REQUIRED_OPERAND_KINDS = frozenset({"BinaryOperator", "CXXOperatorCallExpr", "ConditionalOperator"})
_OBVIOUS_AUTO_INIT_KINDS = frozenset({
    "CXXStaticCastExpr",
    "CXXDynamicCastExpr",
    "CXXReinterpretCastExpr",
    "CXXConstCastExpr",
    "CXXFunctionalCastExpr",
    "CXXTemporaryObjectExpr",
    "CXXUnresolvedConstructExpr",
    "LambdaExpr",
})
_TRANSPARENT_INIT_KINDS = frozenset({
    "ExprWithCleanups",
    "CXXBindTemporaryExpr",
    "MaterializeTemporaryExpr",
    "ImplicitCastExpr",
})
_MUTATING_METHOD_NAMES = frozenset({
    "operator=", "operator+=", "operator-=", "operator*=", "operator/=",
    "operator%=", "operator&=", "operator|=", "operator^=",
    "operator<<=", "operator>>=", "operator++", "operator--",
})
_IMPLICIT_STATIC_METHOD_NAMES = frozenset({
    "operator new", "operator new[]", "operator delete", "operator delete[]",
})
_AST_ID_RE = re.compile(rb'^(\s*)"id": "([^"]+)"')
_AST_PREV_RE = re.compile(rb'^(\s*)"previousDecl": "([^"]+)"')
_STATIC_STREAM_FILTER = re.compile(
    rb'"(?:previousDecl|storageClass)":|"kind": "(?:CXXMethodDecl|FunctionTemplateDecl|CXXRecordDecl|FunctionDecl|VarDecl)"'
).search
_TEMPLATE_CALL_RHS_RE = re.compile(r"=\s*(?:[A-Za-z_][A-Za-z0-9_:.\->]*)\s*<[^;{}]+>\s*[({]")
_SYSML_DEP_MOD_RE = re.compile(r"\battribute\s+([a-z0-9_]+)Deps\s*:\s*String\b")
_SYSML_PART_MOD_RE = re.compile(r"\bpart\s+([a-z0-9_]+)\s*:\s*[A-Za-z0-9_]+Module\s*;")


@dataclass(frozen=True)
class StandardsFinding:
    """Single Clean Code or MISRA C++:2023 diagnostic entry.

    @satisfies REQ-VG-013-01
    """

    file: str
    line: int
    rule_id: str
    category: str
    message: str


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


def parse_clean_suppression(line: str, prev_line: str, rule_id: str) -> bool:
    """Return True when an inline clean-allow annotation suppresses rule_id.

    @satisfies REQ-VG-013-01
    """
    target = rule_id.lower()
    for candidate in (line, prev_line):
        match = _CLEAN_ALLOW_RE.search(candidate)
        if not match:
            continue
        tokens = [t.strip().lower() for t in re.split(r"[,;\s]+", match.group(1)) if t.strip()]
        if target in tokens or "all" in tokens:
            return True
    return False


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
    has_doc = all((isinstance(first, ast.Expr), isinstance(getattr(first, "value", None), ast.Constant), isinstance(getattr(getattr(first, "value", None), "value", None), str)))
    body_start = node.body[1].lineno if all((has_doc, len(node.body) > 1)) else getattr(first, "lineno", node.lineno)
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
        if all((val > cap, not parse_clean_suppression(cur, prev, rule_id))):
            findings.append(StandardsFinding(rel, node.lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{node.name}'."))
    defaults = (*node.args.defaults, *node.args.kw_defaults)
    has_mutable = any(isinstance(d, (ast.List, ast.Dict, ast.Set)) for d in defaults)
    if all((has_mutable, not parse_clean_suppression(cur, prev, "CC-007"))):
        findings.append(StandardsFinding(rel, node.lineno, "CC-007", "clean_code", f"Mutable default argument in '{node.name}'."))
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
    findings: list[StandardsFinding] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            findings.extend(_check_python_function(node, rel, lines, cfg))
        if isinstance(node, ast.ExceptHandler):
            is_bad = any((node.type is None, all((len(node.body) == 1, isinstance(node.body[0], ast.Pass)))))
            prev = lines[node.lineno - 2] if node.lineno > 1 else ""
            if all((is_bad, not parse_clean_suppression(lines[node.lineno - 1], prev, "CC-005"))):
                findings.append(StandardsFinding(rel, node.lineno, "CC-005", "clean_code", "Bare except or silent pass handler."))
    run = 0
    dead_cap = int(cfg["max_commented_code_lines"])
    for idx, line in enumerate(lines, start=1):
        run = run + 1 if _PY_DEAD_CODE_RE.match(line) else 0
        if all((run == dead_cap, not parse_clean_suppression(line, lines[idx - 2] if idx > 1 else "", "CC-006"))):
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
        if any((len(run) < min_run, len({eq_col for _, eq_col, _ in run}) == 1)):
            continue
        expected_col = max(len(lhs_stripped) + 1 for _, _, lhs_stripped in run)
        for lineno, eq_col, _ in run:
            if all((eq_col != expected_col, not parse_clean_suppression(raw_lines[lineno - 1], padded[lineno - 1], "CC-008"))):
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
    findings: list[StandardsFinding] = []
    checks = (
        ("CC-001", "length", "cpp_max_function_lines", "Function length"),
        ("CC-002", "params", "cpp_max_parameters", "Parameter count"),
        ("CC-003", "nesting", "cpp_max_nesting_depth", "Nesting depth"),
        ("CC-004", "complexity", "cpp_max_cyclomatic_complexity", "Cyclomatic complexity"),
    )

    line_count = len(lines)
    for fn in _extract_cpp_functions(unit):
        lineno = int(fn["line"])
        cur = lines[lineno - 1] if 0 < lineno <= line_count else ""
        prev = lines[lineno - 2] if 1 < lineno <= line_count else ""
        for rule_id, field, key, label in checks:
            cap, val = int(cfg[key]), int(fn[field])
            if all((val > cap, not parse_clean_suppression(cur, prev, rule_id))):
                findings.append(StandardsFinding(rel, lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{fn['name']}'."))

    run = 0
    dead_cap = int(cfg["max_commented_code_lines"])
    for idx, line in enumerate(lines, start=1):
        run = run + 1 if _CPP_DEAD_CODE_RE.match(line) else 0
        prev = lines[idx - 2] if idx > 1 else ""
        if all((run == dead_cap, not parse_clean_suppression(line, prev, "CC-006"))):
            findings.append(StandardsFinding(rel, idx, "CC-006", "clean_code", "Consecutive commented-out C++ code lines detected."))
    findings.extend(_check_cpp_assignment_alignment(rel, list(unit.masked_lines), lines, cfg))
    return findings


def get_cpp23_exemption_catalogue() -> dict[str, str]:
    """Return the registered C++23 feature keys approved for MISRA C++:2023 exemptions.

    @satisfies REQ-VG-013-02
    """
    return dict(_CPP23_EXEMPTIONS)


def parse_cpp23_exemption(line: str) -> tuple[str, str, str] | None:
    """Parse an inline misra-cpp23-exempt directive into (rule_id, feature_key, rationale).

    @satisfies REQ-VG-013-02
    """
    match = _MISRA_EXEMPT_RE.search(line)
    if not match:
        return None
    return match.group(1).upper(), match.group(2).lower(), match.group(3).strip()


def validate_cpp23_exemptions(
    raw_lines: list[str],
    rel_path: str,
    allowed_features: set[str],
) -> tuple[dict[int, set[str]], list[StandardsFinding], int]:
    """Validate every inline MISRA C++:2023 exemption directive in one source file.

    @satisfies REQ-VG-013-02
    """
    exempt_map: dict[int, set[str]] = {}
    findings: list[StandardsFinding] = []
    valid_count = 0
    for lineno, line in enumerate(raw_lines, start=1):
        if "misra-cpp23-exempt" not in line.lower():
            continue
        parsed = parse_cpp23_exemption(line)
        if parsed is None:
            findings.append(StandardsFinding(rel_path, lineno, "MISRA-EXEMPT-INVALID", "misra_exemption", "Malformed misra-cpp23-exempt syntax."))
            continue
        rule_id, feature_key, rationale = parsed
        words = [w for w in rationale.split() if re.search(r"[A-Za-z0-9]", w)]
        if feature_key not in allowed_features:
            findings.append(StandardsFinding(rel_path, lineno, "MISRA-EXEMPT-INVALID", "misra_exemption", f"Unregistered C++23 feature key '{feature_key}'."))
            continue
        if len(words) < 2:
            findings.append(StandardsFinding(rel_path, lineno, "MISRA-EXEMPT-INVALID", "misra_exemption", f"Exemption for {rule_id} requires at least two rationale words."))
            continue
        exempt_map.setdefault(lineno, set()).add(rule_id)
        valid_count += 1
    return exempt_map, findings, valid_count


def _is_rule_exempt(line_no: int, rule_id: str, exemptions: dict[int, set[str]]) -> bool:
    """Check whether rule_id is validly exempted on line_no or the preceding line.

    @satisfies REQ-VG-013-02
    """
    target = rule_id.upper()
    return target in exemptions.get(line_no, set()) or target in exemptions.get(line_no - 1, set())


def analyse_cpp_misra_lexical(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    *,
    parsed_unit: CppParsedUnit | None = None,
    raw_lines: list[str] | None = None,
) -> tuple[list[StandardsFinding], dict[int, set[str]], int]:
    """Run lexical MISRA C++:2023 rules and validate inline C++23 exemption directives.

    @satisfies REQ-VG-013-02
    """
    rel = path.relative_to(source_root).as_posix()
    lines = raw_lines if raw_lines is not None else path.read_text(encoding="utf-8").splitlines()
    unit = parsed_unit if parsed_unit is not None else parse_cpp_source("\n".join(lines))
    allowed = set(_CPP23_EXEMPTIONS) | {str(x).lower() for x in cfg.get("extra_cpp23_features", ())}
    exempt_map, findings, valid_count = validate_cpp23_exemptions(lines, rel, allowed)

    for lineno, line in enumerate(unit.masked_lines, start=1):
        raw_line = lines[lineno - 1] if lineno <= len(lines) else ""
        for rule_id, pattern, message in _MISRA_LEXICAL_RULES:
            if _is_rule_exempt(lineno, rule_id, exempt_map):
                continue
            target_text = raw_line if rule_id == "MISRA-M23-012" else line
            is_deleted = rule_id == "MISRA-M23-004" and bool(re.search(r"=\s*delete\b", line))
            if not is_deleted and pattern.search(target_text):
                findings.append(StandardsFinding(rel, lineno, rule_id, "misra_cpp23", message))
    findings.extend(
        StandardsFinding(rel, lineno, rule_id, "misra_cpp23", message)
        for lineno, rule_id, message in check_misra_extra_lexical(list(unit.masked_lines), lines, exempt_map)
    )
    return findings, exempt_map, valid_count


def _evaluate_clang_oop_rule(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Enforce virtual destructors on non-final polymorphic C++23 base classes.

    @satisfies REQ-VG-013-04
    """
    if node.get("kind") != "CXXRecordDecl":
        return []
    is_poly = bool(node.get("definitionData", {}).get("isPolymorphic"))
    if not all((is_poly, not node.get("bases"))):
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    has_final = any(c.get("kind") == "FinalAttr" for c in children)
    has_virt_dtor = any(all((c.get("kind") == "CXXDestructorDecl", c.get("virtual") is True)) for c in children)
    if any((has_final, has_virt_dtor)):
        return []
    return [(0, "MISRA-M23-017", f"Polymorphic base class '{node.get('name', '?')}' requires a virtual destructor.")]


def _check_rule_of_five(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Enforce Rule of Zero or Rule of Five on C++23 class definitions.

    @satisfies REQ-VG-013-04
    """
    name = node.get("name", "")
    if not all((node.get("kind") == "CXXRecordDecl", bool(node.get("definitionData")), bool(name))):
        return []
    esc = re.escape(name)
    patterns = (
        ("copy_ctor", "CXXConstructorDecl", re.compile(rf"^\s*void\s*\(\s*(?:const\s+)?{esc}\s*&\s*\)")),
        ("move_ctor", "CXXConstructorDecl", re.compile(rf"^\s*void\s*\(\s*{esc}\s*&&\s*\)")),
        ("copy_assign", "CXXMethodDecl", re.compile(rf"\(\s*(?:const\s+)?{esc}\s*&\s*\)")),
        ("move_assign", "CXXMethodDecl", re.compile(rf"\(\s*{esc}\s*&&\s*\)")),
    )
    seen: set[str] = set()
    for child in node.get("inner", ()):
        if not isinstance(child, dict) or child.get("isImplicit"):
            continue
        ckind, qtype = child.get("kind", ""), child.get("type", {}).get("qualType", "")
        if ckind == "CXXDestructorDecl":
            seen.add("dtor")
        for slot, want_kind, pat in patterns:
            ok_name = ckind != "CXXMethodDecl" or child.get("name") == "operator="
            if all((ckind == want_kind, ok_name, bool(pat.search(qtype)))):
                seen.add(slot)
    if 0 < len(seen) < 5:
        return [(0, "MISRA-M23-018", f"Class '{name}' declares {len(seen)}/5 special member functions (follow Rule of Zero or Rule of Five).")]
    return []


def _ast_descendants(node: dict[str, Any]) -> list[dict[str, Any]]:
    """Return all dictionary descendant AST nodes via an iterative depth-first walk.

    @satisfies REQ-VG-013-04
    """
    stack = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    out: list[dict[str, Any]] = []
    while stack:
        cur = stack.pop()
        out.append(cur)
        for child in cur.get("inner", ()):
            if isinstance(child, dict):
                stack.append(child)
    return out


def _track_static_method_line(raw_line: bytes, prev_line: bytes, state: dict[str, Any]) -> None:
    """Record static C++23 CXXMethodDecl IDs on filtered Clang JSON-AST lines.

    @satisfies REQ-VG-013-10
    """
    static_ids: set[str] = state.setdefault("static_method_ids", set())
    indent = len(raw_line) - len(raw_line.lstrip(b" "))
    if b'"kind": "FunctionTemplateDecl"' in raw_line:
        state["ft_child"], state["ft_static"], state["method_indent"] = indent + 4, False, -1
        return
    if b'"kind": "CXXMethodDecl"' in raw_line:
        prev_m = _AST_ID_RE.match(prev_line)
        if prev_m is None:
            return
        m_id = prev_m.group(2).decode("ascii", errors="ignore")
        state["method_indent"], state["method_id"] = indent, m_id
        if all((indent == state.get("ft_child"), state.get("ft_static"))):
            static_ids.add(m_id)
        elif indent < int(state.get("ft_child", -1)):
            state["ft_child"], state["ft_static"] = -1, False
        return
    if b'"kind": "' in raw_line:
        state["method_indent"] = -1
        if indent <= int(state.get("ft_child", -1)) - 4:
            state["ft_child"], state["ft_static"] = -1, False
        return
    if indent != state.get("method_indent", -1):
        return
    prev_m = _AST_PREV_RE.match(raw_line)
    prev_id = prev_m.group(2).decode("ascii", errors="ignore") if prev_m else ""
    if any((b'"storageClass": "static"' in raw_line, prev_id in static_ids)):
        static_ids.add(state["method_id"])
        state["ft_static"] = any((state.get("ft_static"), indent == state.get("ft_child")))


def _is_mutating_qual_type(qtype: str) -> bool:
    """Return True when qtype is a non-const object pointer or lvalue reference.

    @satisfies REQ-VG-013-10
    """
    if re.match(r"^\s*const\b", qtype) or "(*)" in qtype or ("&&" in qtype and "*" not in qtype):
        return False
    return "*" in qtype or "&" in qtype


def _json_expr_touches_this(node: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when a JSON AST subtree references CXXThisExpr or a mutable alias.

    @satisfies REQ-VG-013-10
    """
    for item in (node, *_ast_descendants(node)):
        kind = item.get("kind")
        if kind == "CXXThisExpr":
            return True
        if kind == "DeclRefExpr" and item.get("referencedDecl", {}).get("name", "") in aliases:
            return True
    return False


def _collect_json_this_aliases(descs: list[dict[str, Any]]) -> set[str]:
    """Collect local mutable reference or pointer variables initialised from this members.

    @satisfies REQ-VG-013-10
    """
    aliases: set[str] = set()
    changed = True
    while changed:
        changed = False
        for desc in descs:
            if desc.get("kind") != "VarDecl":
                continue
            name = str(desc.get("name", ""))
            if not name or name in aliases or not _is_mutating_qual_type(str(desc.get("type", {}).get("qualType", ""))):
                continue
            inits = [c for c in desc.get("inner", ()) if isinstance(c, dict)]
            if inits and _json_expr_touches_this(inits[-1], aliases):
                aliases.add(name)
                changed = True
    return aliases


def _json_args_mutate_this(args: list[dict[str, Any]], aliases: set[str]) -> bool:
    """Return True when a JSON AST call passes a member or alias by non-const pointer or ref.

    @satisfies REQ-VG-013-10
    """
    for arg in args:
        if not _json_expr_touches_this(arg, aliases):
            continue
        qt = str(arg.get("type", {}).get("qualType", ""))
        is_non_const = not re.match(r"^\s*const\b", qt)
        if is_non_const and (("*" in qt and "(*)" not in qt) or arg.get("valueCategory") == "lvalue"):
            return True
    return False


def _unwrap_json_callee(node: dict[str, Any]) -> dict[str, Any]:
    """Unwrap ImplicitCastExpr wrappers around a CXXOperatorCallExpr callee node.

    @satisfies REQ-VG-013-10
    """
    callee = node
    while callee.get("kind") == "ImplicitCastExpr" and callee.get("inner"):
        nxt = callee["inner"][0]
        if not isinstance(nxt, dict):
            break
        callee = nxt
    return callee


def _json_call_mutates_this(desc: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when a JSON AST call invokes a non-const method or mutating argument on this.

    @satisfies REQ-VG-013-10
    """
    dkind = desc.get("kind", "")
    inner = [c for c in desc.get("inner", ()) if isinstance(c, dict)]
    if all((dkind in ("CXXMemberCallExpr", "CallExpr"), bool(inner), inner[0].get("kind") in ("MemberExpr", "CXXDependentScopeMemberExpr") if inner else False)):
        base = next((c for c in inner[0].get("inner", ()) if isinstance(c, dict)), None)
        base_qt = str(base.get("type", {}).get("qualType", "")) if base is not None else "const"
        if all((base is not None, not re.match(r"^\s*const\b", base_qt), _json_expr_touches_this(base, aliases) if base is not None else False)):
            return True
        return _json_args_mutate_this(inner[1:], aliases)
    if all((dkind == "CXXOperatorCallExpr", len(inner) >= 2)):
        rd = _unwrap_json_callee(inner[0]).get("referencedDecl", {})
        is_non_const_method = all((rd.get("kind") == "CXXMethodDecl", ") const" not in str(rd.get("type", {}).get("qualType", ""))))
        if all((is_non_const_method, _json_expr_touches_this(inner[1], aliases))):
            return True
        return _json_args_mutate_this(inner[1:], aliases)
    args = inner if dkind == "CXXConstructExpr" else inner[1:]
    return _json_args_mutate_this(args, aliases)


def _json_stmt_mutates_this(desc: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when one JSON AST descendant node mutates this or a mutable alias.

    @satisfies REQ-VG-013-10
    """
    dkind = desc.get("kind", "")
    is_assign = all((dkind in ("BinaryOperator", "CompoundAssignOperator"), desc.get("opcode") in _ASSIGN_OPCODES))
    is_inc = all((dkind == "UnaryOperator", desc.get("opcode") in _INC_OPCODES))
    if is_assign or is_inc:
        return _json_expr_touches_this((desc.get("inner") or [{}])[0], aliases)
    if dkind in ("CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr", "CXXConstructExpr"):
        return _json_call_mutates_this(desc, aliases)
    if dkind != "ReturnStmt":
        return False
    ret_in = [c for c in desc.get("inner", ()) if isinstance(c, dict)]
    if not ret_in:
        return False
    ret_qt = str(ret_in[0].get("type", {}).get("qualType", ""))
    return all(("*" in ret_qt, "(*)" not in ret_qt, not re.match(r"^\s*const\b", ret_qt), _json_expr_touches_this(ret_in[0], aliases)))


def _check_const_method(
    node: dict[str, Any],
    static_ids: set[str] | frozenset[str] = frozenset(),
) -> list[tuple[int, str, str]]:
    """Flag non-mutating non-static C++23 member functions missing const qualification.

    @satisfies REQ-VG-013-10
    """
    name = node.get("name", "")
    qual = node.get("type", {}).get("qualType", "")
    skip = any((
        node.get("kind") != "CXXMethodDecl",
        bool(node.get("isImplicit")),
        node.get("storageClass") == "static",
        name in _IMPLICIT_STATIC_METHOD_NAMES,
        node.get("id", "") in static_ids,
        node.get("previousDecl", "") in static_ids,
        bool(node.get("virtual")),
        ") const" in qual,
        qual.split("(", 1)[0].endswith("&") and "const" not in qual.split("(", 1)[0],
        name in _MUTATING_METHOD_NAMES,
    ))
    if skip:
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    body = next((c for c in children if c.get("kind") == "CompoundStmt"), None)
    if body is None or any(c.get("kind") == "OverrideAttr" for c in children):
        return []
    descs = _ast_descendants(body)
    aliases = _collect_json_this_aliases(descs)
    if any(_json_stmt_mutates_this(desc, aliases) for desc in descs):
        return []
    return [(0, "MISRA-M23-019", f"Non-mutating member function '{name}' must be marked const.")]


def _check_const_params(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag unmodified non-const pointer and lvalue-reference parameters in C++23 functions.

    @satisfies REQ-VG-013-10
    """
    if any((node.get("kind") not in ("FunctionDecl", "CXXMethodDecl"), bool(node.get("isImplicit")), bool(node.get("virtual")))):
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    body = next((c for c in children if c.get("kind") == "CompoundStmt"), None)
    if any((body is None, any(c.get("kind") == "OverrideAttr" for c in children))):
        return []
    targets: dict[str, int] = {}
    for parm in (c for c in children if c.get("kind") == "ParmVarDecl"):
        qt = parm.get("type", {}).get("qualType", "")
        is_mut_ref = any((all(("&" in qt, "&&" not in qt, "const" not in qt)), all(("*" in qt, "const" not in qt))))
        if all((is_mut_ref, bool(parm.get("name")))):
            targets[parm["name"]] = int(parm.get("loc", {}).get("line", 0))
    if not targets:
        return []
    descendants = _ast_descendants(body)
    ret_qt = node.get("type", {}).get("qualType", "").split("(", 1)[0]
    returns_mut = any((all(("&" in ret_qt, "const" not in ret_qt)), all(("*" in ret_qt, "const" not in ret_qt))))
    referenced = {d.get("referencedDecl", {}).get("name", "") for d in descendants if d.get("kind") == "DeclRefExpr"}
    mutated: set[str] = set()
    for desc in descendants:
        dkind = desc.get("kind", "")
        if any((all((dkind == "BinaryOperator", desc.get("opcode") in _ASSIGN_OPCODES)), all((dkind == "UnaryOperator", desc.get("opcode") in _INC_OPCODES)))):
            lhs = (desc.get("inner") or [{}])[0]
            mutated.update(n.get("referencedDecl", {}).get("name", "") for n in (lhs, *_ast_descendants(lhs)) if n.get("kind") == "DeclRefExpr")
        elif any((dkind in ("CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr", "CXXConstructExpr"), all((dkind == "ReturnStmt", returns_mut)))):
            mutated.update(n.get("referencedDecl", {}).get("name", "") for n in _ast_descendants(desc) if n.get("kind") == "DeclRefExpr")
    return [
        (pline, "MISRA-M23-020", f"Unmodified pointer or reference parameter '{pname}' must be const.")
        for pname, pline in targets.items()
        if all((pname in referenced, pname not in mutated))
    ]


def _check_obvious_auto(node: dict[str, Any], raw_text: str) -> list[tuple[int, str, str]]:
    """Restrict C++23 auto declarations to obvious explicit initialisers.

    @satisfies REQ-VG-013-04
    """
    inits = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    if any((node.get("kind") != "VarDecl", bool(node.get("isImplicit")), not inits)):
        return []
    b_off = int(node.get("range", {}).get("begin", {}).get("offset", 0))
    l_off = int(node.get("loc", {}).get("offset", b_off))
    e_off = int(node.get("range", {}).get("end", {}).get("offset", l_off))
    prefix = raw_text[b_off:l_off] if l_off > b_off else ""
    if not re.search(r"\bauto\b", prefix):
        return []
    init_node = inits[0]
    while all((init_node.get("kind") in _TRANSPARENT_INIT_KINDS, bool(init_node.get("inner")))):
        init_node = init_node["inner"][0]
    rhs_src = raw_text[l_off : e_off + 2] if e_off >= l_off else ""
    obvious = any((init_node.get("kind") in _OBVIOUS_AUTO_INIT_KINDS, bool(_TEMPLATE_CALL_RHS_RE.search(rhs_src))))
    if obvious:
        return []
    return [(0, "MISRA-M23-021", f"Non-obvious 'auto' on '{node.get('name', '?')}'; state the explicit type or use an explicit template, cast, constructor, or lambda initialiser.")]


def _normalise_scalar_name(type_info: Any) -> str:
    """Return a desugared, cv-stripped scalar type name from a Clang AST type dict.

    @satisfies REQ-VG-013-04
    """
    if not isinstance(type_info, dict):
        return ""
    raw = str(type_info.get("desugaredQualType") or type_info.get("qualType") or "")
    cleaned = re.sub(r"\b(?:const|volatile)\b", "", raw)
    return " ".join(cleaned.split())


def _check_implicit_cast_rule(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag unsafe implicit narrowing, sign-changing, float-to-int, and boolean casts.

    @satisfies REQ-VG-013-04
    """
    if any((node.get("kind") != "ImplicitCastExpr", bool(node.get("isPartOfExplicitCast")), _is_external_macro_spelling(node, ctx))):
        return []
    cast_kind = str(node.get("castKind", ""))
    inner_list = node.get("inner", ())
    inner = inner_list[0] if all((bool(inner_list), isinstance(inner_list[0], dict))) else {}
    src = _normalise_scalar_name(inner.get("type", {}))
    dst = _normalise_scalar_name(node.get("type", {}))
    if cast_kind in _UNSAFE_IMPLICIT_CAST_KINDS:
        return [(0, "MISRA-M23-023", f"Disallow implicit {cast_kind} conversion from '{src}' to '{dst}'; use explicit cast or comparison.")]
    if all((cast_kind == "FloatingCast", _FLOAT_TYPE_BITS.get(dst, 1024) < _FLOAT_TYPE_BITS.get(src, 0))):
        return [(0, "MISRA-M23-023", f"Disallow implicit narrowing float conversion from '{src}' to '{dst}'; use explicit static_cast.")]
    if all((cast_kind == "IntegralCast", inner.get("kind") != "IntegerLiteral")):
        src_bits, src_sig = _INT_TYPE_INFO.get(src, (0, False))
        dst_bits, dst_sig = _INT_TYPE_INFO.get(dst, (1024, src_sig))
        src_min, src_max = (-(1 << (src_bits - 1)), (1 << (src_bits - 1)) - 1) if src_sig else (0, (1 << src_bits) - 1)
        dst_min, dst_max = (-(1 << (dst_bits - 1)), (1 << (dst_bits - 1)) - 1) if dst_sig else (0, (1 << dst_bits) - 1)
        if all((src_bits > 0, any((src_min < dst_min, src_max > dst_max)))):
            return [(0, "MISRA-M23-023", f"Disallow implicit narrowing or sign-changing integral conversion from '{src}' to '{dst}'; use explicit static_cast.")]
    return []


def _check_logical_operand_parens(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Require parentheses around non-postfix operands of logical '&&' and '||' operators.

    @satisfies REQ-VG-013-04
    """
    opcode = str(node.get("opcode", ""))
    if any((node.get("kind") != "BinaryOperator", opcode not in _LOGICAL_OPCODES, _is_external_macro_spelling(node, ctx))):
        return []
    for raw_child in node.get("inner", ()):
        if not isinstance(raw_child, dict):
            continue
        cur = raw_child
        while cur.get("kind") in _TRANSPARENT_INIT_KINDS and cur.get("inner"):
            nxt = cur["inner"][0]
            if not isinstance(nxt, dict):
                break
            cur = nxt
        ckind = cur.get("kind", "")
        if ckind not in _PAREN_REQUIRED_OPERAND_KINDS:
            continue
        if all((ckind == "BinaryOperator", str(cur.get("opcode", "")) == opcode)):
            continue
        return [(0, "MISRA-M23-024", f"Wrap operand of logical '{opcode}' in parentheses for explicit precedence.")]
    return []


def _evaluate_clang_semantic_rules(
    node: dict[str, Any],
    ctx: dict[str, Any],
    in_ns_scope: bool,
) -> list[tuple[int, str, str]]:
    """Aggregate all MISRA C++:2023, OOP, const, and obvious-auto AST checks for one node.

    @satisfies REQ-VG-013-04
    """
    static_ids: set[str] = ctx.setdefault("static_method_ids", set())
    kind = node.get("kind")
    if kind == "FunctionTemplateDecl":
        methods = [c for c in node.get("inner", ()) if isinstance(c, dict) and c.get("kind") == "CXXMethodDecl"]
        if any(any((m.get("storageClass") == "static", m.get("id", "") in static_ids, m.get("previousDecl", "") in static_ids)) for m in methods):
            static_ids.update(str(m["id"]) for m in methods if m.get("id"))
    elif kind == "CXXMethodDecl" and all((bool(node.get("id")), any((node.get("storageClass") == "static", node.get("previousDecl", "") in static_ids)))):
        static_ids.add(str(node["id"]))
    hits: list[tuple[int, str, str]] = []
    core = _evaluate_clang_misra_rule(node, ctx, in_ns_scope)
    if core is not None:
        hits.append((0, core[0], core[1]))
    hits.extend(_evaluate_clang_oop_rule(node))
    hits.extend(_check_rule_of_five(node))
    hits.extend(_check_const_method(node, static_ids))
    hits.extend(_check_const_params(node))
    hits.extend(_check_obvious_auto(node, ctx.get("raw_text", "")))
    hits.extend(_check_implicit_cast_rule(node, ctx))
    hits.extend(_check_logical_operand_parens(node, ctx))
    hits.extend(evaluate_misra_extra_ast(node, ctx, in_ns_scope))
    return hits


def _is_external_macro_spelling(node: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """Return True when a node's macro spelling location lies outside project files.

    @satisfies REQ-VG-013-02
    """
    begin = node.get("range", {}).get("begin", {})
    spelling = begin.get("spellingLoc")
    expansion = begin.get("expansionLoc")
    if not isinstance(spelling, dict):
        return False
    if isinstance(expansion, dict) and expansion.get("isMacroArgExpansion") is True:
        return False
    raw_file = spelling.get("file") if isinstance(spelling.get("file"), str) and spelling["file"] else str(ctx.get("last_spelling_file", ""))
    if not raw_file:
        return False
    cand = pathlib.Path(raw_file)
    base = ctx.get("source_root", pathlib.Path("."))
    resolved = ctx.get("path_cache", {}).get(raw_file) or str((cand if cand.is_absolute() else base / cand).resolve())
    return resolved not in ctx.get("project_files", {})


def _evaluate_clang_misra_rule(node: dict[str, Any], ctx: dict[str, Any], in_ns_scope: bool) -> tuple[str, str] | None:
    """Return a (rule_id, message) violation for a single Clang AST node, or None.

    @satisfies REQ-VG-013-02
    """
    if _is_external_macro_spelling(node, ctx):
        return None
    kind = node.get("kind", "")
    if kind == "CXXConstructorDecl":
        params = [c for c in node.get("inner", ()) if c.get("kind") == "ParmVarDecl"]
        qtype = params[0].get("type", {}).get("qualType", "") if params else ""
        b_off = node.get("range", {}).get("begin", {}).get("offset", 0)
        l_off = node.get("loc", {}).get("offset", b_off)
        prefix = ctx.get("raw_text", "")[b_off:l_off] if l_off > b_off else ""
        is_explicit = any((bool(node.get("explicit")), bool(re.search(r"\bexplicit\b", prefix))))
        cname = re.escape(node.get("name", ""))
        ctor_qt = node.get("type", {}).get("qualType", "")
        is_copy_move = any((
            bool(node.get("isCopyConstructor")),
            bool(node.get("isMoveConstructor")),
            bool(re.search(rf"^\s*void\s*\(\s*(?:const\s+)?{cname}\s*&&?\s*\)", ctor_qt)),
        ))
        checks = (
            len(params) == 1,
            "initializer_list" not in qtype,  # uk-compat std-api
            not node.get("isImplicit"),
            not is_explicit,
            not is_copy_move,
        )
        return ("MISRA-M23-014", "Single-parameter converting constructor must be explicit.") if all(checks) else None
    if kind == "VarDecl":
        qual = node.get("type", {}).get("qualType", "")
        immutable = any(("const " in qual, qual.endswith(" const"), bool(node.get("isConstexpr"))))
        is_global_mut = all((in_ns_scope, node.get("storageClass") != "extern", not immutable))
        return ("MISRA-M23-015", f"Mutable global variable '{node.get('name', '?')}' violates MISRA C++:2023.") if is_global_mut else None
    if kind == "CStyleCastExpr" and all((node.get("castKind") != "ToVoid", not _is_external_macro_spelling(node, ctx))):
        return ("MISRA-M23-001", "Disallow C-style cast; use named C++ cast.")
    if kind == "SwitchStmt":
        children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
        body_nodes = [g for c in children for g in c.get("inner", ()) if isinstance(g, dict)]
        has_default = any(n.get("kind") == "DefaultStmt" for n in (*children, *body_nodes))
        return None if has_default else ("MISRA-M23-016", "Switch statement requires a default branch.")
    return None


def _build_clang_ast_options(cfg: dict[str, Any]) -> ClangAstOptions:
    """Build ClangAstOptions from the resolved [code_standards] configuration dictionary.

    @satisfies REQ-VG-013-02
    """
    return ClangAstOptions(
        clang_bin=str(cfg.get("clang_bin", "clang++")),
        cpp_standard=str(cfg.get("cpp_standard", "c++23")),
        include_dirs=tuple(str(x) for x in cfg.get("include_dirs", ())),
        system_include_dirs=tuple(str(x) for x in cfg.get("system_include_dirs", ())),
        cpp_defines=tuple(str(x) for x in cfg.get("cpp_defines", ())),
        extra_clang_args=tuple(str(x) for x in cfg.get("extra_clang_args", ())),
        compile_commands=str(cfg.get("compile_commands", "")),
        timeout_s=float(cfg.get("clang_timeout_s", 30.0)),
        workers=int(cfg.get("clang_workers", 0)),
        max_json_mb=int(cfg.get("clang_max_json_mb", 1024)),
        require_clang_ast=bool(cfg.get("require_clang_ast", True)),
        ast_backend=str(cfg.get("clang_ast_backend", "auto")),
        libclang_path=str(cfg.get("libclang_path", "")),
        max_memory_mb=int(cfg.get("clang_max_memory_mb", 0)),
    )


def analyse_cpp_misra_clang_ast(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    exemptions_by_file: dict[str, dict[int, set[str]]],
    build_dir: pathlib.Path | None = None,
) -> list[StandardsFinding]:
    """Run bounded streaming Clang C++23 JSON-AST MISRA checks across sources and headers.

    @satisfies REQ-VG-013-02
    """
    shared: dict[str, Any] = {
        "opts": _build_clang_ast_options(cfg),
        "exemptions_by_file": exemptions_by_file,
        "evaluator": _evaluate_clang_semantic_rules,
        "stream_observer": _track_static_method_line,
        "stream_filter": _STATIC_STREAM_FILTER,
        "is_exempt": _is_rule_exempt,
    }
    raw_findings, _ = run_clang_ast_analysis(cpp_files, source_root, build_dir, shared)
    return [StandardsFinding(*item) for item in raw_findings]


def run_external_cpp_analysers(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Optionally invoke clang-tidy and cppcheck for deeper MISRA C++:2023 static analysis.

    @satisfies REQ-VG-013-02
    """
    findings: list[StandardsFinding] = []
    if not cpp_files:
        return findings
    require_tools = bool(cfg.get("require_external_tools", False))
    timeout_s = float(cfg.get("external_timeout_s", 60.0))
    checks = (
        ("run_clang_tidy", "clang-tidy", ["-p", str(build_dir)] if build_dir else ["--"]),
        ("run_cppcheck", "cppcheck", ["--std=c++23", "--error-exitcode=1", "--quiet"]),
    )
    for flag, binary, base_args in checks:
        if not bool(cfg.get(flag, False)):
            continue
        exe = shutil.which(binary)
        if not exe:
            if require_tools:
                findings.append(StandardsFinding(binary, 1, "MISRA-TOOL-MISSING", "external_analyser", f"Required tool '{binary}' not found on PATH."))
            continue
        cmd = [exe, *base_args, *[str(p) for p in cpp_files]]
        try:
            proc = subprocess.run(cmd, cwd=source_root, capture_output=True, text=True, timeout=timeout_s, check=False)
        except subprocess.TimeoutExpired:
            findings.append(StandardsFinding(binary, 1, f"MISRA-{binary.upper()}-TIMEOUT", "external_analyser", f"Tool '{binary}' exceeded {timeout_s:.1f} s timeout."))
            continue
        if proc.returncode != 0:
            summary = (proc.stderr or proc.stdout).strip().splitlines()[0][:140]
            findings.append(StandardsFinding(binary, 1, f"MISRA-{binary.upper()}", "external_analyser", summary))
    return findings


def _load_architecture_modules(source_root: pathlib.Path, cfg: dict[str, Any]) -> set[str]:
    """Load declared module directory names from config and the SysML architecture model.

    @satisfies REQ-VG-013-04
    """
    modules = {m.lower() for m in cfg.get("architecture_modules", ())}
    arch_rel = str(cfg.get("architecture_sysml", "")).strip()
    if not arch_rel:
        return modules
    arch_path = source_root / arch_rel
    if not arch_path.is_file():
        return modules
    text = arch_path.read_text(encoding="utf-8")
    modules.update(m.lower() for m in _SYSML_DEP_MOD_RE.findall(text))
    modules.update(m.lower() for m in _SYSML_PART_MOD_RE.findall(text))
    return modules


def analyse_cpp_namespaces_and_architecture(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    arch_modules: set[str],
    parsed_unit: CppParsedUnit | None = None,
) -> list[StandardsFinding]:
    """Verify folder names match the SysML architecture and namespaces mirror folders.

    @satisfies REQ-VG-013-04
    """
    rel = path.relative_to(source_root).as_posix()
    dir_parts: list[str] = []
    for entry in cfg.get("cpp_roots", ()):
        base = source_root / entry
        if path.is_relative_to(base):
            dir_parts = list(path.relative_to(base).parent.parts)
            break
    root_prefix = [p for p in str(cfg.get("namespace_root_prefix", "")).split("::") if p]
    if not any((bool(dir_parts), bool(root_prefix))):
        return []
    findings: list[StandardsFinding] = []
    strip_pref = str(cfg.get("namespace_strip_prefix", "")).strip("/")
    mod_parts = dir_parts[1:] if all((bool(strip_pref), bool(dir_parts), dir_parts[:1] == [strip_pref])) else dir_parts
    if all((bool(arch_modules), bool(mod_parts))):
        mod_name = mod_parts[0]
        if mod_name.lower() not in arch_modules:
            findings.append(StandardsFinding(rel, 1, "ARCH-001", "architecture", f"Folder module '{mod_name}' is not declared in the SysML architecture model."))
    unit = parsed_unit if parsed_unit is not None else parse_cpp_source(path.read_text(encoding="utf-8"))
    declared, anon_lines = extract_cpp_namespaces(unit)
    if path.suffix in _CPP_HEADER_EXTS:
        findings.extend(StandardsFinding(rel, ln, "MISRA-M23-022", "namespace", "Disallow anonymous namespace in header files.") for ln in anon_lines)
    expected = "::".join((*root_prefix, *dir_parts))
    allowed_exact = {expected, f"{expected}::detail", "std"}
    has_expected = False
    for lineno, ns_name in declared:
        is_exact = ns_name in allowed_exact
        has_expected = any((has_expected, ns_name == expected))
        if not any((is_exact, expected.startswith(f"{ns_name}::"))):
            findings.append(StandardsFinding(rel, lineno, "MISRA-M23-022", "namespace", f"Namespace '{ns_name}' does not match directory path (expected '{expected}')."))
    if not any((has_expected, bool(re.search(r"\bmain\s*\(", unit.masked_text)))):
        findings.append(StandardsFinding(rel, 1, "MISRA-M23-022", "namespace", f"Missing directory-aligned namespace '{expected}'."))
    return findings


def resolve_code_standards_config(config: VanguardConfig) -> dict[str, Any]:
    """Merge [code_standards] manifest values with Vanguard's Clean Code and MISRA defaults.

    @satisfies REQ-VG-013-03
    """
    cfg = config.code_standards
    return {
        "python_roots": list(cfg.get("python_roots", [])),
        "cpp_roots": list(cfg.get("cpp_roots", [])),
        "include_dirs": list(cfg.get("include_dirs", ["include"])),
        "system_include_dirs": list(cfg.get("system_include_dirs", [])),
        "cpp_defines": list(cfg.get("cpp_defines", [])),
        "extra_clang_args": list(cfg.get("extra_clang_args", [])),
        "compile_commands": str(cfg.get("compile_commands", "")).strip(),
        "exclude_globs": tuple(str(g) for g in cfg.get("exclude_globs", _EXEMPT_PATH_DEFAULTS)),
        "py_max_function_lines": int(cfg.get("py_max_function_lines", 50)),
        "py_max_parameters": int(cfg.get("py_max_parameters", 5)),
        "py_max_nesting_depth": int(cfg.get("py_max_nesting_depth", 4)),
        "py_max_cyclomatic_complexity": int(cfg.get("py_max_cyclomatic_complexity", 12)),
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
        "clang_ast_backend": str(cfg.get("clang_ast_backend", "auto")).strip().lower() or "auto",
        "libclang_path": str(cfg.get("libclang_path", "")).strip(),
        "clang_max_memory_mb": int(cfg.get("clang_max_memory_mb", 0)),
        "require_clang_ast": bool(cfg.get("require_clang_ast", True)),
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
    findings: list[StandardsFinding] = []
    if cfg["fail_on_empty_inventory"]:
        for key, files, label in (("python_roots", py_files, "Python"), ("cpp_roots", cpp_files, "C++")):
            if cfg[key] and not files:
                findings.append(StandardsFinding(".", 1, "INVENTORY-EMPTY", "inventory", f"Configured {key} resolved to zero {label} files."))
    t_py = time.perf_counter()
    for py_path in py_files:
        findings.extend(analyse_python_clean_code(py_path, config.source_root, cfg))
    py_s = time.perf_counter() - t_py
    t_cpp = time.perf_counter()
    exemptions_by_file: dict[str, dict[int, set[str]]] = {}
    exempt_count = 0
    arch_modules = _load_architecture_modules(config.source_root, cfg)
    for cpp_path in cpp_files:
        raw_text = cpp_path.read_text(encoding="utf-8")
        raw_lines, unit = raw_text.splitlines(), parse_cpp_source(raw_text)
        findings.extend(analyse_cpp_clean_code(cpp_path, config.source_root, cfg, parsed_unit=unit, raw_lines=raw_lines))
        if cfg["enforce_namespace_matches_directory"]:
            findings.extend(analyse_cpp_namespaces_and_architecture(cpp_path, config.source_root, cfg, arch_modules, parsed_unit=unit))
        misra_hits, exempt_map, count = analyse_cpp_misra_lexical(cpp_path, config.source_root, cfg, parsed_unit=unit, raw_lines=raw_lines)
        findings.extend(misra_hits)
        exemptions_by_file[cpp_path.relative_to(config.source_root).as_posix()] = exempt_map
        exempt_count += count
    cpp_s = time.perf_counter() - t_cpp
    t_ast, ast_coverage = time.perf_counter(), {}
    if cfg["use_clang_ast"]:
        shared = {
            "opts": _build_clang_ast_options(cfg),
            "exemptions_by_file": exemptions_by_file,
            "evaluator": _evaluate_clang_semantic_rules,
            "stream_observer": _track_static_method_line,
        "stream_filter": _STATIC_STREAM_FILTER,
            "is_exempt": _is_rule_exempt,
        }
        raw_ast, ast_coverage = run_clang_ast_analysis(cpp_files, config.source_root, build_dir, shared)
        findings.extend(StandardsFinding(*item) for item in raw_ast)
    ast_s, t_ext = time.perf_counter() - t_ast, time.perf_counter()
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
