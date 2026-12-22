"""Project-local Python hook loader and Git pre-commit hook installer."""

from __future__ import annotations

import importlib.util
import pathlib
import shutil
import stat
import sys
from types import ModuleType

from .config import VANGUARD_ROOT, VanguardConfig


def load_hook_module(config: VanguardConfig) -> ModuleType | None:
    """Dynamically load an optional project-local verification hook module.

    @satisfies REQ-VG-010-01
    """
    hook_rel = config.hooks.get("module")
    if not hook_rel:
        return None
    hook_path = config.source_root / str(hook_rel)
    if not hook_path.is_file():
        raise RuntimeError(f"Configured hook module not found: {hook_path}")
    spec = importlib.util.spec_from_file_location("vanguard_project_hooks", hook_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to create import spec for hook module: {hook_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_pre_commit_hook(source_root: pathlib.Path) -> int:
    """Copy Vanguard's pre-commit hook template into .git/hooks/pre-commit.

    @satisfies REQ-VG-010-01
    """
    src_hook = VANGUARD_ROOT / "templates" / "pre-commit"
    dst_hook = source_root.resolve() / ".git" / "hooks" / "pre-commit"
    if not src_hook.is_file():
        print(f"ERROR: hook template missing at {src_hook}", file=sys.stderr)
        return 1
    if not dst_hook.parent.is_dir():
        print(f"ERROR: Git hooks directory missing at {dst_hook.parent}", file=sys.stderr)
        return 1
    shutil.copy2(src_hook, dst_hook)
    mode = dst_hook.stat().st_mode
    dst_hook.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Installed pre-commit hook: {dst_hook} -> copied from {src_hook}")
    return 0
