"""Performance, scaling, accuracy, Clang AST, and fail-closed tests for C++ standards analysis."""

from __future__ import annotations

import json
import pathlib
import stat
import sys
import tempfile
import time
import tracemalloc
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.code_standards import (
    _extract_cpp_functions,
    _strip_cpp_comments_and_strings,
    analyse_cpp_clean_code,
    analyse_cpp_misra_clang_ast,
    analyse_cpp_namespaces_and_architecture,
    evaluate_code_standards,
    resolve_code_standards_config,
)
from vanguard.config import load_config


def _make_decl_heavy_header(method_count: int) -> str:
    """Build a synthetic declaration-heavy header with Doxygen comments."""
    lines = ["#pragma once", "#include <string>", "namespace demo::editor {", "class Editor {", "public:"]
    for idx in range(method_count):
        lines.extend([
            f"    /// Brief documentation for channel method {idx}.",
            "    /// @param index Channel index value.",
            "    /// @param label Descriptive label text.",
            f"    virtual auto getChannel_{idx}(int index, const std::string& label = \"\") const noexcept -> int = 0;",
        ])
    lines.extend(["};", "}"])
    return "\n".join(lines) + "\n"


def _write_cfg(root: pathlib.Path, extra: str = "") -> dict[str, object]:
    """Write a minimal vanguard.toml manifest and return resolved code_standards config."""
    (root / "vanguard.toml").write_text("[code_standards]\n" + extra, encoding="utf-8")
    return resolve_code_standards_config(load_config(root))


class CppPerformanceAndScalingTests(unittest.TestCase):
    def test_declaration_heavy_headers_do_not_stall_and_scale_linearly(self) -> None:
        budget_ms = 500.0 if sys.gettrace() is not None else 50.0
        sizes = (25, 50, 100, 200)
        timings_ms: list[float] = []
        for size in sizes:
            src = _make_decl_heavy_header(size)
            masked, _ = _strip_cpp_comments_and_strings(src)
            start = time.perf_counter()
            funcs = _extract_cpp_functions(masked)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            timings_ms.append(elapsed_ms)
            self.assertEqual(funcs, [])
            self.assertLess(elapsed_ms, budget_ms, f"Size {size} took {elapsed_ms:.2f} ms")
        floor = max(timings_ms[0], 0.5)
        self.assertLess(timings_ms[-1] / floor, 16.0, f"Superlinear scaling: {list(zip(sizes, timings_ms))}")

    def test_adversarial_backtracking_shapes_finish_fast(self) -> None:
        budget_ms = 500.0 if sys.gettrace() is not None else 50.0
        cases = {
            "comment_block": "\n".join("// " + "x" * 70 for _ in range(200)) + "\nvoid foo(int a, int b);\n",
            "blank_lines": "\n".join(" " * 80 for _ in range(100)) + "\nint x = 1;\n",
            "doc_between_paren_and_semi": "void foo(int x)\n" + "\n".join("// " + "a" * 60 for _ in range(50)) + "\n;\n",
            "arrow_chain": "auto foo(int x) -> " + " -> ".join(f"T{i}" for i in range(20)) + ";\n",
            "enum_large": "enum class Big {\n" + ",\n".join(f"    Item_{i}" for i in range(200)) + "\n};\n",
        }
        for name, src in cases.items():
            masked, _ = _strip_cpp_comments_and_strings(src)
            start = time.perf_counter()
            _extract_cpp_functions(masked)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self.assertLess(elapsed_ms, budget_ms, f"Case '{name}' stalled for {elapsed_ms:.2f} ms")

    def test_peak_memory_is_bounded_for_large_header(self) -> None:
        src = _make_decl_heavy_header(400)
        tracemalloc.start()
        try:
            masked, _ = _strip_cpp_comments_and_strings(src)
            _extract_cpp_functions(masked)
            _, peak_bytes = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak_bytes, 16 * 1024 * 1024)


class CppStructuralAccuracyTests(unittest.TestCase):
    def _funcs(self, src: str) -> dict[str, dict[str, object]]:
        masked, _ = _strip_cpp_comments_and_strings(src)
        return {str(f["name"]): f for f in _extract_cpp_functions(masked)}

    def test_multiline_ctor_dtor_and_initialiser_list(self) -> None:
        src = (
            "namespace a::b {\n"
            "struct Widget {\n"
            "    Widget(\n"
            "        int first,\n"
            "        int second\n"
            "    )\n"
            "        : x_(first)\n"
            "        , y_{second}\n"
            "    {\n"
            "        if (first > 0) {\n"
            "            x_ = first;\n"
            "        }\n"
            "    }\n"
            "    ~Widget() noexcept {\n"
            "        x_ = 0;\n"
            "    }\n"
            "    int x_;\n"
            "    int y_;\n"
            "};\n"
            "Widget::~Widget() noexcept {\n"
            "    y_ = 0;\n"
            "}\n"
            "}\n"
        )
        found = self._funcs(src)
        self.assertIn("Widget", found)
        self.assertEqual(found["Widget"]["line"], 3)
        self.assertEqual(found["Widget"]["params"], 2)
        self.assertEqual(found["Widget"]["complexity"], 2)
        self.assertEqual(found["Widget"]["nesting"], 1)
        self.assertIn("~Widget", found)
        self.assertEqual(found["~Widget"]["params"], 0)
        self.assertIn("Widget::~Widget", found)

    def test_templates_requires_and_nested_defaults(self) -> None:
        src = (
            "template <typename T = std::vector<int>>\n"
            "requires std::copyable<T>\n"
            "int process(\n"
            "    const std::map<int, int>& table,\n"
            "    std::function<void(int, int)> cb = {},\n"
            "    int fallback = Pair(1, 2).first\n"
            ") noexcept(noexcept(cb(1, 2))) {\n"
            "    if (!table.empty() && fallback > 0) {\n"
            "        return fallback;\n"
            "    }\n"
            "    return 0;\n"
            "}\n"
        )
        found = self._funcs(src)
        self.assertIn("process", found)
        fn = found["process"]
        self.assertEqual(fn["params"], 3)
        self.assertEqual(fn["complexity"], 3)
        self.assertEqual(fn["nesting"], 1)

    def test_trailing_requires_expression_is_not_function_body(self) -> None:
        src = (
            "template <typename T>\n"
            "int constrained(T value) requires requires(T t) { t.size(); } {\n"
            "    return 1;\n"
            "}\n"
        )
        found = self._funcs(src)
        self.assertIn("constrained", found)
        self.assertEqual(found["constrained"]["params"], 1)
        self.assertEqual(found["constrained"]["complexity"], 1)

    def test_lambdas_operators_and_trailing_return_types(self) -> None:
        src = (
            "struct Vec {\n"
            "    int operator+(const Vec& rhs) const noexcept {\n"
            "        return rhs.v;\n"
            "    }\n"
            "    int operator()(int a, int b) const noexcept {\n"
            "        return a + b;\n"
            "    }\n"
            "    auto operator<=>(const Vec& rhs) const = default;\n"
            "    auto scale(int k) const noexcept -> std::expected<int, int> {\n"
            "        auto lam = [k](int x) {\n"
            "            if (x > 0) {\n"
            "                return x * k;\n"
            "            }\n"
            "            return 0;\n"
            "        };\n"
            "        return lam(v);\n"
            "    }\n"
            "    int v = 0;\n"
            "};\n"
        )
        found = self._funcs(src)
        self.assertEqual(found["operator+"]["params"], 1)
        self.assertEqual(found["operator()"]["params"], 2)
        self.assertIn("scale", found)
        self.assertEqual(found["scale"]["params"], 1)
        self.assertNotIn("lam", found)

    def test_raw_strings_digit_separators_and_preprocessor(self) -> None:
        src = (
            "#define FAKE_FN(x) { if (x) return x; }\n"
            "#if 1 \\\n"
            "    && 1\n"
            "int realFn(int limit) {\n"
            "    const char* txt = R\"delim(void fake(int a, int b) { if (a) {} })delim\";\n"
            "    int big = 1'000'000;\n"
            "    int other = 2'500;\n"
            "    if (limit > big || limit < other) {\n"
            "        return big;\n"
            "    }\n"
            "    return static_cast<int>(txt[0]);\n"
            "}\n"
            "#endif\n"
        )
        found = self._funcs(src)
        self.assertEqual(list(found.keys()), ["realFn"])
        self.assertEqual(found["realFn"]["params"], 1)
        self.assertEqual(found["realFn"]["complexity"], 3)
        self.assertEqual(found["realFn"]["nesting"], 1)

    def test_nested_namespaces_aliases_and_malformed_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_cfg(root, 'cpp_roots = ["include"]\nenforce_namespace_matches_directory = true\n')
            hdr = root / "include" / "app" / "core" / "ns.hpp"
            hdr.parent.mkdir(parents=True)
            hdr.write_text(
                "namespace app::core {\n"
                "inline namespace v1 {\n"
                "int ok() { return 1; }\n"
                "}\n"
                "namespace alias_ns = app::core;\n"
                "}\n",
                encoding="utf-8",
            )
            hits = analyse_cpp_namespaces_and_architecture(hdr, root, cfg, set())
            self.assertEqual([f for f in hits if "alias_ns" in f.message], [])

        malformed = [
            "void broken(int a, int b",
            "namespace x { class Y { void f(int a) { if (a) {",
            "template <typename T, typename U = std::vector<T> void bad() {",
            "} } } ; ; ; ((( )))",
        ]
        for text in malformed:
            masked, _ = _strip_cpp_comments_and_strings(text)
            self.assertIsInstance(_extract_cpp_functions(masked), list)

    def test_clean_code_reports_expected_metrics_with_brace_initialiser(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_cfg(root, "cpp_max_parameters = 5\ncpp_max_nesting_depth = 1\ncpp_max_cyclomatic_complexity = 2\n")
            src = root / "metrics.cpp"
            src.write_text(
                "struct Pair { int a; int b; };\n"
                "Pair build(int a, int b) {\n"
                "    if (a > 0) {\n"
                "        Pair p{a, b};\n"
                "        return p;\n"
                "    }\n"
                "    return Pair{0, 0};\n"
                "}\n",
                encoding="utf-8",
            )
            self.assertEqual(analyse_cpp_clean_code(src, root, cfg), [])


class ClangAstAndFailClosedTests(unittest.TestCase):
    def test_compile_commands_defines_and_standalone_header_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            gen = root / "gen_inc"
            src = root / "src"
            build = root / "build"
            for folder in (inc, gen, src, build):
                folder.mkdir(parents=True)
            (gen / "generated_cfg.h").write_text("#define GEN_VALUE 42\n", encoding="utf-8")
            (inc / "good_hdr.hpp").write_text(
                "#pragma once\n"
                "#include <expected>\n"
                "struct GoodHdr { GoodHdr(int v) : x(v) {} int x; };\n",
                encoding="utf-8",
            )
            (inc / "broken_hdr.hpp").write_text("#pragma once\nthis is not valid c++;\n", encoding="utf-8")
            (src / "main.cpp").write_text(
                '#include "generated_cfg.h"\n'
                "#ifdef ENABLE_DEMO\n"
                "struct FromDefine { FromDefine(int v) : x(v + GEN_VALUE) {} int x; };\n"
                "#endif\n",
                encoding="utf-8",
            )
            (build / "compile_commands.json").write_text(
                json.dumps([
                    {
                        "directory": str(build),
                        "file": str(src / "main.cpp"),
                        "arguments": [
                            "clang++",
                            "-std=c++23",
                            "-I../gen_inc",
                            "-DENABLE_DEMO=1",
                            "-c",
                            str(src / "main.cpp"),
                            "-o",
                            "main.o",
                        ],
                    }
                ]),
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["include", "src"]\n'
                'include_dirs = ["include"]\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root), build_dir=build)
            self.assertEqual(report["status"], "FAIL")
            by_rule = {(f["rule_id"], f["file"]) for f in report["findings"]}
            self.assertIn(("MISRA-M23-014", "src/main.cpp"), by_rule)
            self.assertIn(("MISRA-M23-014", "include/good_hdr.hpp"), by_rule)
            self.assertIn(("MISRA-AST-ERROR", "include/broken_hdr.hpp"), by_rule)

    def test_streaming_filter_parses_small_fraction_of_stl_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[code_standards]\n'
                'cpp_roots = ["src"]\n'
                'clang_ast_backend = "json"\n'
                'enforce_namespace_matches_directory = false\n',
                encoding="utf-8",
            )
            src = root / "src"
            src.mkdir()
            (src / "macro.h").write_text("#define DECL_GLOBAL(name) int name = 0;\n", encoding="utf-8")
            (src / "heavy.cpp").write_text(
                "#include <vector>\n#include <string>\n#include <expected>\n"
                '#include "macro.h"\n'
                "namespace demo { struct Box { Box(int v) : x(v) {} int x; }; }\n"
                "DECL_GLOBAL(g_bad)\n",
                encoding="utf-8",
            )
            report = evaluate_code_standards(load_config(root))
            rules = {(f["rule_id"], f["file"]) for f in report["findings"]}
            self.assertIn(("MISRA-M23-014", "src/heavy.cpp"), rules)
            self.assertIn(("MISRA-M23-015", "src/heavy.cpp"), rules)
            ast_cov = report["ast_coverage"]
            self.assertGreater(ast_cov["json_bytes_streamed"], 1_000_000)
            ratio = ast_cov["json_bytes_parsed"] / ast_cov["json_bytes_streamed"]
            self.assertLess(ratio, 0.05, f"Streaming filter parsed too much JSON: {ratio:.4f}")

    def test_missing_clang_timeout_and_empty_inventory_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "a.cpp").write_text("int a() { return 0; }\n", encoding="utf-8")
            cfg = _write_cfg(root, 'cpp_roots = ["src"]\nclang_bin = "missing-clang-xyz"\nenforce_namespace_matches_directory = false\n')
            missing_hits = analyse_cpp_misra_clang_ast([root / "src" / "a.cpp"], root, cfg, {})
            self.assertEqual([f.rule_id for f in missing_hits], ["MISRA-TOOL-MISSING"])

            cfg_opt = _write_cfg(
                root,
                'cpp_roots = ["src"]\nclang_bin = "missing-clang-xyz"\nrequire_clang_ast = false\n',
            )
            self.assertEqual(analyse_cpp_misra_clang_ast([root / "src" / "a.cpp"], root, cfg_opt, {}), [])

            slow_clang = root / "slow_clang.sh"
            slow_clang.write_text("#!/bin/sh\nsleep 5\n", encoding="utf-8")
            slow_clang.chmod(slow_clang.stat().st_mode | stat.S_IXUSR)
            cfg_timeout = _write_cfg(
                root,
                f'cpp_roots = ["src"]\nclang_bin = "{slow_clang}"\nclang_timeout_s = 0.05\n',
            )
            timeout_hits = analyse_cpp_misra_clang_ast([root / "src" / "a.cpp"], root, cfg_timeout, {})
            self.assertEqual([f.rule_id for f in timeout_hits], ["MISRA-AST-TIMEOUT"])

            empty_root = root / "empty"
            empty_root.mkdir()
            (empty_root / "vanguard.toml").write_text('[code_standards]\ncpp_roots = ["src"]\n', encoding="utf-8")
            empty_report = evaluate_code_standards(load_config(empty_root))
            self.assertEqual(empty_report["status"], "FAIL")
            self.assertIn("INVENTORY-EMPTY", {f["rule_id"] for f in empty_report["findings"]})

            (empty_root / "vanguard.toml").write_text(
                '[code_standards]\ncpp_roots = ["src"]\nfail_on_empty_inventory = false\nuse_clang_ast = false\n',
                encoding="utf-8",
            )
            opt_empty_report = evaluate_code_standards(load_config(empty_root))
            self.assertEqual(opt_empty_report["status"], "PASS")

    def test_heavy_cpp23_tu_succeeds_with_libclang_and_fails_tight_json_limit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "heavy.cpp").write_text(
                "#include <algorithm>\n#include <expected>\n#include <filesystem>\n"
                "#include <format>\n#include <functional>\n#include <iostream>\n"
                "#include <map>\n#include <memory>\n#include <optional>\n"
                "#include <ranges>\n#include <regex>\n#include <string>\n"
                "#include <string_view>\n#include <sys/mman.h>\n#include <thread>\n"
                "#include <unordered_map>\n#include <variant>\n#include <vector>\n"
                "namespace heavy {\n"
                "bool ok(const void* const p) { return (p == MAP_FAILED) || (p == MAP_FAILED); }\n"
                "int bad(const double d) { return (int)d; }\n"
                "}\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                "[code_standards]\n"
                'cpp_roots = ["src"]\n'
                'clang_ast_backend = "json"\n'
                "clang_max_json_mb = 50\n"
                "enforce_namespace_matches_directory = false\n",
                encoding="utf-8",
            )
            json_rep = evaluate_code_standards(load_config(root))
            self.assertEqual(json_rep["status"], "FAIL")
            self.assertIn("MISRA-AST-LIMIT", {f["rule_id"] for f in json_rep["findings"]})

            (root / "vanguard.toml").write_text(
                "[code_standards]\n"
                'cpp_roots = ["src"]\n'
                "clang_max_json_mb = 50\n"
                "enforce_namespace_matches_directory = false\n",
                encoding="utf-8",
            )
            lc_rep = evaluate_code_standards(load_config(root))
            cov = lc_rep["ast_coverage"]
            self.assertEqual(cov["backend"], "libclang")
            self.assertEqual(cov["json_bytes_streamed"], 0)
            self.assertLess(cov["output_bytes"], 65_536)
            self.assertEqual(cov["ast_limits"], 0)
            self.assertEqual(cov["ast_errors"], 0)
            self.assertEqual(cov["ast_timeouts"], 0)
            m001 = [(f["file"], f["line"]) for f in lc_rep["findings"] if f["rule_id"] == "MISRA-M23-001"]
            self.assertEqual(m001, [("src/heavy.cpp", 21)])

    def test_invalid_backend_and_memory_limit_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "a.cpp").write_text("int ok() { return 0; }\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                "[code_standards]\n"
                'cpp_roots = ["src"]\n'
                'clang_ast_backend = "libclang"\n'
                'libclang_path = "/nonexistent/libclang.so"\n'
                "enforce_namespace_matches_directory = false\n",
                encoding="utf-8",
            )
            missing_lib = evaluate_code_standards(load_config(root))
            self.assertEqual(missing_lib["status"], "FAIL")
            self.assertIn("MISRA-AST-ERROR", {f["rule_id"] for f in missing_lib["findings"]})

            (root / "vanguard.toml").write_text(
                "[code_standards]\n"
                'cpp_roots = ["src"]\n'
                'clang_ast_backend = "unknown_backend"\n'
                "enforce_namespace_matches_directory = false\n",
                encoding="utf-8",
            )
            bad_backend = evaluate_code_standards(load_config(root))
            self.assertEqual(bad_backend["status"], "FAIL")
            self.assertIn("MISRA-AST-ERROR", {f["rule_id"] for f in bad_backend["findings"]})

            (root / "vanguard.toml").write_text(
                "[code_standards]\n"
                'cpp_roots = ["src"]\n'
                'clang_ast_backend = "libclang"\n'
                "clang_max_memory_mb = 16\n"
                "enforce_namespace_matches_directory = false\n",
                encoding="utf-8",
            )
            oom_rep = evaluate_code_standards(load_config(root))
            self.assertEqual(oom_rep["status"], "FAIL")
            self.assertIn("MISRA-AST-ERROR", {f["rule_id"] for f in oom_rep["findings"]})


if __name__ == "__main__":
    unittest.main()
