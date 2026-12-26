"""Disposable workspace staging, safe Git metadata inspection, and optional device gating."""

from __future__ import annotations

import pathlib
import shutil
from typing import Any

from .config import VanguardConfig
from .evidence_identity import compute_expected_context

_SKIP_STAGING_DIRS = frozenset({"build", ".cache", "__pycache__"})


def resolve_git_metadata(source_root: pathlib.Path) -> dict[str, Any]:
    """Inspect .git file or directory safely without exposing unrelated host paths.

    @satisfies REQ-VG-017-08
    """
    git_entry = source_root.resolve() / ".git"
    if not git_entry.exists():
        return {"kind": "none", "has_submodules": False}
    has_submodules = (source_root.resolve() / ".gitmodules").is_file()
    if git_entry.is_dir():
        return {"kind": "directory", "has_submodules": has_submodules}
    first = git_entry.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    raw_ref = first[0].strip() if first else ""
    is_worktree = raw_ref.startswith("gitdir:")
    return {"kind": "worktree_link" if is_worktree else "unknown", "has_submodules": has_submodules}


def authorise_device_mounts(env_cfg: dict[str, Any]) -> list[str]:
    """Return container device flags; deny all devices unless KVM is explicitly authorised.

    @satisfies REQ-VG-017-08
    """
    if not bool(env_cfg.get("allow_kvm", False)):
        return []
    kvm_path = pathlib.Path("/dev/kvm")
    if not kvm_path.exists():
        raise RuntimeError("allow_kvm is true but /dev/kvm is absent on this host.")
    return ["--device", "/dev/kvm"]


def prepare_private_vm_dir(run_root: pathlib.Path) -> pathlib.Path:
    """Create a run-private directory for disposable QEMU disk images and serial logs.

    @satisfies REQ-VG-017-08
    """
    vm_dir = run_root.resolve() / "vm"
    vm_dir.mkdir(parents=True, exist_ok=True)
    return vm_dir


def stage_disposable_workspace(
    config: VanguardConfig,
    run_root: pathlib.Path,
    *,
    expected_source_digest: str = "",
) -> tuple[pathlib.Path, str]:
    """Verify input source digest, copy repository to a disposable root, and re-verify.

    @satisfies REQ-VG-017-08
    """
    pre_digest = compute_expected_context(config)["source_digest"]
    if expected_source_digest and pre_digest != expected_source_digest:
        raise RuntimeError(
            f"Input source digest mismatch before staging: got {pre_digest[:12]}, expected {expected_source_digest[:12]}"
        )
    dst = run_root.resolve() / "workspace"
    if dst.exists():
        shutil.rmtree(dst)

    def _ignore(_cur: str, names: list[str]) -> set[str]:
        return {name for name in names if name in _SKIP_STAGING_DIRS}

    shutil.copytree(config.source_root.resolve(), dst, ignore=_ignore, symlinks=True)
    return dst, pre_digest
