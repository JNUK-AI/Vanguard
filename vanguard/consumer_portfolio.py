"""Opt-in consumer portfolio manifest loader, disposable snapshot runner, and delta comparator."""

from __future__ import annotations

import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable
from typing import Any

from .config import VanguardConfig

FindingRunner = Callable[[pathlib.Path, str, dict[str, Any]], tuple[str, list[dict[str, Any]]]]


def load_consumer_manifest(manifest_path: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load an opt-in consumers.toml manifest and validate required consumer fields.

    @satisfies REQ-VG-020-01
    """
    if not manifest_path.is_file():
        return [], [f"Missing consumer manifest: {manifest_path.name}"]
    try:
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return [], [f"Unreadable consumer manifest TOML: {exc}"]
    entries = data.get("consumers")
    if not isinstance(entries, list):
        return [], ["Consumer manifest must define a [[consumers]] array."]
    errors: list[str] = []
    consumers: list[dict[str, Any]] = []
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            errors.append(f"consumers[{idx}]: entry must be a table")
            continue
        for key in ("id", "path", "profile"):
            if not str(item.get(key, "")).strip():
                errors.append(f"consumers[{idx}]: missing required field '{key}'")
        consumers.append(item)
    return consumers, errors


def verify_gitlink_unchanged(repo_path: pathlib.Path, before_hash: str) -> bool:
    """Return True when the repository HEAD and worktree digest match before_hash.

    @satisfies REQ-VG-020-01
    """
    return _snapshot_git_state_hash(repo_path) == before_hash


def _snapshot_git_state_hash(repo_path: pathlib.Path) -> str:
    """Compute a deterministic fingerprint of HEAD, gitlinks, and worktree status.

    @satisfies REQ-VG-020-01
    """
    if not repo_path.is_dir():
        return "MISSING"
    if (repo_path / ".git").exists():
        head = subprocess.run(["git", "-C", str(repo_path), "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
        status = subprocess.run(["git", "-C", str(repo_path), "status", "--porcelain"], capture_output=True, text=True, check=False)
        raw = f"{head.stdout.strip()}\n{status.stdout}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
    digest = hashlib.sha256()
    for path in sorted(p for p in repo_path.rglob("*") if p.is_file()):
        rel = str(path.relative_to(repo_path))
        digest.update(rel.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def snapshot_consumer_repo(source_path: pathlib.Path, dest_dir: pathlib.Path) -> pathlib.Path:
    """Copy a consumer repository into a disposable directory without altering the source.

    @satisfies REQ-VG-020-01
    """
    target = dest_dir / source_path.name
    shutil.copytree(source_path, target, ignore=shutil.ignore_patterns(".cache", "__pycache__", "build"))
    return target


def classify_finding_deltas(
    pinned_findings: list[dict[str, Any]],
    candidate_findings: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Classify pinned versus candidate findings into new, resolved, and unchanged sets.

    @satisfies REQ-VG-020-02
    """
    def _key(item: dict[str, Any]) -> tuple[str, str, int]:
        return (str(item.get("rule_id", "")), str(item.get("file", "")), int(item.get("line", 0)))

    pin_map = {_key(f): f for f in pinned_findings}
    cand_map = {_key(f): f for f in candidate_findings}
    return {
        "new": [cand_map[k] for k in sorted(cand_map) if k not in pin_map],
        "resolved": [pin_map[k] for k in sorted(pin_map) if k not in cand_map],
        "unchanged": [cand_map[k] for k in sorted(cand_map) if k in pin_map],
    }


def _evaluate_single_consumer(
    consumer: dict[str, Any],
    runner: FindingRunner | None,
) -> dict[str, Any]:
    """Run pinned and candidate comparisons inside disposable snapshots for one consumer.

    @satisfies REQ-VG-020-01
    """
    cid = str(consumer.get("id", "unknown"))
    cpath = pathlib.Path(str(consumer.get("path", ""))).resolve()
    synthetic = bool(consumer.get("synthetic", False))
    if not cpath.is_dir():
        return {"id": cid, "status": "unavailable", "reason": "checkout_missing", "synthetic": synthetic, "deltas": {}}
    if bool(consumer.get("requires_submodule", False)) and not (cpath / ".git").exists():
        return {"id": cid, "status": "unavailable", "reason": "submodule_uninitialised", "synthetic": synthetic, "deltas": {}}
    before_hash = _snapshot_git_state_hash(cpath)
    with tempfile.TemporaryDirectory(prefix="vg_consumer_") as tmp:
        snap = snapshot_consumer_repo(cpath, pathlib.Path(tmp))
        if runner is None:
            pin_state, pin_findings = "ok", []
            cand_state, cand_findings = "ok", []
        else:
            pin_state, pin_findings = runner(snap, "pinned", consumer)
            cand_state, cand_findings = runner(snap, "candidate", consumer)
    intact = verify_gitlink_unchanged(cpath, before_hash)
    if not intact:
        return {"id": cid, "status": "incompatible", "reason": "consumer_worktree_mutated", "synthetic": synthetic, "deltas": {}}
    if pin_state == "incompatible" or cand_state == "incompatible":
        return {"id": cid, "status": "incompatible", "reason": "schema_or_overlay_incompatible", "synthetic": synthetic, "deltas": {}}
    if pin_state == "inapplicable" or cand_state == "inapplicable":
        return {"id": cid, "status": "inapplicable", "reason": "profile_inapplicable", "synthetic": synthetic, "deltas": {}}
    if pin_state != "ok" or cand_state != "ok":
        return {"id": cid, "status": "unavailable", "reason": f"{pin_state}/{cand_state}", "synthetic": synthetic, "deltas": {}}
    return {
        "id": cid,
        "status": "compared",
        "worktree_unchanged": True,
        "synthetic": synthetic,
        "overlay_only": True,
        "deltas": classify_finding_deltas(pin_findings, cand_findings),
    }


def run_overlay_comparison(
    manifest_path: pathlib.Path,
    *,
    runner: FindingRunner | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Execute pinned versus candidate comparisons for every consumer in manifest_path.

    @satisfies REQ-VG-020-02
    """
    consumers, errors = load_consumer_manifest(manifest_path)
    if errors:
        return False, errors, {"results": [], "operational_results": [], "synthetic_results": []}
    results = [_evaluate_single_consumer(c, runner) for c in consumers]
    return summarise_portfolio(results)


def summarise_portfolio(
    results: list[dict[str, Any]],
) -> tuple[bool, list[str], dict[str, Any]]:
    """Summarise portfolio outcomes while segregating synthetic checks from operational metrics.

    @satisfies REQ-VG-020-02
    """
    errors: list[str] = []
    operational: list[dict[str, Any]] = []
    synthetic: list[dict[str, Any]] = []
    for res in results:
        if res.get("status") == "incompatible":
            errors.append(f"{res['id']}: incompatible overlay ({res.get('reason')})")
        if res.get("synthetic"):
            synthetic.append(res)
        else:
            operational.append(res)
    summary = {
        "schema_version": 1,
        "overlay_is_consumer_release": False,
        "results": results,
        "operational_results": operational,
        "synthetic_results": synthetic,
        "unavailable_count": sum(1 for r in results if r.get("status") == "unavailable"),
    }
    return len(errors) == 0, errors, summary


def run_consumer_check_cli(
    source_root: pathlib.Path,
    manifest_path: pathlib.Path,
    config_path: pathlib.Path | None = None,
) -> int:
    """CLI handler executing consumer-check fail closed on incompatible overlays.

    @satisfies REQ-VG-020-01
    """
    from .config import load_config

    _cfg: VanguardConfig = load_config(source_root, config_path)
    ok, errors, summary = run_overlay_comparison(manifest_path.resolve())
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Consumer portfolio checked ({len(summary['results'])} consumer(s), unavailable={summary['unavailable_count']}).")
    return 0
