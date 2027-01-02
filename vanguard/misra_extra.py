"""Extended MISRA C++:2023 lexical, control-flow, and Clang AST safety checks."""

from __future__ import annotations

import pathlib
import re
from typing import Any

_COND_ASSIGN_RE = re.compile(r"\b(?:if|while)\s*\([^;]*?(?<![=!<>+\-*/%&|^])=(?!=)[^;]*\)")
_OCTAL_LITERAL_RE = re.compile(r"\b0[0-7]+[uUlL]*\b")
_MULTI_DECL_RE = re.compile(
    r"^\s*(?:const\s+|constexpr\s+|static\s+|mutable\s+)*"
    r"(?:unsigned\s+|signed\s+|long\s+|short\s+)*"
    r"[A-Za-z_][A-Za-z0-9_:]*\s+"
    r"(?:\*?\s*[A-Za-z_][A-Za-z0-9_]*\s*(?:=[^,;]+)?,\s*)+"
    r"\*?\s*[A-Za-z_][A-Za-z0-9_]*\s*(?:=[^;]+)?;"
)
_FALLTHROUGH_RE = re.compile(r"\[\[\s*fallthrough\s*\]\]|\b(?:break|return|throw)\b")
_ELSE_IF_RE = re.compile(r"}\s*else\s+if\s*\(|^\s*else\s+if\s*\(")
_ELSE_RE = re.compile(r"}\s*else\b|^\s*else\b")
_BITWISE_OPCODES = frozenset({"&", "|", "^", "<<", ">>", "&=", "|=", "^=", "<<=", ">>="})
_SIGNED_INT_TYPES = frozenset({
    "char", "signed char", "short", "short int", "signed short",
    "int", "signed", "signed int", "long", "long int", "signed long",
    "long long", "long long int", "signed long long",
})
_FLOAT_TYPES = frozenset({"float", "double", "long double"})
_AMBIGUOUS_NAMES = frozenset({"l", "O"})
_SIDE_EFFECT_OPCODES = frozenset({"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "++", "--"})
_TERMINAL_KIND_NAMES = frozenset({"BreakStmt", "ReturnStmt", "CXXThrowExpr"})
_VOID_CAST_CALL_RE = re.compile(
    r"(?:\(\s*void\s*\)|static_cast\s*<\s*void\s*>\s*\()\s*[A-Za-z_][A-Za-z0-9_:]*\s*\("
)
_CEIL_DIV_OVERFLOW_RE = re.compile(
    r"\(\s*[A-Za-z0-9_.\->]+\s*\+\s*\(?\s*[A-Za-z0-9_.\->]+\s*-\s*1[uUlL]*\s*\)?\s*\)\s*/"
)
_STATUS_IF_RE = re.compile(r"\bif\s*\([^;\n]*!=\s*(?:[A-Za-z0-9_]+::)*([A-Za-z0-9_]*Status)::Ok\b")
_FATAL_RETURN_RE = re.compile(
    r"\breturn\s+(?:[A-Za-z0-9_]+::)*(Corrupt[A-Za-z0-9_]*|Fatal[A-Za-z0-9_]*|InternalError)\b"
)
_INCLUSIVE_SPAN_RE = re.compile(
    r"\(\s*[A-Za-z0-9_.\->]+\s*-\s*[A-Za-z0-9_.\->]+\s*\)\s*\+\s*1[uUlL]*"
)
_FIELD_MUT_RE = re.compile(
    r"(?:[A-Za-z_][A-Za-z0-9_]*(?:\.|->))*([A-Za-z_][A-Za-z0-9_]*)"
    r"(?:\.|->)(entries\s*\[[^\]\n]+\](?:\.[A-Za-z0-9_]+)*|entryCount|nextFreeBlock)"
    r"\s*(?:=(?!=)|\+\+|--|\+=|-=)"
)
_PREFIX_INC_DEC_FIELD_RE = re.compile(
    r"(?:\+\+|--)\s*(?:[A-Za-z_][A-Za-z0-9_]*(?:\.|->))*([A-Za-z_][A-Za-z0-9_]*)(?:\.|->)(entryCount\b|nextFreeBlock\b)"
)
_TYPE_DECL_RE = re.compile(r"\b(?:struct|class)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")


def check_discarded_void_calls(masked_lines: list[str]) -> list[tuple[int, str, str]]:
    """Flag C and C++ calls whose return values are discarded through void casts.

    @satisfies REQ-VG-013-11
    """
    findings: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(masked_lines, start=1):
        if _VOID_CAST_CALL_RE.search(line):
            findings.append(
                (lineno, "MISRA-M23-039", "Discarded function return value via void cast; handle status explicitly.")
            )
    return findings


def check_overflow_prone_ceil_div(masked_lines: list[str]) -> list[tuple[int, str, str]]:
    """Flag overflow-prone `(a + b - 1) / b` ceiling division idioms (`CERT INT30-C`).

    @satisfies REQ-VG-013-11
    """
    findings: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(masked_lines, start=1):
        if _CEIL_DIV_OVERFLOW_RE.search(line):
            findings.append(
                (
                    lineno,
                    "MISRA-M23-040",
                    "Overflow-prone ceiling division '(a + b - 1) / b'; use '(a / b) + ((a % b) != 0 ? 1 : 0)'.",
                )
            )
    return findings


def check_lossy_status_collapse(
    masked_lines: list[str],
    status_enums: tuple[str, ...] = (),
) -> list[tuple[int, str, str]]:
    """Flag `!= Enum::Ok` checks that collapse status codes directly into fatal or corrupt errors.

    @satisfies REQ-VG-013-25
    """
    findings: list[tuple[int, str, str]] = []
    total = len(masked_lines)
    allowed = set(status_enums)
    for idx, line in enumerate(masked_lines):
        match = _STATUS_IF_RE.search(line)
        if match is None:
            continue
        enum_name = match.group(1)
        if allowed and enum_name not in allowed:
            continue
        window = "\n".join(masked_lines[idx : min(total, idx + 6)])
        if "switch" in window:
            continue
        ret_match = _FATAL_RETURN_RE.search(window)
        if ret_match is not None:
            findings.append(
                (
                    idx + 1,
                    "MISRA-M23-041",
                    f"Lossy status collapse from '{enum_name}' to '{ret_match.group(1)}'; translate via exhaustive switch.",
                )
            )
    return findings


def check_inclusive_span_overflow(masked_lines: list[str]) -> list[tuple[int, str, str]]:
    """Flag unchecked inclusive `(hi - lo) + 1` span expressions that wrap at full integer width.

    @satisfies REQ-VG-013-25
    """
    findings: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(masked_lines, start=1):
        if _INCLUSIVE_SPAN_RE.search(line):
            findings.append(
                (
                    lineno,
                    "MISRA-M23-042",
                    "Inclusive span '(hi - lo) + 1' can wrap to zero; use a checked span helper.",
                )
            )
    return findings


def discover_encapsulated_member_names(
    cpp_files: list[pathlib.Path],
    encapsulated_types: tuple[str, ...],
) -> tuple[str, ...]:
    """Discover member field names typed as configured encapsulated C++ types.

    @satisfies REQ-VG-013-25
    """
    if not encapsulated_types:
        return ()
    type_alt = "|".join(re.escape(t) for t in encapsulated_types)
    pat = re.compile(
        rf"(?:^|[;{{])\s*(?:const\s+|mutable\s+)*(?:[A-Za-z_][A-Za-z0-9_]*::)*(?:{type_alt})"
        rf"(?:\s*[*&]+\s*|\s+)([A-Za-z_][A-Za-z0-9_]*)\s*(?:\{{[^}}]*\}}|=[^;]*)?;",
        re.MULTILINE,
    )
    excluded = {"return", "delete", "default"}
    names: set[str] = set()
    for cpp_path in cpp_files:
        text = cpp_path.read_text(encoding="utf-8", errors="ignore")
        names.update(n for n in pat.findall(text) if n not in excluded)
    return tuple(sorted(names))


def check_cross_module_field_mutation(
    masked_lines: list[str],
    encapsulated_types: tuple[str, ...] = (),
    member_aliases: tuple[str, ...] = (),
) -> list[tuple[int, str, str]]:
    """Flag direct mutations of internal allocator fields outside the declaring header.

    @satisfies REQ-VG-013-25
    """
    if not encapsulated_types:
        return []
    joined = "\n".join(masked_lines)
    declared = {m.group(1) for m in _TYPE_DECL_RE.finditer(joined)}
    if declared.intersection(encapsulated_types):
        return []
    type_alt = "|".join(re.escape(t) for t in encapsulated_types)
    var_pat = re.compile(rf"\b(?:{type_alt})\s*(?:[&*]\s*)+([A-Za-z_][A-Za-z0-9_]*)\b|\b(?:{type_alt})\s+([A-Za-z_][A-Za-z0-9_]*)\b")
    targets = {m.group(1) or m.group(2) for m in var_pat.finditer(joined)} | set(member_aliases)
    if not targets:
        return []
    findings: list[tuple[int, str, str]] = []
    for lineno, line in enumerate(masked_lines, start=1):
        match = _FIELD_MUT_RE.search(line) or _PREFIX_INC_DEC_FIELD_RE.search(line)
        if match is not None and match.group(1) in targets:
            findings.append(
                (
                    lineno,
                    "MISRA-M23-043",
                    "Direct mutation of encapsulated internal field outside owning header; use an owning helper.",
                )
            )
    return findings


def _desugared_type(type_info: Any) -> str:
    """Return a cv-stripped, desugared Clang type name string.

    @satisfies REQ-VG-013-12
    """
    if not isinstance(type_info, dict):
        return ""
    raw = str(type_info.get("desugaredQualType") or type_info.get("qualType") or "")
    return " ".join(re.sub(r"\b(?:const|volatile)\b", "", raw).split())


def _is_external_node(node: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """Return True when a node's macro spelling lies outside project files.

    @satisfies REQ-VG-013-12
    """
    spelling = node.get("range", {}).get("begin", {}).get("spellingLoc")
    raw_file = spelling.get("file") if isinstance(spelling, dict) else None
    if not isinstance(raw_file, str) or not raw_file:
        if isinstance(spelling, dict):
            raw_file = str(ctx.get("last_spelling_file", ""))
        if not raw_file:
            return False
    cand = pathlib.Path(raw_file)
    base = ctx.get("source_root", pathlib.Path("."))
    resolved = ctx.get("path_cache", {}).get(raw_file) or str((cand if cand.is_absolute() else base / cand).resolve())
    return resolved not in ctx.get("project_files", {})


def _check_else_if_chains(
    masked_lines: list[str],
    raw_lines: list[str],
) -> list[tuple[int, str, str]]:
    """Require an else branch or explanatory comment after every if-else-if chain.

    @satisfies REQ-VG-013-11
    """
    findings: list[tuple[int, str, str]] = []
    padded_raw = [*raw_lines, ""]
    depth = chain_line = 0
    chain_depth = -1
    for lineno, masked in enumerate(masked_lines, start=1):
        base_depth = depth - int(masked.lstrip().startswith("}"))
        if _ELSE_IF_RE.search(masked):
            chain_line, chain_depth = lineno, base_depth
        elif _ELSE_RE.search(masked) is not None and chain_depth == base_depth:
            chain_line, chain_depth = 0, -1
        depth += masked.count("{") - masked.count("}")
        if chain_line <= 0 or "}" not in masked or depth != chain_depth:
            continue
        cur_raw, next_raw = padded_raw[lineno - 1], padded_raw[lineno]
        has_comment = "//" in cur_raw or "/*" in cur_raw or "//" in next_raw
        if _ELSE_RE.search(next_raw) is None and not has_comment:
            findings.append((chain_line, "MISRA-M23-025", "End if-else-if chain with an else branch or explanatory comment."))
        chain_line, chain_depth = 0, -1
    return findings


def _check_switch_fallthrough(
    masked_lines: list[str],
    raw_lines: list[str],
) -> list[tuple[int, str, str]]:
    """Require break, return, throw, or [[fallthrough]] before the next switch case.

    @satisfies REQ-VG-013-11
    """
    findings: list[tuple[int, str, str]] = []
    case_line = 0
    has_stmt = False
    terminated = False
    for lineno, masked in enumerate(masked_lines, start=1):
        stripped = masked.strip()
        is_case = bool(re.match(r"^(?:case\b.*:|default\s*:)", stripped))
        if is_case:
            if case_line > 0 and has_stmt and not terminated:
                findings.append((case_line, "MISRA-M23-026", "Non-empty switch case requires break, return, throw, or [[fallthrough]]."))
            case_line, has_stmt, terminated = lineno, False, False
            continue
        if case_line == 0:
            continue
        if stripped == "}":
            if has_stmt and not terminated:
                findings.append((case_line, "MISRA-M23-026", "Non-empty switch case requires break, return, throw, or [[fallthrough]]."))
            case_line, has_stmt, terminated = 0, False, False
            continue
        if stripped:
            has_stmt = True
            terminated = terminated or bool(_FALLTHROUGH_RE.search(raw_lines[lineno - 1]))
    return findings


def _check_lexical_statements(masked_lines: list[str]) -> list[tuple[int, str, str]]:
    """Flag condition assignments, octal literals, and multiple declarations per line.

    @satisfies REQ-VG-013-11
    """
    findings: list[tuple[int, str, str]] = []
    for lineno, masked in enumerate(masked_lines, start=1):
        if _COND_ASSIGN_RE.search(masked):
            findings.append((lineno, "MISRA-M23-027", "Disallow assignment inside an if or while condition."))
        if _OCTAL_LITERAL_RE.search(masked) and not re.search(r"\b0\.\d+", masked):
            findings.append((lineno, "MISRA-M23-028", "Disallow octal integer literal; use decimal or hexadecimal."))
        if _MULTI_DECL_RE.match(masked) is not None and "(" not in masked:
            findings.append((lineno, "MISRA-M23-030", "Declare only one variable per statement."))
    return findings


def check_misra_extra_lexical(
    masked_lines: list[str],
    raw_lines: list[str],
    exempt_map: dict[int, set[str]] | None = None,
) -> list[tuple[int, str, str]]:
    """Run extended MISRA C++:2023 lexical and control-flow checks for one file.

    @satisfies REQ-VG-013-11
    """
    raw_hits: list[tuple[int, str, str]] = [
        *_check_else_if_chains(masked_lines, raw_lines),
        *_check_switch_fallthrough(masked_lines, raw_lines),
        *_check_lexical_statements(masked_lines),
    ]
    if not exempt_map:
        return raw_hits
    return [
        hit for hit in raw_hits
        if hit[1] not in exempt_map.get(hit[0], set()) and hit[1] not in exempt_map.get(hit[0] - 1, set())
    ]


def _check_explicit_conversion_op(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Require explicit on user-defined conversion operators such as operator bool().

    @satisfies REQ-VG-013-12
    """
    if node.get("kind") != "CXXConversionDecl" or node.get("isImplicit"):
        return []
    b_off = node.get("range", {}).get("begin", {}).get("offset", 0)
    l_off = node.get("loc", {}).get("offset", b_off)
    prefix = ctx.get("raw_text", "")[b_off:l_off] if l_off > b_off else ""
    if node.get("explicit") or re.search(r"\bexplicit\b", prefix):
        return []
    return [(0, "MISRA-M23-031", f"Conversion operator '{node.get('name', '?')}' must be explicit.")]


def _check_uninitialised_local(node: dict[str, Any], in_ns_scope: bool) -> list[tuple[int, str, str]]:
    """Flag uninitialised local built-in or pointer variable declarations.

    @satisfies REQ-VG-013-12
    """
    if in_ns_scope or node.get("kind") != "VarDecl" or node.get("isImplicit"):
        return []
    if node.get("storageClass") in ("extern", "static") or node.get("init"):
        return []
    qtype = _desugared_type(node.get("type", {}))
    is_builtin_or_ptr = qtype in _SIGNED_INT_TYPES or qtype in _FLOAT_TYPES or qtype.startswith("unsigned ") or qtype == "bool" or "*" in qtype
    if is_builtin_or_ptr:
        return [(0, "MISRA-M23-032", f"Initialise local variable '{node.get('name', '?')}' at declaration.")]
    return []


def _check_binary_operator_safety(opcode: str, operands: list[dict[str, Any]]) -> list[tuple[int, str, str]]:
    """Flag float equality comparisons and signed bitwise binary operators.

    @satisfies REQ-VG-013-24
    """
    lhs_t = _desugared_type(operands[0].get("type", {}))
    rhs_t = _desugared_type(operands[1].get("type", {}))
    if opcode in ("==", "!=") and (lhs_t in _FLOAT_TYPES or rhs_t in _FLOAT_TYPES):
        return [(0, "MISRA-M23-029", f"Disallow direct floating-point '{opcode}' comparison.")]
    if opcode in _BITWISE_OPCODES and (lhs_t in _SIGNED_INT_TYPES or rhs_t in _SIGNED_INT_TYPES):
        return [(0, "MISRA-M23-033", f"Disallow bitwise '{opcode}' on signed integral operand.")]
    return []


def _check_signed_bitwise_and_float_eq(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag signed bitwise operations, float equality, and comma operator expressions.

    @satisfies REQ-VG-013-12
    """
    if _is_external_node(node, ctx):
        return []
    kind = node.get("kind", "")
    opcode = str(node.get("opcode", ""))
    if kind == "UnaryOperator" and opcode == "~":
        inner = node.get("inner", ())[0] if node.get("inner") else {}
        if _desugared_type(inner.get("type", {})) in _SIGNED_INT_TYPES:
            return [(0, "MISRA-M23-033", "Disallow bitwise '~' on signed integral operand.")]
    if kind != "BinaryOperator":
        return []
    if opcode == ",":
        return [(0, "MISRA-M23-035", "Disallow comma operator expression.")]
    operands = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    return _check_binary_operator_safety(opcode, operands) if len(operands) == 2 else []


def _check_noexcept_lifetime(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Require noexcept on destructors and move constructors or assignment operators.

    @satisfies REQ-VG-013-12
    """
    kind = node.get("kind", "")
    if kind not in ("CXXDestructorDecl", "CXXConstructorDecl", "CXXMethodDecl") or node.get("isImplicit"):
        return []
    if node.get("explicitlyDefaulted") in ("default", "deleted") or node.get("explicitlyDeleted"):
        return []
    qtype = str(node.get("type", {}).get("qualType", ""))
    is_move_assign = kind == "CXXMethodDecl" and node.get("name") == "operator=" and "&&" in qtype
    if kind != "CXXDestructorDecl" and not node.get("isMoveConstructor") and not is_move_assign:
        return []
    is_bad = "noexcept(false)" in qtype if kind == "CXXDestructorDecl" else "noexcept" not in qtype
    return [(0, "MISRA-M23-034", f"Mark '{node.get('name', '?')}' noexcept.")] if is_bad else []


def _node_line(node: dict[str, Any], raw_text: str) -> int:
    """Resolve a Clang AST node line number from loc, range, or byte offset.

    @satisfies REQ-VG-013-12
    """
    loc = node.get("loc", {})
    line = loc.get("line") or node.get("range", {}).get("begin", {}).get("line", 0)
    if not line and isinstance(loc.get("offset"), int) and raw_text:
        line = raw_text.count("\n", 0, loc["offset"]) + 1
    return int(line)


def _check_shadowing_and_ambiguous_names(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Detect ambiguous identifier names and local variable shadowing inside functions.

    @satisfies REQ-VG-013-12
    """
    hits: list[tuple[int, str, str]] = []
    if node.get("kind") in ("VarDecl", "ParmVarDecl") and node.get("name") in _AMBIGUOUS_NAMES:
        hits.append((0, "MISRA-M23-037", f"Avoid visually ambiguous identifier '{node.get('name')}'."))
    if node.get("kind") not in ("FunctionDecl", "CXXMethodDecl"):
        return hits
    params = {c.get("name") for c in node.get("inner", ()) if isinstance(c, dict) and c.get("kind") == "ParmVarDecl" and c.get("name")}
    raw_text = ctx.get("raw_text", "")
    stack = [c for c in node.get("inner", ()) if isinstance(c, dict) and c.get("kind") == "CompoundStmt"]
    while stack:
        cur = stack.pop()
        if cur.get("kind") == "VarDecl" and cur.get("name") in params:
            hits.append((_node_line(cur, raw_text), "MISRA-M23-037", f"Local variable '{cur.get('name')}' shadows a parameter."))
        stack.extend(c for c in cur.get("inner", ()) if isinstance(c, dict))
    return hits


def _has_sizeof_side_effect(node: dict[str, Any]) -> bool:
    """Return True when a sizeof operand subtree contains a call or mutating operator.

    @satisfies REQ-VG-013-24
    """
    stack = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    while stack:
        cur = stack.pop()
        if cur.get("kind") in ("CallExpr", "CXXMemberCallExpr") or str(cur.get("opcode", "")) in _SIDE_EFFECT_OPCODES:
            return True
        stack.extend(c for c in cur.get("inner", ()) if isinstance(c, dict))
    return False


def _check_direct_recursion_and_sizeof(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag side effects inside sizeof and direct recursion inside function bodies.

    @satisfies REQ-VG-013-12
    """
    if _is_external_node(node, ctx):
        return []
    kind = node.get("kind", "")
    if kind == "UnaryExprOrTypeTraitExpr" and node.get("name") == "sizeof" and _has_sizeof_side_effect(node):
        return [(0, "MISRA-M23-036", "Disallow side effects inside sizeof operand.")]
    if kind not in ("FunctionDecl", "CXXMethodDecl") or not node.get("id"):
        return []
    fn_id = str(node["id"])
    stack = [c for c in node.get("inner", ()) if isinstance(c, dict) and c.get("kind") == "CompoundStmt"]
    while stack:
        cur = stack.pop()
        if cur.get("kind") == "DeclRefExpr" and str(cur.get("referencedDecl", {}).get("id", "")) == fn_id:
            return [(cur.get("range", {}).get("begin", {}).get("line", 0), "MISRA-M23-038", f"Direct recursion detected in '{node.get('name', '?')}'.")]
        stack.extend(c for c in cur.get("inner", ()) if isinstance(c, dict))
    return []


def _sliced_construct_source(node: dict[str, Any]) -> tuple[str, str] | None:
    """Return (src_ty, base_ty) when a CXXConstructExpr slices a derived operand to base_ty.

    @satisfies REQ-VG-013-24
    """
    base_ty = _desugared_type(node.get("type", {}))
    if not base_ty:
        return None
    for child in node.get("inner", ()):
        if not isinstance(child, dict) or child.get("kind") != "ImplicitCastExpr":
            continue
        if child.get("castKind") != "DerivedToBase" or _desugared_type(child.get("type", {})) != base_ty:
            continue
        inner = [sub for sub in child.get("inner", ()) if isinstance(sub, dict)]
        src_ty = _desugared_type(inner[0].get("type", {})) if inner else ""
        if src_ty and src_ty != base_ty:
            return src_ty, base_ty
    return None


def _check_throw_object_slicing(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag CXXThrowExpr nodes that slice a derived exception object to a base type by value.

    @satisfies REQ-VG-013-24
    """
    if node.get("kind") != "CXXThrowExpr" or _is_external_node(node, ctx):
        return []
    stack = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    while stack:
        cur = stack.pop()
        if cur.get("kind") == "CXXConstructExpr":
            hit = _sliced_construct_source(cur)
            if hit is not None:
                return [(0, "CPP_THROW_OBJECT_SLICING", f"Throw expression slices '{hit[0]}' to base '{hit[1]}' by value.")]
        stack.extend(c for c in cur.get("inner", ()) if isinstance(c, dict))
    return []


def evaluate_misra_extra_ast(
    node: dict[str, Any],
    ctx: dict[str, Any],
    in_ns_scope: bool,
) -> list[tuple[int, str, str]]:
    """Aggregate all extended MISRA C++:2023 Clang AST safety checks for one node.

    @satisfies REQ-VG-013-12
    """
    hits: list[tuple[int, str, str]] = []
    hits.extend(_check_explicit_conversion_op(node, ctx))
    hits.extend(_check_uninitialised_local(node, in_ns_scope))
    hits.extend(_check_signed_bitwise_and_float_eq(node, ctx))
    hits.extend(_check_noexcept_lifetime(node))
    hits.extend(_check_shadowing_and_ambiguous_names(node, ctx))
    hits.extend(_check_direct_recursion_and_sizeof(node, ctx))
    hits.extend(_check_throw_object_slicing(node, ctx))
    return hits
