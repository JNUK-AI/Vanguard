"""Unit and integration tests for Clean Code, MISRA C++:2023, and project bootstrapping."""

from __future__ import annotations

import json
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
            bad = root / "ast_bad.cpp"
            bad.write_text(
                "int mutableGlobal = 0;\n"
                "struct Wrapper {\n"
                "    Wrapper(int value) : v(value) {}\n"
                "    int v;\n"
                "};\n"
                "class UnsafeBase {\n"
                "public:\n"
                "    virtual int compute() const = 0;\n"
                "};\n"
                "int check(double d, int mode) {\n"
                "    int x = (int)d;\n"
                "    switch (mode) {\n"
                "    case 1:\n"
                "        return x;\n"
                "    }\n"
                "    return 0;\n"
                "}\n",
                encoding="utf-8",
            )
            hits = {f.rule_id for f in analyse_cpp_misra_clang_ast([bad], root, cfg, {})}
            for expected in ("MISRA-M23-001", "MISRA-M23-014", "MISRA-M23-015", "MISRA-M23-016", "MISRA-M23-017"):
                self.assertIn(expected, hits)

            clean = root / "ast_clean.cpp"
            clean.write_text(
                "#include <expected>\n"
                "#include <utility>\n"
                "enum class Err { Bad };\n"
                "constexpr int addOne(int x) noexcept { return x + 1; }\n"
                "struct Safe final {\n"
                "    explicit constexpr Safe(int v) noexcept : m(v) {}\n"
                "    int m;\n"
                "};\n"
                "class Interface {\n"
                "public:\n"
                "    Interface() = default;\n"
                "    Interface(const Interface&) = delete;\n"
                "    Interface& operator=(const Interface&) = delete;\n"
                "    Interface(Interface&&) = delete;\n"
                "    Interface& operator=(Interface&&) = delete;\n"
                "    virtual ~Interface() = default;\n"
                "    virtual int value() const noexcept = 0;\n"
                "};\n"
                "class Concrete final : public Interface {\n"
                "public:\n"
                "    int value() const noexcept override { return 1; }\n"
                "};\n"
                "std::expected<Safe, Err> makeSafe(int v) noexcept {\n"
                "    if consteval { return Safe(addOne(v)); }\n"
                "    switch (v) {\n"
                "    case 0: return Safe(0);\n"
                "    default: return Safe(v);\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(analyse_cpp_misra_clang_ast([clean], root, cfg, {}), [])

    def test_misra_rule_of_five_const_defaults_and_obvious_auto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root)
            bad = root / "oop_const_auto_bad.cpp"
            bad.write_text(
                "struct PartialRule5 {\n"
                "    ~PartialRule5() {}\n"
                "    int x = 0;\n"
                "};\n"
                "struct ConstViolations {\n"
                "    int v = 1;\n"
                "    int readOnly() { return v; }\n"
                "    int takeRef(int& r) const { return r + v; }\n"
                "    int takePtr(int* p) const { return *p + v; }\n"
                "};\n"
                "int opaque() { return 7; }\n"
                "void autoBad() {\n"
                "    auto x = opaque();\n"
                "    auto n = 42;\n"
                "    (void)x;\n"
                "    (void)n;\n"
                "}\n",
                encoding="utf-8",
            )
            findings = analyse_cpp_misra_clang_ast([bad], root, cfg, {})
            hits = {f.rule_id for f in findings}
            for expected in ("MISRA-M23-018", "MISRA-M23-019", "MISRA-M23-020", "MISRA-M23-021"):
                self.assertIn(expected, hits, findings)

            good = root / "oop_const_auto_good.cpp"
            good.write_text(
                "namespace std { template <typename T> struct shared_ptr {}; template <typename T> shared_ptr<T> make_shared() { return {}; } }\n"
                "struct Obj { int x = 0; };\n"
                "template <typename T> T Get() { return T{}; }\n"
                "struct FullRule5 {\n"
                "    FullRule5() = default;\n"
                "    FullRule5(const FullRule5&) = default;\n"
                "    FullRule5& operator=(const FullRule5&) = default;\n"
                "    FullRule5(FullRule5&&) noexcept = default;\n"
                "    FullRule5& operator=(FullRule5&&) noexcept = default;\n"
                "    ~FullRule5() = default;\n"
                "};\n"
                "struct ConstOk {\n"
                "    int v = 1;\n"
                "    int readConst() const { return v; }\n"
                "    void mutate() { v = 2; }\n"
                "    int takeConstRef(const int& r) const { return r + v; }\n"
                "    int takeConstPtr(const int* p) const { return *p + v; }\n"
                "    void writeRef(int& r) const { r = v; }\n"
                "};\n"
                "void autoGood() {\n"
                "    auto a = std::make_shared<Obj>();\n"
                "    auto b = Get<Obj>();\n"
                "    auto c = static_cast<double>(1);\n"
                "    auto d = Obj{};\n"
                "    auto lam = [](int x) { return x + 1; };\n"
                "    (void)a; (void)b; (void)c; (void)d; (void)lam;\n"
                "}\n",
                encoding="utf-8",
            )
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

    def test_misra_m23_023_unsafe_implicit_casts(self) -> None:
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
            (src / "casts.cpp").write_text(
                "#include <cstddef>\n"
                "#include <cstdint>\n"
                "int check_casts(const void* const p, const int i, const unsigned u, const double d, const float fl, const int64_t i64) {\n"
                "    const size_t ok_lit = 0;\n"
                "    const double ok_widen = fl;\n"
                "    const float bad_narrow_f = d;\n"
                "    const int bad_f2i = d;\n"
                "    const int bad_sign = u;\n"
                "    const int32_t bad_narrow_i = i64;\n"
                "    const bool ok_cmp = p != nullptr;\n"
                "    int acc = ok_cmp ? 1 : 0;\n"
                "    if (p) { acc += 1; }\n"
                "    if (i) { acc += 1; }\n"
                "    if (d) { acc += 1; }\n"
                "    // misra-cpp23-exempt: MISRA-M23-023 (constexpr-cpp23) - explicit test exemption\n"
                "    const int exempt_f2i = d;\n"
                "    (void)ok_lit; (void)ok_widen; (void)bad_narrow_f; (void)bad_f2i;\n"
                "    (void)bad_sign; (void)bad_narrow_i; (void)exempt_f2i;\n"
                "    return acc;\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            hits = sorted(f["line"] for f in report["findings"] if f["rule_id"] == "MISRA-M23-023")
            self.assertEqual(hits, [6, 7, 8, 9, 12, 13, 14])

    def test_misra_m23_024_logical_operand_parens(self) -> None:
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
            (src / "logic.cpp").write_text(
                "#include <string_view>\n"
                "bool bad_sv(const std::string_view raw) {\n"
                '    return raw == "<think>" || raw == "</think>";\n'
                "}\n"
                "bool good_sv(const std::string_view raw) {\n"
                '    return (raw == "<think>") || (raw == "</think>");\n'
                "}\n"
                "bool bad_int(const int a, const int b) {\n"
                "    return a == 1 || b == 2;\n"
                "}\n"
                "bool good_int(const int a, const int b) {\n"
                "    return (a == 1) || (b == 2);\n"
                "}\n"
                "bool bad_mix(const bool a, const bool b, const bool c) {\n"
                "    return a && b || c;\n"
                "}\n"
                "bool good_mix(const bool a, const bool b, const bool c) {\n"
                "    return (a && b) || c;\n"
                "}\n"
                "bool good_chain(const bool a, const bool b, const bool c) {\n"
                "    return a || b || c;\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            hits = sorted(f["line"] for f in report["findings"] if f["rule_id"] == "MISRA-M23-024")
            self.assertEqual(hits, [3, 9, 15])

    def test_misra_extra_lexical_and_control_flow_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["src"]\n'
                'use_clang_ast = false\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            src = root / "src"
            src.mkdir()
            (src / "extra_lex.cpp").write_text(
                "int control(const int val, int& out) {\n"
                "    if (val == 1) {\n"
                "        out = 1;\n"
                "    } else if (val == 2) {\n"
                "        out = 2;\n"
                "    }\n"
                "    if (val == 3) {\n"
                "        out = 3;\n"
                "    } else if (val == 4) {\n"
                "        out = 4;\n"
                "    } // no action for other values\n"
                "    switch (val) {\n"
                "    case 1:\n"
                "        out = 10;\n"
                "    case 2:\n"
                "        out = 20;\n"
                "        [[fallthrough]];\n"
                "    default:\n"
                "        break;\n"
                "    }\n"
                "    if ((out = val) != 0) {\n"
                "        out = 0;\n"
                "    }\n"
                "    const int oct = 0755;\n"
                "    int first = 1, second = 2;\n"
                "    return oct + first + second;\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            by_rule: dict[str, list[int]] = {}
            for item in report["findings"]:
                by_rule.setdefault(item["rule_id"], []).append(item["line"])
            self.assertEqual(by_rule.get("MISRA-M23-025"), [4])
            self.assertEqual(by_rule.get("MISRA-M23-026"), [13])
            self.assertEqual(by_rule.get("MISRA-M23-027"), [21])
            self.assertEqual(by_rule.get("MISRA-M23-028"), [24])
            self.assertEqual(by_rule.get("MISRA-M23-030"), [25])

    def test_misra_extra_ast_safety_rules(self) -> None:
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
            (src / "extra_ast.cpp").write_text(
                "#include <cstddef>\n"
                "struct BadType final {\n"
                "    operator bool() const { return true; }\n"
                "    ~BadType() noexcept(false) {}\n"
                "};\n"
                "int bad_ast(const int x, const int y, const double a, const double b) {\n"
                "    int uninit;\n"
                "    const bool eq = a == b;\n"
                "    const int bw = x & y;\n"
                "    const int cm = (x, y);\n"
                "    int l = 0;\n"
                "    const size_t sz = sizeof(l++);\n"
                "    if (eq) {\n"
                "        int x = 1;\n"
                "        uninit = x;\n"
                "    } else {\n"
                "        uninit = 0;\n"
                "    }\n"
                "    return uninit + bw + cm + l + static_cast<int>(sz);\n"
                "}\n"
                "int recurse(const int n) {\n"
                "    if (n <= 0) {\n"
                "        return 0;\n"
                "    } else {\n"
                "        return recurse(n - 1);\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            rules = {item["rule_id"] for item in report["findings"]}
            for expected in (
                "MISRA-M23-029",
                "MISRA-M23-031",
                "MISRA-M23-032",
                "MISRA-M23-033",
                "MISRA-M23-034",
                "MISRA-M23-035",
                "MISRA-M23-036",
                "MISRA-M23-037",
                "MISRA-M23-038",
            ):
                self.assertIn(expected, rules, f"Missing {expected} in {sorted(rules)}")

    def test_shared_header_findings_deduplicated_across_tus(self) -> None:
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
            (inc / "shared.hpp").write_text(
                "#pragma once\n"
                "struct Shared {\n"
                "    Shared(int v) : value(v) {}\n"
                "    int value;\n"
                "};\n",
                encoding="utf-8",
            )
            (src / "first.cpp").write_text('#include "shared.hpp"\nint f1() { Shared s(1); return s.value; }\n', encoding="utf-8")
            (src / "second.cpp").write_text('#include "shared.hpp"\nint f2() { Shared s(2); return s.value; }\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            m014 = [f for f in report["findings"] if f["rule_id"] == "MISRA-M23-014"]
            self.assertEqual(len(m014), 1, report["findings"])
            self.assertEqual(m014[0]["file"], "include/shared.hpp")
            self.assertEqual(m014[0]["line"], 3)

    def test_header_inline_misra_exemption_is_honoured(self) -> None:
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
            (inc / "exempt_hdr.hpp").write_text(
                "#pragma once\n"
                "struct ExemptBox {\n"
                "    // misra-cpp23-exempt: MISRA-M23-014 (auto-decay-copy) - deliberate implicit conversion\n"
                "    ExemptBox(int v) : value(v) {}\n"
                "    int value;\n"
                "};\n",
                encoding="utf-8",
            )
            (src / "use_exempt.cpp").write_text('#include "exempt_hdr.hpp"\nint use_box() { ExemptBox b(1); return b.value; }\n', encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            self.assertEqual(report["status"], "PASS", report["findings"])
            self.assertEqual(report["cpp23_exemptions_audited"], 1)

    def test_macro_source_provenance_matrix_across_ast_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sys_inc = root / "sysinc"
            inc = root / "include"
            src = root / "src"
            for folder in (sys_inc, inc, src):
                folder.mkdir(parents=True)
            (sys_inc / "sys_macros.h").write_text(
                "#define SYS_CAST_VAL ((void*)-1)\n"
                "#define SYS_WRAP(arg) ((arg) != 0)\n"
                "#define SYS_SWITCH(v) switch (v) { case 1: break; }\n"
                "#define SYS_GLOBAL int g_sys_mut = 0;\n",
                encoding="utf-8",
            )
            (inc / "proj_hdr.hpp").write_text(
                "#pragma once\n"
                "#define PROJ_CAST(x) ((int)(x))\n"
                "template <typename T> int tmpl_cast(const T v) { return (int)v; }\n",
                encoding="utf-8",
            )
            (src / "provenance.cpp").write_text(
                "#include <sys/mman.h>\n"
                "#include <sys_macros.h>\n"
                '#include "proj_hdr.hpp"\n'
                "#define PROJ_WRAP_SYS(p) ((p) == MAP_FAILED)\n"
                "SYS_GLOBAL\n"
                "bool ok_repeated(const void* const p) { return (p == MAP_FAILED) || (p == MAP_FAILED); }\n"
                "bool ok_proj_wrap(const void* const p) { return PROJ_WRAP_SYS(p); }\n"
                "bool ok_sys_cast(const void* const p) { return (p == SYS_CAST_VAL) || (p == SYS_CAST_VAL); }\n"
                "void ok_sys_switch(const int v) { SYS_SWITCH(v) }\n"
                "bool bad_arg_cast(const double d) { return SYS_WRAP((int)d); }\n"
                "bool bad_nested_macro(const double d) { return SYS_WRAP(PROJ_CAST(d)); }\n"
                "int bad_direct_and_tmpl(const double d) { return (int)d + tmpl_cast(d); }\n",
                encoding="utf-8",
            )
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    "[code_standards]\n"
                    'cpp_roots = ["include", "src"]\n'
                    'include_dirs = ["include"]\n'
                    f'system_include_dirs = ["{sys_inc}"]\n'
                    f'clang_ast_backend = "{backend}"\n'
                    "enforce_namespace_matches_directory = false\n",
                    encoding="utf-8",
                )
                report = evaluate_code_standards(load_config(root))
                self.assertEqual(report["ast_coverage"]["backend"], backend)
                m001 = sorted((f["file"], f["line"]) for f in report["findings"] if f["rule_id"] == "MISRA-M23-001")
                self.assertEqual(
                    m001,
                    [
                        ("include/proj_hdr.hpp", 3),
                        ("src/provenance.cpp", 10),
                        ("src/provenance.cpp", 11),
                        ("src/provenance.cpp", 12),
                    ],
                    f"backend={backend}, findings={report['findings']}",
                )
                sys_macro_rules = [f for f in report["findings"] if f["rule_id"] in ("MISRA-M23-015", "MISRA-M23-016")]
                self.assertEqual(sys_macro_rules, [], f"backend={backend}, leaked={sys_macro_rules}")

    def test_libclang_and_json_backend_semantic_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "parity.cpp").write_text(
                "#include <cstddef>\n"
                "#include <string_view>\n"
                "int g_mut = 0;\n"
                "int opaque();\n"
                "struct Wrap { Wrap(int v) : x(v) {} int x; };\n"
                "class Base { public: virtual int run() const = 0; };\n"
                "struct Partial { ~Partial() noexcept(false) {} operator bool() const { return true; } };\n"
                "struct ConstCheck {\n"
                "    int data = 1;\n"
                "    int getter() { return data; }\n"
                "    int readRef(int& r) const { return r + data; }\n"
                "};\n"
                "int check(const int x, const int y, const double d, const std::string_view sv) {\n"
                "    int uninit;\n"
                "    auto inferred = opaque();\n"
                "    int c = (int)d;\n"
                "    int f2i = d;\n"
                "    bool lg = sv == \"a\" || sv == \"b\";\n"
                "    bool feq = d == 1.0;\n"
                "    int bw = x & y;\n"
                "    int cm = (x, y);\n"
                "    int l = 0;\n"
                "    size_t sz = sizeof(l++);\n"
                "    switch (x) { case 1: uninit = 1; break; }\n"
                "    if (lg && feq) { int x = 2; uninit = x; }\n"
                "    return uninit + inferred + c + f2i + bw + cm + l + static_cast<int>(sz);\n"
                "}\n"
                "int rec(const int n) { if (n <= 0) { return 0; } return rec(n - 1); }\n",
                encoding="utf-8",
            )
            results: dict[str, set[tuple[str, str, int]]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    "[code_standards]\n"
                    'cpp_roots = ["src"]\n'
                    f'clang_ast_backend = "{backend}"\n'
                    "enforce_namespace_matches_directory = false\n",
                    encoding="utf-8",
                )
                rep = evaluate_code_standards(load_config(root))
                results[backend] = {
                    (f["rule_id"], f["file"], f["line"])
                    for f in rep["findings"]
                    if f["category"] == "misra_cpp23_ast"
                }
            self.assertEqual(results["libclang"], results["json"])
            rules = {r[0] for r in results["libclang"]}
            for num in (1, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 29, 31, 32, 33, 34, 35, 36, 37, 38):
                self.assertIn(f"MISRA-M23-{num:03d}", rules)

    def test_libclang_in_process_direct_api_and_diagnostics(self) -> None:
        from vanguard.libclang_ast import analyse_tu_with_libclang

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            sys_inc = root / "sysinc"
            src = root / "src"
            sys_inc.mkdir()
            src.mkdir()
            (sys_inc / "sys_wrap.h").write_text("#define SYS_WRAP(arg) ((arg) != 0)\n", encoding="utf-8")
            good = src / "direct.cpp"
            good.write_text(
                "#include <cstddef>\n"
                "#include <string_view>\n"
                "#include <sys/mman.h>\n"
                "#include <sys_wrap.h>\n"
                "int g_mut = 0;\n"
                "int opaque();\n"
                "struct Wrap { Wrap(int v) : x(v) {} int x; };\n"
                "class Base { public: virtual int run() const = 0; };\n"
                "struct Partial { ~Partial() noexcept(false) {} operator bool() const { return true; } };\n"
                "struct ConstCheck {\n"
                "    int data = 1;\n"
                "    int getter() { return data; }\n"
                "    int readRef(int& r) const { return r + data; }\n"
                "};\n"
                "int check(const int x, const int y, const double d, const float fl, const void* const p, const std::string_view sv) {\n"
                "    int uninit;\n"
                "    auto inferred = opaque();\n"
                "    const bool ok_map = (p == MAP_FAILED) || (p == MAP_FAILED);\n"
                "    const bool bad_arg = SYS_WRAP((int)d);\n"
                "    const float nf = d;\n"
                "    const int f2i = d;\n"
                "    const double widen = fl;\n"
                "    const bool pb = p;\n"
                "    const bool ib = x;\n"
                "    const bool db = d;\n"
                "    bool lg = sv == \"a\" || sv == \"b\";\n"
                "    bool feq = d == 1.0;\n"
                "    int bw = x & y;\n"
                "    int bwn = ~x;\n"
                "    int cm = (x, y);\n"
                "    int l = 0;\n"
                "    size_t sz = sizeof(l++);\n"
                "    switch (x) { case 1: uninit = 1; break; }\n"
                "    if (ok_map && bad_arg && lg && feq && pb && ib && db) { int x = 2; uninit = x; }\n"
                "    (void)nf; (void)widen; (void)bwn;\n"
                "    return uninit + inferred + f2i + bw + cm + l + static_cast<int>(sz);\n"
                "}\n"
                "int rec(const int n) { if (n <= 0) { return 0; } return rec(n - 1); }\n",
                encoding="utf-8",
            )
            res = analyse_tu_with_libclang({
                "target": str(good),
                "is_header": False,
                "flags": ["-std=c++23", "-isystem", str(sys_inc)],
                "source_root": str(root),
                "project_files": {str(good.resolve()): "src/direct.cpp"},
                "exemptions_by_file": {"src/direct.cpp": {"5": ["MISRA-M23-015"]}},
                "libclang_path": "",
                "clang_bin": "clang++",
            })
            self.assertIsNone(res["error"])
            rules = {item[2] for item in res["findings"]}
            self.assertIn("MISRA-M23-001", rules)
            self.assertNotIn("MISRA-M23-015", rules)
            for num in (14, 16, 17, 18, 19, 20, 21, 23, 24, 29, 31, 32, 33, 34, 35, 36, 37, 38):
                self.assertIn(f"MISRA-M23-{num:03d}", rules)

            bad = src / "broken.cpp"
            bad.write_text("this is invalid c++;\n", encoding="utf-8")
            bad_res = analyse_tu_with_libclang({
                "target": str(bad),
                "is_header": False,
                "flags": ["-std=c++23"],
                "source_root": str(root),
                "project_files": {str(bad.resolve()): "src/broken.cpp"},
                "exemptions_by_file": {},
                "libclang_path": "",
                "clang_bin": "clang++",
            })
            self.assertIsNotNone(bad_res["error"])

            miss_res = analyse_tu_with_libclang({
                "target": str(bad),
                "is_header": False,
                "flags": ["-std=c++23"],
                "source_root": str(root),
                "project_files": {},
                "exemptions_by_file": {},
                "libclang_path": "/nonexistent/libclang.so",
                "clang_bin": "clang++",
            })
            self.assertIn("not found", str(miss_res["error"]))

    def test_standalone_unincluded_header_analysed_by_clang_ast(self) -> None:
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
            (inc / "header_only.hpp").write_text(
                "#pragma once\n"
                "struct Standalone {\n"
                "    Standalone(int v) : value(v) {}\n"
                "    int value;\n"
                "};\n",
                encoding="utf-8",
            )
            (src / "unrelated.cpp").write_text("int unrelated() { return 42; }\n", encoding="utf-8")
            report = evaluate_code_standards(load_config(root))
            self.assertEqual(report["status"], "FAIL")
            hits = [(f["rule_id"], f["file"], f["line"]) for f in report["findings"]]
            self.assertIn(("MISRA-M23-014", "include/header_only.hpp", 3), hits)

    def test_misra_m23_019_static_methods_allowed_and_non_static_enforced(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._cfg(root, 'include_dirs = ["include"]\n')
            inc = root / "include"
            src = root / "src"
            inc.mkdir()
            src.mkdir()
            hdr = inc / "statics.hpp"
            hdr.write_text(
                "#pragma once\n"
                "#include <cstddef>\n"
                "namespace app {\n"
                "class Widget {\n"
                "public:\n"
                "    static int inClass(int x) { return x + 1; }\n"
                "    static constexpr int inConstexpr(int x) { return x + 2; }\n"
                "    static consteval int inConsteval(int x) { return x + 3; }\n"
                "    static inline int inInline(int x) noexcept { return x + 4; }\n"
                "    static int operator()(int x) { return x; }\n"
                "    static int operator[](int x) { return x; }\n"
                "    static int sharedName(int x) { return x + 5; }\n"
                "    static int outOfLine(int x);\n"
                "    template <typename T>\n"
                "    static T tmplIn(T x) { return x; }\n"
                "    template <typename T>\n"
                "    static T tmplOut(T x);\n"
                "    template <typename T>\n"
                "    T nonStaticTmplAfterStatic(T x);\n"
                "    struct Nested {\n"
                "        static int nestedOut(int x);\n"
                "    };\n"
                "    int value = 0;\n"
                "};\n"
                "class CallOutOfLine {\n"
                "public:\n"
                "    static int operator()(int x);\n"
                "    static int operator[](int x);\n"
                "};\n"
                "template <typename T>\n"
                "T Widget::tmplOut(T x) { return x; }\n"
                "template <>\n"
                "inline int Widget::tmplOut<int>(int x) { return x + 1; }\n"
                "template <typename T>\n"
                "T Widget::nonStaticTmplAfterStatic(T x) { return x + static_cast<T>(value); }\n"
                "template <typename T>\n"
                "class Box {\n"
                "public:\n"
                "    static T makeOut(T x);\n"
                "};\n"
                "template <typename T>\n"
                "class Box<T*> {\n"
                "public:\n"
                "    static int makePtrOut();\n"
                "};\n"
                "template <typename T>\n"
                "T Box<T>::makeOut(T x) { return x; }\n"
                "template <typename T>\n"
                "int Box<T*>::makePtrOut() { return 7; }\n"
                "template <>\n"
                "inline int Box<int>::makeOut(int x) { return x + 1; }\n"
                "struct CustomAlloc {\n"
                "    void* operator new(std::size_t) { return nullptr; }\n"
                "    void operator delete(void*) noexcept {}\n"
                "    void* operator new[](std::size_t);\n"
                "    void operator delete[](void*) noexcept;\n"
                "};\n"
                "struct NonStaticCases {\n"
                "    int data = 3;\n"
                "    int sharedName(int x) { return x + data; }\n"
                "    int withStaticLocal() {\n"
                "        static int counter = 0;\n"
                "        return counter + data;\n"
                "    }\n"
                "    int beforeStaticField() { return data; }\n"
                "    static int staticField;\n"
                "    int outOfLineNonStatic();\n"
                "};\n"
                "}\n",
                encoding="utf-8",
            )
            cpp = src / "statics.cpp"
            cpp.write_text(
                '#include "statics.hpp"\n'
                "namespace app {\n"
                "int Widget::outOfLine(int x) { return x + 10; }\n"
                "int Widget::Nested::nestedOut(int x) { return x + 20; }\n"
                "int CallOutOfLine::operator()(int x) { return x + 1; }\n"
                "int CallOutOfLine::operator[](int x) { return x + 2; }\n"
                "void* CustomAlloc::operator new[](std::size_t) { return nullptr; }\n"
                "void CustomAlloc::operator delete[](void*) noexcept {}\n"
                "int NonStaticCases::outOfLineNonStatic() { return data; }\n"
                "int useAll() {\n"
                "    auto lam = [](int x) static { return x + 1; };\n"
                "    Widget w;\n"
                "    return Widget::inClass(1) + Widget::inConstexpr(1) + Widget::inConsteval(1)\n"
                "        + Widget::inInline(1) + Widget::sharedName(1) + Widget::outOfLine(1)\n"
                "        + Widget::tmplIn(1) + Widget::tmplOut(1) + Widget::tmplOut(1.0)\n"
                "        + w.nonStaticTmplAfterStatic(1) + Widget::Nested::nestedOut(1)\n"
                "        + CallOutOfLine()(1) + CallOutOfLine()[1]\n"
                "        + Box<int>::makeOut(1) + Box<double>::makeOut(1.0) + Box<int*>::makePtrOut()\n"
                "        + lam(1);\n"
                "}\n"
                "}\n",
                encoding="utf-8",
            )
            findings = analyse_cpp_misra_clang_ast([hdr, cpp], root, cfg, {})
            m019 = [f for f in findings if f.rule_id == "MISRA-M23-019"]
            flagged = sorted(f.message for f in m019)
            self.assertEqual(
                flagged,
                [
                    "Non-mutating member function 'beforeStaticField' must be marked const.",
                    "Non-mutating member function 'nonStaticTmplAfterStatic' must be marked const.",
                    "Non-mutating member function 'outOfLineNonStatic' must be marked const.",
                    "Non-mutating member function 'sharedName' must be marked const.",
                    "Non-mutating member function 'withStaticLocal' must be marked const.",
                ],
                findings,
            )

    def test_misra_m23_019_static_methods_with_non_project_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["src"]\n'
                'include_dirs = ["include"]\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            inc = root / "include"
            src = root / "src"
            inc.mkdir()
            src.mkdir()
            (inc / "external_api.hpp").write_text(
                "#pragma once\n"
                "struct ExternalApi {\n"
                "    static int staticOut(int x);\n"
                "    template <typename T>\n"
                "    static T staticTmpl(T x);\n"
                "    int nonStaticOut();\n"
                "    int field = 5;\n"
                "};\n",
                encoding="utf-8",
            )
            (src / "external_api.cpp").write_text(
                '#include "external_api.hpp"\n'
                "int ExternalApi::staticOut(int x) { return x + 1; }\n"
                "template <typename T>\n"
                "T ExternalApi::staticTmpl(T x) { return x; }\n"
                "template <>\n"
                "int ExternalApi::staticTmpl<int>(int x) { return x + 2; }\n"
                "int ExternalApi::nonStaticOut() { return field; }\n"
                "int callExternal() {\n"
                "    ExternalApi api;\n"
                "    return ExternalApi::staticOut(1) + ExternalApi::staticTmpl(1)\n"
                "        + ExternalApi::staticTmpl(1.0) + api.nonStaticOut();\n"
                "}\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            m019 = [f for f in report["findings"] if f["rule_id"] == "MISRA-M23-019"]
            self.assertEqual(
                [f["message"] for f in m019],
                ["Non-mutating member function 'nonStaticOut' must be marked const."],
                report["findings"],
            )

    def test_misra_m23_023_allows_explicit_casts_and_value_preserving_promotions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "repro.cpp").write_text(
                "#include <stdint.h>\n"
                "uint8_t f(int value) { return static_cast<uint8_t>(value); }\n"
                "bool g(uint16_t a, uint16_t b) { return a == b; }\n",
                encoding="utf-8",
            )
            (src / "casts_parity.cpp").write_text(
                "#include <stdint.h>\n"
                "int take_int(int x) { return x; }\n"
                "uint8_t ok_static(int v) { return static_cast<uint8_t>(v); }\n"
                "int ok_f2i(double d) { return static_cast<int>(d); }\n"
                "float ok_narrow_f(double d) { return static_cast<float>(d); }\n"
                "bool ok_bool_int(int v) { return static_cast<bool>(v); }\n"
                "bool ok_bool_ptr(const void* p) { return static_cast<bool>(p); }\n"
                "bool ok_bool_dbl(double d) { return static_cast<bool>(d); }\n"
                "uint8_t ok_func_cast(int v) { return uint8_t(v); }\n"
                "bool ok_eq_u8(uint8_t a, uint8_t b) { return a == b; }\n"
                "bool ok_eq_u16(uint16_t a, uint16_t b) { return a == b; }\n"
                "bool ok_eq_bool(bool a, bool b) { return a == b; }\n"
                "uint16_t ok_sum(uint8_t a, uint8_t b) { return static_cast<uint16_t>(a + b); }\n"
                "int ok_widen_u8(uint8_t a) { return a; }\n"
                "int ok_widen_u16(uint16_t a) { return a; }\n"
                "int64_t ok_widen_u32_i64(uint32_t a) { return a; }\n"
                "uint8_t bad_nested(double d) { return static_cast<uint8_t>(take_int(d)); }\n"
                "int32_t bad_u32_i32(uint32_t a) { return a; }\n"
                "int16_t bad_u16_i16(uint16_t a) { return a; }\n"
                "uint32_t bad_i16_u32(int16_t a) { return a; }\n"
                "uint64_t bad_i32_u64(int32_t a) { return a; }\n"
                "int32_t bad_i64_i32(int64_t a) { return a; }\n"
                "uint16_t bad_u32_u16(uint32_t a) { return a; }\n",
                encoding="utf-8",
            )
            results: dict[str, list[tuple[str, int]]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    "[code_standards]\n"
                    'cpp_roots = ["src"]\n'
                    f'clang_ast_backend = "{backend}"\n'
                    "enforce_namespace_matches_directory = false\n",
                    encoding="utf-8",
                )
                cfg = resolve_code_standards_config(load_config(root))
                repro_hits = analyse_cpp_misra_clang_ast([src / "repro.cpp"], root, cfg, {})
                self.assertEqual(repro_hits, [], f"backend={backend}, repro={repro_hits}")
                parity_hits = analyse_cpp_misra_clang_ast([src / "casts_parity.cpp"], root, cfg, {})
                m023 = sorted((h.file, h.line) for h in parity_hits if h.rule_id == "MISRA-M23-023")
                results[backend] = m023
            self.assertEqual(results["libclang"], results["json"])
            expected = [("src/casts_parity.cpp", ln) for ln in range(17, 24)]
            self.assertEqual(results["libclang"], expected)

    def test_misra_m23_019_implicit_this_mutations_parity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            target = src / "m019_parity.cpp"
            target.write_text(
                "#include <stddef.h>\n"
                "struct Cap {\n"
                "    int id = 0;\n"
                "    Cap() = default;\n"
                "    Cap(const Cap&) = default;\n"
                "    Cap& operator=(const Cap& o) { id = o.id; return *this; }\n"
                "    Cap& operator++() { ++id; return *this; }\n"
                "    bool operator==(const Cap& o) const { return id == o.id; }\n"
                "    void clear() { id = 0; }\n"
                "    int get() const { return id; }\n"
                "};\n"
                "struct Vec {\n"
                "    Cap data[4];\n"
                "    Cap& operator[](size_t i) { return data[i]; }\n"
                "    const Cap& operator[](size_t i) const { return data[i]; }\n"
                "};\n"
                "struct Lock { int held = 0; };\n"
                "struct Guard { Lock& ref; explicit Guard(Lock& l) : ref(l) { ref.held = 1; } };\n"
                "struct Reader { explicit Reader(const Lock& l) { (void)l; } };\n"
                "struct Base {\n"
                "    int bx = 0;\n"
                "    void baseHelper() { bx = 1; }\n"
                "    template <typename T> void tmplHelper(T v) { bx = static_cast<int>(v); }\n"
                "};\n"
                "void mutate_ref(int& r) { r = 1; }\n"
                "void mutate_ptr(int* p) { *p = 1; }\n"
                "void copy_buf(void* dst, const void* src, size_t n) { (void)dst; (void)src; (void)n; }\n"
                "void read_val(int r) { (void)r; }\n"
                "void read_cref(const int& r) { (void)r; }\n"
                "void read_cptr(const int* p) { (void)p; }\n"
                "void read_cap_val(Cap c) { (void)c; }\n"
                "struct Service : Base {\n"
                "    int count = 0;\n"
                "    char buf[16] = {};\n"
                "    int* raw_ptr = nullptr;\n"
                "    Cap item;\n"
                "    Cap slots[4];\n"
                "    Cap* ptr = nullptr;\n"
                "    Vec vec;\n"
                "    Lock lock_;\n"
                "    void helper() { count = 1; }\n"
                "    void constHelper() const { (void)count; }\n"
                "    static void staticHelper() {}\n"
                "    Cap& getSlot(size_t i) { return slots[i]; }\n"
                "    void m_implicit_call() { helper(); }\n"
                "    void m_explicit_this_call() { this->helper(); }\n"
                "    void m_base_call() { Base::baseHelper(); }\n"
                "    void m_tmpl_call() { tmplHelper<int>(1); }\n"
                "    void m_inner_call() { item.clear(); }\n"
                "    void m_ptr_call() { ptr->clear(); }\n"
                "    void m_slot_clear() { slots[0].clear(); }\n"
                "    void m_get_slot_clear() { getSlot(0).clear(); }\n"
                "    void m_compound_assign() { count += 1; }\n"
                "    void m_op_assign() { Cap tmp; item = tmp; }\n"
                "    void m_op_inc() { ++item; }\n"
                "    void m_slot_assign(const Cap& c) { slots[0] = c; }\n"
                "    void m_vec_assign(const Cap& c) { vec[0] = c; }\n"
                "    void m_local_ref_alias() { Cap& s = slots[0]; s.id = 5; }\n"
                "    void m_local_ptr_alias() { Cap* t = ptr; t->id = 1; }\n"
                "    void m_pass_ref() { mutate_ref(count); }\n"
                "    void m_pass_addr() { mutate_ptr(&count); }\n"
                "    void m_pass_raw_ptr() { mutate_ptr(raw_ptr); }\n"
                "    void m_pass_buf() { copy_buf(buf, buf, 4); }\n"
                "    void m_guard() { Guard g(lock_); (void)g; }\n"
                "    char* m_ret_arr() { return buf; }\n"
                "    int* m_ret_addr() { return &count; }\n"
                "    int nm_read_field() { return count; }\n"
                "    void nm_call_const_helper() { constHelper(); }\n"
                "    void nm_call_item_const() { (void)item.get(); }\n"
                "    void nm_call_static() { staticHelper(); }\n"
                "    void nm_read_val() { read_val(count); }\n"
                "    void nm_read_cref() { read_cref(count); }\n"
                "    void nm_read_cptr() { read_cptr(&count); }\n"
                "    void nm_reader_guard() { Reader r(lock_); (void)r; }\n"
                "    void nm_read_cap_val() { read_cap_val(item); }\n"
                "    bool nm_const_eq(const Cap& o) { return item == o; }\n"
                "    int nm_local_obj() { Cap loc; loc.id = 5; loc.clear(); return loc.get() + count; }\n"
                "    int nm_param_mut(Cap& p) { p.clear(); return count; }\n"
                "    int* nm_ret_null() { return nullptr; }\n"
                "};\n"
                "template <typename T>\n"
                "struct TmplBox {\n"
                "    T val{};\n"
                "    void help() { val = T{}; }\n"
                "    void callHelp() { help(); }\n"
                "    T readVal() { return val; }\n"
                "};\n",
                encoding="utf-8",
            )
            results: dict[str, set[str]] = {}
            for backend in ("libclang", "json"):
                (root / "vanguard.toml").write_text(
                    "[code_standards]\n"
                    'cpp_roots = ["src"]\n'
                    f'clang_ast_backend = "{backend}"\n'
                    "enforce_namespace_matches_directory = false\n",
                    encoding="utf-8",
                )
                cfg = resolve_code_standards_config(load_config(root))
                hits = analyse_cpp_misra_clang_ast([target], root, cfg, {})
                results[backend] = {h.message for h in hits if h.rule_id == "MISRA-M23-019"}
            self.assertEqual(results["libclang"], results["json"])
            expected_names = (
                "nm_read_field",
                "nm_call_const_helper",
                "nm_call_item_const",
                "nm_call_static",
                "nm_read_val",
                "nm_read_cref",
                "nm_read_cptr",
                "nm_reader_guard",
                "nm_read_cap_val",
                "nm_const_eq",
                "nm_local_obj",
                "nm_param_mut",
                "nm_ret_null",
                "readVal",
            )
            self.assertEqual(
                results["libclang"],
                {f"Non-mutating member function '{nm}' must be marked const." for nm in expected_names},
            )


if __name__ == "__main__":
    unittest.main()
