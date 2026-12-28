"""Shared Clean Code finding model and C++23 JSON AST constness helpers."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

_CLEAN_ALLOW_RE = re.compile(r"(?:#|//|--)\s*clean-allow\s*:\s*([^\n]+)", re.IGNORECASE)

_ASSIGN_OPCODES = frozenset({"=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="})

_INC_OPCODES = frozenset({"++", "--"})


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


@dataclass(frozen=True)
class StandardsFinding:
    """Single Clean Code or MISRA C++:2023 diagnostic entry.

    @satisfies REQ-VG-013-21
    """

    file: str
    line: int
    rule_id: str
    category: str
    message: str


def parse_clean_suppression(line: str, prev_line: str, rule_id: str) -> bool:
    """Return True when an inline clean-allow annotation suppresses rule_id.

    @satisfies REQ-VG-013-21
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


def _ast_descendants(node: dict[str, Any]) -> list[dict[str, Any]]:
    """Return all dictionary descendant AST nodes via an iterative depth-first walk.

    @satisfies REQ-VG-013-21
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


def _track_method_decl_line(raw_line: bytes, prev_line: bytes, state: dict[str, Any], static_ids: set[str]) -> None:
    """Record a CXXMethodDecl indent and propagate FunctionTemplateDecl static status.

    @satisfies REQ-VG-013-21
    """
    indent = len(raw_line) - len(raw_line.lstrip(b" "))
    prev_m = _AST_ID_RE.match(prev_line)
    if prev_m is None:
        return
    m_id = prev_m.group(2).decode("ascii", errors="ignore")
    state["method_indent"], state["method_id"] = indent, m_id
    ft_child = int(state.get("ft_child", -1))
    if indent == ft_child and state.get("ft_static"):
        static_ids.add(m_id)
    elif indent < ft_child:
        state["ft_child"], state["ft_static"] = -1, False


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
        _track_method_decl_line(raw_line, prev_line, state, static_ids)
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
    if b'"storageClass": "static"' in raw_line or prev_id in static_ids:
        static_ids.add(state["method_id"])
        if indent == state.get("ft_child"):
            state["ft_static"] = True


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


def _is_member_base_mutated(member_node: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when a member-access base expression references a non-const this or alias.

    @satisfies REQ-VG-013-21
    """
    base = next((c for c in member_node.get("inner", ()) if isinstance(c, dict)), None)
    if base is None:
        return False
    base_qt = str(base.get("type", {}).get("qualType", ""))
    return not re.match(r"^\s*const\b", base_qt) and _json_expr_touches_this(base, aliases)


def _json_call_mutates_this(desc: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when a JSON AST call invokes a non-const method or mutating argument on this.

    @satisfies REQ-VG-013-10
    """
    dkind = desc.get("kind", "")
    inner = [c for c in desc.get("inner", ()) if isinstance(c, dict)]
    if dkind in ("CXXMemberCallExpr", "CallExpr") and inner:
        if inner[0].get("kind") in ("MemberExpr", "CXXDependentScopeMemberExpr"):
            return _is_member_base_mutated(inner[0], aliases) or _json_args_mutate_this(inner[1:], aliases)
    if dkind == "CXXOperatorCallExpr" and len(inner) >= 2:
        rd = _unwrap_json_callee(inner[0]).get("referencedDecl", {})
        is_non_const = rd.get("kind") == "CXXMethodDecl" and ") const" not in str(rd.get("type", {}).get("qualType", ""))
        if is_non_const and _json_expr_touches_this(inner[1], aliases):
            return True
        return _json_args_mutate_this(inner[1:], aliases)
    args = inner if dkind == "CXXConstructExpr" else inner[1:]
    return _json_args_mutate_this(args, aliases)


def _json_stmt_mutates_this(desc: dict[str, Any], aliases: set[str]) -> bool:
    """Return True when one JSON AST descendant node mutates this or a mutable alias.

    @satisfies REQ-VG-013-10
    """
    dkind = desc.get("kind", "")
    is_assign = dkind in ("BinaryOperator", "CompoundAssignOperator") and desc.get("opcode") in _ASSIGN_OPCODES
    is_inc = dkind == "UnaryOperator" and desc.get("opcode") in _INC_OPCODES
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
    return "*" in ret_qt and "(*)" not in ret_qt and not re.match(r"^\s*const\b", ret_qt) and _json_expr_touches_this(ret_in[0], aliases)


def _should_skip_const_method(node: dict[str, Any], static_ids: set[str] | frozenset[str]) -> bool:
    """Return True when a JSON AST method is exempt from MISRA-M23-019 const checks.

    @satisfies REQ-VG-013-21
    """
    name = node.get("name", "")
    if node.get("kind") != "CXXMethodDecl" or node.get("isImplicit") or node.get("virtual"):
        return True
    if node.get("storageClass") == "static" or name in _IMPLICIT_STATIC_METHOD_NAMES or name in _MUTATING_METHOD_NAMES:
        return True
    if node.get("id", "") in static_ids or node.get("previousDecl", "") in static_ids:
        return True
    qual = node.get("type", {}).get("qualType", "")
    head = qual.split("(", 1)[0]
    return ") const" in qual or (head.endswith("&") and "const" not in head)


def _check_const_method(
    node: dict[str, Any],
    static_ids: set[str] | frozenset[str] = frozenset(),
) -> list[tuple[int, str, str]]:
    """Flag non-mutating non-static C++23 member functions missing const qualification.

    @satisfies REQ-VG-013-10
    """
    if _should_skip_const_method(node, static_ids):
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    body = next((c for c in children if c.get("kind") == "CompoundStmt"), None)
    if body is None or any(c.get("kind") == "OverrideAttr" for c in children):
        return []
    descs = _ast_descendants(body)
    aliases = _collect_json_this_aliases(descs)
    if any(_json_stmt_mutates_this(desc, aliases) for desc in descs):
        return []
    return [(0, "MISRA-M23-019", f"Non-mutating member function '{node.get('name', '')}' must be marked const.")]


def _is_mutable_param_qual(qtype: str, *, allow_rvalue: bool = False) -> bool:
    """Return True when qtype is a non-const pointer or reference type.

    @satisfies REQ-VG-013-21
    """
    if "const" in qtype:
        return False
    if "*" in qtype:
        return True
    return "&" in qtype and (allow_rvalue or "&&" not in qtype)


def _collect_mutated_json_params(descendants: list[dict[str, Any]], returns_mut: bool) -> set[str]:
    """Return parameter names referenced in mutating contexts within a JSON AST body.

    @satisfies REQ-VG-013-21
    """
    mutated: set[str] = set()
    for desc in descendants:
        dkind = desc.get("kind", "")
        is_assign = dkind == "BinaryOperator" and desc.get("opcode") in _ASSIGN_OPCODES
        is_inc = dkind == "UnaryOperator" and desc.get("opcode") in _INC_OPCODES
        if is_assign or is_inc:
            lhs = (desc.get("inner") or [{}])[0]
            mutated.update(n.get("referencedDecl", {}).get("name", "") for n in (lhs, *_ast_descendants(lhs)) if n.get("kind") == "DeclRefExpr")
        elif dkind in ("CallExpr", "CXXMemberCallExpr", "CXXOperatorCallExpr", "CXXConstructExpr") or (dkind == "ReturnStmt" and returns_mut):
            mutated.update(n.get("referencedDecl", {}).get("name", "") for n in _ast_descendants(desc) if n.get("kind") == "DeclRefExpr")
    return mutated


def _check_const_params(node: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Flag unmodified non-const pointer and lvalue-reference parameters in C++23 functions.

    @satisfies REQ-VG-013-10
    """
    if node.get("kind") not in ("FunctionDecl", "CXXMethodDecl") or node.get("isImplicit") or node.get("virtual"):
        return []
    children = [c for c in node.get("inner", ()) if isinstance(c, dict)]
    body = next((c for c in children if c.get("kind") == "CompoundStmt"), None)
    if body is None or any(c.get("kind") == "OverrideAttr" for c in children):
        return []
    targets: dict[str, int] = {
        parm["name"]: int(parm.get("loc", {}).get("line", 0))
        for parm in children
        if parm.get("kind") == "ParmVarDecl"
        and parm.get("name")
        and _is_mutable_param_qual(parm.get("type", {}).get("qualType", ""))
    }
    if not targets:
        return []
    descendants = _ast_descendants(body)
    ret_qt = node.get("type", {}).get("qualType", "").split("(", 1)[0]
    referenced = {d.get("referencedDecl", {}).get("name", "") for d in descendants if d.get("kind") == "DeclRefExpr"}
    mutated = _collect_mutated_json_params(descendants, _is_mutable_param_qual(ret_qt, allow_rvalue=True))
    return [
        (pline, "MISRA-M23-020", f"Unmodified pointer or reference parameter '{pname}' must be const.")
        for pname, pline in targets.items()
        if pname in referenced and pname not in mutated
    ]

