"""Project bootstrapper scaffolding uniform Vanguard standards for C++23 and Python repositories."""

from __future__ import annotations

from dataclasses import dataclass
import pathlib
import re
import tomllib

from .config_schema import validate_manifest_schema
from .hooks import install_pre_commit_hook
from .project_init_templates import (
    render_agents_md,
    render_cpp23_manifest_and_cmake,
    render_cpp23_sources,
    render_python_files,
    render_sysml_models,
    render_tcb_md,
)
from .project_init_vhdl import render_vhdl_files


@dataclass(frozen=True)
class InitOptions:
    """Configuration options controlling new-project scaffolding.

    @satisfies REQ-VG-014-02
    """

    name: str | None = None
    profile: str = "cpp23"
    vanguard_rel: str = "tools/vanguard"
    install_hooks: bool = False
    force: bool = False


def _normalise_project_slug(name: str) -> str:
    """Convert a project display name into a valid lowercase identifier slug.

    @satisfies REQ-VG-014-01
    """
    cleaned = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    if not cleaned:
        return "vanguard_project"
    return f"p_{cleaned}" if cleaned[0].isdigit() else cleaned


def build_project_files(
    project_name: str,
    profile: str,
    vanguard_rel: str = "tools/vanguard",
) -> dict[str, str]:
    """Assemble and schema-check the starter file map for a C++23 or Python project.

    @satisfies REQ-VG-014-01
    """
    if profile not in ("cpp23", "python", "vhdl"):
        raise ValueError(f"Unsupported project profile '{profile}' (expected 'cpp23', 'python', or 'vhdl').")
    slug = _normalise_project_slug(project_name)
    if profile == "cpp23":
        files = {
            **render_cpp23_manifest_and_cmake(project_name, slug, vanguard_rel),
            **render_cpp23_sources(project_name, slug),
        }
    elif profile == "vhdl":
        files = render_vhdl_files(project_name, slug, vanguard_rel)
    else:
        files = render_python_files(project_name, slug, vanguard_rel)
    validate_manifest_schema(tomllib.loads(files["vanguard.toml"]))
    files["AGENTS.md"] = render_agents_md(project_name, slug, profile, vanguard_rel)
    standards_map = {
        "cpp23": "`MISRA` C++:2023 compliance, and formal verification",
        "python": "strict traceability, and formal verification",
        "vhdl": "synthesisable `VHDL` discipline, `FPGA` timing benchmarks, and formal verification",
    }
    standards_desc = standards_map[profile]
    files["README.md"] = (
        f"# {project_name}\n\n"
        f"{project_name} uses Vanguard (`{profile}` profile) for Clean Code, "
        f"{standards_desc}.\n\n"
        "Read `AGENTS.md` before contributing code.\n"
    )
    files["verification/TCB.md"] = render_tcb_md(project_name, slug, profile)
    files.update(render_sysml_models(project_name, slug, profile))
    files["docs/reports/commits/.gitkeep"] = ""
    return files


def _write_scaffold_files(
    target_dir: pathlib.Path,
    files: dict[str, str],
    *,
    force: bool = False,
) -> list[pathlib.Path]:
    """Write scaffold files to target_dir while rejecting overwrites unless force is True.

    @satisfies REQ-VG-014-02
    """
    collisions = [rel for rel in sorted(files) if (target_dir / rel).exists() and not force]
    if collisions:
        raise RuntimeError(f"Refusing to overwrite existing files without --force: {', '.join(collisions[:5])}")
    created: list[pathlib.Path] = []
    for rel, content in sorted(files.items()):
        dest = target_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        created.append(dest)
    return created


def init_project(
    target_dir: pathlib.Path,
    options: InitOptions | None = None,
) -> list[pathlib.Path]:
    """Bootstrap a target directory with uniform Vanguard standards, models, and starter code.

    @satisfies REQ-VG-014-02
    """
    opts = options or InitOptions()
    resolved = target_dir.resolve()
    files = build_project_files(opts.name or resolved.name, opts.profile, opts.vanguard_rel)
    resolved.mkdir(parents=True, exist_ok=True)
    created = _write_scaffold_files(resolved, files, force=opts.force)
    if opts.install_hooks and install_pre_commit_hook(resolved, opts.vanguard_rel) != 0:
        raise RuntimeError("Failed to install Git hooks into target repository.")
    return created


def format_init_summary(
    target_dir: pathlib.Path,
    profile: str,
    created_files: list[pathlib.Path],
) -> str:
    """Format a concise summary of scaffolded project files.

    @satisfies REQ-VG-014-02
    """
    return f"[PASS] Bootstrapped '{target_dir.resolve()}' (profile={profile}, files={len(created_files)})"
