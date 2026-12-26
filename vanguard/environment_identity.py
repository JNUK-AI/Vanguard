"""Container environment identity validation, tool inventory checks, and host metadata capture."""

from __future__ import annotations

import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
from typing import Any

from .config import VanguardConfig
from .toolchain import verify_toolchain_lock

_PINNED_IMAGE_RE = re.compile(r"^[^\s]+@sha256:[0-9a-f]{64}$")
_SUPPORTED_RUNTIMES: frozenset[str] = frozenset({"podman", "docker"})
_SUPPORTED_PLATFORMS: frozenset[str] = frozenset({"linux/amd64", "linux/arm64"})


def validate_image_ref(image: str) -> tuple[bool, str]:
    """Require an immutable @sha256:<64-hex> digest on configured OCI image references.

    @satisfies REQ-VG-017-01
    """
    clean = str(image).strip()
    if not clean:
        return False, "Missing [environment].image digest reference. Pin an observed @sha256 digest."
    if not _PINNED_IMAGE_RE.match(clean):
        return False, f"Unpinned image reference {clean!r}. Use '<name>@sha256:<64 hex chars>'."
    return True, ""


def detect_runtime_capabilities(runtime: str) -> dict[str, Any]:
    """Inspect whether the requested container runtime binary is installed and report its version.

    @satisfies REQ-VG-017-02
    """
    clean = str(runtime).strip()
    if clean not in _SUPPORTED_RUNTIMES:
        return {"runtime": clean, "supported": False, "available": False, "version": "", "reason": "Unsupported runtime."}
    binary = shutil.which(clean)
    if not binary:
        return {"runtime": clean, "supported": True, "available": False, "version": "", "reason": f"'{clean}' not on PATH."}
    proc = subprocess.run([binary, "--version"], capture_output=True, text=True)
    version = proc.stdout.strip().splitlines()[0] if proc.returncode == 0 and proc.stdout.strip() else "unknown"
    return {"runtime": clean, "supported": True, "available": True, "binary": binary, "version": version, "reason": ""}


def capture_host_metadata(config: VanguardConfig) -> dict[str, Any]:
    """Capture host kernel, architecture, processor count, and effective configured resource limits.

    @satisfies REQ-VG-017-02
    """
    env_cfg = config.environment
    resources = env_cfg.get("resources", {}) if isinstance(env_cfg.get("resources"), dict) else {}
    return {
        "os": platform.system(),
        "kernel": platform.release(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count() or 0,
        "in_container": os.environ.get("VANGUARD_IN_CONTAINER") == "1",
        "effective_limits": {
            "cpus": int(resources.get("cpus", 0)),
            "memory_bytes": int(resources.get("memory_bytes", 0)),
            "pids_limit": int(resources.get("pids_limit", 0)),
        },
    }


def _check_inventory_file(config: VanguardConfig, env_cfg: dict[str, Any]) -> list[str]:
    """Verify optional environment inventory JSON matches locked tool names and hashes.

    @satisfies REQ-VG-017-01
    """
    inv_rel = str(env_cfg.get("inventory_file", "")).strip()
    if not inv_rel:
        return []
    inv_path = config.source_root / inv_rel
    if not inv_path.is_file():
        return [f"Missing environment inventory file: {inv_rel}. Regenerate offline inventory."]
    try:
        inv = json.loads(inv_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Unreadable environment inventory JSON: {exc}"]
    if not isinstance(inv, dict) or not isinstance(inv.get("tools"), dict):
        return ["Environment inventory must be a JSON object with a 'tools' mapping."]
    lock_path = config.source_root / config.toolchain_lock_file
    if not lock_path.is_file():
        return [f"Missing toolchain lock file: {config.toolchain_lock_file}."]
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    for name, entry in sorted(lock.get("tools", {}).items()):
        inv_entry = inv["tools"].get(name)
        if not isinstance(inv_entry, dict):
            errors.append(f"Inventory missing locked tool '{name}'. Rebuild image from toolchain.lock.")
        elif inv_entry.get("sha256") != entry.get("sha256"):
            errors.append(f"Inventory digest mismatch for '{name}'. Never rewrite the lock; rebuild image.")
    return errors


def _verify_oci_environment(
    config: VanguardConfig,
    env_cfg: dict[str, Any],
    record: dict[str, Any],
    *,
    check_runtime: bool,
    check_tools: bool,
) -> list[str]:
    """Validate pinned OCI image digest, platform, runtime availability, inventory, and lock.

    @satisfies REQ-VG-017-01
    """
    errors: list[str] = []
    ok_img, img_err = validate_image_ref(str(env_cfg.get("image", "")))
    if not ok_img:
        errors.append(img_err)
    plat = str(env_cfg.get("platform", "")).strip()
    if plat and plat not in _SUPPORTED_PLATFORMS:
        errors.append(f"Unsupported platform {plat!r}. Supported: {sorted(_SUPPORTED_PLATFORMS)}.")
    runtime = str(env_cfg.get("runtime", "podman"))
    if check_runtime:
        rt_info = detect_runtime_capabilities(runtime)
        record["runtime"] = rt_info
        if not rt_info["available"]:
            errors.append(f"Container runtime '{runtime}' unavailable: {rt_info['reason']}")
    errors.extend(_check_inventory_file(config, env_cfg))
    if check_tools and not errors:
        try:
            verify_toolchain_lock(config)
        except RuntimeError as exc:
            errors.append(str(exc))
    record["image"] = str(env_cfg.get("image", ""))
    record["platform"] = plat
    return errors


def verify_environment_inventory(
    config: VanguardConfig,
    *,
    check_runtime: bool = True,
    check_tools: bool = True,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Validate configured OCI image digest, platform, runtime, inventory, and tool lock.

    @satisfies REQ-VG-017-01
    """
    env_cfg = config.environment
    provider = str(env_cfg.get("provider", "native"))
    record: dict[str, Any] = {"provider": provider, "host": capture_host_metadata(config)}
    if provider == "native":
        if check_tools:
            try:
                verify_toolchain_lock(config)
            except RuntimeError as exc:
                return False, [str(exc)], record
        return True, [], record
    if provider != "oci":
        return False, [f"Unsupported [environment].provider {provider!r}. Use 'native' or 'oci'."], record
    errors = _verify_oci_environment(config, env_cfg, record, check_runtime=check_runtime, check_tools=check_tools)
    return len(errors) == 0, errors, record


def build_environment_record(config: VanguardConfig) -> dict[str, Any]:
    """Assemble a structured execution environment record for provenance linking.

    @satisfies REQ-VG-017-02
    """
    env_cfg = config.environment
    provider = str(env_cfg.get("provider", "native"))
    return {
        "provider": provider,
        "runtime": str(env_cfg.get("runtime", "native" if provider == "native" else "podman")),
        "image": str(env_cfg.get("image", "")),
        "platform": str(env_cfg.get("platform", "")),
        "require_for_release": bool(env_cfg.get("require_for_release", False)),
        "host": capture_host_metadata(config),
    }
