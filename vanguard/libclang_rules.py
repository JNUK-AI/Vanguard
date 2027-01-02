"""MISRA C++:2023 rule evaluators operating directly on native libclang AST cursors."""

from __future__ import annotations

import pathlib
import re
from typing import Any

from .libclang_abi import CursorProvenance, CXCursor, LibClangApi, resolve_cursor_provenance

# libclang CXCursorKind constants.
_CK_STRUCT = 2
_CK_CLASS = 4
_CK_VAR_DECL = 9
_CK_PARM_DECL = 10
_CK_FUNCTION_DECL = 8
_CK_CXX_METHOD = 21
_CK_NAMESPACE = 22
_CK_LINKAGE_SPEC = 23
_CK_CONSTRUCTOR = 24
_CK_DESTRUCTOR = 25
_CK_CONVERSION = 26
_CK_FUNCTION_TEMPLATE = 30
_CK_CXX_BASE_SPEC = 44
_CK_UNEXPOSED_EXPR = 100
_CK_DECL_REF_EXPR = 101
_CK_MEMBER_REF_EXPR = 102
_CK_CALL_EXPR = 103
_CK_INTEGER_LITERAL = 106
_CK_PAREN_EXPR = 111
_CK_UNARY_OPERATOR = 112
_CK_BINARY_OPERATOR = 114
_CK_COMPOUND_ASSIGN = 115
_CK_CONDITIONAL_OP = 116
_CK_CSTYLE_CAST = 117
_CK_CXX_STATIC_CAST = 124
_CK_CXX_DYNAMIC_CAST = 125
_CK_CXX_REINTERPRET_CAST = 126
_CK_CXX_CONST_CAST = 127
_CK_CXX_FUNCTIONAL_CAST = 128
_CK_CXX_THIS_EXPR = 132
_CK_CXX_THROW_EXPR = 133
_CK_UNARY_EXPR = 136
_CK_LAMBDA_EXPR = 144
_CK_COMPOUND_STMT = 202
_CK_DEFAULT_STMT = 204
_CK_SWITCH_STMT = 206
_CK_RETURN_STMT = 214
_CK_FINAL_ATTR = 404
_CK_OVERRIDE_ATTR = 405
_CK_TRANSLATION_UNIT = 350

_CK_FIRST_EXPR = 100
_CK_LAST_EXPR = 199

_CK_TYPE_VOID = 2
_CK_TYPE_POINTER = 101
_CK_TYPE_LVAL_REF = 103
_CK_TYPE_FUNC_NOPROTO = 110
_CK_TYPE_FUNC_PROTO = 111
_SC_EXTERN = 2
_SC_STATIC = 3
_EXC_NONE = 0
_EXC_DYNAMIC_NONE = 2
_EXC_BASIC_NOEXCEPT = 4
_EXC_COMPUTED_NOEXCEPT = 5

_BINOP_SHL = 8
_BINOP_SHR = 9
_BINOP_EQ = 15
_BINOP_NE = 16
_BINOP_AND = 17
_BINOP_XOR = 18
_BINOP_OR = 19
_BINOP_LAND = 20
_BINOP_LOR = 21
_BINOP_ASSIGN = 22
_BINOP_SHL_ASSIGN = 28
_BINOP_SHR_ASSIGN = 29
_BINOP_AND_ASSIGN = 30
_BINOP_XOR_ASSIGN = 31
_BINOP_OR_ASSIGN = 32
_BINOP_COMMA = 33
_UNOP_POST_INC = 1
_UNOP_POST_DEC = 2
_UNOP_PRE_INC = 3
_UNOP_PRE_DEC = 4
_UNOP_BIT_NOT = 9

_BITWISE_BINOPS = frozenset({_BINOP_SHL, _BINOP_SHR, _BINOP_AND, _BINOP_XOR, _BINOP_OR, _BINOP_SHL_ASSIGN, _BINOP_SHR_ASSIGN, _BINOP_AND_ASSIGN, _BINOP_XOR_ASSIGN, _BINOP_OR_ASSIGN})
_ASSIGN_BINOPS = frozenset(range(22, 33))
_INC_DEC_UNOPS = frozenset({_UNOP_POST_INC, _UNOP_POST_DEC, _UNOP_PRE_INC, _UNOP_PRE_DEC})
_INT_TYPE_INFO: dict[str, tuple[int, bool]] = {
    "bool": (1, False), "char": (8, True), "signed char": (8, True), "unsigned char": (8, False),
    "short": (16, True), "short int": (16, True), "signed short": (16, True),
    "unsigned short": (16, False), "unsigned short int": (16, False),
    "int": (32, True), "signed": (32, True), "signed int": (32, True),
    "unsigned": (32, False), "unsigned int": (32, False),
    "long": (64, True), "long int": (64, True), "signed long": (64, True),
    "unsigned long": (64, False), "unsigned long int": (64, False),
    "long long": (64, True), "long long int": (64, True), "signed long long": (64, True),
    "unsigned long long": (64, False), "unsigned long long int": (64, False),
}
_SIGNED_INT_TYPES = frozenset(name for name, (_, sig) in _INT_TYPE_INFO.items() if sig)
_FLOAT_TYPE_BITS: dict[str, int] = {"float": 32, "double": 64, "long double": 128}
_MUTATING_METHOD_NAMES = frozenset({
    "operator=", "operator+=", "operator-=", "operator*=", "operator/=",
    "operator%=", "operator&=", "operator|=", "operator^=",
    "operator<<=", "operator>>=", "operator++", "operator--",
})
_IMPLICIT_STATIC_OPS = frozenset({"operator new", "operator new[]", "operator delete", "operator delete[]"})
_OBVIOUS_INIT_KINDS = frozenset({
    _CK_CXX_STATIC_CAST, _CK_CXX_DYNAMIC_CAST, _CK_CXX_REINTERPRET_CAST,
    _CK_CXX_CONST_CAST, _CK_CXX_FUNCTIONAL_CAST, _CK_LAMBDA_EXPR,
})
_AMBIGUOUS_NAMES = frozenset({"l", "O"})
_TEMPLATE_CALL_RHS_RE = re.compile(r"=\s*(?:[A-Za-z_][A-Za-z0-9_:.\->]*)\s*<[^;{}]+>\s*[({]")
_PAREN_REQUIRED_KINDS = frozenset({_CK_BINARY_OPERATOR, _CK_CONDITIONAL_OP})
_DECL_SKIP_KINDS = frozenset({_CK_VAR_DECL, _CK_PARM_DECL})


def _norm_type(api: LibClangApi, cx_type: Any) -> str:
    """Return a canonical, cv-stripped C++ type name string.

    @satisfies REQ-VG-013-16
    """
    canon = api.get_canonical_type(cx_type)
    raw = api.to_str(api.get_type_spelling(canon))
    return " ".join(re.sub(r"\b(?:const|volatile)\b", "", raw).split())


def _source_slice(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> tuple[str, str]:
    """Read (prefix, full_text) UTF-8 slices for cursor extent in its spelling file.

    @satisfies REQ-VG-013-16
    """
    if not prov.spell_file:
        return "", ""
    cache: dict[str, bytes] = ctx["text_cache"]
    data = cache.get(prov.spell_file)
    if data is None:
        data = pathlib.Path(prov.spell_file).read_bytes()
        cache[prov.spell_file] = data
    extent = api.get_cursor_extent(cursor)
    start_prov = resolve_cursor_provenance(api, api.get_range_start(extent), ctx)
    end_prov = resolve_cursor_provenance(api, api.get_range_end(extent), ctx)
    b_off, l_off, e_off = start_prov.spell_offset, prov.spell_offset, end_prov.spell_offset
    prefix = data[b_off:l_off].decode("utf-8", errors="replace") if l_off > b_off else ""
    full = data[b_off : min(len(data), e_off + 2)].decode("utf-8", errors="replace") if e_off >= b_off else ""
    return prefix, full


def _has_mutating_ref_or_ptr(raw_type: str) -> bool:
    """Return True when raw_type denotes a non-const pointer or lvalue reference.

    @satisfies REQ-VG-013-15
    """
    if "const" in raw_type or "&&" in raw_type:
        return False
    return "*" in raw_type or "&" in raw_type


def _is_copy_or_move_ctor(api: LibClangApi, cursor: CXCursor, name: str) -> bool:
    """Return True when a constructor cursor is a copy or move constructor.

    @satisfies REQ-VG-013-15
    """
    if api.is_copy_ctor(cursor) or api.is_move_ctor(cursor):
        return True
    qtype = api.to_str(api.get_type_spelling(api.get_cursor_type(cursor)))
    esc = re.escape(name)
    return bool(re.search(rf"^\s*void\s*\(\s*(?:const\s+)?{esc}\s*&&?\s*\)", qtype))


def _check_ctor_and_cast(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-001 C-style casts and MISRA-M23-014 converting constructors.

    @satisfies REQ-VG-013-15
    """
    if cursor.kind == _CK_CSTYLE_CAST:
        if api.get_cursor_type(cursor).kind == _CK_TYPE_VOID:
            return []
        return [(0, "MISRA-M23-001", "Disallow C-style cast; use named C++ cast.")]
    if cursor.kind != _CK_CONSTRUCTOR:
        return []
    params = [c for c in api.children(cursor) if c.kind == _CK_PARM_DECL]
    if len(params) != 1:
        return []
    param_qt = api.to_str(api.get_type_spelling(api.get_cursor_type(params[0])))
    name = api.to_str(api.get_cursor_spelling(cursor))
    if "initializer_list" in param_qt or _is_copy_or_move_ctor(api, cursor, name):  # uk-compat std-api
        return []
    if api.is_explicit_method and api.is_explicit_method(cursor):
        return []
    prefix, _ = _source_slice(api, cursor, prov, ctx)
    if re.search(r"\bexplicit\b", prefix):
        return []
    return [(0, "MISRA-M23-014", "Single-parameter converting constructor must be explicit.")]


def _check_global_and_switch(api: LibClangApi, cursor: CXCursor, in_ns_scope: bool) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-015 mutable globals and MISRA-M23-016 switch default branches.

    @satisfies REQ-VG-013-15
    """
    if cursor.kind == _CK_VAR_DECL and in_ns_scope:
        parent = api.get_semantic_parent(cursor)
        if parent.kind not in (_CK_TRANSLATION_UNIT, _CK_NAMESPACE, _CK_LINKAGE_SPEC):
            return []
        if api.get_storage_class(cursor) == _SC_EXTERN:
            return []
        cx_type = api.get_cursor_type(cursor)
        if api.is_const_type(cx_type) or api.is_const_type(api.get_canonical_type(cx_type)):
            return []
        name = api.to_str(api.get_cursor_spelling(cursor))
        return [(0, "MISRA-M23-015", f"Mutable global variable '{name}' violates MISRA C++:2023.")]
    if cursor.kind == _CK_SWITCH_STMT:
        kids = api.children(cursor)
        grandkids = [g for k in kids if k.kind == _CK_COMPOUND_STMT for g in api.children(k)]
        if any(n.kind == _CK_DEFAULT_STMT for n in (*kids, *grandkids)):
            return []
        return [(0, "MISRA-M23-016", "Switch statement requires a default branch.")]
    return []


def _record_special_members(api: LibClangApi, kids: list[CXCursor]) -> set[str]:
    """Return the set of user-declared special member function slots on a class cursor.

    @satisfies REQ-VG-013-15
    """
    seen: set[str] = set()
    for kid in kids:
        if kid.kind == _CK_DESTRUCTOR:
            seen.add("dtor")
        elif kid.kind == _CK_CONSTRUCTOR:
            seen.update(("copy_ctor",) if api.is_copy_ctor(kid) else (("move_ctor",) if api.is_move_ctor(kid) else ()))
        elif kid.kind == _CK_CXX_METHOD:
            is_cp = bool(api.is_copy_assign and api.is_copy_assign(kid))
            is_mv = bool(api.is_move_assign and api.is_move_assign(kid))
            seen.update(("copy_assign",) if is_cp else (("move_assign",) if is_mv else ()))
    return seen


def _check_class_oop_rules(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-017 virtual destructors and MISRA-M23-018 Rule of Five.

    @satisfies REQ-VG-013-15
    """
    del prov, ctx
    if cursor.kind not in (_CK_CLASS, _CK_STRUCT) or not api.is_definition(cursor):
        return []
    name = api.to_str(api.get_cursor_spelling(cursor))
    if not name:
        return []
    kids = api.children(cursor)
    hits: list[tuple[int, str, str]] = []
    has_base = any(k.kind == _CK_CXX_BASE_SPEC for k in kids)
    has_final = any(k.kind == _CK_FINAL_ATTR for k in kids)
    has_virt = any(k.kind == _CK_CXX_METHOD and api.is_virtual_method(k) for k in kids)
    has_virt_dtor = any(k.kind == _CK_DESTRUCTOR and api.is_virtual_method(k) for k in kids)
    if has_virt and not has_base and not has_final and not has_virt_dtor:
        hits.append((0, "MISRA-M23-017", f"Polymorphic base class '{name}' requires a virtual destructor."))
    seen = _record_special_members(api, kids)
    if 0 < len(seen) < 5:
        hits.append((0, "MISRA-M23-018", f"Class '{name}' declares {len(seen)}/5 special member functions (follow Rule of Zero or Rule of Five)."))
    return hits


def _is_non_const_method_candidate(api: LibClangApi, cursor: CXCursor, kids: list[CXCursor]) -> tuple[bool, str]:
    """Return (should_check, name) for MISRA-M23-019 on a method or method template.

    @satisfies REQ-VG-013-20
    """
    name = api.to_str(api.get_cursor_spelling(cursor))
    is_tmpl_member = cursor.kind == _CK_FUNCTION_TEMPLATE and api.get_semantic_parent(cursor).kind in (_CK_CLASS, _CK_STRUCT)
    if cursor.kind != _CK_CXX_METHOD and not is_tmpl_member:
        return False, name
    ret_qt = api.to_str(api.get_type_spelling(api.get_result_type(cursor)))
    if api.is_static_method(cursor) or api.is_const_method(cursor) or api.is_virtual_method(cursor):
        return False, name
    if any(k.kind == _CK_OVERRIDE_ATTR for k in kids) or name in _IMPLICIT_STATIC_OPS or name in _MUTATING_METHOD_NAMES:
        return False, name
    return not (ret_qt.endswith("&") and "const" not in ret_qt), name


def _is_mutating_cx_type(api: LibClangApi, cx_type: Any) -> bool:
    """Return True when cx_type is a non-const object pointer or lvalue reference.

    @satisfies REQ-VG-013-20
    """
    canon = api.get_canonical_type(cx_type)
    if canon.kind not in (_CK_TYPE_POINTER, _CK_TYPE_LVAL_REF):
        return False
    pointee = api.get_pointee_type(canon)
    return not api.is_const_type(pointee) and pointee.kind not in (_CK_TYPE_FUNC_PROTO, _CK_TYPE_FUNC_NOPROTO)


def _expr_touches_this(api: LibClangApi, cursor: CXCursor, aliases: set[str]) -> bool:
    """Return True when cursor references explicit/implicit this or a mutable member alias.

    @satisfies REQ-VG-013-20
    """
    for node in (cursor, *api.descendants(cursor)):
        if node.kind == _CK_CXX_THIS_EXPR:
            return True
        if node.kind == _CK_MEMBER_REF_EXPR and not any(_CK_FIRST_EXPR <= c.kind <= _CK_LAST_EXPR for c in api.children(node)):
            return True
        if node.kind == _CK_DECL_REF_EXPR and api.to_str(api.get_cursor_spelling(node)) in aliases:
            return True
    return False


def _collect_this_aliases(api: LibClangApi, descs: list[CXCursor]) -> set[str]:
    """Collect local mutable reference or pointer variables initialised from this members.

    @satisfies REQ-VG-013-20
    """
    aliases: set[str] = set()
    for desc in descs:
        if desc.kind != _CK_VAR_DECL or not _is_mutating_cx_type(api, api.get_cursor_type(desc)):
            continue
        exprs = [c for c in api.children(desc) if _CK_FIRST_EXPR <= c.kind <= _CK_LAST_EXPR]
        if exprs and _expr_touches_this(api, exprs[-1], aliases):
            name = api.to_str(api.get_cursor_spelling(desc))
            if name:
                aliases.add(name)
    return aliases


def _call_args_mutate_this(api: LibClangApi, ref: CXCursor, args: list[CXCursor], aliases: set[str]) -> bool:
    """Return True when a call passes a member or alias by non-const pointer or reference.

    @satisfies REQ-VG-013-20
    """
    fn_type = api.get_cursor_type(ref)
    n_params = int(api.get_num_arg_types(fn_type)) if api.get_num_arg_types else -1
    for idx, arg in enumerate(args):
        if not _expr_touches_this(api, arg, aliases):
            continue
        if 0 <= idx < n_params and api.get_arg_type:
            if _is_mutating_cx_type(api, api.get_arg_type(fn_type, idx)):
                return True
        else:
            canon = api.get_canonical_type(api.get_cursor_type(arg))
            if canon.kind == _CK_TYPE_POINTER and _is_mutating_cx_type(api, canon):
                return True
    return False


def _call_mutates_this(api: LibClangApi, desc: CXCursor, aliases: set[str]) -> bool:
    """Return True when a call expression invokes a non-const method or mutating argument on this.

    @satisfies REQ-VG-013-20
    """
    dkids = api.children(desc)
    if not dkids:
        return False
    ref = api.get_referenced(desc)
    if dkids[0].kind == _CK_MEMBER_REF_EXPR:
        mref = ref if ref.kind == _CK_CXX_METHOD else api.get_referenced(dkids[0])
        is_const_call = mref.kind == _CK_CXX_METHOD and bool(api.is_const_method(mref))
        if _expr_touches_this(api, dkids[0], aliases) and not is_const_call:
            return True
        return _call_args_mutate_this(api, mref, dkids[1:], aliases)
    if ref.kind == _CK_CXX_METHOD and not api.is_static_method(ref):
        if not api.is_const_method(ref) and _expr_touches_this(api, dkids[0], aliases):
            return True
        return _call_args_mutate_this(api, ref, dkids[2:], aliases)
    args = [c for c in dkids if _CK_FIRST_EXPR <= c.kind <= _CK_LAST_EXPR] if ref.kind == _CK_CONSTRUCTOR else dkids[1:]
    return _call_args_mutate_this(api, ref, args, aliases)


def _stmt_mutates_this(api: LibClangApi, desc: CXCursor, aliases: set[str]) -> bool:
    """Return True when one native libclang descendant cursor mutates this or a mutable alias.

    @satisfies REQ-VG-013-20
    """
    is_assign = desc.kind in (_CK_BINARY_OPERATOR, _CK_COMPOUND_ASSIGN) and api.get_binop_kind(desc) in _ASSIGN_BINOPS
    is_inc = desc.kind == _CK_UNARY_OPERATOR and api.get_unop_kind(desc) in _INC_DEC_UNOPS
    if is_assign or is_inc:
        dkids = api.children(desc)
        return bool(dkids) and _expr_touches_this(api, dkids[0], aliases)
    if desc.kind == _CK_CALL_EXPR:
        return _call_mutates_this(api, desc, aliases)
    if desc.kind != _CK_RETURN_STMT:
        return False
    rkids = api.children(desc)
    return bool(rkids) and _is_mutating_cx_type(api, api.get_cursor_type(rkids[0])) and _expr_touches_this(api, rkids[0], aliases)


def _check_const_method(api: LibClangApi, cursor: CXCursor) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-019 non-static member functions missing const qualification.

    @satisfies REQ-VG-013-20
    """
    kids = api.children(cursor)
    body = next((k for k in kids if k.kind == _CK_COMPOUND_STMT), None)
    check, name = _is_non_const_method_candidate(api, cursor, kids)
    if body is None or not check:
        return []
    descs = api.descendants(body)
    aliases = _collect_this_aliases(api, descs)
    if any(_stmt_mutates_this(api, desc, aliases) for desc in descs):
        return []
    return [(0, "MISRA-M23-019", f"Non-mutating member function '{name}' must be marked const.")]


def _collect_mutated_param_names(api: LibClangApi, descs: list[CXCursor], returns_mut: bool) -> set[str]:
    """Collect parameter names modified, passed to calls, or returned by mutable handle.

    @satisfies REQ-VG-013-15
    """
    mutated: set[str] = set()
    for desc in descs:
        is_assign = desc.kind in (_CK_BINARY_OPERATOR, _CK_COMPOUND_ASSIGN) and api.get_binop_kind(desc) in _ASSIGN_BINOPS
        is_inc = desc.kind == _CK_UNARY_OPERATOR and api.get_unop_kind(desc) in _INC_DEC_UNOPS
        if is_assign or is_inc:
            dkids = api.children(desc)
            if dkids:
                mutated.update(api.to_str(api.get_cursor_spelling(n)) for n in (dkids[0], *api.descendants(dkids[0])) if n.kind == _CK_DECL_REF_EXPR)
        elif desc.kind == _CK_CALL_EXPR or (desc.kind == _CK_RETURN_STMT and returns_mut):
            mutated.update(api.to_str(api.get_cursor_spelling(n)) for n in api.descendants(desc) if n.kind == _CK_DECL_REF_EXPR)
    return mutated


def _check_const_params(api: LibClangApi, cursor: CXCursor, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-020 unmodified non-const pointer and reference parameters.

    @satisfies REQ-VG-013-15
    """
    if cursor.kind not in (_CK_FUNCTION_DECL, _CK_CXX_METHOD) or (cursor.kind == _CK_CXX_METHOD and api.is_virtual_method(cursor)):
        return []
    kids = api.children(cursor)
    body = next((k for k in kids if k.kind == _CK_COMPOUND_STMT), None)
    if body is None or any(k.kind == _CK_OVERRIDE_ATTR for k in kids):
        return []
    targets: dict[str, int] = {}
    for parm in (k for k in kids if k.kind == _CK_PARM_DECL):
        pname = api.to_str(api.get_cursor_spelling(parm))
        if pname and _has_mutating_ref_or_ptr(api.to_str(api.get_type_spelling(api.get_cursor_type(parm)))):
            targets[pname] = resolve_cursor_provenance(api, api.get_cursor_loc(parm), ctx).report_line
    if not targets:
        return []
    descs = api.descendants(body)
    referenced = {api.to_str(api.get_cursor_spelling(d)) for d in descs if d.kind == _CK_DECL_REF_EXPR}
    returns_mut = _has_mutating_ref_or_ptr(api.to_str(api.get_type_spelling(api.get_result_type(cursor))))
    mutated = _collect_mutated_param_names(api, descs, returns_mut)
    return [(ln, "MISRA-M23-020", f"Unmodified pointer or reference parameter '{pn}' must be const.") for pn, ln in targets.items() if pn in referenced and pn not in mutated]


def _unwrap_unexposed(api: LibClangApi, cursor: CXCursor) -> CXCursor:
    """Strip transparent UnexposedExpr wrappers around an expression cursor.

    @satisfies REQ-VG-013-16
    """
    cur = cursor
    while cur.kind == _CK_UNEXPOSED_EXPR:
        kids = api.children(cur)
        if not kids:
            break
        cur = kids[0]
    return cur


def _check_obvious_auto(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-021 restricting auto declarations to obvious initialisers.

    @satisfies REQ-VG-013-16
    """
    if cursor.kind != _CK_VAR_DECL:
        return []
    kids = api.children(cursor)
    if not kids:
        return []
    prefix, full = _source_slice(api, cursor, prov, ctx)
    if not re.search(r"\bauto\b", prefix):
        return []
    init = _unwrap_unexposed(api, kids[-1])
    is_obvious = init.kind in _OBVIOUS_INIT_KINDS or bool(_TEMPLATE_CALL_RHS_RE.search(full))
    if not is_obvious and init.kind == _CK_CALL_EXPR:
        ref = api.get_referenced(init)
        is_obvious = ref.kind in (_CK_CONSTRUCTOR, _CK_CLASS, _CK_STRUCT)
    if is_obvious:
        return []
    name = api.to_str(api.get_cursor_spelling(cursor))
    return [(0, "MISRA-M23-021", f"Non-obvious 'auto' on '{name}'; state the explicit type or use an explicit template, cast, constructor, or lambda initialiser.")]


def _classify_bool_cast(src: str) -> str | None:
    """Return the implicit-to-bool conversion category for canonical src, or None.

    @satisfies REQ-VG-013-16
    """
    if src in _FLOAT_TYPE_BITS:
        return "FloatingToBoolean"
    if src in _INT_TYPE_INFO:
        return "IntegralToBoolean"
    return "PointerToBoolean" if ("*" in src and "(" not in src) else None


def _is_unsafe_int_conversion(src: str, dst: str) -> bool:
    """Return True when converting canonical integer type src to dst can lose range or sign.

    @satisfies REQ-VG-013-16
    """
    sb, ss = _INT_TYPE_INFO[src]
    db, ds = _INT_TYPE_INFO[dst]
    src_min, src_max = (-(1 << (sb - 1)), (1 << (sb - 1)) - 1) if ss else (0, (1 << sb) - 1)
    dst_min, dst_max = (-(1 << (db - 1)), (1 << (db - 1)) - 1) if ds else (0, (1 << db) - 1)
    return src_min < dst_min or src_max > dst_max


def _classify_implicit_cast(src: str, dst: str, child_kind: int) -> tuple[str, str] | None:
    """Classify an implicit conversion from canonical src to dst type name.

    @satisfies REQ-VG-013-16
    """
    if dst == "bool":
        label = _classify_bool_cast(src)
        return (label, f"Disallow implicit {label} conversion from '{src}' to '{dst}'; use explicit cast or comparison.") if label else None
    if src in _FLOAT_TYPE_BITS and dst in _INT_TYPE_INFO:
        return ("FloatingToIntegral", f"Disallow implicit FloatingToIntegral conversion from '{src}' to '{dst}'; use explicit cast or comparison.")
    if src in _FLOAT_TYPE_BITS and _FLOAT_TYPE_BITS.get(dst, 1024) < _FLOAT_TYPE_BITS[src]:
        return ("FloatingCast", f"Disallow implicit narrowing float conversion from '{src}' to '{dst}'; use explicit static_cast.")
    if src in _INT_TYPE_INFO and dst in _INT_TYPE_INFO and child_kind != _CK_INTEGER_LITERAL:
        if _is_unsafe_int_conversion(src, dst):
            return ("IntegralCast", f"Disallow implicit narrowing or sign-changing integral conversion from '{src}' to '{dst}'; use explicit static_cast.")
    return None


def _check_implicit_cast(api: LibClangApi, cursor: CXCursor, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-023 unsafe implicit scalar and pointer conversions.

    @satisfies REQ-VG-013-16
    """
    if cursor.kind != _CK_UNEXPOSED_EXPR or bool(ctx.get("in_explicit_cast")):
        return []
    kids = api.children(cursor)
    if len(kids) != 1:
        return []
    child = kids[0]
    src = _norm_type(api, api.get_cursor_type(child))
    dst = _norm_type(api, api.get_cursor_type(cursor))
    if not src or not dst or src == dst:
        return []
    verdict = _classify_implicit_cast(src, dst, child.kind)
    return [(0, "MISRA-M23-023", verdict[1])] if verdict is not None else []


def _check_logical_parens(api: LibClangApi, cursor: CXCursor) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-024 explicit parentheses around logical operator operands.

    @satisfies REQ-VG-013-16
    """
    if cursor.kind != _CK_BINARY_OPERATOR:
        return []
    opcode = int(api.get_binop_kind(cursor))
    if opcode not in (_BINOP_LAND, _BINOP_LOR):
        return []
    sym = "&&" if opcode == _BINOP_LAND else "||"
    for raw_kid in api.children(cursor):
        cur = _unwrap_unexposed(api, raw_kid)
        if cur.kind == _CK_PAREN_EXPR:
            continue
        is_op_call = cur.kind == _CK_CALL_EXPR and api.to_str(api.get_cursor_spelling(cur)).startswith("operator")
        if cur.kind not in _PAREN_REQUIRED_KINDS and not is_op_call:
            continue
        if cur.kind == _CK_BINARY_OPERATOR and int(api.get_binop_kind(cur)) == opcode:
            continue
        return [(0, "MISRA-M23-024", f"Wrap operand of logical '{sym}' in parentheses for explicit precedence.")]
    return []


def _check_explicit_conversion(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-031 explicit qualification on user-defined conversion operators.

    @satisfies REQ-VG-013-16
    """
    if cursor.kind != _CK_CONVERSION:
        return []
    if api.is_explicit_method and api.is_explicit_method(cursor):
        return []
    prefix, _ = _source_slice(api, cursor, prov, ctx)
    if re.search(r"\bexplicit\b", prefix):
        return []
    name = api.to_str(api.get_cursor_spelling(cursor))
    return [(0, "MISRA-M23-031", f"Conversion operator '{name}' must be explicit.")]


def _check_uninit_local(api: LibClangApi, cursor: CXCursor, in_ns_scope: bool) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-032 uninitialised local scalar and pointer variables.

    @satisfies REQ-VG-013-17
    """
    if in_ns_scope or cursor.kind != _CK_VAR_DECL or bool(api.children(cursor)):
        return []
    parent_kind = api.get_semantic_parent(cursor).kind
    if parent_kind in (_CK_TRANSLATION_UNIT, _CK_NAMESPACE, _CK_LINKAGE_SPEC, _CK_CLASS, _CK_STRUCT):
        return []
    if api.get_storage_class(cursor) in (_SC_EXTERN, _SC_STATIC):
        return []
    qt = _norm_type(api, api.get_cursor_type(cursor))
    if qt in _INT_TYPE_INFO or qt in _FLOAT_TYPE_BITS or "*" in qt:
        return [(0, "MISRA-M23-032", f"Initialise local variable '{api.to_str(api.get_cursor_spelling(cursor))}' at declaration.")]
    return []


def _is_move_operation(api: LibClangApi, cursor: CXCursor) -> bool:
    """Return True when cursor declares a move constructor or move assignment operator.

    @satisfies REQ-VG-013-17
    """
    if cursor.kind == _CK_CONSTRUCTOR:
        return bool(api.is_move_ctor(cursor))
    return cursor.kind == _CK_CXX_METHOD and bool(api.is_move_assign and api.is_move_assign(cursor))


def _check_noexcept_lifetime(api: LibClangApi, cursor: CXCursor) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-034 noexcept specification on destructors and move operations.

    @satisfies REQ-VG-013-17
    """
    if cursor.kind not in (_CK_DESTRUCTOR, _CK_CONSTRUCTOR, _CK_CXX_METHOD):
        return []
    if (api.is_defaulted and api.is_defaulted(cursor)) or (api.is_deleted and api.is_deleted(cursor)):
        return []
    if cursor.kind != _CK_DESTRUCTOR and not _is_move_operation(api, cursor):
        return []
    exc = int(api.get_exception_spec(cursor)) if api.get_exception_spec else _EXC_NONE
    bad = exc == _EXC_COMPUTED_NOEXCEPT if cursor.kind == _CK_DESTRUCTOR else exc not in (_EXC_DYNAMIC_NONE, _EXC_BASIC_NOEXCEPT, _EXC_COMPUTED_NOEXCEPT)
    return [(0, "MISRA-M23-034", f"Mark '{api.to_str(api.get_cursor_spelling(cursor))}' noexcept.")] if bad else []


def _check_binary_op_safety(api: LibClangApi, cursor: CXCursor, opcode: int, kids: list[CXCursor]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-029 float equality and MISRA-M23-033 signed bitwise binary operators.

    @satisfies REQ-VG-013-17
    """
    types = (_norm_type(api, api.get_cursor_type(kids[0])), _norm_type(api, api.get_cursor_type(kids[1])))
    if opcode in (_BINOP_EQ, _BINOP_NE) and any(t in _FLOAT_TYPE_BITS for t in types):
        return [(0, "MISRA-M23-029", f"Disallow direct floating-point '{'==' if opcode == _BINOP_EQ else '!='}' comparison.")]
    if opcode in _BITWISE_BINOPS and any(t in _SIGNED_INT_TYPES for t in types):
        return [(0, "MISRA-M23-033", f"Disallow bitwise '{api.to_str(api.get_cursor_spelling(cursor)) or 'bitwise'}' on signed integral operand.")]
    return []


def _check_operators_safety(api: LibClangApi, cursor: CXCursor) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-029 float equality, MISRA-M23-033 signed bitwise, and MISRA-M23-035 comma.

    @satisfies REQ-VG-013-17
    """
    if cursor.kind == _CK_UNARY_OPERATOR and int(api.get_unop_kind(cursor)) == _UNOP_BIT_NOT:
        kids = api.children(cursor)
        bad_tilde = bool(kids) and _norm_type(api, api.get_cursor_type(kids[0])) in _SIGNED_INT_TYPES
        return [(0, "MISRA-M23-033", "Disallow bitwise '~' on signed integral operand.")] if bad_tilde else []
    if cursor.kind not in (_CK_BINARY_OPERATOR, _CK_COMPOUND_ASSIGN):
        return []
    opcode = int(api.get_binop_kind(cursor))
    if opcode == _BINOP_COMMA:
        return [(0, "MISRA-M23-035", "Disallow comma operator expression.")]
    kids = api.children(cursor)
    return _check_binary_op_safety(api, cursor, opcode, kids) if len(kids) == 2 else []


def _check_sizeof_side_effects(api: LibClangApi, cursor: CXCursor, prov: CursorProvenance, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-036 for side-effecting expressions inside sizeof operands.

    @satisfies REQ-VG-013-17
    """
    if cursor.kind != _CK_UNARY_EXPR or not _source_slice(api, cursor, prov, ctx)[1].lstrip().startswith("sizeof"):
        return []
    for desc in api.descendants(cursor):
        is_assign = desc.kind in (_CK_BINARY_OPERATOR, _CK_COMPOUND_ASSIGN) and api.get_binop_kind(desc) in _ASSIGN_BINOPS
        is_inc = desc.kind == _CK_UNARY_OPERATOR and api.get_unop_kind(desc) in _INC_DEC_UNOPS
        if desc.kind == _CK_CALL_EXPR or is_assign or is_inc:
            return [(0, "MISRA-M23-036", "Disallow side effects inside sizeof operand.")]
    return []


def _check_shadow_and_recursion(api: LibClangApi, cursor: CXCursor, ctx: dict[str, Any]) -> list[tuple[int, str, str]]:
    """Check MISRA-M23-037 shadowing/ambiguous names and MISRA-M23-038 direct recursion.

    @satisfies REQ-VG-013-17
    """
    hits: list[tuple[int, str, str]] = []
    if cursor.kind in _DECL_SKIP_KINDS and api.to_str(api.get_cursor_spelling(cursor)) in _AMBIGUOUS_NAMES:
        hits.append((0, "MISRA-M23-037", f"Avoid visually ambiguous identifier '{api.to_str(api.get_cursor_spelling(cursor))}'."))
    kids = api.children(cursor)
    body = next((k for k in kids if k.kind == _CK_COMPOUND_STMT), None)
    if cursor.kind not in (_CK_FUNCTION_DECL, _CK_CXX_METHOD) or body is None:
        return hits
    params = {api.to_str(api.get_cursor_spelling(k)) for k in kids if k.kind == _CK_PARM_DECL} - {""}
    fn_name = api.to_str(api.get_cursor_spelling(cursor))
    for desc in api.descendants(body):
        if desc.kind == _CK_VAR_DECL and api.to_str(api.get_cursor_spelling(desc)) in params:
            hits.append((resolve_cursor_provenance(api, api.get_cursor_loc(desc), ctx).report_line, "MISRA-M23-037", f"Local variable '{api.to_str(api.get_cursor_spelling(desc))}' shadows a parameter."))
        elif desc.kind == _CK_DECL_REF_EXPR and api.equal_cursors(api.get_referenced(desc), cursor):
            hits.append((resolve_cursor_provenance(api, api.get_cursor_loc(desc), ctx).report_line, "MISRA-M23-038", f"Direct recursion detected in '{fn_name}'."))
            break
    return hits


def _is_sliced_copy_arg(api: LibClangApi, arg: CXCursor, base_ty: str) -> str:
    """Return the derived source type when a constructor argument slices to base_ty.

    @satisfies REQ-VG-013-17
    """
    if arg.kind != _CK_UNEXPOSED_EXPR or _norm_type(api, api.get_cursor_type(arg)) != base_ty:
        return ""
    akids = api.children(arg)
    src_ty = _norm_type(api, api.get_cursor_type(akids[0])) if akids else ""
    return src_ty if src_ty and src_ty != base_ty else ""


def _check_throw_slicing(api: LibClangApi, cursor: CXCursor) -> list[tuple[int, str, str]]:
    """Detect throw expressions that slice a derived exception to a base type by value.

    @satisfies REQ-VG-013-17
    """
    if cursor.kind != _CK_CXX_THROW_EXPR:
        return []
    for desc in api.descendants(cursor):
        if desc.kind != _CK_CALL_EXPR:
            continue
        ref = api.get_referenced(desc)
        if ref.kind != _CK_CONSTRUCTOR or not (api.is_copy_ctor(ref) or api.is_move_ctor(ref)):
            continue
        base_ty = _norm_type(api, api.get_cursor_type(desc))
        for arg in api.children(desc):
            src_ty = _is_sliced_copy_arg(api, arg, base_ty)
            if src_ty:
                return [(0, "CPP_THROW_OBJECT_SLICING", f"Throw expression slices '{src_ty}' to base '{base_ty}' by value.")]
    return []


def evaluate_cursor_rules(
    api: LibClangApi,
    cursor: CXCursor,
    prov: CursorProvenance,
    ctx: dict[str, Any],
    in_ns_scope: bool,
) -> list[tuple[int, str, str]]:
    """Evaluate all native libclang MISRA C++:2023 AST rules for one project-authored cursor.

    @satisfies REQ-VG-013-17
    """
    hits: list[tuple[int, str, str]] = []
    hits.extend(_check_ctor_and_cast(api, cursor, prov, ctx))
    hits.extend(_check_global_and_switch(api, cursor, in_ns_scope))
    hits.extend(_check_class_oop_rules(api, cursor, prov, ctx))
    hits.extend(_check_const_method(api, cursor))
    hits.extend(_check_const_params(api, cursor, ctx))
    hits.extend(_check_obvious_auto(api, cursor, prov, ctx))
    hits.extend(_check_implicit_cast(api, cursor, ctx))
    hits.extend(_check_logical_parens(api, cursor))
    hits.extend(_check_explicit_conversion(api, cursor, prov, ctx))
    hits.extend(_check_uninit_local(api, cursor, in_ns_scope))
    hits.extend(_check_noexcept_lifetime(api, cursor))
    hits.extend(_check_operators_safety(api, cursor))
    hits.extend(_check_sizeof_side_effects(api, cursor, prov, ctx))
    hits.extend(_check_shadow_and_recursion(api, cursor, ctx))
    hits.extend(_check_throw_slicing(api, cursor))
    return hits
