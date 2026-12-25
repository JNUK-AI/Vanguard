"""Native libclang backend parity, diagnostics, constness, and cast promotion tests."""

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
from vanguard.config import load_config
from vanguard.libclang_ast import analyse_tu_with_libclang

_PARITY_CPP = """\
#include <cstddef>
#include <string_view>
int g_mut = 0;
int opaque();
struct Wrap { Wrap(int v) : x(v) {} int x; };
class Base { public: virtual int run() const = 0; };
struct Partial { ~Partial() noexcept(false) {} operator bool() const { return true; } };
struct ConstCheck {
    int data = 1;
    int getter() { return data; }
    int readRef(int& r) const { return r + data; }
};
int check(const int x, const int y, const double d, const std::string_view sv) {
    int uninit;
    auto inferred = opaque();
    int c = (int)d;
    int f2i = d;
    bool lg = sv == "a" || sv == "b";
    bool feq = d == 1.0;
    int bw = x & y;
    int cm = (x, y);
    int l = 0;
    size_t sz = sizeof(l++);
    switch (x) { case 1: uninit = 1; break; }
    if (lg && feq) { int x = 2; uninit = x; }
    return uninit + inferred + c + f2i + bw + cm + l + static_cast<int>(sz);
}
int rec(const int n) { if (n <= 0) { return 0; } return rec(n - 1); }
"""

_DIRECT_CPP = """\
#include <cstddef>
#include <string_view>
#include <sys/mman.h>
#include <sys_wrap.h>
int g_mut = 0;
int opaque();
struct Wrap { Wrap(int v) : x(v) {} int x; };
class Base { public: virtual int run() const = 0; };
struct Partial { ~Partial() noexcept(false) {} operator bool() const { return true; } };
struct ConstCheck { int data = 1; int getter() { return data; } int readRef(int& r) const { return r + data; } };
int check(const int x, const int y, const double d, const float fl, const void* const p, const std::string_view sv) {
    int uninit;
    auto inferred = opaque();
    const bool ok_map = (p == MAP_FAILED) || (p == MAP_FAILED);
    const bool bad_arg = SYS_WRAP((int)d);
    const float nf = d; const int f2i = d; const double widen = fl;
    const bool pb = p; const bool ib = x; const bool db = d;
    bool lg = sv == "a" || sv == "b"; bool feq = d == 1.0;
    int bw = x & y; int bwn = ~x; int cm = (x, y); int l = 0; size_t sz = sizeof(l++);
    switch (x) { case 1: uninit = 1; break; }
    if (ok_map && bad_arg && lg && feq && pb && ib && db) { int x = 2; uninit = x; }
    (void)nf; (void)widen; (void)bwn;
    return uninit + inferred + f2i + bw + cm + l + static_cast<int>(sz);
}
int rec(const int n) { if (n <= 0) { return 0; } return rec(n - 1); }
"""

_STATICS_HPP = """\
#pragma once
#include <cstddef>
namespace app {
class Widget {
public:
    static int inClass(int x) { return x + 1; }
    static constexpr int inConstexpr(int x) { return x + 2; }
    static consteval int inConsteval(int x) { return x + 3; }
    static inline int inInline(int x) noexcept { return x + 4; }
    static int operator()(int x) { return x; }
    static int operator[](int x) { return x; }
    static int sharedName(int x) { return x + 5; }
    static int outOfLine(int x);
    template <typename T> static T tmplIn(T x) { return x; }
    template <typename T> static T tmplOut(T x);
    template <typename T> T nonStaticTmplAfterStatic(T x);
    struct Nested { static int nestedOut(int x); };
    int value = 0;
};
class CallOutOfLine { public: static int operator()(int x); static int operator[](int x); };
template <typename T> T Widget::tmplOut(T x) { return x; }
template <> inline int Widget::tmplOut<int>(int x) { return x + 1; }
template <typename T> T Widget::nonStaticTmplAfterStatic(T x) { return x + static_cast<T>(value); }
template <typename T> class Box { public: static T makeOut(T x); };
template <typename T> class Box<T*> { public: static int makePtrOut(); };
template <typename T> T Box<T>::makeOut(T x) { return x; }
template <typename T> int Box<T*>::makePtrOut() { return 7; }
template <> inline int Box<int>::makeOut(int x) { return x + 1; }
struct CustomAlloc {
    void* operator new(std::size_t) { return nullptr; }
    void operator delete(void*) noexcept {}
    void* operator new[](std::size_t);
    void operator delete[](void*) noexcept;
};
struct NonStaticCases {
    int data = 3;
    int sharedName(int x) { return x + data; }
    int withStaticLocal() { static int counter = 0; return counter + data; }
    int beforeStaticField() { return data; }
    static int staticField;
    int outOfLineNonStatic();
};
}
"""

_STATICS_CPP = """\
#include "statics.hpp"
namespace app {
int Widget::outOfLine(int x) { return x + 10; }
int Widget::Nested::nestedOut(int x) { return x + 20; }
int CallOutOfLine::operator()(int x) { return x + 1; }
int CallOutOfLine::operator[](int x) { return x + 2; }
void* CustomAlloc::operator new[](std::size_t) { return nullptr; }
void CustomAlloc::operator delete[](void*) noexcept {}
int NonStaticCases::outOfLineNonStatic() { return data; }
int useAll() {
    auto lam = [](int x) static { return x + 1; };
    Widget w;
    return Widget::inClass(1) + Widget::inConstexpr(1) + Widget::inConsteval(1)
        + Widget::inInline(1) + Widget::sharedName(1) + Widget::outOfLine(1)
        + Widget::tmplIn(1) + Widget::tmplOut(1) + Widget::tmplOut(1.0)
        + w.nonStaticTmplAfterStatic(1) + Widget::Nested::nestedOut(1)
        + CallOutOfLine()(1) + CallOutOfLine()[1]
        + Box<int>::makeOut(1) + Box<double>::makeOut(1.0) + Box<int*>::makePtrOut() + lam(1);
}
}
"""

_CASTS_PARITY_CPP = """\
#include <stdint.h>
int take_int(int x) { return x; }
uint8_t ok_static(int v) { return static_cast<uint8_t>(v); }
int ok_f2i(double d) { return static_cast<int>(d); }
float ok_narrow_f(double d) { return static_cast<float>(d); }
bool ok_bool_int(int v) { return static_cast<bool>(v); }
bool ok_bool_ptr(const void* p) { return static_cast<bool>(p); }
bool ok_bool_dbl(double d) { return static_cast<bool>(d); }
uint8_t ok_func_cast(int v) { return uint8_t(v); }
bool ok_eq_u8(uint8_t a, uint8_t b) { return a == b; }
bool ok_eq_u16(uint16_t a, uint16_t b) { return a == b; }
bool ok_eq_bool(bool a, bool b) { return a == b; }
uint16_t ok_sum(uint8_t a, uint8_t b) { return static_cast<uint16_t>(a + b); }
int ok_widen_u8(uint8_t a) { return a; }
int ok_widen_u16(uint16_t a) { return a; }
int64_t ok_widen_u32_i64(uint32_t a) { return a; }
uint8_t bad_nested(double d) { return static_cast<uint8_t>(take_int(d)); }
int32_t bad_u32_i32(uint32_t a) { return a; }
int16_t bad_u16_i16(uint16_t a) { return a; }
uint32_t bad_i16_u32(int16_t a) { return a; }
uint64_t bad_i32_u64(int32_t a) { return a; }
int32_t bad_i64_i32(int64_t a) { return a; }
uint16_t bad_u32_u16(uint32_t a) { return a; }
"""

_M019_PARITY_CPP = """\
#include <stddef.h>
struct Cap {
    int id = 0;
    Cap() = default;
    Cap(const Cap&) = default;
    Cap& operator=(const Cap& o) { id = o.id; return *this; }
    Cap& operator++() { ++id; return *this; }
    bool operator==(const Cap& o) const { return id == o.id; }
    void clear() { id = 0; }
    int get() const { return id; }
};
struct Vec {
    Cap data[4];
    Cap& operator[](size_t i) { return data[i]; }
    const Cap& operator[](size_t i) const { return data[i]; }
};
struct Lock { int held = 0; };
struct Guard { Lock& ref; explicit Guard(Lock& l) : ref(l) { ref.held = 1; } };
struct Reader { explicit Reader(const Lock& l) { (void)l; } };
struct Base {
    int bx = 0;
    void baseHelper() { bx = 1; }
    template <typename T> void tmplHelper(T v) { bx = static_cast<int>(v); }
};
void mutate_ref(int& r) { r = 1; }
void mutate_ptr(int* p) { *p = 1; }
void copy_buf(void* dst, const void* src, size_t n) { (void)dst; (void)src; (void)n; }
void read_val(int r) { (void)r; }
void read_cref(const int& r) { (void)r; }
void read_cptr(const int* p) { (void)p; }
void read_cap_val(Cap c) { (void)c; }
struct Service : Base {
    int count = 0; char buf[16] = {}; int* raw_ptr = nullptr;
    Cap item; Cap slots[4]; Cap* ptr = nullptr; Vec vec; Lock lock_;
    void helper() { count = 1; }
    void constHelper() const { (void)count; }
    static void staticHelper() {}
    Cap& getSlot(size_t i) { return slots[i]; }
    void m_implicit_call() { helper(); }
    void m_explicit_this_call() { this->helper(); }
    void m_base_call() { Base::baseHelper(); }
    void m_tmpl_call() { tmplHelper<int>(1); }
    void m_inner_call() { item.clear(); }
    void m_ptr_call() { ptr->clear(); }
    void m_slot_clear() { slots[0].clear(); }
    void m_get_slot_clear() { getSlot(0).clear(); }
    void m_compound_assign() { count += 1; }
    void m_op_assign() { Cap tmp; item = tmp; }
    void m_op_inc() { ++item; }
    void m_slot_assign(const Cap& c) { slots[0] = c; }
    void m_vec_assign(const Cap& c) { vec[0] = c; }
    void m_local_ref_alias() { Cap& s = slots[0]; s.id = 5; }
    void m_local_ptr_alias() { Cap* t = ptr; t->id = 1; }
    void m_pass_ref() { mutate_ref(count); }
    void m_pass_addr() { mutate_ptr(&count); }
    void m_pass_raw_ptr() { mutate_ptr(raw_ptr); }
    void m_pass_buf() { copy_buf(buf, buf, 4); }
    void m_guard() { Guard g(lock_); (void)g; }
    char* m_ret_arr() { return buf; }
    int* m_ret_addr() { return &count; }
    int nm_read_field() { return count; }
    void nm_call_const_helper() { constHelper(); }
    void nm_call_item_const() { (void)item.get(); }
    void nm_call_static() { staticHelper(); }
    void nm_read_val() { read_val(count); }
    void nm_read_cref() { read_cref(count); }
    void nm_read_cptr() { read_cptr(&count); }
    void nm_reader_guard() { Reader r(lock_); (void)r; }
    void nm_read_cap_val() { read_cap_val(item); }
    bool nm_const_eq(const Cap& o) { return item == o; }
    int nm_local_obj() { Cap loc; loc.id = 5; loc.clear(); return loc.get() + count; }
    int nm_param_mut(Cap& p) { p.clear(); return count; }
    int* nm_ret_null() { return nullptr; }
};
template <typename T> struct TmplBox { T val{}; void help() { val = T{}; } void callHelp() { help(); } T readVal() { return val; } };
"""


class CodeStandardsLibclangTests(unittest.TestCase):
    def _cfg(self, root: pathlib.Path, extra: str = "") -> dict[str, object]:
        (root / "vanguard.toml").write_text("[code_standards]\n" + extra, encoding="utf-8")
        return resolve_code_standards_config(load_config(root))

    def test_libclang_and_json_backend_semantic_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "parity.cpp").write_text(_PARITY_CPP, encoding="utf-8")
            results: dict[str, set[tuple[str, str, int]]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    f'[code_standards]\ncpp_roots = ["src"]\nclang_ast_backend = "{backend}"\nenforce_namespace_matches_directory = false\n',
                    encoding="utf-8",
                )
                rep = evaluate_code_standards(load_config(root))
                results[backend] = {(f["rule_id"], f["file"], f["line"]) for f in rep["findings"] if f["category"] == "misra_cpp23_ast"}
            self.assertEqual(results["libclang"], results["json"])
            rules = {r[0] for r in results["libclang"]}
            for num in (1, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 29, 31, 32, 33, 34, 35, 36, 37, 38):
                self.assertIn(f"MISRA-M23-{num:03d}", rules)

    def test_libclang_in_process_direct_api_and_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sys_inc, src = root / "sysinc", root / "src"
            sys_inc.mkdir()
            src.mkdir()
            (sys_inc / "sys_wrap.h").write_text("#define SYS_WRAP(arg) ((arg) != 0)\n", encoding="utf-8")
            good, bad = src / "direct.cpp", src / "broken.cpp"
            good.write_text(_DIRECT_CPP, encoding="utf-8")
            bad.write_text("this is invalid c++;\n", encoding="utf-8")
            res = analyse_tu_with_libclang({
                "target": str(good), "is_header": False, "flags": ["-std=c++23", "-isystem", str(sys_inc)],
                "source_root": str(root), "project_files": {str(good.resolve()): "src/direct.cpp"},
                "exemptions_by_file": {"src/direct.cpp": {"5": ["MISRA-M23-015"]}}, "libclang_path": "", "clang_bin": "clang++",
            })
            self.assertIsNone(res["error"])
            rules = {item[2] for item in res["findings"]}
            self.assertIn("MISRA-M23-001", rules)
            self.assertNotIn("MISRA-M23-015", rules)
            for num in (14, 16, 17, 18, 19, 20, 21, 23, 24, 29, 31, 32, 33, 34, 35, 36, 37, 38):
                self.assertIn(f"MISRA-M23-{num:03d}", rules)
            self.assertIsNotNone(analyse_tu_with_libclang({"target": str(bad), "is_header": False, "flags": ["-std=c++23"], "source_root": str(root), "project_files": {str(bad.resolve()): "src/broken.cpp"}, "exemptions_by_file": {}, "libclang_path": "", "clang_bin": "clang++"})["error"])
            self.assertIn("not found", str(analyse_tu_with_libclang({"target": str(bad), "is_header": False, "flags": ["-std=c++23"], "source_root": str(root), "project_files": {}, "exemptions_by_file": {}, "libclang_path": "/nonexistent/libclang.so", "clang_bin": "clang++"})["error"]))

    def test_standalone_unincluded_header_analysed_by_clang_ast(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            inc.mkdir()
            (inc / "header_only.hpp").write_text("#pragma once\nstruct HeaderOnly {\n    HeaderOnly(int v) : x(v) {}\n    int x;\n};\n", encoding="utf-8")
            (root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["include"]\ninclude_dirs = ["include"]\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            hits = {(f["rule_id"], f["file"], f["line"]) for f in report["findings"]}
            self.assertIn(("MISRA-M23-014", "include/header_only.hpp", 3), hits)

    def test_misra_m23_019_static_methods_allowed_and_non_static_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root, 'include_dirs = ["include"]\n')
            inc, src = root / "include", root / "src"
            inc.mkdir()
            src.mkdir()
            hdr, cpp = inc / "statics.hpp", src / "statics.cpp"
            hdr.write_text(_STATICS_HPP, encoding="utf-8")
            cpp.write_text(_STATICS_CPP, encoding="utf-8")
            findings = analyse_cpp_misra_clang_ast([hdr, cpp], root, cfg, {})
            flagged = sorted(f.message for f in findings if f.rule_id == "MISRA-M23-019")
            self.assertEqual(
                flagged,
                [f"Non-mutating member function '{nm}' must be marked const." for nm in ("beforeStaticField", "nonStaticTmplAfterStatic", "outOfLineNonStatic", "sharedName", "withStaticLocal")],
                findings,
            )

    def test_misra_m23_019_static_methods_with_non_project_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["src"]\ninclude_dirs = ["include"]\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
            inc, src = root / "include", root / "src"
            inc.mkdir()
            src.mkdir()
            (inc / "external_api.hpp").write_text("#pragma once\nstruct ExternalApi { static int staticOut(int x); template <typename T> static T staticTmpl(T x); int nonStaticOut(); int field = 5; };\n", encoding="utf-8")
            (src / "external_api.cpp").write_text('#include "external_api.hpp"\nint ExternalApi::staticOut(int x) { return x + 1; }\ntemplate <typename T> T ExternalApi::staticTmpl(T x) { return x; }\ntemplate <> int ExternalApi::staticTmpl<int>(int x) { return x + 2; }\nint ExternalApi::nonStaticOut() { return field; }\nint callExternal() { ExternalApi api; return ExternalApi::staticOut(1) + ExternalApi::staticTmpl(1) + ExternalApi::staticTmpl(1.0) + api.nonStaticOut(); }\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            self.assertEqual([f["message"] for f in report["findings"] if f["rule_id"] == "MISRA-M23-019"], ["Non-mutating member function 'nonStaticOut' must be marked const."])

    def test_misra_m23_023_allows_explicit_casts_and_value_preserving_promotions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "repro.cpp").write_text("#include <stdint.h>\nuint8_t f(int value) { return static_cast<uint8_t>(value); }\nbool g(uint16_t a, uint16_t b) { return a == b; }\n", encoding="utf-8")
            (src / "casts_parity.cpp").write_text(_CASTS_PARITY_CPP, encoding="utf-8")
            results: dict[str, list[tuple[str, int]]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(f'[code_standards]\ncpp_roots = ["src"]\nclang_ast_backend = "{backend}"\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
                cfg = resolve_code_standards_config(load_config(root))
                self.assertEqual(analyse_cpp_misra_clang_ast([src / "repro.cpp"], root, cfg, {}), [])
                results[backend] = sorted((h.file, h.line) for h in analyse_cpp_misra_clang_ast([src / "casts_parity.cpp"], root, cfg, {}) if h.rule_id == "MISRA-M23-023")
            self.assertEqual(results["libclang"], results["json"])
            self.assertEqual(results["libclang"], [("src/casts_parity.cpp", ln) for ln in range(17, 24)])

    def test_misra_m23_019_implicit_this_mutations_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            target = src / "m019_parity.cpp"
            target.write_text(_M019_PARITY_CPP, encoding="utf-8")
            results: dict[str, set[str]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(f'[code_standards]\ncpp_roots = ["src"]\nclang_ast_backend = "{backend}"\nenforce_namespace_matches_directory = false\n', encoding="utf-8")
                cfg = resolve_code_standards_config(load_config(root))
                results[backend] = {h.message for h in analyse_cpp_misra_clang_ast([target], root, cfg, {}) if h.rule_id == "MISRA-M23-019"}
            self.assertEqual(results["libclang"], results["json"])
            expected_names = ("nm_read_field", "nm_call_const_helper", "nm_call_item_const", "nm_call_static", "nm_read_val", "nm_read_cref", "nm_read_cptr", "nm_reader_guard", "nm_read_cap_val", "nm_const_eq", "nm_local_obj", "nm_param_mut", "nm_ret_null", "readVal")
            self.assertEqual(results["libclang"], {f"Non-mutating member function '{nm}' must be marked const." for nm in expected_names})


if __name__ == "__main__":
    unittest.main()
