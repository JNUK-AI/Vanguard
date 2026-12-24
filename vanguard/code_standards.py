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
from typing import Any

from .config import VanguardConfig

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
_CPP_FUNC_RE = re.compile(
    r"^[ \t]*(?:(?:constexpr|consteval|inline|static|virtual|explicit|noexcept|template\s*<[^>]*>|[\w:~<>&*,\s]+?)\s+)?"
    r"([A-Za-z_~][A-Za-z0-9_]*(?:\s*::\s*[A-Za-z_~][A-Za-z0-9_]*)?)\s*\(([^;{}]*)\)"
    r"\s*(?:const|noexcept(?:\([^)]*\))?|override|final|mutable|->\s*[^;{]+|\s)*\{",
    re.MULTILINE,
)
_CPP_NON_FUNC_KW = frozenset({"if", "for", "while", "switch", "catch", "else", "do", "namespace", "class", "struct", "enum"})
_CPP_BRANCH_RE = re.compile(r"\b(?:if|for|while|case|catch)\b|\&\&|\|\||\?")
_CPP_MASK_RE = re.compile(
    r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'",
    re.DOTALL,
)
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
_TEMPLATE_CALL_RHS_RE = re.compile(r"=\s*(?:[A-Za-z_][A-Za-z0-9_:.\->]*)\s*<[^;{}]+>\s*[({]")
_CPP_NS_DECL_RE = re.compile(r"\b(?:inline\s+)?namespace\s*(?:([A-Za-z_][A-Za-z0-9_:]*)\s*)?\{")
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


def _strip_cpp_comments_and_strings(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Mask C++ comments and string literals with spaces while retaining line structure.

    @satisfies REQ-VG-013-01
    """
    comments: list[tuple[int, str]] = []

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith(("//", "/*")):
            lineno = text.count("\n", 0, match.start()) + 1
            comments.append((lineno, token))
        return "".join("\n" if ch == "\n" else " " for ch in token)

    return _CPP_MASK_RE.sub(_replace, text), comments


def _extract_cpp_functions(masked_text: str) -> list[dict[str, Any]]:
    """Extract C++23 function definitions and structural metrics from masked source text.

    @satisfies REQ-VG-013-01
    """
    functions: list[dict[str, Any]] = []
    for match in _CPP_FUNC_RE.finditer(masked_text):
        name = match.group(1).replace(" ", "")
        short_name = name.split("::")[-1]
        if short_name in _CPP_NON_FUNC_KW:
            continue
        open_idx = match.end() - 1
        depth = 0
        peak = 0
        end_idx = open_idx
        for pos in range(open_idx, len(masked_text)):
            ch = masked_text[pos]
            depth += 1 if ch == "{" else (-1 if ch == "}" else 0)
            peak = max(peak, depth)
            if depth == 0:
                end_idx = pos
                break
        if end_idx == open_idx:
            continue
        body = masked_text[open_idx + 1 : end_idx]
        raw_params = match.group(2).strip()
        param_count = 0 if not raw_params or raw_params == "void" else raw_params.count(",") + 1
        start_line = masked_text.count("\n", 0, match.start()) + 1
        end_line = masked_text.count("\n", 0, end_idx) + 1
        complexity = 1 + len(_CPP_BRANCH_RE.findall(body))
        functions.append({
            "name": name,
            "line": start_line,
            "length": max(0, end_line - start_line + 1),
            "params": param_count,
            "nesting": max(0, peak - 1),
            "complexity": complexity,
        })
    return functions


def analyse_cpp_clean_code(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Check Clean Code metrics and commented-out code blocks in one C++23 file.

    @satisfies REQ-VG-013-01
    """
    rel = path.relative_to(source_root).as_posix()
    raw_text = path.read_text(encoding="utf-8")
    raw_lines = raw_text.splitlines()
    masked, _ = _strip_cpp_comments_and_strings(raw_text)
    findings: list[StandardsFinding] = []
    checks = (
        ("CC-001", "length", "cpp_max_function_lines", "Function length"),
        ("CC-002", "params", "cpp_max_parameters", "Parameter count"),
        ("CC-003", "nesting", "cpp_max_nesting_depth", "Nesting depth"),
        ("CC-004", "complexity", "cpp_max_cyclomatic_complexity", "Cyclomatic complexity"),
    )

    for fn in _extract_cpp_functions(masked):
        lineno = int(fn["line"])
        cur = raw_lines[lineno - 1] if 0 < lineno <= len(raw_lines) else ""
        prev = raw_lines[lineno - 2] if 1 < lineno <= len(raw_lines) else ""
        for rule_id, field, key, label in checks:
            cap = int(cfg[key])
            val = int(fn[field])
            if val > cap and not parse_clean_suppression(cur, prev, rule_id):
                findings.append(StandardsFinding(rel, lineno, rule_id, "clean_code", f"{label} {val} exceeds limit {cap} in '{fn['name']}'."))

    run = 0
    dead_cap = int(cfg["max_commented_code_lines"])
    for idx, line in enumerate(raw_lines, start=1):
        run = run + 1 if _CPP_DEAD_CODE_RE.match(line) else 0
        if run == dead_cap:
            prev = raw_lines[idx - 2] if idx > 1 else ""
            if not parse_clean_suppression(line, prev, "CC-006"):
                findings.append(StandardsFinding(rel, idx, "CC-006", "clean_code", "Consecutive commented-out C++ code lines detected."))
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
) -> tuple[list[StandardsFinding], dict[int, set[str]], int]:
    """Run lexical MISRA C++:2023 rules and validate inline C++23 exemption directives.

    @satisfies REQ-VG-013-02
    """
    rel = path.relative_to(source_root).as_posix()
    raw_text = path.read_text(encoding="utf-8")
    raw_lines = raw_text.splitlines()
    masked, _ = _strip_cpp_comments_and_strings(raw_text)
    masked_lines = masked.splitlines()
    allowed = set(_CPP23_EXEMPTIONS) | {str(x).lower() for x in cfg.get("extra_cpp23_features", ())}
    exempt_map, findings, valid_count = validate_cpp23_exemptions(raw_lines, rel, allowed)

    for lineno, line in enumerate(masked_lines, start=1):
        raw_line = raw_lines[lineno - 1] if lineno <= len(raw_lines) else ""
        for rule_id, pattern, message in _MISRA_LEXICAL_RULES:
            if rule_id == "MISRA-M23-012" and pattern.search(raw_line) and not _is_rule_exempt(lineno, rule_id, exempt_map):
                findings.append(StandardsFinding(rel, lineno, rule_id, "misra_cpp23", message))
                continue
            if rule_id == "MISRA-M23-004" and re.search(r"=\s*delete\b", line):
                continue
            if pattern.search(line) and not _is_rule_exempt(lineno, rule_id, exempt_map):
                findings.append(StandardsFinding(rel, lineno, rule_id, "misra_cpp23", message))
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


def _check_const_method(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag non-mutating non-static C++23 member functions missing const qualification.

    @satisfies REQ-VG-013-04
    """
    name = node.get("name", "")
    qual = node.get("type", {}).get("qualType", "")
    skip = any((
        node.get("kind") != "CXXMethodDecl",
        bool(node.get("isImplicit")),
        node.get("storageClass") == "static",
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
    for desc in _ast_descendants(body):
        dkind = desc.get("kind", "")
        is_assign = all((dkind == "BinaryOperator", desc.get("opcode") in _ASSIGN_OPCODES))
        is_inc = all((dkind == "UnaryOperator", desc.get("opcode") in _INC_OPCODES))
        if any((is_assign, is_inc)):
            lhs_nodes = _ast_descendants((desc.get("inner") or [{}])[0])
            if any(n.get("kind") in ("MemberExpr", "CXXThisExpr") for n in lhs_nodes):
                return []
        if dkind == "CXXMemberCallExpr" and any(n.get("kind") == "CXXThisExpr" for n in _ast_descendants(desc)):
            return []
    return [(0, "MISRA-M23-019", f"Non-mutating member function '{name}' must be marked const.")]


def _check_const_params(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag unmodified non-const pointer and lvalue-reference parameters in C++23 functions.

    @satisfies REQ-VG-013-04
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


def _evaluate_clang_semantic_rules(
    node: dict[str, Any],
    ctx: dict[str, Any],
    in_ns_scope: bool,
) -> list[tuple[int, str, str]]:
    """Aggregate all MISRA C++:2023, OOP, const, and obvious-auto AST checks for one node.

    @satisfies REQ-VG-013-04
    """
    hits: list[tuple[int, str, str]] = []
    core = _evaluate_clang_misra_rule(node, ctx, in_ns_scope)
    if core is not None:
        hits.append((0, core[0], core[1]))
    hits.extend(_evaluate_clang_oop_rule(node))
    hits.extend(_check_rule_of_five(node))
    hits.extend(_check_const_method(node))
    hits.extend(_check_const_params(node))
    hits.extend(_check_obvious_auto(node, ctx.get("raw_text", "")))
    return hits


def _evaluate_clang_misra_rule(node: dict[str, Any], ctx: dict[str, Any], in_ns_scope: bool) -> tuple[str, str] | None:
    """Return a (rule_id, message) violation for a single Clang AST node, or None.

    @satisfies REQ-VG-013-02
    """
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
    if kind == "CStyleCastExpr" and node.get("castKind") != "ToVoid":
        return ("MISRA-M23-001", "Disallow C-style cast; use named C++ cast.")
    if kind == "SwitchStmt":
        children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
        body_nodes = [g for c in children for g in c.get("inner", ()) if isinstance(g, dict)]
        has_default = any(n.get("kind") == "DefaultStmt" for n in (*children, *body_nodes))
        return None if has_default else ("MISRA-M23-016", "Switch statement requires a default branch.")
    return None


def _activate_ast_file(loc: Any, ctx: dict[str, Any]) -> bool:
    """Update active AST file/line context and return True when inside a project file.

    @satisfies REQ-VG-013-02
    """
    if isinstance(loc, dict):
        raw_file = loc.get("file")
        if raw_file:
            cached = ctx["path_cache"].get(raw_file)
            if cached is None:
                candidate = pathlib.Path(raw_file)
                cached = str((candidate if candidate.is_absolute() else ctx["source_root"] / candidate).resolve())
                ctx["path_cache"][raw_file] = cached
            ctx["file"] = cached
        ctx["line"] = loc.get("line", ctx.get("line", 0))
    active_file = ctx.get("file", "")
    entry = ctx["project_files"].get(active_file)
    if entry is None:
        return False
    rel, file_path = entry
    ctx["visited_files"].add(active_file)
    if active_file not in ctx["text_cache"]:
        ctx["text_cache"][active_file] = file_path.read_text(encoding="utf-8")
    ctx["rel"] = rel
    ctx["raw_text"] = ctx["text_cache"][active_file]
    ctx["exemptions"] = ctx["exemptions_by_file"].get(rel, {})
    return True


def _inspect_clang_ast_node(node: dict[str, Any], ctx: dict[str, Any]) -> None:
    """Recursively evaluate MISRA C++:2023 AST predicates on one Clang JSON-AST node.

    @satisfies REQ-VG-013-02
    """
    kind = node.get("kind", "")
    loc = node.get("loc", node.get("range", {}).get("begin", {}))
    prev_line, prev_scope = ctx.get("line", 0), ctx["scope"]
    in_project = _activate_ast_file(loc, ctx)
    if not in_project and kind != "TranslationUnitDecl":
        ctx["line"] = prev_line
        return
    if in_project:
        base_line = int(ctx.get("line", 0))
        rel = ctx["rel"]
        for hit_line, rule_id, message in _evaluate_clang_semantic_rules(node, ctx, prev_scope == "namespace"):
            emit_line = hit_line or base_line
            key = (rel, emit_line, rule_id, message)
            if all((emit_line > 0, key not in ctx["seen_findings"], not _is_rule_exempt(emit_line, rule_id, ctx["exemptions"]))):
                ctx["seen_findings"].add(key)
                ctx["findings"].append(StandardsFinding(rel, emit_line, rule_id, "misra_cpp23_ast", message))
    ctx["scope"] = "local" if kind in ("CXXRecordDecl", "CXXMethodDecl", "FunctionDecl") else prev_scope
    for child in node.get("inner", ()):
        if isinstance(child, dict):
            _inspect_clang_ast_node(child, ctx)
    ctx["line"], ctx["scope"] = prev_line, prev_scope


def analyse_cpp_misra_clang_ast(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    exemptions_by_file: dict[str, dict[int, set[str]]],
) -> list[StandardsFinding]:
    """Run Clang C++23 JSON-AST MISRA checks across sources and headers.

    @satisfies REQ-VG-013-02
    """
    clang_bin = shutil.which(str(cfg.get("clang_bin", "clang++")))
    if not clang_bin or not cpp_files:
        return []
    inc_flags = [f"-I{source_root / inc}" for inc in cfg.get("include_dirs", ())]
    std_flag = f"-std={cfg.get('cpp_standard', 'c++23')}"
    project_files = {
        str(p.resolve()): (p.relative_to(source_root).as_posix(), p)
        for p in cpp_files
    }
    ctx: dict[str, Any] = {
        "source_root": source_root,
        "project_files": project_files,
        "path_cache": {},
        "text_cache": {},
        "visited_files": set(),
        "seen_findings": set(),
        "exemptions_by_file": exemptions_by_file,
        "findings": [],
        "file": "",
        "rel": "",
        "raw_text": "",
        "exemptions": {},
        "scope": "namespace",
    }
    source_tus = [p for p in cpp_files if p.suffix not in _CPP_HEADER_EXTS]
    header_files = [p for p in cpp_files if p.suffix in _CPP_HEADER_EXTS]
    for path in (*source_tus, *header_files):
        is_header = path.suffix in _CPP_HEADER_EXTS
        resolved = str(path.resolve())
        if is_header and resolved in ctx["visited_files"]:
            continue
        rel = project_files[resolved][0]
        extra = ["-x", "c++-header"] if is_header else []
        cmd = [clang_bin, std_flag, *extra, "-fsyntax-only", "-Xclang", "-ast-dump=json", *inc_flags, str(path)]
        proc = subprocess.run(cmd, cwd=source_root, capture_output=True, text=True, timeout=30.0, check=False)
        if proc.returncode != 0 or not proc.stdout.strip().startswith("{"):
            ctx["findings"].append(StandardsFinding(rel, 1, "MISRA-AST-ERROR", "misra_cpp23_ast", "Clang C++23 AST dump failed."))
            continue
        ctx["file"], ctx["line"], ctx["scope"] = "", 0, "namespace"
        _inspect_clang_ast_node(json.loads(proc.stdout), ctx)
    return ctx["findings"]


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
        proc = subprocess.run(cmd, cwd=source_root, capture_output=True, text=True, timeout=60.0, check=False)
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


def _extract_cpp_namespaces(masked_text: str) -> tuple[list[tuple[int, str]], list[int]]:
    """Extract named namespace chains and anonymous namespace lines from masked C++ text.

    @satisfies REQ-VG-013-04
    """
    declared: list[tuple[int, str]] = []
    anon_lines: list[int] = []
    pending = {m.start(): (m.end() - 1, (m.group(1) or "").strip()) for m in _CPP_NS_DECL_RE.finditer(masked_text)}
    by_brace = {open_idx: (start_idx, ns_name) for start_idx, (open_idx, ns_name) in pending.items()}
    ns_stack: list[tuple[int, str]] = []
    depth = 0
    for idx, ch in enumerate(masked_text):
        if ch == "{":
            depth += 1
            if idx in by_brace:
                start_idx, raw_name = by_brace[idx]
                lineno = masked_text.count("\n", 0, start_idx) + 1
                if not raw_name:
                    anon_lines.append(lineno)
                    continue
                ns_stack.append((depth, raw_name))
                declared.append((lineno, "::".join(part for _, part in ns_stack)))
        elif ch == "}":
            while all((bool(ns_stack), ns_stack[-1][0] == depth if ns_stack else False)):
                ns_stack.pop()
            depth = max(0, depth - 1)
    return declared, anon_lines


def analyse_cpp_namespaces_and_architecture(
    path: pathlib.Path,
    source_root: pathlib.Path,
    cfg: dict[str, Any],
    arch_modules: set[str],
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
    masked, _ = _strip_cpp_comments_and_strings(path.read_text(encoding="utf-8"))
    declared, anon_lines = _extract_cpp_namespaces(masked)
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
    if not any((has_expected, bool(re.search(r"\bmain\s*\(", masked)))):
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
        "cpp_standard": str(cfg.get("cpp_standard", "c++23")),
        "clang_bin": str(cfg.get("clang_bin", "clang++")),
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
    cfg = resolve_code_standards_config(config)
    py_files = _collect_standards_files(config.source_root, cfg["python_roots"], (".py",), cfg["exclude_globs"])
    cpp_files = _collect_standards_files(config.source_root, cfg["cpp_roots"], (".h", ".hh", ".hpp", ".hxx", ".c", ".cc", ".cpp", ".cxx"), cfg["exclude_globs"])
    findings: list[StandardsFinding] = []
    exemptions_by_file: dict[str, dict[int, set[str]]] = {}
    exempt_count = 0

    for py_path in py_files:
        findings.extend(analyse_python_clean_code(py_path, config.source_root, cfg))
    arch_modules = _load_architecture_modules(config.source_root, cfg)
    for cpp_path in cpp_files:
        rel = cpp_path.relative_to(config.source_root).as_posix()
        findings.extend(analyse_cpp_clean_code(cpp_path, config.source_root, cfg))
        if cfg["enforce_namespace_matches_directory"]:
            findings.extend(analyse_cpp_namespaces_and_architecture(cpp_path, config.source_root, cfg, arch_modules))
        misra_hits, exempt_map, count = analyse_cpp_misra_lexical(cpp_path, config.source_root, cfg)
        findings.extend(misra_hits)
        exemptions_by_file[rel] = exempt_map
        exempt_count += count
    if cfg["use_clang_ast"]:
        findings.extend(analyse_cpp_misra_clang_ast(cpp_files, config.source_root, cfg, exemptions_by_file))
    findings.extend(run_external_cpp_analysers(cpp_files, config.source_root, build_dir, cfg))
    return {
        "status": "PASS" if not findings else "FAIL",
        "python_files": len(py_files),
        "cpp_files": len(cpp_files),
        "cpp23_exemptions_audited": exempt_count,
        "findings": [f.__dict__ for f in findings],
    }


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
