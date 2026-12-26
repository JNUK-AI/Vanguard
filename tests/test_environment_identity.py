"""Unit tests for container environment identity validation, schema, and toolchain path translation."""

from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.config_schema import ManifestSchemaError
from vanguard.environment_identity import (
    build_environment_record,
    capture_host_metadata,
    detect_runtime_capabilities,
    validate_image_ref,
    verify_environment_inventory,
)
from vanguard.toolchain import translate_tool_path


class EnvironmentIdentityTests(unittest.TestCase):
    """Verify [environment] schema, pinned digest enforcement, inventory checks, and path translation."""

    def test_native_default_and_environment_schema_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            cfg = load_config(root)
            self.assertEqual(cfg.environment["provider"], "native")
            self.assertFalse(cfg.environment["require_for_release"])

            good_img = "localhost/vanguard-full@sha256:" + "a" * 64
            (root / "vanguard.toml").write_text(
                f'[environment]\nprovider = "oci"\nruntime = "podman"\nimage = "{good_img}"\n'
                'platform = "linux/amd64"\nrequire_for_release = true\n'
                '[environment.resources]\ncpus = 8\nmemory_bytes = 16000000000\npids_limit = 2048\n',
                encoding="utf-8",
            )
            cfg_oci = load_config(root)
            self.assertEqual(cfg_oci.environment["resources"]["memory_bytes"], 16000000000)

            (root / "vanguard.toml").write_text('[environment]\nunknown_key = true\n', encoding="utf-8")
            with self.assertRaises(ManifestSchemaError):
                load_config(root)

            (root / "vanguard.toml").write_text('[environment.resources]\nmemory_bytes = 0\n', encoding="utf-8")
            with self.assertRaises(ManifestSchemaError):
                load_config(root)

    def test_image_ref_platform_runtime_and_inventory_checks(self) -> None:
        self.assertFalse(validate_image_ref("docker.io/library/fedora:latest")[0])
        self.assertFalse(validate_image_ref("")[0])
        good_img = "localhost/vanguard-full@sha256:" + "b" * 64
        self.assertTrue(validate_image_ref(good_img)[0])
        bad_rt = detect_runtime_capabilities("unsupported_rt")
        self.assertFalse(bad_rt["supported"])

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            lock = root / "verification" / "toolchain.lock"
            lock.parent.mkdir(parents=True)
            lock.write_text(json.dumps({"tools": {"z3": {"sha256": "1" * 64}}}), encoding="utf-8")
            inv = root / "env_inventory.json"
            inv.write_text(json.dumps({"tools": {"z3": {"sha256": "2" * 64}}}), encoding="utf-8")
            (root / "vanguard.toml").write_text(
                f'[environment]\nprovider = "oci"\nruntime = "podman"\nimage = "{good_img}"\n'
                'platform = "linux/riscv64"\ninventory_file = "env_inventory.json"\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            ok, errors, record = verify_environment_inventory(cfg, check_runtime=False, check_tools=False)
            self.assertFalse(ok)
            self.assertTrue(any("platform" in e.lower() for e in errors), errors)
            self.assertTrue(any("mismatch" in e.lower() for e in errors), errors)
            self.assertIn("host", record)
            self.assertIn("kernel", capture_host_metadata(cfg))
            self.assertEqual(build_environment_record(cfg)["provider"], "oci")

    def test_translate_tool_path_without_mutating_lock(self) -> None:
        old = os.environ.get("VANGUARD_TOOL_PATH_MAP")
        os.environ["VANGUARD_TOOL_PATH_MAP"] = json.dumps({"${VANGUARD_TOOLS_DIR}": "/opt/vanguard-tools"})
        try:
            self.assertEqual(translate_tool_path("${VANGUARD_TOOLS_DIR}/bin/syster"), "/opt/vanguard-tools/bin/syster")
            self.assertEqual(translate_tool_path("/usr/bin/git"), "/usr/bin/git")
        finally:
            if old is None:
                os.environ.pop("VANGUARD_TOOL_PATH_MAP", None)
            else:
                os.environ["VANGUARD_TOOL_PATH_MAP"] = old


if __name__ == "__main__":
    unittest.main()
