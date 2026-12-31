"""Unit tests for content-addressed proof caching in vanguard/proof_cache.py."""

from __future__ import annotations

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from vanguard.config import VanguardConfig
from vanguard.proof_cache import (
    compute_proof_cache_key,
    is_proof_cache_enabled,
    load_proof_cache,
    lookup_cached_proof,
    save_proof_cache,
    store_cached_proof,
)


def _make_config(root: pathlib.Path, proofs_extra: dict[str, object] | None = None) -> VanguardConfig:
    """Create a minimal VanguardConfig rooted at a temporary directory."""
    proofs: dict[str, object] = {"cache": True, "bmc_include_dirs": ["include"]}
    if proofs_extra:
        proofs.update(proofs_extra)
    return VanguardConfig(
        source_root=root,
        config_path=root / "vanguard.toml",
        raw={
            "project": {"name": "demo"},
            "toolchain": {"lock_file": "verification/toolchain.lock"},
            "proofs": proofs,
        },
    )


class ProofCacheTests(unittest.TestCase):
    """Verify hit, invalidation, fail-closed, and bypass rules for proof_cache."""

    def test_enable_flag_and_env_bypass(self) -> None:
        """Disable caching when config is false or VANGUARD_NO_CACHE=1."""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VANGUARD_NO_CACHE", None)
            self.assertFalse(is_proof_cache_enabled({}))
            self.assertTrue(is_proof_cache_enabled({"cache": True}))
        with mock.patch.dict(os.environ, {"VANGUARD_NO_CACHE": "1"}, clear=False):
            self.assertFalse(is_proof_cache_enabled({"cache": True}))

    def test_roundtrip_and_pass_only_storage(self) -> None:
        """Persist only PASS results atomically and recover cleanly from corrupt JSON."""
        with tempfile.TemporaryDirectory() as tmp:
            bdir = pathlib.Path(tmp)
            cache = load_proof_cache(bdir)
            store_cached_proof(cache, "verification/smt/a.py", "abc", {"status": "FAIL"})
            self.assertIsNone(lookup_cached_proof(cache, "verification/smt/a.py", "abc"))
            store_cached_proof(cache, "verification/smt/a.py", "abc", {"status": "PASS", "file": "a.py"})
            save_proof_cache(bdir, cache)
            loaded = load_proof_cache(bdir)
            self.assertEqual(lookup_cached_proof(loaded, "verification/smt/a.py", "abc"), {"status": "PASS", "file": "a.py"})
            self.assertIsNone(lookup_cached_proof(loaded, "verification/smt/a.py", "different"))
            (bdir / ".vanguard_cache" / "proof_cache.json").write_text("{bad", encoding="utf-8")
            self.assertEqual(load_proof_cache(bdir), {"schema_version": 1, "entries": {}})

    def test_bmc_key_tracks_transitive_headers_lock_and_config(self) -> None:
        """Invalidate BMC cache key on header, lockfile, config, or missing include changes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "verification" / "bmc").mkdir(parents=True)
            (root / "include").mkdir(parents=True)
            lock = root / "verification" / "toolchain.lock"
            lock.write_text("esbmc = 8.9\n", encoding="utf-8")
            leaf = root / "include" / "leaf.hpp"
            leaf.write_text("constexpr int kX = 1;\n", encoding="utf-8")
            hdr = root / "include" / "top.hpp"
            hdr.write_text('#include "leaf.hpp"\n', encoding="utf-8")
            harness = root / "verification" / "bmc" / "demo_bmc.cpp"
            harness.write_text('#include "top.hpp"\nint main(){return 0;}\n', encoding="utf-8")
            cfg = _make_config(root)

            k1 = compute_proof_cache_key("bmc", harness, cfg)
            self.assertIsNotNone(k1)
            leaf.write_text("constexpr int kX = 2;\n", encoding="utf-8")
            k2 = compute_proof_cache_key("bmc", harness, cfg)
            self.assertNotEqual(k1, k2)
            lock.write_text("esbmc = 9.0\n", encoding="utf-8")
            k3 = compute_proof_cache_key("bmc", harness, cfg)
            self.assertNotEqual(k2, k3)
            k4 = compute_proof_cache_key("bmc", harness, _make_config(root, {"bmc_overflow_check": True}))
            self.assertNotEqual(k3, k4)
            hdr.write_text('#include "missing.hpp"\n', encoding="utf-8")
            self.assertIsNone(compute_proof_cache_key("bmc", harness, cfg))

    def test_smt_and_tla_keys_track_sibling_and_cfg(self) -> None:
        """Include sibling SMT helpers and TLA+ config/extended modules in cache keys."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "verification" / "smt").mkdir(parents=True)
            (root / "verification" / "tla").mkdir(parents=True)
            (root / "verification" / "toolchain.lock").write_text("z3 = 4.13\n", encoding="utf-8")
            helper = root / "verification" / "smt" / "common_z3.py"
            helper.write_text("V = 1\n", encoding="utf-8")
            smt = root / "verification" / "smt" / "proof.py"
            smt.write_text("import common_z3\n", encoding="utf-8")
            cfg = _make_config(root)
            s1 = compute_proof_cache_key("smt", smt, cfg)
            helper.write_text("V = 2\n", encoding="utf-8")
            self.assertNotEqual(s1, compute_proof_cache_key("smt", smt, cfg))

            tla_base = root / "verification" / "tla" / "Base.tla"
            tla_base.write_text("---- MODULE Base ----\n====\n", encoding="utf-8")
            tla = root / "verification" / "tla" / "Sys.tla"
            tla.write_text("---- MODULE Sys ----\nEXTENDS Base, Naturals\n====\n", encoding="utf-8")
            tla_cfg = tla.with_suffix(".cfg")
            tla_cfg.write_text("SPECIFICATION Spec\n", encoding="utf-8")
            t1 = compute_proof_cache_key("tla", tla, cfg)
            self.assertIsNotNone(t1)
            tla_cfg.write_text("INVARIANT Inv\n", encoding="utf-8")
            self.assertNotEqual(t1, compute_proof_cache_key("tla", tla, cfg))
            tla_cfg.unlink()
            self.assertIsNone(compute_proof_cache_key("tla", tla, cfg))


if __name__ == "__main__":
    unittest.main()
