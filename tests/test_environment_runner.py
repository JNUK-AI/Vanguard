"""Unit tests for disposable OCI container runner policy guards, argument arrays, and staging."""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.environment_runner import (
    build_container_args,
    check_nesting_and_policy,
    classify_runtime_fault,
    cleanup_run_resources,
)
from vanguard.environment_workspace import (
    authorise_device_mounts,
    prepare_private_vm_dir,
    resolve_git_metadata,
    stage_disposable_workspace,
)


class EnvironmentRunnerTests(unittest.TestCase):
    """Verify container isolation flags, policy guards, fault classes, and workspace staging."""

    def _oci_cfg(self, root: pathlib.Path, extra: str = ""):
        img = "localhost/vanguard-full@sha256:" + "c" * 64
        (root / "vanguard.toml").write_text(
            f'[environment]\nprovider = "oci"\nruntime = "podman"\nimage = "{img}"\n'
            f'require_for_release = true\n{extra}'
            '[environment.resources]\ncpus = 4\nmemory_bytes = 8000000000\npids_limit = 1024\n',
            encoding="utf-8",
        )
        return load_config(root)

    def test_build_container_args_and_isolation_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = self._oci_cfg(root)
            out = root / "out"
            tdir = root / "tmp"
            out.mkdir()
            tdir.mkdir()
            cmd = build_container_args(cfg, ["vanguard.py", "dag", "/work"], "run123", {"source": root, "output": out, "tmp": tdir})
            self.assertIn("--pull=never", cmd)
            self.assertIn("--network=none", cmd)
            self.assertIn("--read-only", cmd)
            self.assertIn("no-new-privileges", cmd)
            self.assertIn("vanguard.run_id=run123", cmd)
            self.assertIn("8000000000b", cmd)
            self.assertIn("--userns=keep-id:uid=65532,gid=65532", cmd)
            self.assertIn("label=disable", cmd)
            self.assertFalse(any("docker.sock" in arg for arg in cmd))
            self.assertFalse(any("podman.sock" in arg for arg in cmd))

    def test_policy_guards_block_recursion_and_silent_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            native_cfg = load_config(root)
            oci_cfg = self._oci_cfg(root)
            old = os.environ.get("VANGUARD_IN_CONTAINER")
            try:
                os.environ.pop("VANGUARD_IN_CONTAINER", None)
                ok_fb, msg_fb = check_nesting_and_policy(native_cfg, force_container=True)
                self.assertFalse(ok_fb)
                self.assertIn("SILENT_FALLBACK_BLOCKED", msg_fb)
                os.environ["VANGUARD_IN_CONTAINER"] = "1"
                ok_rec, msg_rec = check_nesting_and_policy(oci_cfg)
                self.assertFalse(ok_rec)
                self.assertIn("RECURSIVE_CONTAINER", msg_rec)
            finally:
                if old is None:
                    os.environ.pop("VANGUARD_IN_CONTAINER", None)
                else:
                    os.environ["VANGUARD_IN_CONTAINER"] = old

    def test_fault_classification_and_workspace_staging(self) -> None:
        self.assertEqual(classify_runtime_fault(1, "", missing_runtime=True), "MISSING_RUNTIME")
        self.assertEqual(classify_runtime_fault(1, "", timed_out=True), "TIMEOUT")
        self.assertEqual(classify_runtime_fault(137, ""), "OOM")
        self.assertEqual(classify_runtime_fault(130, ""), "CANCELLED")
        self.assertEqual(classify_runtime_fault(1, "gate failed"), "GATE_FAILED")
        self.assertEqual(classify_runtime_fault(0, ""), "PASS")
        self.assertEqual(authorise_device_mounts({"allow_kvm": False}), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src.py").write_text("X = 1\n", encoding="utf-8")
            cfg = self._oci_cfg(root)
            run_root = pathlib.Path(tempfile.mkdtemp(prefix="vanguard-stage-"))
            try:
                staged, digest = stage_disposable_workspace(cfg, run_root)
                self.assertTrue((staged / "src.py").is_file())
                self.assertTrue(digest)
                self.assertTrue(prepare_private_vm_dir(run_root).is_dir())
                self.assertEqual(resolve_git_metadata(root)["kind"], "none")
                with self.assertRaises(RuntimeError):
                    stage_disposable_workspace(cfg, run_root, expected_source_digest="0" * 64)
            finally:
                cleanup_run_resources("nonexistent_runtime_xyz", "r1", run_root)
            self.assertFalse(run_root.exists())


if __name__ == "__main__":
    unittest.main()
