"""Unit tests for AST result caching, persistent libclang workers, parallel format, and CTest -j."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from vanguard.ast_cache import (
    collect_transitive_includes,
    compute_ast_cache_key,
    extract_include_dirs,
    hash_ast_cache_key,
    is_ast_cache_enabled,
    load_ast_cache,
    lookup_ast_entry,
    save_ast_cache,
    store_ast_entry,
)
from vanguard.config import VanguardConfig
from vanguard.format_check import run_format_check
from vanguard.test_matrix_drivers import _run_ctest_driver


class AstCacheTests(unittest.TestCase):
    """Verify AST caching, invalidation, persistent worker streaming, and parallel gate helpers."""

    def test_angle_and_macro_dependency_changes(self) -> None:
        """Track the active system header, including paths with spaces and nested macros."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "headers with spaces"
            inc.mkdir()
            src = root / "main.cpp"
            src.write_text('#include <outer.hpp>\n')
            (root / "outer.hpp").write_text('#error wrong search order\n')
            (inc / "outer.hpp").write_text('#define NEXT <inner.hpp>\n#include NEXT\n')
            inner = inc / "inner.hpp"
            inner.write_text("#define VALUE 1\n")
            def key():
                return compute_ast_cache_key("clang_ast", src, ["-isystem", str(inc)], {"source_root": tmp}, {})
            first = key()
            self.assertIsNotNone(first)
            self.assertEqual(first, key())
            inner.write_text("#define VALUE 2\n")
            self.assertNotEqual(first, key())
            inner.unlink()
            self.assertIsNone(key())

    def test_angle_shadow_and_forced_include(self) -> None:
        """Use the compiler search order and track forced includes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "early").mkdir()
            src = root / "main.cpp"
            src.write_text('#include <value.hpp>\n')
            (root / "value.hpp").write_text("int a;\n")
            forced = root / "prefix.hpp"
            forced.write_text("#define N 1\n")
            flags = ["-Iearly", "-I.", "-include", "prefix.hpp"]
            def key():
                return compute_ast_cache_key("doxygen", src, flags, {"source_root": tmp}, {})
            first = key()
            self.assertIsNotNone(first)
            (root / "early/value.hpp").write_text("int b;\n")
            second = key()
            self.assertIsNotNone(second)
            self.assertNotEqual(first, second)
            forced.write_text("#define N 2\n")
            self.assertNotEqual(second, key())

    def test_fail_closed_with_old_cache_or_failed_scan(self) -> None:
        """Ignore quoted-only results and refuse partial compiler evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "main.cpp"
            src.write_text("int a;\n")
            save_ast_cache(root, "old.json", {"schema_version": 1, "entries": {"old": {}}})
            self.assertEqual(load_ast_cache(root, "old.json")["entries"], {})
            with mock.patch("vanguard.ast_cache.subprocess.run") as scan:
                scan.return_value.stdout = "unexpected: other.cpp"
                self.assertIsNone(compute_ast_cache_key("doxygen", src, [], {}, {}))
                scan.side_effect = subprocess.TimeoutExpired("clang++", 30)
                self.assertIsNone(compute_ast_cache_key("clang_ast", src, [], {}, {}))

    def test_enable_flag_and_env_bypass(self) -> None:
        """Honour cache flag and VANGUARD_NO_CACHE=1 override."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VANGUARD_NO_CACHE", None)
            self.assertFalse(is_ast_cache_enabled({}))
            self.assertTrue(is_ast_cache_enabled({"cache": True}))
        with mock.patch.dict(os.environ, {"VANGUARD_NO_CACHE": "1"}, clear=False):
            self.assertFalse(is_ast_cache_enabled({"cache": True}))

    def test_transitive_includes_and_missing_local_include(self) -> None:
        """Resolve nested local headers and fail closed when a quoted include is missing."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            inc.mkdir()
            sub = inc / "sub.hpp"
            sub.write_text("#pragma once\nint x = 1;\n", encoding="utf-8")
            hdr = inc / "top.hpp"
            hdr.write_text('#include "sub.hpp"\n', encoding="utf-8")
            src = root / "main.cpp"
            src.write_text('#include "top.hpp"\n', encoding="utf-8")
            memo: dict[pathlib.Path, tuple[str, list[str]]] = {}
            found = collect_transitive_includes(src, extract_include_dirs(["-I", "include"], root), memo)
            self.assertEqual(found, sorted([src.resolve(), hdr.resolve(), sub.resolve()]))

            broken = root / "broken.cpp"
            broken.write_text('#include "does_not_exist.hpp"\n', encoding="utf-8")
            self.assertIsNone(collect_transitive_includes(broken, [inc.resolve()], memo))

    def test_cache_key_invalidation_and_round_trip(self) -> None:
        """Invalidate keys on header, flag, or extra changes and persist JSON atomically."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            inc.mkdir()
            hdr = inc / "a.hpp"
            hdr.write_text("int a = 1;\n", encoding="utf-8")
            src = root / "a.cpp"
            src.write_text('#include "a.hpp"\n', encoding="utf-8")
            flags = [f"-I{inc}"]
            extra = {"source_root": str(root), "compiler": "clang++:1:1"}
            key1 = compute_ast_cache_key("doxygen", src, flags, extra, {})
            self.assertIsNotNone(key1)
            key_flag = compute_ast_cache_key("doxygen", src, [*flags, "-DFOO=1"], extra, {})
            key_extra = compute_ast_cache_key("doxygen", src, flags, {**extra, "compiler": "clang++:2:2"}, {})
            self.assertNotEqual(key1, key_flag)
            self.assertNotEqual(key1, key_extra)

            hdr.write_text("int a = 2;\n", encoding="utf-8")
            key2 = compute_ast_cache_key("doxygen", src, flags, extra, {})
            self.assertNotEqual(key1, key2)

            bdir = root / "build"
            cache = load_ast_cache(bdir, "ast_cache.json")
            self.assertIsNone(lookup_ast_entry(cache, str(src), key2))
            store_ast_entry(cache, str(src), key2, {"seen": [["a.cpp", 1, "VarDecl", "a"]], "missing": []})
            save_ast_cache(bdir, "ast_cache.json", cache)
            reloaded = load_ast_cache(bdir, "ast_cache.json")
            self.assertEqual(lookup_ast_entry(reloaded, str(src), key2), {"seen": [["a.cpp", 1, "VarDecl", "a"]], "missing": []})
            self.assertIsNone(lookup_ast_entry(reloaded, str(src), key1))

    def test_libclang_stream_worker_processes_multiple_jobs(self) -> None:
        """Serve multiple NDJSON jobs from one libclang_ast --stream process."""
        vanguard_root = str(pathlib.Path(__file__).resolve().parent.parent)
        env = dict(os.environ, PYTHONPATH=vanguard_root)
        bad_job = {
            "target": "missing.cpp",
            "is_header": False,
            "flags": ["-std=c++23"],
            "source_root": vanguard_root,
            "project_files": {},
            "exemptions_by_file": {},
            "libclang_path": "/nonexistent/libclang.so",
            "clang_bin": "clang++",
            "max_memory_mb": 0,
        }
        payload = json.dumps(bad_job) + "\n" + json.dumps(bad_job) + "\n"
        proc = subprocess.run(
            [sys.executable, "-m", "vanguard.libclang_ast", "--stream"],
            input=payload,
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assertIn("error", json.loads(line))

    def test_ctest_driver_appends_parallel_workers_flag(self) -> None:
        """Pass -j <workers> to CTest when the gate sets workers > 1."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = VanguardConfig(source_root=root, config_path=root / "vanguard.toml", raw={})
            captured: list[list[str]] = []

            def fake_bounded(cmd: list[str], **_kw: object) -> tuple[subprocess.CompletedProcess[str], float, int]:
                captured.append(cmd)
                proc = subprocess.CompletedProcess(cmd, 0, "100% tests passed, 0 tests failed out of 2\n", "")
                return proc, 0.1, 1024

            with mock.patch("vanguard.test_matrix_drivers._run_bounded", side_effect=fake_bounded):
                _run_ctest_driver(cfg, {"id": "unit_p", "category": "unit", "label": "unit", "workers": 4, "min_tests": 1}, root, 10.0)
            self.assertIn("-j", captured[0])
            self.assertEqual(captured[0][captured[0].index("-j") + 1], "4")

    def test_format_check_parallel_chunking(self) -> None:
        """Run clang-format across parallel chunks when file count reaches threshold."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src_dir = root / "src"
            src_dir.mkdir()
            for idx in range(40):
                (src_dir / f"f{idx}.cpp").write_text("int main() {}\n", encoding="utf-8")
            cfg = VanguardConfig(
                source_root=root,
                config_path=root / "vanguard.toml",
                raw={"format": {"workers": 4, "targets": [{"dir": "src", "extensions": [".cpp"]}]}},
            )
            calls: list[list[str]] = []

            def fake_run(cmd: list[str], **_kw: object) -> subprocess.CompletedProcess[str]:
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with mock.patch("vanguard.format_check.subprocess.run", side_effect=fake_run):
                rc = run_format_check(cfg, formatter="clang-format")
            self.assertEqual(rc, 0)
            self.assertGreater(len(calls), 1)
            self.assertEqual(sum(len([a for a in c if a.endswith(".cpp")]) for c in calls), 40)

    def test_resolve_memo_and_hash_ast_cache_key_match(self) -> None:
        """Reuse resolve_memo entries and match compute_ast_cache_key digest output."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            inc.mkdir()
            (inc / "h.hpp").write_text("int h = 1;\n", encoding="utf-8")
            src = root / "u.cpp"
            src.write_text('#include "h.hpp"\n', encoding="utf-8")
            flags = [f"-I{inc}"]
            extra = {"source_root": str(root)}
            memo: dict[pathlib.Path, tuple[str, list[str]]] = {}
            rmemo: dict[tuple[pathlib.Path, str, tuple[pathlib.Path, ...]], pathlib.Path | None] = {}
            files = collect_transitive_includes(src, extract_include_dirs(flags, root), memo, rmemo)
            self.assertTrue(files)
            self.assertEqual(len(rmemo), 1)
            self.assertEqual(
                hash_ast_cache_key("doxygen", flags, extra, files, memo),
                compute_ast_cache_key("doxygen", src, flags, extra, {}),
            )
            self.assertIsNone(hash_ast_cache_key("doxygen", flags, extra, None, memo))
            self.assertIsNone(hash_ast_cache_key("doxygen", flags, extra, [], memo))


if __name__ == "__main__":
    unittest.main()
