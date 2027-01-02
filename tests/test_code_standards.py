"""Unit and integration tests for Clean Code, MISRA C++:2023, and project bootstrapping."""

from __future__ import annotations

import json
import os
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.code_standards import (
    analyse_cpp_clean_code,
    analyse_cpp_misra_clang_ast,
    analyse_cpp_misra_lexical,
    analyse_cpp_namespaces_and_architecture,
    analyse_python_clean_code,
    evaluate_code_standards,
    get_cpp23_exemption_catalogue,
    parse_cpp23_exemption,
    resolve_code_standards_config,
    run_external_cpp_analysers,
)
from vanguard.config import load_config
from vanguard.project_init import InitOptions, build_project_files, format_init_summary, init_project
from vanguard.ste100_check import run_ste100_check


_AST_BAD_CPP = """\
int mutableGlobal = 0;
struct Wrapper { Wrapper(int value) : v(value) {} int v; };
class UnsafeBase { public: virtual int compute() const = 0; };
int check(double d, int mode) {
    int x = (int)d;
    switch (mode) { case 1: return x; }
    return 0;
}
"""
_AST_CLEAN_CPP = """\
#include <expected>
#include <utility>
enum class Err { Bad };
constexpr int addOne(int x) noexcept { return x + 1; }
struct Safe final { explicit constexpr Safe(int v) noexcept : m(v) {} int m; };
class Interface {
public:
    Interface() = default;
    Interface(const Interface&) = delete;
    Interface& operator=(const Interface&) = delete;
    Interface(Interface&&) = delete;
    Interface& operator=(Interface&&) = delete;
    virtual ~Interface() = default;
    virtual int value() const noexcept = 0;
};
class Concrete final : public Interface { public: int value() const noexcept override { return 1; } };
std::expected<Safe, Err> makeSafe(int v) noexcept {
    if consteval { return Safe(addOne(v)); }
    switch (v) { case 0: return Safe(0); default: return Safe(v); }
}
"""
_OOP_BAD_CPP = """\
struct PartialRule5 { ~PartialRule5() {} int x = 0; };
struct ConstViolations {
    int v = 1;
    int readOnly() { return v; }
    int takeRef(int& r) const { return r + v; }
    int takePtr(int* p) const { return *p + v; }
};
int opaque() { return 7; }
void autoBad() { auto x = opaque(); auto n = 42; (void)x; (void)n; }
"""
_OOP_GOOD_CPP = """\
namespace std { template <typename T> struct shared_ptr {}; template <typename T> shared_ptr<T> make_shared() { return {}; } }
struct Obj { int x = 0; };
template <typename T> T Get() { return T{}; }
struct FullRule5 {
    FullRule5() = default;
    FullRule5(const FullRule5&) = default;
    FullRule5& operator=(const FullRule5&) = default;
    FullRule5(FullRule5&&) noexcept = default;
    FullRule5& operator=(FullRule5&&) noexcept = default;
    ~FullRule5() = default;
};
struct ConstOk {
    int v = 1;
    int readConst() const { return v; }
    void mutate() { v = 2; }
    int takeConstRef(const int& r) const { return r + v; }
    int takeConstPtr(const int* p) const { return *p + v; }
    void writeRef(int& r) const { r = v; }
};
void autoGood() {
    auto a = std::make_shared<Obj>();
    auto b = Get<Obj>();
    auto c = static_cast<double>(1);
    auto d = Obj{};
    auto lam = [](int x) { return x + 1; };
    (void)a; (void)b; (void)c; (void)d; (void)lam;
}
"""


class CodeStandardsTests(unittest.TestCase):
    def _cfg(self, root: pathlib.Path, extra: str = "") -> dict[str, object]:
        (root / "vanguard.toml").write_text("[code_standards]\n" + extra, encoding="utf-8")
        return resolve_code_standards_config(load_config(root))

    def test_python_clean_code_detects_all_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root, "py_max_function_lines = 10\npy_max_cyclomatic_complexity = 4\n")
            bad = root / "bad.py"
            bad.write_text(
                "def wide(a, b, c, d, e, f, items=[]):\n"
                "    if a:\n"
                "        if b:\n"
                "            if c:\n"
                "                if d:\n"
                "                    if e:\n"
                "                        return f\n"
                "    try:\n"
                "        value = items[0]\n"
                "        return value\n"
                "    except:\n"
                "        pass\n"
                "# x = 1\n"
                "# y = 2\n"
                "# z = 3\n",
                encoding="utf-8",
            )
            rule_ids = {f.rule_id for f in analyse_python_clean_code(bad, root, cfg)}
            for expected in ("CC-001", "CC-002", "CC-003", "CC-004", "CC-005", "CC-006", "CC-007"):
                self.assertIn(expected, rule_ids)

    def test_python_clean_code_honours_suppression_and_clean_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            clean = root / "clean.py"
            clean.write_text(
                "def add(left: int, right: int) -> int:\n"
                '    """Return sum."""\n'
                "    return left + right\n\n"
                "def six(a, b, c, d, e, f):  # clean-allow: CC-002\n"
                "    return a + b + c + d + e + f\n",
                encoding="utf-8",
            )
            self.assertEqual(analyse_python_clean_code(clean, root, cfg), [])

    def test_cpp_clean_code_metrics_and_dead_comments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root, "cpp_max_function_lines = 8\ncpp_max_parameters = 3\ncpp_max_nesting_depth = 2\ncpp_max_cyclomatic_complexity = 3\n")
            src = root / "bad.cpp"
            src.write_text(
                "int compute(int a, int b, int c, int d) {\n"
                "    if (a > 0) {\n"
                "        if (b > 0) {\n"
                "            if (c > 0) {\n"
                "                return d;\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "    return 0;\n"
                "}\n"
                "// return 1;\n"
                "// return 2;\n"
                "// return 3;\n",
                encoding="utf-8",
            )
            hits = {f.rule_id for f in analyse_cpp_clean_code(src, root, cfg)}
            for expected in ("CC-001", "CC-002", "CC-003", "CC-004", "CC-006"):
                self.assertIn(expected, hits)

    def test_misra_lexical_rules_detect_violations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            src = root / "viol.cpp"
            src.write_text(
                "#include <cstdarg>\n"
                "#define BAD(x) ((x) + 1)\n"
                "#undef BAD\n"
                "using namespace std;\n"
                "void demo(char* dst, const char* s, int x) {\n"
                "    int* p = new int(1);\n"
                "    p = reinterpret_cast<int*>(const_cast<char*>(s));\n"
                "    p = NULL;\n"
                "    strcpy(dst, s);\n"
                "    if (x > 0) return;\n"
                "    try {} catch (...) {}\n"
                "    goto end;\n"
                "end:\n"
                "    delete p;\n"
                "}\n",
                encoding="utf-8",
            )
            findings, _, count = analyse_cpp_misra_lexical(src, root, cfg)
            self.assertEqual(count, 0)
            rule_ids = {f.rule_id for f in findings}
            for num in range(2, 14):
                self.assertIn(f"MISRA-M23-{num:03d}", rule_ids)

    def test_misra_cpp23_exemptions_valid_and_invalid(self) -> None:
        catalogue = get_cpp23_exemption_catalogue()
        self.assertIn("std-expected", catalogue)
        self.assertIn("std-byteswap-unreachable", catalogue)
        self.assertIsNone(parse_cpp23_exemption("// regular comment"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            src = root / "exempt.cpp"
            src.write_text(
                "void ok(const unsigned char* raw) {\n"
                "    // misra-cpp23-exempt: MISRA-M23-002 (std-byteswap-unreachable) - hardware byte view\n"
                "    auto ptr = reinterpret_cast<const char*>(raw);\n"
                "    (void)ptr;\n"
                "}\n"
                "void bad_key(const unsigned char* raw) {\n"
                "    // misra-cpp23-exempt: MISRA-M23-002 (fake-feature) - invalid key\n"
                "    auto ptr = reinterpret_cast<const char*>(raw);\n"
                "    (void)ptr;\n"
                "}\n"
                "void bad_syntax() {\n"
                "    // misra-cpp23-exempt: malformed\n"
                "    // misra-cpp23-exempt: MISRA-M23-005 (if-consteval) - x\n"
                "}\n",
                encoding="utf-8",
            )
            findings, _, valid_count = analyse_cpp_misra_lexical(src, root, cfg)
            self.assertEqual(valid_count, 1)
            invalid_msgs = [f.message for f in findings if f.rule_id == "MISRA-EXEMPT-INVALID"]
            self.assertEqual(len(invalid_msgs), 3)
            self.assertTrue(any("fake-feature" in m for m in invalid_msgs))
            self.assertTrue(any("Malformed" in m for m in invalid_msgs))
            self.assertTrue(any("two rationale words" in m for m in invalid_msgs))

    def test_misra_clang_ast_rules_on_real_cpp23(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            bad, clean = root / "ast_bad.cpp", root / "ast_clean.cpp"
            bad.write_text(_AST_BAD_CPP, encoding="utf-8")
            clean.write_text(_AST_CLEAN_CPP, encoding="utf-8")
            hits = {f.rule_id for f in analyse_cpp_misra_clang_ast([bad], root, cfg, {})}
            for expected in ("MISRA-M23-001", "MISRA-M23-014", "MISRA-M23-015", "MISRA-M23-016", "MISRA-M23-017"):
                self.assertIn(expected, hits)
            self.assertEqual(analyse_cpp_misra_clang_ast([clean], root, cfg, {}), [])

    def test_misra_rule_of_five_const_defaults_and_obvious_auto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            bad, good = root / "oop_const_auto_bad.cpp", root / "oop_const_auto_good.cpp"
            bad.write_text(_OOP_BAD_CPP, encoding="utf-8")
            good.write_text(_OOP_GOOD_CPP, encoding="utf-8")
            findings = analyse_cpp_misra_clang_ast([bad], root, cfg, {})
            hits = {f.rule_id for f in findings}
            for expected in ("MISRA-M23-018", "MISRA-M23-019", "MISRA-M23-020", "MISRA-M23-021"):
                self.assertIn(expected, hits, findings)
            self.assertEqual(analyse_cpp_misra_clang_ast([good], root, cfg, {}), [])

    def test_external_analyser_missing_required_tool_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            dummy = root / "a.cpp"
            dummy.write_text("int main() { return 0; }\n", encoding="utf-8")
            cfg = self._cfg(root, "run_cppcheck = true\nrequire_external_tools = true\n")
            hits = run_external_cpp_analysers([dummy], root, None, cfg)
            self.assertTrue(hits == [] or hits[0].rule_id in ("MISRA-TOOL-MISSING", "MISRA-CPPCHECK"))
            # Force missing binary by invoking non-existent name directly via clang_bin check.
            cfg_no_clang = dict(cfg, clang_bin="definitely-missing-clang-binary")
            missing_hits = analyse_cpp_misra_clang_ast([dummy], root, cfg_no_clang, {})
            self.assertEqual([h.rule_id for h in missing_hits], ["MISRA-TOOL-MISSING"])
            cfg_opt_clang = dict(cfg_no_clang, require_clang_ast=False)
            self.assertEqual(analyse_cpp_misra_clang_ast([dummy], root, cfg_opt_clang, {}), [])

    def test_init_project_cpp23_compiles_and_passes_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "alpha_core"
            created = init_project(target, InitOptions(name="Alpha Core", profile="cpp23"))
            self.assertIn("Bootstrapped", format_init_summary(target, "cpp23", created))
            with self.assertRaises(RuntimeError):
                init_project(target, InitOptions(name="Alpha Core", profile="cpp23", force=False))
            self.assertEqual(vanguard_main(["format", str(target)]), 0)
            self.assertEqual(vanguard_main(["code-standards", str(target)]), 0)
            self.assertEqual(vanguard_main(["dag", str(target)]), 0)
            self.assertEqual(run_ste100_check(load_config(target)), 0)
            exe = target / "alpha_tests"
            subprocess.run(
                [
                    "clang++",
                    "-std=c++23",
                    "-Wall",
                    "-Wextra",
                    "-Wpedantic",
                    "-Werror",
                    f"-I{target / 'include'}",
                    str(target / "src" / "alpha_core" / "core" / "sample_value.cpp"),
                    str(target / "tests" / "test_core.cpp"),
                    "-o",
                    str(exe),
                ],
                check=True,
            )
            subprocess.run([str(exe)], check=True)

    def test_cpp_namespace_directory_and_architecture_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root, 'cpp_roots = ["include", "src"]\nnamespace_strip_prefix = "app"\n')
            arch_modules = {"physics"}

            ok_hpp = root / "include" / "app" / "physics" / "solver.hpp"
            ok_hpp.parent.mkdir(parents=True)
            ok_hpp.write_text(
                "namespace app::physics {\n"
                "int step();\n"
                "namespace detail { int helper(); }\n"
                "}\n"
                "namespace std { template <typename T> struct hash; }\n",
                encoding="utf-8",
            )
            self.assertEqual(analyse_cpp_namespaces_and_architecture(ok_hpp, root, cfg, arch_modules), [])

            ok_cpp = root / "src" / "app" / "physics" / "solver.cpp"
            ok_cpp.parent.mkdir(parents=True)
            ok_cpp.write_text(
                "namespace { int local() { return 1; } }\n"
                "namespace app { namespace physics { int step() { return local(); } } }\n",
                encoding="utf-8",
            )
            self.assertEqual(analyse_cpp_namespaces_and_architecture(ok_cpp, root, cfg, arch_modules), [])

            bad_hpp = root / "include" / "app" / "physics" / "bad.hpp"
            bad_hpp.write_text("namespace { int x = 0; }\nnamespace wrong { int y(); }\n", encoding="utf-8")
            bad_hits = {f.rule_id for f in analyse_cpp_namespaces_and_architecture(bad_hpp, root, cfg, arch_modules)}
            self.assertIn("MISRA-M23-022", bad_hits)

            bad_mod = root / "include" / "app" / "rogue" / "mod.hpp"
            bad_mod.parent.mkdir(parents=True)
            bad_mod.write_text("namespace app::rogue { int z(); }\n", encoding="utf-8")
            mod_hits = {f.rule_id for f in analyse_cpp_namespaces_and_architecture(bad_mod, root, cfg, arch_modules)}
            self.assertIn("ARCH-001", mod_hits)

    def test_init_project_python_and_hooks_and_invalid_profile(self) -> None:
        with self.assertRaises(ValueError):
            build_project_files("Bad", "rust")
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "beta_py"
            subprocess.run(["git", "init", str(target)], capture_output=True, check=True)
            self.assertEqual(
                vanguard_main(["init-project", str(target), "--name", "Beta Py", "--profile", "python", "--install-hooks"]),
                0,
            )
            self.assertEqual(vanguard_main(["code-standards", str(target)]), 0)
            self.assertEqual(vanguard_main(["dag", str(target)]), 0)
            self.assertEqual(run_ste100_check(load_config(target)), 0)
            for hook in ("pre-commit", "commit-msg", "pre-push"):
                hp = target / ".git" / "hooks" / hook
                self.assertTrue(hp.is_file() and bool(hp.stat().st_mode & stat.S_IXUSR))
            self.assertEqual(vanguard_main(["hook-run", "pre-commit", str(target)]), 0)
            env_proc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=target,
                env={"PYTHONPATH": str(target / "src")},
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("OK", env_proc.stderr)

    def test_vanguard_self_code_standards_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            json_out = pathlib.Path(tmp) / "standards.json"
            rc = vanguard_main(["code-standards", str(ROOT), "--json-out", str(json_out)])
            self.assertEqual(rc, 0)
            payload = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "PASS")
            self.assertGreaterEqual(payload["python_files"], 20)

    def test_mixed_project_reports_clang_ast_violations_in_headers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["include", "src"]\n'
                'include_dirs = ["include"]\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            inc = root / "include"
            src = root / "src"
            inc.mkdir()
            src.mkdir()
            (inc / "widget.hpp").write_text(
                "#pragma once\n"
                "int opaque_val();\n"
                "struct Widget {\n"
                "    Widget(int v) : value(v) {}\n"
                "    ~Widget() {}\n"
                "    int compute(double d) const {\n"
                "        auto inferred = opaque_val();\n"
                "        return (int)d + value + inferred;\n"
                "    }\n"
                "    int value;\n"
                "};\n",
                encoding="utf-8",
            )
            (src / "widget.cpp").write_text(
                '#include "widget.hpp"\n'
                "int opaque_val() { return 1; }\n"
                "int run_widget() {\n"
                "    Widget w(2);\n"
                "    return w.compute(3.0);\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            self.assertEqual(report["status"], "FAIL")
            by_rule = {(f["rule_id"], f["file"], f["line"]) for f in report["findings"]}
            self.assertIn(("MISRA-M23-014", "include/widget.hpp", 4), by_rule)
            self.assertIn(("MISRA-M23-018", "include/widget.hpp", 3), by_rule)
            self.assertIn(("MISRA-M23-021", "include/widget.hpp", 7), by_rule)
            self.assertIn(("MISRA-M23-001", "include/widget.hpp", 8), by_rule)

    def test_system_macro_c_style_cast_not_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["src"]\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            src = root / "src"
            src.mkdir()
            (src / "mmap_check.cpp").write_text(
                "#include <sys/mman.h>\n"
                "bool is_map_failed(const void* const ptr) {\n"
                "    return ptr == MAP_FAILED;\n"
                "}\n"
                "int bad_project_cast(const double value) {\n"
                "    return (int)value;\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            cast_hits = [(f["file"], f["line"]) for f in report["findings"] if f["rule_id"] == "MISRA-M23-001"]
            self.assertEqual(cast_hits, [("src/mmap_check.cpp", 6)])

    def test_project_macro_c_style_cast_still_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["src"]\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            src = root / "src"
            src.mkdir()
            (src / "macro_cast.cpp").write_text(
                "#define PROJECT_CAST(x) ((int)(x))\n"
                "int use_macro(const double value) {\n"
                "    return PROJECT_CAST(value);\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            cast_hits = [(f["file"], f["line"]) for f in report["findings"] if f["rule_id"] == "MISRA-M23-001"]
            self.assertEqual(cast_hits, [("src/macro_cast.cpp", 3)])

    def test_cpp_assignment_alignment_rule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            cpp_file = src / "align.cpp"
            cpp_file.write_text(
                "void demo() {\n"
                "    const int x = 1;\n"
                "    const double longer_name = 2.0;\n"
                "    bool ok = true;\n"
                "\n"
                "    const int a          = 1;\n"
                "    const double b_value = 2.0;\n"
                "    bool ready           = true;\n"
                "\n"
                "    int s = 1;\n"
                "    double longer_pair = 2.0;\n"
                "\n"
                "    // clean-allow: CC-008\n"
                "    int u = 1;\n"
                "    // clean-allow: CC-008\n"
                "    double vv = 2.0;\n"
                "    // clean-allow: CC-008\n"
                "    bool www = true;\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[code_standards]\ncpp_roots = ["src"]\nenforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            cfg = resolve_code_standards_config(load_config(root))
            hits = analyse_cpp_clean_code(cpp_file, root, cfg)
            cc008_lines = [h.line for h in hits if h.rule_id == "CC-008"]
            self.assertEqual(cc008_lines, [2, 4])

            (root / "vanguard.toml").write_text(
                '[code_standards]\ncpp_roots = ["src"]\ncpp_assignment_align_min_run = 4\nenforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            cfg_min4 = resolve_code_standards_config(load_config(root))
            self.assertEqual([h.line for h in analyse_cpp_clean_code(cpp_file, root, cfg_min4) if h.rule_id == "CC-008"], [])

            (root / "vanguard.toml").write_text(
                '[code_standards]\ncpp_roots = ["src"]\nenforce_assignment_alignment = false\nenforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            cfg_off = resolve_code_standards_config(load_config(root))
            self.assertEqual([h.line for h in analyse_cpp_clean_code(cpp_file, root, cfg_off) if h.rule_id == "CC-008"], [])

    def test_cc009_file_length_and_suppression(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            py_file, cpp_file = root / "long.py", root / "long.cpp"
            py_body = "\n".join(f"X{i} = {i}" for i in range(15)) + "\n"
            cpp_body = "\n".join(f"constexpr int kV{i:<2} = {i};" for i in range(15)) + "\n"
            py_file.write_text(py_body, encoding="utf-8")
            cpp_file.write_text(cpp_body, encoding="utf-8")
            cfg = self._cfg(root, "py_max_file_lines = 10\ncpp_max_file_lines = 10\n")
            self.assertEqual([f.rule_id for f in analyse_python_clean_code(py_file, root, cfg)], ["CC-009"])
            self.assertEqual([f.rule_id for f in analyse_cpp_clean_code(cpp_file, root, cfg)], ["CC-009"])
            cfg_off = self._cfg(root, "py_max_file_lines = 0\ncpp_max_file_lines = 0\n")
            self.assertEqual(analyse_python_clean_code(py_file, root, cfg_off), [])
            self.assertEqual(analyse_cpp_clean_code(cpp_file, root, cfg_off), [])
            py_file.write_text("# clean-allow: CC-009\n" + py_body, encoding="utf-8")
            cpp_file.write_text("// clean-allow: CC-009\n" + cpp_body, encoding="utf-8")
            self.assertEqual(analyse_python_clean_code(py_file, root, cfg), [])
            self.assertEqual(analyse_cpp_clean_code(cpp_file, root, cfg), [])

    def test_strict_cc004_counts_all_any_tuple_calls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "evasive.py"
            src.write_text(
                "def check(a, b, c, d, e, f):\n"
                "    return all((a, b, c, d)) and any((e, f, a, b))\n",
                encoding="utf-8",
            )
            cfg = self._cfg(root, "py_max_cyclomatic_complexity = 6\n")
            hits = [f for f in analyse_python_clean_code(src, root, cfg) if f.rule_id == "CC-004"]
            self.assertEqual(len(hits), 1)
            self.assertIn("8", hits[0].message)

    def test_python_import_dag_and_cycle_rejection(self) -> None:
        from vanguard.dag_check import run_dag_check

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pkg = root / "pkg"
            pkg.mkdir()
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            (pkg / "leaf.py").write_text("VAL = 1\n", encoding="utf-8")
            (pkg / "top.py").write_text("from .leaf import VAL\n", encoding="utf-8")
            model = root / "arch.sysml"
            model.write_text(
                'package A { part def ModuleDagSpec {\n'
                '  attribute leafDeps : String = "";\n'
                '  attribute topDeps : String = "leaf";\n} }\n',
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[dag]\nsysml_file = "arch.sysml"\npython_package = "pkg"\n', encoding="utf-8")
            self.assertEqual(run_dag_check(load_config(root)), 0)
            (pkg / "leaf.py").write_text("from .top import VAL\n", encoding="utf-8")
            self.assertEqual(run_dag_check(load_config(root)), 1)
            model.write_text(
                'package A { part def ModuleDagSpec {\n'
                '  attribute leafDeps : String = "top";\n'
                '  attribute topDeps : String = "leaf";\n} }\n',
                encoding="utf-8",
            )
            self.assertEqual(run_dag_check(load_config(root)), 1)

    def test_python_per_file_coverage_floors(self) -> None:
        from vanguard.test_matrix_drivers import _check_python_coverage_thresholds

        summary = {
            "lines_covered": 18, "lines_total": 20, "line_pct": 90.0,
            "functions_covered": 2, "functions_total": 2, "function_pct": 100.0,
            "branches_covered": 2, "branches_total": 2, "branch_pct": 100.0,
            "per_file": {
                "pkg/__init__.py": {"lines_covered": 0, "lines_total": 0, "functions_covered": 0, "functions_total": 0, "branches_covered": 0, "branches_total": 0},
                "pkg/good.py": {"lines_covered": 16, "lines_total": 16, "functions_covered": 1, "functions_total": 1, "branches_covered": 2, "branches_total": 2},
                "pkg/weak.py": {"lines_covered": 2, "lines_total": 4, "functions_covered": 1, "functions_total": 1, "branches_covered": 0, "branches_total": 0},
            },
        }
        gate = {"min_line_pct": 80.0, "min_function_pct": 90.0, "min_branch_pct": 50.0, "min_file_line_pct": 60.0}
        with self.assertRaisesRegex(RuntimeError, "pkg/weak.py lines 2/4"):
            _check_python_coverage_thresholds("cov", gate, summary)
        gate["min_file_line_pct"] = 50.0
        _check_python_coverage_thresholds("cov", gate, summary)

    def test_ste100_skips_frontmatter_and_nested_fences(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            doc = root / "SKILL.md"
            doc.write_text(
                "---\nname: demo\ndescription: A very long frontmatter line with should and may and YYYY and MD tokens that exceeds the limit.\n---\n\n"
                "# Demo\n\nThis guide checks behaviour.\n\n"
                "````markdown\n```mermaid\nflowchart LR\n  A --> B\n```\n````\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text('[ste100]\nmarkdown_files = ["SKILL.md"]\n', encoding="utf-8")
            self.assertEqual(run_ste100_check(load_config(root)), 0)

    def test_python_coverage_excludes_pep649_annotate_thunks(self) -> None:
        from vanguard.test_matrix_runtime import _COLLECTOR_SENTINEL, _parse_collector_json

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "pkg" / "typed_mod.py").write_text(
                "def add_one(value: int) -> int:\n    return value + 1\n",
                encoding="utf-8",
            )
            (root / "test_typed.py").write_text(
                "import unittest\nfrom pkg.typed_mod import add_one\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self) -> None:\n"
                "        self.assertEqual(add_one(2), 3)\n",
                encoding="utf-8",
            )
            cmd = [
                sys.executable, "-m", "vanguard.python_coverage",
                str(root), json.dumps(["pkg"]), json.dumps(["test_typed"]),
            ]
            env = {**os.environ, "PYTHONPATH": str(ROOT)}
            proc = subprocess.run(cmd, cwd=root, env=env, text=True, capture_output=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            summary = _parse_collector_json(proc.stdout, _COLLECTOR_SENTINEL, "pep649")
            mod_cov = summary["per_file"]["pkg/typed_mod.py"]
            self.assertEqual(mod_cov["lines_covered"], mod_cov["lines_total"])
            self.assertEqual(mod_cov["line_pct"], 100.0)

    def test_cpp_throw_object_slicing_both_backends(self) -> None:
        """Detect derived-to-base throw slicing in both libclang and JSON AST backends."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bad = root / "slice_bad.cpp"
            bad.write_text(
                "#include <stdexcept>\n"
                "void f(bool c) {\n"
                '    throw c ? std::range_error("a") : std::runtime_error("b");\n'
                "}\n"
                "void g() {\n"
                '    throw static_cast<std::runtime_error>(std::range_error("a"));\n'
                "}\n",
                encoding="utf-8",
            )
            good = root / "slice_good.cpp"
            good.write_text(
                "#include <stdexcept>\n"
                "void ok(bool c) {\n"
                "    if (c) {\n"
                '        throw std::range_error("a");\n'
                "    }\n"
                '    throw std::runtime_error("b");\n'
                "}\n"
                "void ok2(bool c) {\n"
                '    throw c ? std::range_error("a") : std::range_error("b");\n'
                "}\n",
                encoding="utf-8",
            )
            for backend in ("libclang", "json"):
                with self.subTest(backend=backend):
                    cfg = self._cfg(root, f'clang_ast_backend = "{backend}"\n')
                    bad_hits = [f for f in analyse_cpp_misra_clang_ast([bad], root, cfg, {}) if f.rule_id == "CPP_THROW_OBJECT_SLICING"]
                    self.assertEqual([h.line for h in bad_hits], [3, 6])
                    good_hits = [f for f in analyse_cpp_misra_clang_ast([good], root, cfg, {}) if f.rule_id == "CPP_THROW_OBJECT_SLICING"]
                    self.assertEqual(good_hits, [])

    def test_python_archive_traversal_and_unbounded_network_rules(self) -> None:
        """Detect unguarded archive extraction and network calls without timeouts."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            bad_py = root / "unsafe.py"
            bad_py.write_text(
                "import tarfile, urllib.request\n"
                "def bad_unpack(arc, dest):\n"
                "    with tarfile.open(arc) as tf:\n"
                "        tf.extractall(dest)\n"
                "def bad_file(arc, out):\n"
                "    with tarfile.open(arc) as tf:\n"
                "        out.write_bytes(tf.extractfile('x').read())\n"
                "def bad_net(url):\n"
                "    urllib.request.urlretrieve(url, 'x')\n"
                "    return urllib.request.urlopen(url)\n",
                encoding="utf-8",
            )
            bad_hits = {(f.rule_id, f.line) for f in analyse_python_clean_code(bad_py, root, cfg)}
            self.assertIn(("PY_ARCHIVE_PATH_TRAVERSAL", 4), bad_hits)
            self.assertIn(("PY_ARCHIVE_PATH_TRAVERSAL", 7), bad_hits)
            self.assertIn(("PY_UNBOUNDED_NETWORK_CALL", 9), bad_hits)
            self.assertIn(("PY_UNBOUNDED_NETWORK_CALL", 10), bad_hits)
            good_py = root / "safe.py"
            good_py.write_text(
                "import tarfile, urllib.request\n"
                "def ok_filter(arc, dest):\n"
                "    with tarfile.open(arc) as tf:\n"
                "        tf.extractall(dest, filter='data')\n"
                "def ok_contained(arc, dest_root, member):\n"
                "    with tarfile.open(arc) as tf:\n"
                "        out = (dest_root / member.name).resolve()\n"
                "        if not out.is_relative_to(dest_root):\n"
                "            raise ValueError('bad')\n"
                "        out.write_bytes(tf.extractfile(member).read())\n"
                "def ok_net(url):\n"
                "    return urllib.request.urlopen(url, timeout=30)\n"
                "def ok_suppressed(url):\n"
                "    # clean-allow: PY_UNBOUNDED_NETWORK_CALL\n"
                "    return urllib.request.urlopen(url)\n",
                encoding="utf-8",
            )
            good_hits = [
                f for f in analyse_python_clean_code(good_py, root, cfg)
                if f.rule_id in {"PY_ARCHIVE_PATH_TRAVERSAL", "PY_UNBOUNDED_NETWORK_CALL"}
            ]
            self.assertEqual(good_hits, [])

    def test_python_archive_rule_ignores_non_archive_extract(self) -> None:
        """Ignore extract() helper calls in modules without tarfile or zipfile imports."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            non_arc = root / "text_extract.py"
            non_arc.write_text(
                "def extract(text):\n    return text.strip()\n"
                "def parse_doc(rules, text):\n    return rules.extract(text), extract(text)\n",
                encoding="utf-8",
            )
            self.assertEqual(
                [f for f in analyse_python_clean_code(non_arc, root, cfg) if f.rule_id == "PY_ARCHIVE_PATH_TRAVERSAL"],
                [],
            )


if __name__ == "__main__":
    unittest.main()
