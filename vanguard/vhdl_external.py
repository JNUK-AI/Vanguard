"""External `GHDL` warning analysis and `VSG` style linter runners for `VHDL` files."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Any

from .code_standards_const import StandardsFinding

_ENTITY_DEF_RE = re.compile(r"^\s*entity\s+([A-Za-z_]\w*)\s+is\b", re.IGNORECASE | re.MULTILINE)
_WORK_INST_RE = re.compile(r"\bentity\s+work\.([A-Za-z_]\w*)\b", re.IGNORECASE)
_GHDL_DIAG_RE = re.compile(r"^([^:\s]+):(\d+):(?:\d+:)?\s*(warning|error):\s*(.+)$", re.IGNORECASE)
_VSG_DIAG_RE = re.compile(r"^(?:ERROR|WARNING):\s*([^\s(]+)\((\d+)\)(\S+)\s*--\s*(.+)$")


def _resolve_tool_bin(source_root: pathlib.Path, configured: str) -> str | None:
    """Resolve an external tool path relative to `source_root` or via system `PATH`.

    @satisfies REQ-VG-040-05
    """
    cand = source_root / configured
    if cand.is_file():
        return str(cand.resolve())
    return shutil.which(configured)


def _order_vhdl_files(vhdl_files: list[pathlib.Path]) -> list[pathlib.Path]:
    """Topologically order `VHDL` files so instantiated entities compile before callers.

    @satisfies REQ-VG-040-05
    """
    by_entity: dict[str, pathlib.Path] = {}
    deps: dict[pathlib.Path, set[str]] = {}
    for path in vhdl_files:
        text = path.read_text(encoding="utf-8")
        for match in _ENTITY_DEF_RE.finditer(text):
            by_entity[match.group(1).lower()] = path
        deps[path] = {m.group(1).lower() for m in _WORK_INST_RE.finditer(text)}
    ordered: list[pathlib.Path] = []
    visited: set[pathlib.Path] = set()

    def visit(item: pathlib.Path, stack: set[pathlib.Path]) -> None:
        if item in visited or item in stack:
            return
        stack.add(item)
        for ent in sorted(deps.get(item, set())):
            dep_path = by_entity.get(ent)
            if dep_path is not None and dep_path != item:
                visit(dep_path, stack)
        stack.discard(item)
        visited.add(item)
        ordered.append(item)

    for path in sorted(vhdl_files):
        visit(path, set())
    return ordered


def _parse_ghdl_diagnostics(output: str, source_root: pathlib.Path) -> list[StandardsFinding]:
    """Parse `GHDL` `-Wall` diagnostic lines into `StandardsFinding` entries.

    @satisfies REQ-VG-040-05
    """
    findings: list[StandardsFinding] = []
    for line in output.splitlines():
        match = _GHDL_DIAG_RE.match(line.strip())
        if match is None:
            continue
        raw_path, lineno, level, msg = match.groups()
        cand = pathlib.Path(raw_path)
        rel = raw_path
        if cand.is_absolute() and source_root.resolve() in cand.resolve().parents:
            rel = cand.resolve().relative_to(source_root.resolve()).as_posix()
        findings.append(StandardsFinding(rel, int(lineno), "VHDL-GHDL-LINT", "vhdl_lint", f"{level}: {msg}"))
    return findings


def _run_ghdl_lint(
    vhdl_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Analyse ordered `VHDL` files with `GHDL` `-Wall -Werror` inside an isolated workdir.

    @satisfies REQ-VG-040-05
    """
    if not cfg.get("vhdl_run_ghdl_lint", False):
        return []
    ghdl_bin = _resolve_tool_bin(source_root, str(cfg.get("vhdl_ghdl_bin", "ghdl")))
    if ghdl_bin is None:
        if cfg.get("vhdl_require_external_tools", False):
            return [StandardsFinding(".", 1, "VHDL-TOOL-MISSING", "vhdl_lint", "Configured GHDL linter binary not found.")]
        return []
    ordered = [str(p.relative_to(source_root)) for p in _order_vhdl_files(vhdl_files)]
    std_flag = f"--std={cfg.get('vhdl_std', '08')}"
    timeout_s = float(cfg.get("external_timeout_s", 60.0))
    with tempfile.TemporaryDirectory(prefix="vg-ghdl-lint-") as tmp:
        cmd = [ghdl_bin, "-a", std_flag, "-Wall", "-Werror", f"--workdir={tmp}", *ordered]
        proc = subprocess.run(cmd, cwd=source_root, capture_output=True, text=True, timeout=timeout_s)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    findings = _parse_ghdl_diagnostics(combined, source_root)
    if proc.returncode != 0 and not findings:
        findings.append(StandardsFinding(".", 1, "VHDL-GHDL-LINT", "vhdl_lint", combined[:300] or "GHDL lint failed."))
    return findings


def _parse_vsg_diagnostics(output: str, source_root: pathlib.Path) -> list[StandardsFinding]:
    """Parse `VSG` syntastic output lines into `StandardsFinding` entries.

    @satisfies REQ-VG-040-05
    """
    findings: list[StandardsFinding] = []
    root_resolved = source_root.resolve()
    for line in output.splitlines():
        match = _VSG_DIAG_RE.match(line.strip())
        if match is None:
            continue
        raw_path, lineno, rule_id, msg = match.groups()
        cand = pathlib.Path(raw_path)
        rel = raw_path
        if cand.is_absolute() and root_resolved in cand.resolve().parents:
            rel = cand.resolve().relative_to(root_resolved).as_posix()
        findings.append(StandardsFinding(rel, int(lineno), "VHDL-VSG", "vhdl_style", f"{rule_id}: {msg}"))
    return findings


def _run_vsg_lint(
    vhdl_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Run external `VHDL` Style Guide (`VSG`) checks in syntastic output mode.

    @satisfies REQ-VG-040-05
    """
    if not cfg.get("vhdl_run_vsg", False):
        return []
    vsg_bin = _resolve_tool_bin(source_root, str(cfg.get("vhdl_vsg_bin", "vsg")))
    if vsg_bin is None:
        if cfg.get("vhdl_require_external_tools", False):
            return [StandardsFinding(".", 1, "VHDL-TOOL-MISSING", "vhdl_style", "Configured VSG binary not found.")]
        return []
    cmd = [vsg_bin, "--output_format", "syntastic"]
    vsg_cfg = str(cfg.get("vhdl_vsg_config", "")).strip()
    if vsg_cfg:
        cmd.extend(["-c", str((source_root / vsg_cfg).resolve())])
    cmd.extend(["-f", *[str(p.relative_to(source_root)) for p in sorted(vhdl_files)]])
    timeout_s = float(cfg.get("external_timeout_s", 60.0))
    proc = subprocess.run(cmd, cwd=source_root, capture_output=True, text=True, timeout=timeout_s)
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    findings = _parse_vsg_diagnostics(combined, source_root)
    if proc.returncode != 0 and not findings:
        findings.append(StandardsFinding(".", 1, "VHDL-VSG", "vhdl_style", combined[:300] or "VSG check failed."))
    return findings


def run_external_vhdl_analysers(
    vhdl_files: list[pathlib.Path],
    source_root: pathlib.Path,
    cfg: dict[str, Any],
) -> list[StandardsFinding]:
    """Execute configured external `GHDL` and `VSG` analysers across the `VHDL` file inventory.

    @satisfies REQ-VG-040-05
    """
    if not vhdl_files:
        return []
    findings = _run_ghdl_lint(vhdl_files, source_root, cfg)
    findings.extend(_run_vsg_lint(vhdl_files, source_root, cfg))
    return findings
