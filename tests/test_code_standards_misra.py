"""MISRA C++:2023 extended rule, header deduplication, and macro provenance tests."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.code_standards import (
    analyse_cpp_misra_clang_ast,
    evaluate_code_standards,
    resolve_code_standards_config,
)
from vanguard.code_standards_const import (
    _check_const_method,
    _check_const_params,
    _collect_json_this_aliases,
    _json_call_mutates_this,
    _json_stmt_mutates_this,
    _track_static_method_line,
)
from vanguard.config import load_config
from vanguard.misra_extra import (
    _check_explicit_conversion_op,
    _check_noexcept_lifetime,
    _check_signed_bitwise_and_float_eq,
    _check_uninitialised_local,
)

_EXTRA_AST_CPP = """\
#include <cstddef>
struct BadType final {
    operator bool() const { return true; }
    ~BadType() noexcept(false) {}
};
int bad_ast(const int x, const int y, const double a, const double b) {
    int uninit;
    const bool eq = a == b;
    const int bw = x & y;
    const int cm = (x, y);
    int l = 0;
    const size_t sz = sizeof(l++);
    if (eq) {
        int x = 1;
        uninit = x;
    } else {
        uninit = 0;
    }
    return uninit + bw + cm + l + static_cast<int>(sz);
}
int recurse(const int n) {
    if (n <= 0) {
        return 0;
    } else {
        return recurse(n - 1);
    }
}
"""

_PROVENANCE_SYS_H = """\
#define SYS_CAST_VAL ((void*)-1)
#define SYS_WRAP(arg) ((arg) != 0)
#define SYS_SWITCH(v) switch (v) { case 1: break; }
#define SYS_GLOBAL int g_sys_mut = 0;
"""
_PROVENANCE_PROJ_H = """\
#pragma once
#define PROJ_CAST(x) ((int)(x))
template <typename T> int tmpl_cast(const T v) { return (int)v; }
"""
_PROVENANCE_CPP = """\
#include <sys/mman.h>
#include <sys_macros.h>
#include "proj_hdr.hpp"
#define PROJ_WRAP_SYS(p) ((p) == MAP_FAILED)
SYS_GLOBAL
bool ok_repeated(const void* const p) { return (p == MAP_FAILED) || (p == MAP_FAILED); }
bool ok_proj_wrap(const void* const p) { return PROJ_WRAP_SYS(p); }
bool ok_sys_cast(const void* const p) { return (p == SYS_CAST_VAL) || (p == SYS_CAST_VAL); }
void ok_sys_switch(const int v) { SYS_SWITCH(v) }
bool bad_arg_cast(const double d) { return SYS_WRAP((int)d); }
bool bad_nested_macro(const double d) { return SYS_WRAP(PROJ_CAST(d)); }
int bad_direct_and_tmpl(const double d) { return (int)d + tmpl_cast(d); }
"""


class CodeStandardsMisraTests(unittest.TestCase):
    def _cfg(self, root: pathlib.Path, extra: str = "") -> dict[str, object]:
        (root / "vanguard.toml").write_text("[code_standards]\n" + extra, encoding="utf-8")
        return resolve_code_standards_config(load_config(root))

    def test_misra_m23_023_unsafe_implicit_casts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            cpp = root / "casts.cpp"
            cpp.write_text(
                "#include <cstdint>\n"
                "int bad_f2i(const double d) { return d; }\n"
                "float bad_d2f(const double d) { return d; }\n"
                "bool bad_i2b(const int x) { return x; }\n"
                "bool bad_p2b(const void* const p) { return p; }\n"
                "int bad_sign(const unsigned int u) { return u; }\n"
                "std::int8_t bad_narrow(const int x) { return x; }\n"
                "int ok_safe(const double d, const int x, const void* const p) {\n"
                "    const bool b = (x != 0) && (p != nullptr);\n"
                "    return static_cast<int>(d) + static_cast<int>(b);\n"
                "}\n",
                encoding="utf-8",
            )
            hits = analyse_cpp_misra_clang_ast([cpp], root, cfg, {})
            m023 = sorted(h.line for h in hits if h.rule_id == "MISRA-M23-023")
            self.assertEqual(m023, [2, 3, 4, 5, 6, 7], hits)

    def test_misra_m23_024_logical_operand_parens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            cpp = root / "logic.cpp"
            cpp.write_text(
                "bool bad_and(const int a, const int b) { return a > 0 && b > 0; }\n"
                "bool bad_or(const bool a, const bool b, const bool c) { return a || b && c; }\n"
                "bool ok_parens(const int a, const int b, const bool c) {\n"
                "    return ((a > 0) && (b > 0)) || (c && (a != b));\n"
                "}\n"
                "bool ok_chain(const bool a, const bool b, const bool c) { return a && b && c; }\n",
                encoding="utf-8",
            )
            hits = analyse_cpp_misra_clang_ast([cpp], root, cfg, {})
            m024 = sorted(h.line for h in hits if h.rule_id == "MISRA-M23-024")
            self.assertEqual(m024, [1, 2], hits)

    def test_misra_extra_lexical_and_control_flow_rules(self) -> None:
        from vanguard.code_standards import analyse_cpp_misra_lexical

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            cpp = root / "extra_lex.cpp"
            cpp.write_text(
                "int f(const int x) {\n"
                "    int a, b;\n"
                "    const int oct = 0755;\n"
                "    if (x == 1) {\n"
                "        a = 1;\n"
                "    } else if (x == 2) {\n"
                "        a = 2;\n"
                "    }\n"
                "    if (a = 3) {\n"
                "        b = 1;\n"
                "    } else {\n"
                "        b = 2;\n"
                "    }\n"
                "    switch (x) {\n"
                "    case 1:\n"
                "        a = 10;\n"
                "    case 2:\n"
                "        a = 20;\n"
                "        break;\n"
                "    default:\n"
                "        a = 0;\n"
                "        break;\n"
                "    }\n"
                "    return a + b + oct;\n"
                "}\n",
                encoding="utf-8",
            )
            findings, _, _ = analyse_cpp_misra_lexical(cpp, root, cfg)
            rules = {f.rule_id for f in findings}
            for expected in ("MISRA-M23-025", "MISRA-M23-026", "MISRA-M23-027", "MISRA-M23-028", "MISRA-M23-030"):
                self.assertIn(expected, rules, findings)

    def test_misra_extra_ast_safety_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["src"]\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
            src = root / "src"
            src.mkdir()
            (src / "extra_ast.cpp").write_text(_EXTRA_AST_CPP, encoding="utf-8")
            rules = {item["rule_id"] for item in evaluate_code_standards(load_config(root))["findings"]}
            for num in (29, 31, 32, 33, 34, 35, 36, 37, 38):
                self.assertIn(f"MISRA-M23-{num:03d}", rules, f"Missing MISRA-M23-{num:03d} in {sorted(rules)}")

    def test_shared_header_findings_deduplicated_across_tus(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["include", "src"]\ninclude_dirs = ["include"]\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
            inc, src = root / "include", root / "src"
            inc.mkdir()
            src.mkdir()
            (inc / "shared.hpp").write_text("#pragma once\nstruct Shared {\n    Shared(int v) : value(v) {}\n    int value;\n};\n", encoding="utf-8")
            (src / "first.cpp").write_text('#include "shared.hpp"\nint f1() { Shared s(1); return s.value; }\n', encoding="utf-8")
            (src / "second.cpp").write_text('#include "shared.hpp"\nint f2() { Shared s(2); return s.value; }\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            m014 = [f for f in report["findings"] if f["rule_id"] == "MISRA-M23-014"]
            self.assertEqual([(f["file"], f["line"]) for f in m014], [("include/shared.hpp", 3)])

    def test_header_inline_misra_exemption_is_honoured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["include", "src"]\ninclude_dirs = ["include"]\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
            inc, src = root / "include", root / "src"
            inc.mkdir()
            src.mkdir()
            (inc / "exempt_hdr.hpp").write_text(
                "#pragma once\nstruct ExemptBox {\n"
                "    // misra-cpp23-exempt: MISRA-M23-014 (auto-decay-copy) - deliberate implicit conversion\n"
                "    ExemptBox(int v) : value(v) {}\n    int value;\n};\n",
                encoding="utf-8",
            )
            (src / "use_exempt.cpp").write_text('#include "exempt_hdr.hpp"\nint use_box() { ExemptBox b(1); return b.value; }\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            self.assertEqual((report["status"], report["cpp23_exemptions_audited"]), ("PASS", 1), report["findings"])

    def test_macro_source_provenance_matrix_across_ast_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sys_inc, inc, src = root / "sysinc", root / "include", root / "src"
            for folder in (sys_inc, inc, src):
                folder.mkdir(parents=True)
            (sys_inc / "sys_macros.h").write_text(_PROVENANCE_SYS_H, encoding="utf-8")
            (inc / "proj_hdr.hpp").write_text(_PROVENANCE_PROJ_H, encoding="utf-8")
            (src / "provenance.cpp").write_text(_PROVENANCE_CPP, encoding="utf-8")
            expected = [("include/proj_hdr.hpp", 3), ("src/provenance.cpp", 10), ("src/provenance.cpp", 11), ("src/provenance.cpp", 12)]
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    f'[code_standards]\ncpp_roots = ["include", "src"]\ninclude_dirs = ["include"]\n'
                    f'system_include_dirs = ["{sys_inc}"]\nclang_ast_backend = "{backend}"\nenforce_namespace_matches_directory = false\n',
                    encoding="utf-8",
                )
                report = evaluate_code_standards(load_config(root))
                self.assertEqual(report["ast_coverage"]["backend"], backend)
                self.assertEqual(sorted((f["file"], f["line"]) for f in report["findings"] if f["rule_id"] == "MISRA-M23-001"), expected)
                self.assertEqual([f for f in report["findings"] if f["rule_id"] in ("MISRA-M23-015", "MISRA-M23-016")], [])

    def test_json_ast_constness_helpers_in_process(self) -> None:
        state: dict[str, object] = {}
        _track_static_method_line(b'  "kind": "FunctionTemplateDecl",', b"", state)
        _track_static_method_line(b'      "kind": "CXXMethodDecl",', b'      "id": "0x1",', state)
        _track_static_method_line(b'      "storageClass": "static",', b"", state)
        _track_static_method_line(b'      "kind": "CXXMethodDecl",', b'      "id": "0x2",', state)
        _track_static_method_line(b'      "previousDecl": "0x1",', b"", state)
        _track_static_method_line(b'  "kind": "CXXRecordDecl",', b"", state)
        _track_static_method_line(b'      "kind": "CXXMethodDecl",', b'      "id": "0x3",', state)
        _track_static_method_line(b'      "previousDecl": "0x2",', b"", state)
        static_ids = state["static_method_ids"]
        self.assertEqual(static_ids, {"0x1", "0x2", "0x3"})

        this_expr = {"kind": "CXXThisExpr", "type": {"qualType": "Widget *"}}
        member_lhs = {"kind": "MemberExpr", "type": {"qualType": "int"}, "inner": [this_expr]}
        alias_decl = {"kind": "VarDecl", "name": "ref", "type": {"qualType": "int &"}, "inner": [member_lhs]}
        alias_ref = {"kind": "DeclRefExpr", "type": {"qualType": "int"}, "valueCategory": "lvalue", "referencedDecl": {"name": "ref"}}
        self.assertEqual(_collect_json_this_aliases([alias_decl]), {"ref"})

        callee = {"kind": "ImplicitCastExpr", "inner": [{"kind": "DeclRefExpr", "referencedDecl": {"kind": "CXXMethodDecl", "type": {"qualType": "void (int)"}}}]}
        op_call = {"kind": "CXXOperatorCallExpr", "inner": [callee, alias_ref]}
        mem_call = {"kind": "CXXMemberCallExpr", "inner": [member_lhs]}
        ctor_call = {"kind": "CXXConstructExpr", "inner": [alias_ref]}
        self.assertTrue(_json_call_mutates_this(op_call, {"ref"}))
        self.assertTrue(_json_call_mutates_this(mem_call, {"ref"}))
        self.assertTrue(_json_call_mutates_this(ctor_call, {"ref"}))
        self.assertTrue(_json_stmt_mutates_this({"kind": "BinaryOperator", "opcode": "=", "inner": [member_lhs]}, set()))
        self.assertTrue(_json_stmt_mutates_this({"kind": "UnaryOperator", "opcode": "++", "inner": [alias_ref]}, {"ref"}))
        ret_ptr = {"kind": "ReturnStmt", "inner": [{"kind": "MemberExpr", "type": {"qualType": "int *"}, "inner": [this_expr]}]}
        self.assertTrue(_json_stmt_mutates_this(ret_ptr, set()))
        self.assertFalse(_json_stmt_mutates_this({"kind": "NullStmt"}, set()))

        pure_fn = {"kind": "CXXMethodDecl", "name": "get", "type": {"qualType": "int ()"}, "inner": [{"kind": "CompoundStmt", "inner": [{"kind": "ReturnStmt", "inner": [member_lhs]}]}]}
        mut_fn = {"kind": "CXXMethodDecl", "name": "bump", "type": {"qualType": "void ()"}, "inner": [{"kind": "CompoundStmt", "inner": [alias_decl, {"kind": "UnaryOperator", "opcode": "++", "inner": [alias_ref]}]}]}
        skip_fn = {"kind": "CXXMethodDecl", "id": "0x1", "name": "helper", "type": {"qualType": "int ()"}, "inner": [{"kind": "CompoundStmt", "inner": []}]}
        ov_fn = {"kind": "CXXMethodDecl", "name": "draw", "type": {"qualType": "void ()"}, "inner": [{"kind": "OverrideAttr"}, {"kind": "CompoundStmt", "inner": []}]}
        self.assertEqual([h[1] for h in _check_const_method(pure_fn)], ["MISRA-M23-019"])
        self.assertEqual(_check_const_method(mut_fn), [])
        self.assertEqual(_check_const_method(skip_fn, static_ids), [])
        self.assertEqual(_check_const_method(ov_fn), [])

    def test_json_ast_const_params_in_process(self) -> None:
        ref_p = lambda name, line: {"kind": "DeclRefExpr", "referencedDecl": {"name": name}, "loc": {"line": line}}
        parms = [
            {"kind": "ParmVarDecl", "name": "ro", "type": {"qualType": "int &"}, "loc": {"line": 2}},
            {"kind": "ParmVarDecl", "name": "wr", "type": {"qualType": "int *"}, "loc": {"line": 3}},
            {"kind": "ParmVarDecl", "name": "arg", "type": {"qualType": "int &"}, "loc": {"line": 4}},
            {"kind": "ParmVarDecl", "name": "ret", "type": {"qualType": "int &"}, "loc": {"line": 5}},
        ]
        body = {
            "kind": "CompoundStmt",
            "inner": [
                ref_p("ro", 6),
                {"kind": "BinaryOperator", "opcode": "=", "inner": [ref_p("wr", 7)]},
                {"kind": "CallExpr", "inner": [ref_p("fn", 8), ref_p("arg", 8)]},
                {"kind": "ReturnStmt", "inner": [ref_p("ret", 9)]},
            ],
        }
        fn = {"kind": "FunctionDecl", "type": {"qualType": "int &(int &, int *, int &, int &)"}, "inner": [*parms, body]}
        self.assertEqual([(h[0], h[1]) for h in _check_const_params(fn)], [(2, "MISRA-M23-020")])
        skip_fn = {"kind": "FunctionDecl", "isImplicit": True, "type": {"qualType": "void ()"}, "inner": []}
        self.assertEqual(_check_const_params(skip_fn), [])

    def test_misra_extra_json_ast_helpers_direct(self) -> None:
        raw_conv = "operator bool() const { return true; }"
        conv_bad = {"kind": "CXXConversionDecl", "name": "operator bool", "range": {"begin": {"offset": 0}}, "loc": {"offset": 9}}
        conv_ok = {**conv_bad, "explicit": True}
        self.assertEqual([h[1] for h in _check_explicit_conversion_op(conv_bad, {"raw_text": raw_conv})], ["MISRA-M23-031"])
        self.assertEqual(_check_explicit_conversion_op(conv_ok, {"raw_text": raw_conv}), [])
        self.assertEqual(_check_explicit_conversion_op({"kind": "CXXConversionDecl", "isImplicit": True}, {}), [])

        var_bad = {"kind": "VarDecl", "name": "x", "type": {"qualType": "int"}}
        var_init = {**var_bad, "init": "c"}
        var_static = {**var_bad, "storageClass": "static"}
        self.assertEqual([h[1] for h in _check_uninitialised_local(var_bad, False)], ["MISRA-M23-032"])
        self.assertEqual(_check_uninitialised_local(var_bad, True), [])
        self.assertEqual(_check_uninitialised_local(var_init, False), [])
        self.assertEqual(_check_uninitialised_local(var_static, False), [])

        int_arg = {"type": {"qualType": "int"}}
        dbl_arg = {"type": {"qualType": "double"}}
        ctx_in = {"project_files": {"/p/a.cpp": True}, "source_root": pathlib.Path("/p")}
        ext_node = {"kind": "BinaryOperator", "opcode": ",", "range": {"begin": {"spellingLoc": {"file": "/sys/hdr.h"}}}}
        self.assertEqual([h[1] for h in _check_signed_bitwise_and_float_eq({"kind": "UnaryOperator", "opcode": "~", "inner": [int_arg]}, ctx_in)], ["MISRA-M23-033"])
        self.assertEqual([h[1] for h in _check_signed_bitwise_and_float_eq({"kind": "BinaryOperator", "opcode": "&", "inner": [int_arg, int_arg]}, ctx_in)], ["MISRA-M23-033"])
        self.assertEqual([h[1] for h in _check_signed_bitwise_and_float_eq({"kind": "BinaryOperator", "opcode": "==", "inner": [dbl_arg, dbl_arg]}, ctx_in)], ["MISRA-M23-029"])
        self.assertEqual([h[1] for h in _check_signed_bitwise_and_float_eq({"kind": "BinaryOperator", "opcode": ","}, ctx_in)], ["MISRA-M23-035"])
        self.assertEqual(_check_signed_bitwise_and_float_eq(ext_node, ctx_in), [])

        dtor_bad = {"kind": "CXXDestructorDecl", "name": "~S", "type": {"qualType": "void () noexcept(false)"}}
        move_bad = {"kind": "CXXConstructorDecl", "name": "S", "isMoveConstructor": True, "type": {"qualType": "void (S &&)"}}
        dtor_def = {**dtor_bad, "explicitlyDefaulted": "default"}
        self.assertEqual([h[1] for h in _check_noexcept_lifetime(dtor_bad)], ["MISRA-M23-034"])
        self.assertEqual([h[1] for h in _check_noexcept_lifetime(move_bad)], ["MISRA-M23-034"])
        self.assertEqual(_check_noexcept_lifetime(dtor_def), [])

    def test_maybe_unused_discarded_call_rule_and_opt_in_default(self) -> None:
        from vanguard.code_standards_misra import analyse_cpp_misra_lexical
        from vanguard.misra_extra import check_maybe_unused_discarded_calls

        bad_src = (
            "bool revoke();\n"
            "void step() {\n"
            "    [[maybe_unused]] const bool ok = revoke();\n"
            "    [[maybe_unused]] const bool woke =\n"
            "        ep->unlinkThread(&t);\n"
            "}\n"
        )
        ok_src = (
            "bool revoke();\n"
            "bool step([[maybe_unused]] int hint) {\n"
            "    [[maybe_unused]] const int count = 4;\n"
            "    const bool ok = revoke();\n"
            "    return ok;\n"
            "}\n"
        )
        exempt_src = (
            "bool revoke();\n"
            "void step() {\n"
            "    // misra-cpp23-exempt: MISRA-M23-044 (best-effort-cleanup) - cleanup result ignored intentionally\n"
            "    [[maybe_unused]] const bool ok = revoke();\n"
            "}\n"
        )
        hits = check_maybe_unused_discarded_calls(bad_src.splitlines())
        self.assertEqual([(line, rid) for line, rid, _ in hits], [(3, "MISRA-M23-044"), (4, "MISRA-M23-044")])
        self.assertEqual(check_maybe_unused_discarded_calls(ok_src.splitlines()), [])

        with tempfile.TemporaryDirectory() as td:
            p_bad = pathlib.Path(td) / "bad.cpp"
            p_bad.write_text(bad_src, encoding="utf-8")
            p_ex = pathlib.Path(td) / "exempt.cpp"
            p_ex.write_text(exempt_src, encoding="utf-8")
            default_hits, _, _ = analyse_cpp_misra_lexical(p_bad, pathlib.Path(td), {"forbid_maybe_unused_call_discard": False})
            self.assertEqual([f.rule_id for f in default_hits if f.rule_id == "MISRA-M23-044"], [])
            on_hits, _, _ = analyse_cpp_misra_lexical(p_bad, pathlib.Path(td), {"forbid_maybe_unused_call_discard": True})
            self.assertEqual([f.rule_id for f in on_hits if f.rule_id == "MISRA-M23-044"], ["MISRA-M23-044", "MISRA-M23-044"])
            ex_hits, _, _ = analyse_cpp_misra_lexical(
                p_ex,
                pathlib.Path(td),
                {"forbid_maybe_unused_call_discard": True, "extra_cpp23_features": ["best-effort-cleanup"]},
            )
            self.assertEqual([f.rule_id for f in ex_hits if f.rule_id == "MISRA-M23-044"], [])

    def test_clang_thread_safety_rule_and_opt_in_default(self) -> None:
        from vanguard.code_standards import evaluate_code_standards
        from vanguard.config import VanguardConfig
        from vanguard.libclang_ast import check_clang_thread_safety_file, find_libclang_path

        if not find_libclang_path("", "clang++"):
            self.skipTest("libclang unavailable")
        corpus_dir = pathlib.Path(__file__).resolve().parent / "rule_corpus"
        bad_hits = check_clang_thread_safety_file(corpus_dir / "thread_safety_bad.cpp")
        ok_hits = check_clang_thread_safety_file(corpus_dir / "thread_safety_ok.cpp")
        self.assertTrue(any(h["rule_id"] == "CPP-TS-001" and h["line"] == 9 for h in bad_hits), bad_hits)
        self.assertEqual(ok_hits, [])

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            src = root / "src"
            src.mkdir()
            (src / "bad.cpp").write_text((corpus_dir / "thread_safety_bad.cpp").read_text(encoding="utf-8"), encoding="utf-8")
            base_cfg = {
                "code_standards": {
                    "cpp_roots": ["src"],
                    "include_dirs": ["src"],
                    "clang_ast_backend": "libclang",
                    "enforce_namespace_matches_directory": False,
                    "use_clang_ast": True,
                }
            }
            off_res = evaluate_code_standards(VanguardConfig(root, root / "vanguard.toml", base_cfg))
            self.assertEqual([f["rule_id"] for f in off_res["findings"] if f["rule_id"] == "CPP-TS-001"], [])
            on_cfg = {"code_standards": {**base_cfg["code_standards"], "enforce_clang_thread_safety": True}}
            on_res = evaluate_code_standards(VanguardConfig(root, root / "vanguard.toml", on_cfg))
            self.assertTrue(any(f["rule_id"] == "CPP-TS-001" for f in on_res["findings"]), on_res["findings"])

    def test_misra_m23_045_sentinel_only_enum_guard(self) -> None:
        from vanguard.code_standards import analyse_cpp_misra_lexical
        from vanguard.misra_extra import check_sentinel_only_enum_guards

        bad_src = (
            "enum class Mode : unsigned char { Invalid = 0, Fast = 1, Safe = 2 };\n"
            "struct Req { Mode mode; };\n"
            "bool acceptDirect(const Mode mode) {\n"
            "    if (mode == Mode::Invalid) { return false; }\n"
            "    return true;\n"
            "}\n"
            "bool acceptField(const Req& req) {\n"
            "    if (req.mode != Mode::Invalid) { return true; }\n"
            "    return false;\n"
            "}\n"
        )
        ok_src = (
            "enum class Mode : unsigned char { Invalid = 0, Fast = 1, Safe = 2 };\n"
            "Mode queryMode(); bool isValidMode(const Mode m);\n"
            "bool okRange(const Mode m) { return (m != Mode::Invalid) && (m <= Mode::Safe); }\n"
            "bool okAlias(const Mode m) { const auto r = static_cast<unsigned char>(m); return (m != Mode::Invalid) && (r <= static_cast<unsigned char>(Mode::Safe)); }\n"
            "bool okSwitch(const Mode m) { if (m == Mode::Invalid) { return false; } switch (m) { case Mode::Fast: return true; default: return false; } }\n"
            "bool okValidator(const Mode m) { return (m != Mode::Invalid) && isValidMode(m); }\n"
            "bool okLocal() { const Mode m = queryMode(); return m != Mode::Invalid; }\n"
        )
        exempt_src = (
            "enum class Mode : unsigned char { Invalid = 0, Fast = 1 };\n"
            "bool acceptExempt(const Mode mode) {\n"
            "    // misra-cpp23-exempt: MISRA-M23-045 (legacy-enum-check) - bounded at caller boundary\n"
            "    return mode != Mode::Invalid;\n"
            "}\n"
        )
        hits = check_sentinel_only_enum_guards(bad_src.splitlines())
        self.assertEqual([(ln, rid) for ln, rid, _ in hits], [(4, "MISRA-M23-045"), (8, "MISRA-M23-045")])
        self.assertEqual(check_sentinel_only_enum_guards(ok_src.splitlines()), [])

        with tempfile.TemporaryDirectory() as td:
            p_bad, p_ex = pathlib.Path(td) / "bad.cpp", pathlib.Path(td) / "exempt.cpp"
            p_bad.write_text(bad_src, encoding="utf-8")
            p_ex.write_text(exempt_src, encoding="utf-8")
            off_hits, _, _ = analyse_cpp_misra_lexical(p_bad, pathlib.Path(td), {"forbid_sentinel_only_enum_check": False})
            on_hits, _, _ = analyse_cpp_misra_lexical(p_bad, pathlib.Path(td), {"forbid_sentinel_only_enum_check": True})
            ex_hits, _, _ = analyse_cpp_misra_lexical(p_ex, pathlib.Path(td), {"forbid_sentinel_only_enum_check": True, "extra_cpp23_features": ["legacy-enum-check"]})
            self.assertEqual([f.rule_id for f in off_hits if f.rule_id == "MISRA-M23-045"], [])
            self.assertEqual([f.rule_id for f in on_hits if f.rule_id == "MISRA-M23-045"], ["MISRA-M23-045", "MISRA-M23-045"])
            self.assertEqual([f.rule_id for f in ex_hits if f.rule_id == "MISRA-M23-045"], [])


if __name__ == "__main__":
    unittest.main()
