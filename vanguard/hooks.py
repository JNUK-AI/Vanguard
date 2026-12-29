"""Project-local Python hook loader, Git hook policy resolver, and hook installer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import importlib.util
import pathlib
import shutil
import stat
import sys
from types import ModuleType

from .config import VANGUARD_ROOT, VanguardConfig

SUPPORTED_GIT_HOOKS: tuple[str, ...] = ("pre-commit", "commit-msg", "pre-push")

DEFAULT_HOOK_GATES: dict[str, tuple[str, ...]] = {
    "pre-commit": ("format", "ste100", "code-standards"),
    "commit-msg": ("commit-report",),
    "pre-push": ("sysml-verify",),
}

ALLOWED_HOOK_GATES: frozenset[str] = frozenset({
    "format",
    "doxygen",
    "ste100",
    "coverage",
    "sanitisers",
    "sanitizers",  # uk-compat
    "dag",
    "escape-check",
    "rule-audit",
    "rule-test",
    "test-matrix",
    "commit-report",
    "code-standards",
    "sysml-verify",
})


@dataclass(frozen=True)
class HookRunContext:
    """Runtime inputs passed to Git hook gate dispatchers.

    @satisfies REQ-VG-010-03
    """

    hook_name: str
    build_dir: pathlib.Path | None = None
    commit_msg_file: pathlib.Path | None = None


def normalise_hook_name(hook_name: str) -> str:
    """Normalise a Git hook name to canonical hyphenated form and validate support.

    @satisfies REQ-VG-010-03
    """
    canonical = hook_name.strip().replace("_", "-")
    if canonical not in SUPPORTED_GIT_HOOKS:
        allowed = ", ".join(SUPPORTED_GIT_HOOKS)
        raise ValueError(f"Unsupported Git hook '{hook_name}' (expected one of: {allowed})")
    return canonical


def _validate_hook_gates(raw_gates: object, table_label: str) -> list[str]:
    """Validate that a configured hook gate list contains only supported gate names.

    @satisfies REQ-VG-010-03
    """
    if not isinstance(raw_gates, list):
        raise ValueError(f"{table_label}.gates must be a list of gate name strings")
    gates: list[str] = []
    for entry in raw_gates:
        if not isinstance(entry, str) or not entry.strip():
            raise ValueError(f"{table_label}.gates entries must be non-empty strings")
        gate = entry.strip()
        if gate not in ALLOWED_HOOK_GATES:
            raise ValueError(f"Unknown gate '{gate}' in {table_label}.gates")
        gates.append(gate)
    return gates


def resolve_hook_policy(config: VanguardConfig, hook_name: str) -> tuple[list[str], pathlib.Path | None]:
    """Resolve declared gates and optional build directory for a Git hook from vanguard.toml.

    @satisfies REQ-VG-010-03
    """
    canonical = normalise_hook_name(hook_name)
    underscore_key = canonical.replace("-", "_")
    hyphen_key = canonical
    has_underscore = underscore_key in config.hooks
    has_hyphen = hyphen_key != underscore_key and hyphen_key in config.hooks
    if has_underscore and has_hyphen:
        raise ValueError(
            f"Conflicting hook tables '[hooks.{underscore_key}]' and '[hooks.{hyphen_key}]' in vanguard.toml"
        )
    section = config.hooks.get(underscore_key, config.hooks.get(hyphen_key))
    if section is None:
        gates = list(DEFAULT_HOOK_GATES[canonical])
        raw_build = config.hooks.get("build_dir")
    else:
        if not isinstance(section, dict):
            raise ValueError(f"[hooks.{underscore_key}] must be a TOML table")
        if "gates" in section:
            gates = _validate_hook_gates(section["gates"], f"[hooks.{underscore_key}]")
        else:
            gates = list(DEFAULT_HOOK_GATES[canonical])
        raw_build = section.get("build_dir", config.hooks.get("build_dir"))
    resolved_build = (
        (config.source_root / str(raw_build)).resolve()
        if isinstance(raw_build, str) and raw_build.strip()
        else None
    )
    return gates, resolved_build


def run_hook_gates(
    config: VanguardConfig,
    context: HookRunContext,
    gate_runner: Callable[[str, VanguardConfig, HookRunContext], int],
) -> int:
    """Execute a Git hook's configured gates in sequence with fail-closed semantics.

    @satisfies REQ-VG-010-03
    """
    canonical = normalise_hook_name(context.hook_name)
    gates, configured_build = resolve_hook_policy(config, canonical)
    effective_build = context.build_dir.resolve() if context.build_dir is not None else configured_build
    effective_ctx = HookRunContext(
        hook_name=canonical,
        build_dir=effective_build,
        commit_msg_file=context.commit_msg_file,
    )
    if not gates:
        print(f"[SKIP] Hook '{canonical}' configured with no gates.")
        return 0
    for gate in gates:
        print(f"[HOOK {canonical}] Running gate: {gate}")
        rc = gate_runner(gate, config, effective_ctx)
        if rc != 0:
            print(f"[FAIL] Hook '{canonical}' aborted: gate '{gate}' exited with code {rc}.", file=sys.stderr)
            return rc
    print(f"[PASS] Hook '{canonical}' passed ({len(gates)} gate(s): {', '.join(gates)}).")
    return 0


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


def _resolve_git_hooks_dir(source_root: pathlib.Path) -> pathlib.Path:
    """Resolve the Git hooks directory for regular repos, submodules, and worktrees.

    @satisfies REQ-VG-010-01
    """
    root = source_root.resolve()
    dot_git = root / ".git"
    if not dot_git.is_file():
        return dot_git / "hooks"
    text = dot_git.read_text(encoding="utf-8", errors="replace").strip()
    if not text.startswith("gitdir:"):
        return dot_git / "hooks"
    raw_target = text.partition(":")[2].strip()
    if not raw_target:
        return dot_git / "hooks"
    target = pathlib.Path(raw_target)
    git_dir = target.resolve() if target.is_absolute() else (root / target).resolve()
    if not git_dir.is_dir():
        return dot_git / "hooks"
    commondir_file = git_dir / "commondir"
    if commondir_file.is_file():
        common_raw = commondir_file.read_text(encoding="utf-8", errors="replace").strip()
        if common_raw:
            common_path = pathlib.Path(common_raw)
            common_dir = common_path.resolve() if common_path.is_absolute() else (git_dir / common_path).resolve()
            if (common_dir / "hooks").is_dir():
                return common_dir / "hooks"
    return git_dir / "hooks"


def _install_hook_template(source_root: pathlib.Path, template_name: str, vanguard_rel: str) -> int:
    """Render and copy one Vanguard Git hook template into the resolved Git hooks directory.

    @satisfies REQ-VG-010-01
    """
    src_hook = VANGUARD_ROOT / "templates" / template_name
    dst_hook = _resolve_git_hooks_dir(source_root) / template_name
    if not src_hook.is_file():
        print(f"ERROR: hook template missing at {src_hook}", file=sys.stderr)
        return 1
    if not dst_hook.parent.is_dir():
        print(f"ERROR: Git hooks directory missing at {dst_hook.parent}", file=sys.stderr)
        return 1
    rendered = src_hook.read_text(encoding="utf-8").replace("@VANGUARD_REL@", vanguard_rel.strip("/"))
    dst_hook.write_text(rendered, encoding="utf-8")
    mode = dst_hook.stat().st_mode
    dst_hook.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Installed {template_name} hook: {dst_hook} -> rendered from {src_hook}")
    return 0


def install_pre_commit_hook(source_root: pathlib.Path, vanguard_rel: str | None = None) -> int:
    """Install Vanguard's pre-commit, commit-msg, and pre-push hook templates into .git/hooks/.

    @satisfies REQ-VG-010-01
    """
    root = source_root.resolve()
    vg_root = VANGUARD_ROOT.resolve()
    if vanguard_rel is not None:
        effective_rel = vanguard_rel
    elif vg_root != root and vg_root.is_relative_to(root):
        effective_rel = vg_root.relative_to(root).as_posix()
    else:
        effective_rel = "tools/vanguard"
    for template_name in SUPPORTED_GIT_HOOKS:
        rc = _install_hook_template(root, template_name, effective_rel)
        if rc != 0:
            return rc
    return 0
