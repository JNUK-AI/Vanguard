"""Managed incident escalation policy inspection, diff preview, and atomic installer."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import pathlib
import re
import sys
import tempfile
from typing import Any

from .config import VANGUARD_ROOT

MARKER_START: str = "<!-- vanguard:incident-response:start v1 -->"
MARKER_END: str = "<!-- vanguard:incident-response:end -->"
_START_PREFIX: str = "<!-- vanguard:incident-response:start"
_SKILL_REL: str = ".agents/skills/engineering-incident-response/SKILL.md"
_PLACEHOLDER_RE = re.compile(r"@[A-Z0-9_]+@")


def render_managed_incident_block(vanguard_rel: str = "") -> str:
    """Extract and resolve the canonical managed incident escalation block from templates/AGENTS.md.in.

    @satisfies REQ-VG-021-03
    """
    tmpl = (VANGUARD_ROOT / "templates" / "AGENTS.md.in").read_text(encoding="utf-8")
    start_idx = tmpl.find(MARKER_START)
    end_idx = tmpl.find(MARKER_END)
    if start_idx < 0 or end_idx <= start_idx:
        raise RuntimeError("Template AGENTS.md.in is missing valid incident-response markers")
    block = tmpl[start_idx : end_idx + len(MARKER_END)]
    cleaned = vanguard_rel.strip().replace("\\", "/").strip("/")
    skill_ref = _SKILL_REL if not cleaned or cleaned == "." else f"{cleaned}/{_SKILL_REL}"
    rendered = block.replace("@VANGUARD_REL@/" + _SKILL_REL, skill_ref)
    if _PLACEHOLDER_RE.search(rendered):
        raise ValueError("Unresolved placeholder remains in managed incident block")
    return rendered


def _resolve_contained_target(source_root: pathlib.Path, target_file: pathlib.Path | None) -> pathlib.Path:
    """Resolve target_file beneath source_root and reject path traversal or symlink escapes.

    @satisfies REQ-VG-021-03
    """
    root_resolved = source_root.resolve()
    raw_target = target_file if target_file is not None else pathlib.Path("AGENTS.md")
    candidate = raw_target if raw_target.is_absolute() else (root_resolved / raw_target)
    resolved = candidate.resolve()
    if resolved != root_resolved and root_resolved not in resolved.parents:
        raise ValueError(f"Target path escapes repository root: {raw_target}")
    if candidate.is_symlink():
        link_dest = candidate.resolve()
        if root_resolved not in link_dest.parents:
            raise ValueError(f"Symlink target escapes repository root: {raw_target}")
    return resolved


def _locate_managed_block(normalised_text: str) -> tuple[str, list[tuple[int, int, str]]]:
    """Scan normalised text for managed incident markers and detect duplicates or malformation.

    @satisfies REQ-VG-021-03
    """
    starts = [m.start() for m in re.finditer(re.escape(_START_PREFIX), normalised_text)]
    ends = [m.start() for m in re.finditer(re.escape(MARKER_END), normalised_text)]
    if not starts and not ends:
        return "none", []
    if len(starts) != len(ends):
        return "malformed", []
    if len(starts) > 1:
        return "duplicate", []
    s_pos, e_pos = starts[0], ends[0]
    if e_pos <= s_pos:
        return "malformed", []
    close_s = normalised_text.find("-->", s_pos)
    if close_s < 0 or close_s >= e_pos:
        return "malformed", []
    end_full = e_pos + len(MARKER_END)
    return "single", [(s_pos, end_full, normalised_text[s_pos:end_full])]


def _classify_block_state(scan_kind: str, blocks: list[tuple[int, int, str]], expected: str) -> str:
    """Classify the managed incident block state strictly from scan results and expected text.

    @satisfies REQ-VG-021-03
    """
    if scan_kind == "none":
        return "missing"
    if scan_kind in {"malformed", "duplicate"}:
        return scan_kind
    actual = blocks[0][2]
    if actual == expected:
        return "current"
    header = actual.splitlines()[0] if actual.splitlines() else ""
    if header != MARKER_START:
        return "stale"
    return "locally-modified"


def inspect_incident_policy(
    source_root: pathlib.Path,
    *,
    target_file: pathlib.Path | None = None,
    vanguard_rel: str | None = None,
) -> dict[str, Any]:
    """Inspect a repository guide for managed block drift and coordinator skill availability.

    @satisfies REQ-VG-021-03
    """
    root = source_root.resolve()
    target = _resolve_contained_target(root, target_file)
    effective_rel = "" if vanguard_rel is None else vanguard_rel.strip().replace("\\", "/").strip("/")
    skill_rel = _SKILL_REL if not effective_rel or effective_rel == "." else f"{effective_rel}/{_SKILL_REL}"
    skill_path = root / skill_rel
    skill_available = skill_path.is_file()
    expected = render_managed_incident_block(effective_rel)
    if not target.is_file():
        return {
            "status": "missing",
            "target": str(target.relative_to(root)),
            "skill_path": skill_rel,
            "skill_available": skill_available,
            "expected_block": expected,
            "original_sha256": "",
            "line_ending": "\n",
            "diagnostics": [f"Guide file missing: {target.relative_to(root)}"],
        }
    raw_bytes = target.read_bytes()
    raw_text = raw_bytes.decode("utf-8")
    eol = "\r\n" if "\r\n" in raw_text else "\n"
    norm = raw_text.replace("\r\n", "\n")
    scan_kind, blocks = _locate_managed_block(norm)
    status = _classify_block_state(scan_kind, blocks, expected)
    diagnostics: list[str] = []
    if status != "current":
        diagnostics.append(f"Managed incident block status: {status}")
    if not skill_available:
        diagnostics.append(f"Coordinator skill missing at pinned path: {skill_rel}")
    return {
        "status": status,
        "target": str(target.relative_to(root)),
        "skill_path": skill_rel,
        "skill_available": skill_available,
        "expected_block": expected,
        "original_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "line_ending": eol,
        "diagnostics": diagnostics,
    }


def _build_updated_text(original_text: str, status: str, expected_block: str, eol: str) -> str:
    """Insert or update the managed block while preserving surrounding text and line endings.

    @satisfies REQ-VG-021-04
    """
    norm = original_text.replace("\r\n", "\n")
    if status == "current":
        return original_text
    if status == "missing":
        insert_block = expected_block + "\n\n"
        anchor = "\n## "
        idx = norm.find(anchor)
        updated = (norm[: idx + 1] + insert_block + norm[idx + 1 :]) if idx >= 0 else (norm.rstrip("\n") + "\n\n" + expected_block + "\n" if norm else expected_block + "\n")
    elif status == "stale":
        _, blocks = _locate_managed_block(norm)
        s_pos, e_pos, _ = blocks[0]
        updated = norm[:s_pos] + expected_block + norm[e_pos:]
    else:
        raise ValueError(f"Refusing automatic update on '{status}' managed block")
    return updated.replace("\n", eol) if eol == "\r\n" else updated


def plan_incident_policy_update(
    source_root: pathlib.Path,
    *,
    target_file: pathlib.Path | None = None,
    vanguard_rel: str | None = None,
) -> dict[str, Any]:
    """Compute updated guide content and a unified diff preview without mutating disk state.

    @satisfies REQ-VG-021-04
    """
    report = inspect_incident_policy(source_root, target_file=target_file, vanguard_rel=vanguard_rel)
    status = report["status"]
    target = _resolve_contained_target(source_root.resolve(), target_file)
    original = target.read_text(encoding="utf-8", newline="") if target.is_file() else ""
    if status in {"duplicate", "malformed", "locally-modified"}:
        raise ValueError(f"Refusing update due to {status} managed block in {report['target']}")
    updated = _build_updated_text(original, status, report["expected_block"], report["line_ending"])
    diff_lines = list(difflib.unified_diff(
        original.splitlines(keepends=True),
        updated.splitlines(keepends=True),
        fromfile=f"a/{report['target']}",
        tofile=f"b/{report['target']}",
    ))
    return {
        **report,
        "updated_content": updated,
        "diff": "".join(diff_lines),
        "changed": original != updated,
    }


def apply_incident_policy(
    source_root: pathlib.Path,
    *,
    target_file: pathlib.Path | None = None,
    vanguard_rel: str | None = None,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Atomically install or update the managed incident block after digest verification.

    @satisfies REQ-VG-021-04
    """
    plan = plan_incident_policy_update(source_root, target_file=target_file, vanguard_rel=vanguard_rel)
    if expected_sha256 is not None and plan["original_sha256"] != expected_sha256:
        raise RuntimeError("Target file changed since preview; aborting apply")
    if not plan["changed"]:
        return {**plan, "applied": False}
    target = _resolve_contained_target(source_root.resolve(), target_file)
    mode = target.stat().st_mode if target.is_file() else 0o644
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".vg_policy_", dir=str(target.parent))
    tmp_path = pathlib.Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(plan["updated_content"])
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except OSError:
        tmp_path.unlink(missing_ok=True)
        raise
    after = inspect_incident_policy(source_root, target_file=target_file, vanguard_rel=vanguard_rel)
    return {
        **plan,
        "status": after["status"],
        "diagnostics": after["diagnostics"],
        "applied": True,
        "new_sha256": after["original_sha256"],
    }


def register_incident_policy_parser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the opt-in incident-policy CLI subcommand parser.

    @satisfies REQ-VG-021-04
    """
    p_inc = sub.add_parser("incident-policy", help="Inspect, diff, or install the managed incident escalation block")
    p_inc.add_argument("source_root", type=pathlib.Path)
    mode = p_inc.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Read-only drift and skill availability check (default)")
    mode.add_argument("--diff", action="store_true", help="Preview unified diff without changing files")
    mode.add_argument("--apply", action="store_true", help="Atomically apply the managed block to the target guide")
    p_inc.add_argument("--vanguard-rel", default=None, help="Relative path from consumer root to Vanguard")
    p_inc.add_argument("--target", type=pathlib.Path, default=None, help="Guide file path (default: AGENTS.md)")
    p_inc.add_argument("--config", type=pathlib.Path, default=None)
    p_inc.add_argument("--json-out", type=pathlib.Path, default=None)


def run_incident_policy_cli(args: argparse.Namespace) -> int:
    """Execute incident-policy in --check, --diff, or --apply mode fail closed.

    @satisfies REQ-VG-021-04
    """
    try:
        if args.apply:
            result = apply_incident_policy(args.source_root, target_file=args.target, vanguard_rel=args.vanguard_rel)
            exit_code = 0
        elif args.diff:
            result = plan_incident_policy_update(args.source_root, target_file=args.target, vanguard_rel=args.vanguard_rel)
            if result["diff"]:
                print(result["diff"], end="")
            exit_code = 0
        else:
            result = inspect_incident_policy(args.source_root, target_file=args.target, vanguard_rel=args.vanguard_rel)
            exit_code = 0 if (result["status"] == "current" and result["skill_available"]) else 1
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"[FAIL] incident-policy: {exc}", file=sys.stderr)
        return 1
    if args.json_out is not None:
        args.json_out.resolve().parent.mkdir(parents=True, exist_ok=True)
        payload = {k: v for k, v in result.items() if k not in {"updated_content", "expected_block"}}
        args.json_out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not args.diff:
        label = "PASS" if exit_code == 0 else "FAIL"
        print(f"[{label}] incident-policy status={result['status']} skill_available={result['skill_available']} target={result['target']}")
        for diag in result.get("diagnostics", []):
            print(f"  - {diag}")
    return exit_code
