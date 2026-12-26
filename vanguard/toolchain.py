"""Toolchain lock verification and tool path resolution."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
from typing import Any

from .config import VanguardConfig


def sha256_file(path: pathlib.Path) -> str:
    """Compute SHA-256 hex digest of a file.

    @satisfies REQ-VG-001-01
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def translate_tool_path(raw_path: str, path_map: dict[str, str] | None = None) -> str:
    """Translate documented tool path prefixes without altering locked hashes or files.

    @satisfies REQ-VG-001-01
    """
    translated = raw_path
    mapping = dict(path_map or {})
    env_map = os.environ.get("VANGUARD_TOOL_PATH_MAP", "").strip()
    if env_map:
        try:
            loaded = json.loads(env_map)
            if isinstance(loaded, dict):
                mapping = {**{str(k): str(v) for k, v in loaded.items()}, **mapping}
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSON in VANGUARD_TOOL_PATH_MAP: {exc}") from exc
    for prefix, replacement in mapping.items():
        if prefix and translated.startswith(prefix):
            return replacement + translated[len(prefix):]
    return translated


def resolve_tool_path(source_root: pathlib.Path, raw_path: str) -> pathlib.Path:
    """Resolve a tool path, supporting ${VANGUARD_TOOLS_DIR} and source_root-relative paths.

    @satisfies REQ-VG-001-01
    """
    expanded = translate_tool_path(raw_path)
    if "${VANGUARD_TOOLS_DIR}" in expanded:
        tools_dir = os.environ.get("VANGUARD_TOOLS_DIR")
        if tools_dir:
            expanded = expanded.replace("${VANGUARD_TOOLS_DIR}", tools_dir)
        else:
            expanded = expanded.replace("${VANGUARD_TOOLS_DIR}", str(source_root / ".cache" / "verify-tools"))
    p = pathlib.Path(expanded)
    if p.is_absolute():
        return p
    return source_root / p


def first_line(cmd: list[str]) -> str:
    """Run a command and return its first stdout or stderr line.

    @satisfies REQ-VG-001-01
    """
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    text = (proc.stdout or proc.stderr).strip()
    return text.splitlines()[0].strip() if text else ""


def _verify_file_pin(
    source_root: pathlib.Path, name: str, raw_path: str, expected_sha: str
) -> pathlib.Path:
    """Resolve a pinned tool path and verify its SHA-256 digest.

    @satisfies REQ-VG-001-01
    """
    resolved = resolve_tool_path(source_root, raw_path)
    if not resolved.exists():
        raise RuntimeError(f"Toolchain pin '{name}' missing: {resolved}")
    actual_sha = sha256_file(resolved.resolve())
    if actual_sha != expected_sha:
        raise RuntimeError(
            f"Toolchain SHA-256 mismatch for '{name}': expected {expected_sha}, got {actual_sha}"
        )
    return resolved


def _verify_z3_tool(source_root: pathlib.Path, z3_entry: dict[str, Any]) -> None:
    """Verify the pinned Z3 Python interpreter, shared library hash, and version.

    @satisfies REQ-VG-001-01
    """
    z3_py = resolve_tool_path(source_root, z3_entry["python"])
    if not z3_py.exists():
        raise RuntimeError(f"Z3 python missing: {z3_py}")
    _verify_file_pin(source_root, "z3", z3_entry["lib_path"], z3_entry["sha256"])
    z3_ver = first_line([str(z3_py), "-c", "import z3; print(z3.get_version_string())"])
    if z3_ver != z3_entry["version"]:
        raise RuntimeError(
            f"Version mismatch for 'z3': expected '{z3_entry['version']}', got '{z3_ver}'"
        )


def _verify_tlc_tool(source_root: pathlib.Path, tlc_entry: dict[str, Any]) -> None:
    """Verify the pinned Java runtime, TLC archive hash, and version banner.

    @satisfies REQ-VG-001-01
    """
    java_path = resolve_tool_path(source_root, tlc_entry["java"])
    if not java_path.exists():
        raise RuntimeError(f"Java runtime missing: {java_path}")
    jar_path = _verify_file_pin(source_root, "tlc", tlc_entry["jar"], tlc_entry["sha256"])
    tlc_help = subprocess.run(
        [str(java_path), "-cp", str(jar_path), "tlc2.TLC", "-help"],
        capture_output=True,
        text=True,
    )
    if f"Version {tlc_entry['version']}" not in (tlc_help.stdout + tlc_help.stderr):
        raise RuntimeError(f"Version mismatch for 'tlc': expected '{tlc_entry['version']}'")


def verify_toolchain_lock(config: VanguardConfig) -> dict[str, Any]:
    """Verify SHA-256 hashes and versions of all tools pinned in toolchain.lock.

    @satisfies REQ-VG-001-01
    """
    source_root = config.source_root
    lock_path = source_root / config.toolchain_lock_file
    if not lock_path.is_file():
        raise RuntimeError(f"Missing toolchain lock file: {lock_path}")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    tools = lock.get("tools", {})
    if not tools:
        raise RuntimeError("toolchain.lock contains no tools")

    for tool_name in ("clang", "clangxx", "lld", "sysml_validator", "esbmc"):
        if tool_name not in tools:
            continue
        entry = tools[tool_name]
        exe = _verify_file_pin(source_root, tool_name, entry["executable"], entry["sha256"])
        actual_ver = first_line([str(exe), "--version"])
        if actual_ver != entry["version"]:
            raise RuntimeError(
                f"Version mismatch for '{tool_name}': expected '{entry['version']}', got '{actual_ver}'"
            )

    if "z3" in tools:
        _verify_z3_tool(source_root, tools["z3"])

    if "tlc" in tools:
        _verify_tlc_tool(source_root, tools["tlc"])

    print(f"[PASS] toolchain.lock verified ({len(tools)} tools pinned)")
    return tools
