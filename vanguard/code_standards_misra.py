"""MISRA C++:2023 lexical, Clang AST, OOP, namespace, and exemption checkers."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import pathlib
import re
import shutil
import subprocess
from typing import Any

from .clang_ast import (
    ClangAstOptions,
    build_base_clang_flags,
    load_compile_commands,
    resolve_tu_clang_flags,
    run_clang_ast_analysis,
)
from .code_standards_const import (
    _ASSIGN_OPCODES,
    _INC_OPCODES,
    _STATIC_STREAM_FILTER,
    StandardsFinding,
    _ast_descendants,
    _check_const_method,
    _check_const_params,
    _track_static_method_line,
    parse_clean_suppression,
)
from .cpp_parser import CppParsedUnit, extract_cpp_namespaces, parse_cpp_source
from .misra_extra import (
    check_cross_module_field_mutation,
    check_discarded_void_calls,
    check_inclusive_span_overflow,
    check_lossy_status_collapse,
    check_maybe_unused_discarded_calls,
    check_misra_extra_lexical,
    check_overflow_prone_ceil_div,
    check_sentinel_only_enum_guards,
    discover_encapsulated_member_names,
    evaluate_misra_extra_ast,
)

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


_CPP_HEADER_EXTS = (".h", ".hh", ".hpp", ".hxx")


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


_TEMPLATE_CALL_RHS_RE = re.compile(r"=\s*(?:[A-Za-z_][A-Za-z0-9_:.\->]*)\s*<[^;{}]+>\s*[({]")


_SYSML_DEP_MOD_RE = re.compile(r"\battribute\s+([a-z0-9_]+)Deps\s*:\s*String\b")


_SYSML_PART_MOD_RE = re.compile(r"\bpart\s+([a-z0-9_]+)\s*:\s*[A-Za-z0-9_]+Module\s*;")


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
    masked = list(unit.masked_lines)
    findings.extend(_collect_opt_misra_hits(rel, lines, masked, cfg, exempt_map))
    return findings, exempt_map, valid_count


def _collect_opt_misra_hits(
    rel: str,
    lines: list[str],
    masked: list[str],
    cfg: dict[str, Any],
    exempt_map: dict[int, set[str]],
) -> list[StandardsFinding]:
    """Run opt-in lexical MISRA correctness checks honouring exemptions and clean-allow tags.

    @satisfies REQ-VG-013-22
    """
    opt_specs = (
        ("forbid_void_cast_calls", check_discarded_void_calls, ()),
        ("forbid_maybe_unused_call_discard", check_maybe_unused_discarded_calls, ()),
        ("forbid_sentinel_only_enum_check", check_sentinel_only_enum_guards, ()),
        ("forbid_overflow_prone_ceil_div", check_overflow_prone_ceil_div, ()),
        ("forbid_lossy_status_collapse", check_lossy_status_collapse, (tuple(cfg.get("status_collapse_enums", ())),)),
        ("forbid_inclusive_span_overflow", check_inclusive_span_overflow, ()),
        ("forbid_cross_module_field_mutation", check_cross_module_field_mutation, (tuple(cfg.get("encapsulated_types", ())), tuple(cfg.get("encapsulated_member_names", ())))),
    )
    out: list[StandardsFinding] = []
    for opt_key, checker, extra_args in opt_specs:
        if not bool(cfg.get(opt_key, False)):
            continue
        for lineno, rule_id, message in checker(masked, *extra_args):
            prev_raw = lines[lineno - 2] if 2 <= lineno <= len(lines) + 1 else ""
            cur_raw = lines[lineno - 1] if lineno <= len(lines) else ""
            if not _is_rule_exempt(lineno, rule_id, exempt_map) and not parse_clean_suppression(cur_raw, prev_raw, rule_id):
                out.append(StandardsFinding(rel, lineno, rule_id, "misra_cpp23", message))
    return out


def _evaluate_clang_oop_rule(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Enforce virtual destructors on non-final polymorphic C++23 base classes.

    @satisfies REQ-VG-013-04
    """
    if node.get("kind") != "CXXRecordDecl":
        return []
    is_poly = bool(node.get("definitionData", {}).get("isPolymorphic"))
    if not is_poly or node.get("bases"):
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    has_final = any(c.get("kind") == "FinalAttr" for c in children)
    has_virt_dtor = any(c.get("kind") == "CXXDestructorDecl" and c.get("virtual") is True for c in children)
    if has_final or has_virt_dtor:
        return []
    return [(0, "MISRA-M23-017", f"Polymorphic base class '{node.get('name', '?')}' requires a virtual destructor.")]


def _match_special_member(child: dict[str, Any], patterns: tuple[tuple[str, str, re.Pattern[str]], ...]) -> set[str]:
    """Return Rule-of-Five slot names satisfied by one explicit class member node.

    @satisfies REQ-VG-013-22
    """
    ckind, qtype = child.get("kind", ""), child.get("type", {}).get("qualType", "")
    if ckind == "CXXDestructorDecl":
        return {"dtor"}
    found: set[str] = set()
    for slot, want_kind, pat in patterns:
        if ckind != want_kind:
            continue
        if (ckind != "CXXMethodDecl" or child.get("name") == "operator=") and pat.search(qtype):
            found.add(slot)
    return found


def _check_rule_of_five(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Enforce Rule of Zero or Rule of Five on C++23 class definitions.

    @satisfies REQ-VG-013-04
    """
    name = node.get("name", "")
    if node.get("kind") != "CXXRecordDecl" or not node.get("definitionData") or not name:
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
        if isinstance(child, dict) and not child.get("isImplicit"):
            seen.update(_match_special_member(child, patterns))
    if 0 < len(seen) < 5:
        return [(0, "MISRA-M23-018", f"Class '{name}' declares {len(seen)}/5 special member functions (follow Rule of Zero or Rule of Five).")]
    return []


def _check_obvious_auto(node: dict[str, Any], raw_text: str) -> list[tuple[int, str, str]]:
    """Restrict C++23 auto declarations to obvious explicit initialisers.

    @satisfies REQ-VG-013-04
    """
    inits = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    if node.get("kind") != "VarDecl" or node.get("isImplicit") or not inits:
        return []
    b_off = int(node.get("range", {}).get("begin", {}).get("offset", 0))
    l_off = int(node.get("loc", {}).get("offset", b_off))
    e_off = int(node.get("range", {}).get("end", {}).get("offset", l_off))
    prefix = raw_text[b_off:l_off] if l_off > b_off else ""
    if not re.search(r"\bauto\b", prefix):
        return []
    init_node = inits[0]
    while init_node.get("kind") in _TRANSPARENT_INIT_KINDS and init_node.get("inner"):
        init_node = init_node["inner"][0]
    rhs_src = raw_text[l_off : e_off + 2] if e_off >= l_off else ""
    if init_node.get("kind") in _OBVIOUS_AUTO_INIT_KINDS or _TEMPLATE_CALL_RHS_RE.search(rhs_src):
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


def _is_narrowing_int_cast(src: str, dst: str) -> bool:
    """Return True when an integral conversion narrows or alters signedness range.

    @satisfies REQ-VG-013-22
    """
    src_bits, src_sig = _INT_TYPE_INFO.get(src, (0, False))
    if src_bits <= 0:
        return False
    dst_bits, dst_sig = _INT_TYPE_INFO.get(dst, (1024, src_sig))
    src_min, src_max = (-(1 << (src_bits - 1)), (1 << (src_bits - 1)) - 1) if src_sig else (0, (1 << src_bits) - 1)
    dst_min, dst_max = (-(1 << (dst_bits - 1)), (1 << (dst_bits - 1)) - 1) if dst_sig else (0, (1 << dst_bits) - 1)
    return src_min < dst_min or src_max > dst_max


def _check_implicit_cast_rule(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag unsafe implicit narrowing, sign-changing, float-to-int, and boolean casts.

    @satisfies REQ-VG-013-04
    """
    if node.get("kind") != "ImplicitCastExpr" or node.get("isPartOfExplicitCast") or _is_external_macro_spelling(node, ctx):
        return []
    cast_kind = str(node.get("castKind", ""))
    inner_list = node.get("inner", ())
    inner = inner_list[0] if inner_list and isinstance(inner_list[0], dict) else {}
    src = _normalise_scalar_name(inner.get("type", {}))
    dst = _normalise_scalar_name(node.get("type", {}))
    if cast_kind in _UNSAFE_IMPLICIT_CAST_KINDS:
        return [(0, "MISRA-M23-023", f"Disallow implicit {cast_kind} conversion from '{src}' to '{dst}'; use explicit cast or comparison.")]
    if cast_kind == "FloatingCast" and _FLOAT_TYPE_BITS.get(dst, 1024) < _FLOAT_TYPE_BITS.get(src, 0):
        return [(0, "MISRA-M23-023", f"Disallow implicit narrowing float conversion from '{src}' to '{dst}'; use explicit static_cast.")]
    if cast_kind == "IntegralCast" and inner.get("kind") != "IntegerLiteral" and _is_narrowing_int_cast(src, dst):
        return [(0, "MISRA-M23-023", f"Disallow implicit narrowing or sign-changing integral conversion from '{src}' to '{dst}'; use explicit static_cast.")]
    return []


def _check_logical_operand_parens(node: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Require parentheses around non-postfix operands of logical '&&' and '||' operators.

    @satisfies REQ-VG-013-04
    """
    opcode = str(node.get("opcode", ""))
    if node.get("kind") != "BinaryOperator" or opcode not in _LOGICAL_OPCODES or _is_external_macro_spelling(node, ctx):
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
        if ckind == "BinaryOperator" and str(cur.get("opcode", "")) == opcode:
            continue
        return [(0, "MISRA-M23-024", f"Wrap operand of logical '{opcode}' in parentheses for explicit precedence.")]
    return []


def _record_static_method_ids(node: dict[str, Any], static_ids: set[str]) -> None:
    """Propagate static storage status from declarations to out-of-line method IDs.

    @satisfies REQ-VG-013-22
    """
    kind = node.get("kind")
    if kind == "FunctionTemplateDecl":
        methods = [c for c in node.get("inner", ()) if isinstance(c, dict) and c.get("kind") == "CXXMethodDecl"]
        is_static = any(
            m.get("storageClass") == "static" or m.get("id", "") in static_ids or m.get("previousDecl", "") in static_ids
            for m in methods
        )
        if is_static:
            static_ids.update(str(m["id"]) for m in methods if m.get("id"))
    elif kind == "CXXMethodDecl" and node.get("id"):
        if node.get("storageClass") == "static" or node.get("previousDecl", "") in static_ids:
            static_ids.add(str(node["id"]))


def _evaluate_clang_semantic_rules(
    node: dict[str, Any],
    ctx: dict[str, Any],
    in_ns_scope: bool,
) -> list[tuple[int, str, str]]:
    """Aggregate all MISRA C++:2023, OOP, const, and obvious-auto AST checks for one node.

    @satisfies REQ-VG-013-04
    """
    static_ids: set[str] = ctx.setdefault("static_method_ids", set())
    _record_static_method_ids(node, static_ids)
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


def _check_clang_ctor_explicit(node: dict[str, Any], ctx: dict[str, Any]) -> tuple[str, str] | None:
    """Flag implicit single-parameter converting constructors in a JSON AST node.

    @satisfies REQ-VG-013-22
    """
    if node.get("isImplicit") or node.get("explicit"):
        return None
    params = [c for c in node.get("inner", ()) if c.get("kind") == "ParmVarDecl"]
    if len(params) != 1:
        return None
    qtype = params[0].get("type", {}).get("qualType", "")
    if "initializer_list" in qtype:  # uk-compat std-api
        return None
    b_off = node.get("range", {}).get("begin", {}).get("offset", 0)
    l_off = node.get("loc", {}).get("offset", b_off)
    prefix = ctx.get("raw_text", "")[b_off:l_off] if l_off > b_off else ""
    if re.search(r"\bexplicit\b", prefix):
        return None
    cname = re.escape(node.get("name", ""))
    ctor_qt = node.get("type", {}).get("qualType", "")
    if node.get("isCopyConstructor") or node.get("isMoveConstructor") or re.search(rf"^\s*void\s*\(\s*(?:const\s+)?{cname}\s*&&?\s*\)", ctor_qt):
        return None
    return ("MISRA-M23-014", "Single-parameter converting constructor must be explicit.")


def _is_mutable_global_decl(node: dict[str, Any], in_ns_scope: bool) -> bool:
    """Return True when a JSON AST VarDecl defines a mutable namespace-scope global.

    @satisfies REQ-VG-013-22
    """
    if not in_ns_scope or node.get("storageClass") == "extern" or node.get("isConstexpr"):
        return False
    qual = node.get("type", {}).get("qualType", "")
    return "const " not in qual and not qual.endswith(" const")


def _evaluate_clang_misra_rule(node: dict[str, Any], ctx: dict[str, Any], in_ns_scope: bool) -> tuple[str, str] | None:
    """Return a (rule_id, message) violation for a single Clang AST node, or None.

    @satisfies REQ-VG-013-02
    """
    if _is_external_macro_spelling(node, ctx):
        return None
    kind = node.get("kind", "")
    if kind == "CXXConstructorDecl":
        return _check_clang_ctor_explicit(node, ctx)
    if kind == "VarDecl":
        return ("MISRA-M23-015", f"Mutable global variable '{node.get('name', '?')}' violates MISRA C++:2023.") if _is_mutable_global_decl(node, in_ns_scope) else None
    if kind == "CStyleCastExpr" and node.get("castKind") != "ToVoid":
        return ("MISRA-M23-001", "Disallow C-style cast; use named C++ cast.")
    if kind == "SwitchStmt":
        children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
        body_nodes = [g for c in children for g in c.get("inner", ()) if isinstance(g, dict)]
        if not any(n.get("kind") == "DefaultStmt" for n in (*children, *body_nodes)):
            return ("MISRA-M23-016", "Switch statement requires a default branch.")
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
        enforce_thread_safety=bool(cfg.get("enforce_clang_thread_safety", False)),
        cache=bool(cfg.get("cache", False)),
    )


def check_standalone_headers(
    cpp_files: list[pathlib.Path],
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
    cfg: dict[str, Any],
) -> list[tuple[str, int, str, str, str]]:
    """Syntax-check headers standalone so TU-order dependencies cannot hide missing includes.

    @satisfies REQ-VG-013-30
    """
    headers = [p for p in cpp_files if p.suffix in _CPP_HEADER_EXTS]
    clang_bin = shutil.which(str(cfg.get("clang_bin", "clang++")))
    if not headers or not clang_bin:
        return []
    opts = _build_clang_ast_options(cfg)
    db = load_compile_commands(source_root, build_dir, opts.compile_commands)
    base_flags = build_base_clang_flags(source_root, opts)

    def _probe(header: pathlib.Path) -> tuple[str, int, str, str, str] | None:
        rel = header.relative_to(source_root).as_posix()
        flags = resolve_tu_clang_flags(header, True, base_flags, db)
        try:
            proc = subprocess.run([clang_bin, "-fsyntax-only", *flags, str(header)], capture_output=True, text=True, timeout=opts.timeout_s, check=False)
        except subprocess.TimeoutExpired:
            return (rel, 1, "HEADER_SELF_CONTAINMENT", "misra_cpp23_ast", f"Header '{rel}' standalone syntax check exceeded {opts.timeout_s:.1f} s.")
        if proc.returncode == 0:
            return None
        first_err = next((ln.strip() for ln in proc.stderr.splitlines() if ln.strip()), "syntax check failed")
        return (rel, 1, "HEADER_SELF_CONTAINMENT", "misra_cpp23_ast", f"Header '{rel}' is not self-contained: {first_err}")

    workers = max(1, opts.workers if opts.workers > 0 else 1)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return [item for item in pool.map(_probe, headers) if item is not None]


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
    if bool(cfg.get("check_header_self_containment", False)):
        extra = check_standalone_headers(cpp_files, source_root, build_dir, cfg)
        raw_findings = sorted({*raw_findings, *extra}, key=lambda item: (item[0], item[1], item[2], item[4]))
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


def _check_declared_namespaces(
    rel: str,
    unit: CppParsedUnit,
    expected: str,
    is_header: bool,
) -> list[StandardsFinding]:
    """Verify declared namespaces in one parsed C++23 unit match its expected path.

    @satisfies REQ-VG-013-22
    """
    declared, anon_lines = extract_cpp_namespaces(unit)
    findings: list[StandardsFinding] = []
    if is_header:
        findings.extend(StandardsFinding(rel, ln, "MISRA-M23-022", "namespace", "Disallow anonymous namespace in header files.") for ln in anon_lines)
    allowed_exact = {expected, f"{expected}::detail", "std"}
    has_expected = False
    for lineno, ns_name in declared:
        has_expected = has_expected or ns_name == expected
        if ns_name not in allowed_exact and not expected.startswith(f"{ns_name}::"):
            findings.append(StandardsFinding(rel, lineno, "MISRA-M23-022", "namespace", f"Namespace '{ns_name}' does not match directory path (expected '{expected}')."))
    if not has_expected and not re.search(r"\bmain\s*\(", unit.masked_text):
        findings.append(StandardsFinding(rel, 1, "MISRA-M23-022", "namespace", f"Missing directory-aligned namespace '{expected}'."))
    return findings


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
    if not dir_parts and not root_prefix:
        return []
    findings: list[StandardsFinding] = []
    strip_pref = str(cfg.get("namespace_strip_prefix", "")).strip("/")
    mod_parts = dir_parts[1:] if strip_pref and dir_parts[:1] == [strip_pref] else dir_parts
    if arch_modules and mod_parts and mod_parts[0].lower() not in arch_modules:
        findings.append(StandardsFinding(rel, 1, "ARCH-001", "architecture", f"Folder module '{mod_parts[0]}' is not declared in the SysML architecture model."))
    unit = parsed_unit if parsed_unit is not None else parse_cpp_source(path.read_text(encoding="utf-8"))
    expected = "::".join((*root_prefix, *dir_parts))
    findings.extend(_check_declared_namespaces(rel, unit, expected, path.suffix in _CPP_HEADER_EXTS))
    return findings

