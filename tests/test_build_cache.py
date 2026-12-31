"""Unit tests for incremental C++ object caching in vanguard/build_cache.py."""

from __future__ import annotations

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from vanguard.build_cache import (
    build_cached_object,
    compute_cmd_digest,
    is_build_cache_enabled,
    is_object_fresh,
    link_cached_binary,
    parse_depfile,
    prune_stale_cache_files,
    write_object_meta,
)
from vanguard.sanitisers_check import _write_unsigned_ignorelist


class BuildCacheTests(unittest.TestCase):
    """Verify depfile parsing, freshness checks, pruning, and rebuild triggers."""

    def test_enable_flag_and_env_bypass(self) -> None:
        """Honour cache flag and VANGUARD_NO_CACHE=1 override."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VANGUARD_NO_CACHE", None)
            self.assertFalse(is_build_cache_enabled({}))
            self.assertTrue(is_build_cache_enabled({"cache": True}))
        with mock.patch.dict(os.environ, {"VANGUARD_NO_CACHE": "1"}, clear=False):
            self.assertFalse(is_build_cache_enabled({"cache": True}))

    def test_parse_depfile_handles_continuations_and_escaped_spaces(self) -> None:
        """Parse multi-line Make depfiles including escaped spaces and missing files."""
        with tempfile.TemporaryDirectory() as tmp:
            dep = pathlib.Path(tmp) / "foo.o.d"
            self.assertIsNone(parse_depfile(dep))
            dep.write_text("foo.o: /a/b.cpp \\\n  /c/my\\ header.hpp\n", encoding="utf-8")
            parsed = parse_depfile(dep)
            self.assertEqual(parsed, [pathlib.Path("/a/b.cpp"), pathlib.Path("/c/my header.hpp")])
            dep.write_text("no_colon_here\n", encoding="utf-8")
            self.assertIsNone(parse_depfile(dep))

    def test_freshness_invalidation_and_siblings(self) -> None:
        """Invalidate object freshness on missing sibling, header edit, or command change."""
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            src = d / "a.cpp"
            src.write_text("int f();\n", encoding="utf-8")
            obj = d / "0_a.o"
            obj.write_bytes(b"obj")
            gcno = d / "0_a.gcno"
            dep = d / "0_a.o.d"
            meta = d / "0_a.o.meta"
            dep.write_text(f"{obj}: {src}\n", encoding="utf-8")
            os.utime(src, ns=(1_000_000_000, 1_000_000_000))
            os.utime(obj, ns=(2_000_000_000, 2_000_000_000))
            digest = compute_cmd_digest(["clang++", "-c", str(src)])
            write_object_meta(meta, digest)

            self.assertFalse(is_object_fresh(obj, dep, meta, digest, (gcno,)))
            gcno.write_bytes(b"gcno")
            self.assertTrue(is_object_fresh(obj, dep, meta, digest, (gcno,)))
            self.assertFalse(is_object_fresh(obj, dep, meta, digest + "x", (gcno,)))
            os.utime(src, ns=(3_000_000_000, 3_000_000_000))
            self.assertFalse(is_object_fresh(obj, dep, meta, digest, (gcno,)))

    def test_build_and_link_cached_helpers(self) -> None:
        """Skip redundant compile and link steps while keeping metadata accurate."""
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            src = d / "t.cpp"
            src.write_text("int main(){return 0;}\n", encoding="utf-8")
            obj = d / "0_t.o"
            bin_path = d / "t_bin"
            calls: list[list[str]] = []

            def fake_runner(_lbl: str, cmd: list[str], _tmo: float) -> bool:
                calls.append(cmd)
                if "-c" in cmd:
                    obj.write_bytes(b"o")
                    pathlib.Path(cmd[cmd.index("-MF") + 1]).write_text(f"{obj}: {src}\n", encoding="utf-8")
                else:
                    bin_path.write_bytes(b"bin")
                return True

            opts = {"enabled": True, "label": "compile", "timeout_s": 5.0}
            self.assertEqual(build_cached_object(["c++", "-c", str(src)], obj, opts, fake_runner), (True, True))
            self.assertEqual(build_cached_object(["c++", "-c", str(src)], obj, opts, fake_runner), (True, False))
            self.assertEqual(len(calls), 1)
            link_opts = {"enabled": True, "rebuilt_any": False, "label": "link", "timeout_s": 5.0}
            self.assertTrue(link_cached_binary(["c++", str(obj)], bin_path, link_opts, fake_runner))
            self.assertTrue(link_cached_binary(["c++", str(obj)], bin_path, link_opts, fake_runner))
            self.assertEqual(len(calls), 2)

    def test_prune_stale_cache_files_preserves_expected_meta_and_deps(self) -> None:
        """Keep expected .o/.o.d/.o.meta/.gcno files and always remove .gcda files."""
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            for name in ("0_keep.o", "0_keep.o.d", "0_keep.o.meta", "0_keep.gcno", "0_keep.gcda", "1_old.o", "1_old.o.d"):
                (d / name).write_bytes(b"x")
            prune_stale_cache_files(d, {"0_keep"}, (".gcda",))
            remaining = sorted(p.name for p in d.iterdir())
            self.assertEqual(remaining, ["0_keep.gcno", "0_keep.o", "0_keep.o.d", "0_keep.o.meta"])

    def test_write_unsigned_ignorelist_preserves_mtime_when_unchanged(self) -> None:
        """Avoid rewriting identical UBSan ignorelists so cached .o files stay fresh."""
        with tempfile.TemporaryDirectory() as tmp:
            bdir = pathlib.Path(tmp)
            cfg = {"require_unsigned_overflow_sanitiser": True, "unsigned_overflow_ignorelist": ["/usr/include/*"]}
            flag = _write_unsigned_ignorelist(bdir, cfg)
            self.assertIsNotNone(flag)
            ignore_path = bdir / "vanguard_ubsan_unsigned_ignorelist.txt"
            os.utime(ignore_path, ns=(1_000_000_000, 1_000_000_000))
            _write_unsigned_ignorelist(bdir, cfg)
            self.assertEqual(ignore_path.stat().st_mtime_ns, 1_000_000_000)
            cfg["unsigned_overflow_ignorelist"] = ["/usr/lib/*"]
            _write_unsigned_ignorelist(bdir, cfg)
            self.assertNotEqual(ignore_path.stat().st_mtime_ns, 1_000_000_000)


if __name__ == "__main__":
    unittest.main()
