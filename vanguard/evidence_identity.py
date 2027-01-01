"""Run manifest binding, provenance verification, and independent Vanguard revision identity."""

from __future__ import annotations

import json
import pathlib
import subprocess
import uuid
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .ctest_evidence import current
from .test_matrix_runtime import (
    _collect_excluded_paths,
    compute_config_digest,
    compute_file_sha256,
    compute_source_digest,
    compute_toolchain_identity,
)

RUN_MANIFEST_FILENAME = "run_manifest.json"
_MANIFEST_SCHEMA_VERSION = 1


def resolve_vanguard_revision(vanguard_root: pathlib.Path | None = None) -> dict[str, Any]:
    """Return Vanguard's own Git HEAD commit and dirty state independently from consumers.

    @satisfies REQ-VG-016-04
    """
    root = (vanguard_root or VANGUARD_ROOT).resolve()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    if head.returncode != 0:
        return {"head": "unknown", "dirty": True, "root_name": root.name}
    status = subprocess.run(["git", "status", "--porcelain=v1"], cwd=root, capture_output=True, text=True)
    dirty = status.returncode != 0 or bool(status.stdout.strip())
    return {"head": head.stdout.strip(), "dirty": dirty, "root_name": root.name}


def _build_dir_exclusions(source_root: pathlib.Path, build_dir: pathlib.Path | None) -> set[pathlib.Path]:
    """Return resolved files inside a build_dir nested under source_root so artefacts do not drift source digests.

    @satisfies REQ-VG-016-04
    """
    if build_dir is None:
        return set()
    root_res = source_root.resolve()
    bdir_res = build_dir.resolve()
    if bdir_res == root_res or root_res not in bdir_res.parents or not bdir_res.exists():
        return set()
    return {p.resolve() for p in bdir_res.rglob("*") if p.is_file()}


def compute_expected_context(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
) -> dict[str, str]:
    """Compute fresh source, configuration, and toolchain digests for the workspace.

    @satisfies REQ-VG-016-04
    """
    excluded = _collect_excluded_paths(config, _build_dir_exclusions(config.source_root, build_dir))
    return {
        "source_digest": compute_source_digest(config.source_root, None, excluded),
        "config_digest": compute_config_digest(config),
        "toolchain_identity": compute_toolchain_identity(config),
    }


def verify_build_context(
    config: VanguardConfig,
    matrix_report: dict[str, Any] | None,
    build_dir: pathlib.Path | None = None,
) -> list[tuple[str, str, str]]:
    """Compare test_matrix build_context against fresh workspace digests.

    Returns a list of (code, path, message) tuples.

    @satisfies REQ-VG-016-04
    """
    if not isinstance(matrix_report, dict):
        return [("STALE_PROVENANCE", "test_matrix.build_context", "Missing matrix report for provenance check.")]
    ctx = matrix_report.get("build_context")
    if not isinstance(ctx, dict):
        return [("LEGACY_EVIDENCE_INCOMPLETE", "test_matrix.build_context", "Legacy report lacks build_context; re-run test-matrix.")]
    expected = compute_expected_context(config, build_dir)
    issues: list[tuple[str, str, str]] = []
    for key, exp_val in expected.items():
        act_val = ctx.get(key)
        if not isinstance(act_val, str) or not act_val.strip():
            issues.append(("STALE_PROVENANCE", f"test_matrix.build_context.{key}", f"Missing provenance digest '{key}'."))
        elif act_val != exp_val:
            issues.append((
                "STALE_PROVENANCE",
                f"test_matrix.build_context.{key}",
                f"Digest mismatch for '{key}': actual={act_val[:12]}, expected={exp_val[:12]}.",
            ))
    return issues


def create_run_manifest(
    build_dir: pathlib.Path,
    config: VanguardConfig,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Write an IN_PROGRESS run manifest binding a fresh run identifier and pre-run digest.

    @satisfies REQ-VG-016-05
    """
    ver_dir = build_dir.resolve() / "verification"
    ver_dir.mkdir(parents=True, exist_ok=True)
    ctx = compute_expected_context(config, build_dir)
    manifest: dict[str, Any] = {
        "schema_version": _MANIFEST_SCHEMA_VERSION,
        "run_id": run_id or uuid.uuid4().hex,
        "status": "IN_PROGRESS",
        "pre_source_digest": ctx["source_digest"],
        "post_source_digest": "",
        "config_digest": ctx["config_digest"],
        "toolchain_identity": ctx["toolchain_identity"],
        "vanguard_revision": resolve_vanguard_revision(),
        "vanguard_source_digest": compute_source_digest(VANGUARD_ROOT),
        "artefacts": {},
    }
    target = ver_dir / RUN_MANIFEST_FILENAME
    target.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def finalise_run_manifest(
    build_dir: pathlib.Path,
    manifest: dict[str, Any],
    artefact_paths: dict[str, pathlib.Path],
    *,
    status: str = "COMPLETE",
    post_source_digest: str = "",
) -> pathlib.Path:
    """Update and persist the run manifest with final status, digest, and artefact hashes.

    @satisfies REQ-VG-016-05
    """
    ver_dir = build_dir.resolve() / "verification"
    ver_dir.mkdir(parents=True, exist_ok=True)
    hashed: dict[str, str] = {}
    for label, path in sorted(artefact_paths.items()):
        resolved = path.resolve()
        if resolved.is_file():
            hashed[label] = compute_file_sha256(resolved)
    updated = dict(manifest)
    updated["status"] = status
    updated["post_source_digest"] = post_source_digest
    updated["artefacts"] = hashed
    target = ver_dir / RUN_MANIFEST_FILENAME
    target.write_text(json.dumps(updated, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target


def verify_run_manifest(
    build_dir: pathlib.Path,
    config: VanguardConfig,
    matrix_report: dict[str, Any] | None,
) -> list[tuple[str, str, str]]:
    """Verify run manifest completion, run-ID binding, source stability, and artefact hashes.

    Returns a list of (code, path, message) tuples.

    @satisfies REQ-VG-016-05
    """
    manifest_path = build_dir.resolve() / "verification" / RUN_MANIFEST_FILENAME
    if not manifest_path.is_file():
        return [(
            "MISSING_RUN_MANIFEST",
            "run_manifest",
            "Missing run_manifest.json; re-run test-matrix to bind gate artefacts to one run.",
        )]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [("RUN_MANIFEST_MISMATCH", "run_manifest", f"Unreadable run manifest: {exc}")]
    if not isinstance(manifest, dict):
        return [("RUN_MANIFEST_MISMATCH", "run_manifest", "Run manifest must be a JSON object.")]
    issues: list[tuple[str, str, str]] = []
    if manifest.get("status") != "COMPLETE":
        issues.append((
            "RUN_MANIFEST_MISMATCH",
            "run_manifest.status",
            f"Run manifest status is {manifest.get('status')!r} (interrupted or failed rerun).",
        ))
    run_id = manifest.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        issues.append(("RUN_MANIFEST_MISMATCH", "run_manifest.run_id", "Missing non-empty run_id."))
    elif isinstance(matrix_report, dict) and matrix_report.get("run_id") != run_id:
        issues.append((
            "RUN_MANIFEST_MISMATCH",
            "test_matrix.run_id",
            f"Matrix run_id {matrix_report.get('run_id')!r} does not match manifest run_id {run_id!r}.",
        ))
    issues.extend(_check_manifest_digests(manifest, config, build_dir))
    return issues


def _check_vanguard_source_digest(manifest: dict[str, Any], issues: list[tuple[str, str, str]]) -> None:
    """Verify recorded or required Vanguard source digest inside a run manifest.

    @satisfies REQ-VG-016-05
    """
    vg_digest = manifest.get("vanguard_source_digest")
    if vg_digest is not None:
        if vg_digest != compute_source_digest(VANGUARD_ROOT):
            issues.append(("STALE_PROVENANCE", "run_manifest.vanguard_source_digest", "Run manifest Vanguard source digest mismatch."))
    elif resolve_vanguard_revision().get("dirty"):
        issues.append(("STALE_PROVENANCE", "run_manifest.vanguard_source_digest", "Dirty Vanguard lacks vanguard_source_digest."))


def _check_manifest_digests(
    manifest: dict[str, Any],
    config: VanguardConfig,
    build_dir: pathlib.Path,
) -> list[tuple[str, str, str]]:
    """Verify source drift, config/toolchain digests, and hashed report artefacts.

    @satisfies REQ-VG-016-05
    """
    issues: list[tuple[str, str, str]] = []
    pre = manifest.get("pre_source_digest", "")
    post = manifest.get("post_source_digest", "")
    if not pre or not post or pre != post:
        issues.append((
            "SOURCE_DRIFT_DETECTED",
            "run_manifest.post_source_digest",
            "Source digest changed during verification execution or is missing.",
        ))
    expected = compute_expected_context(config, build_dir)
    if post and post != expected["source_digest"]:
        issues.append((
            "STALE_PROVENANCE",
            "run_manifest.post_source_digest",
            "Run manifest source digest does not match current workspace.",
        ))
    if manifest.get("config_digest") != expected["config_digest"]:
        issues.append(("STALE_PROVENANCE", "run_manifest.config_digest", "Run manifest config digest mismatch."))
    if manifest.get("toolchain_identity") != expected["toolchain_identity"]:
        issues.append(("STALE_PROVENANCE", "run_manifest.toolchain_identity", "Run manifest toolchain mismatch."))
    _check_vanguard_source_digest(manifest, issues)
    artefacts = manifest.get("artefacts", {})
    if isinstance(artefacts, dict):
        ver_dir = build_dir.resolve() / "verification"
        for label, exp_sha in sorted(artefacts.items()):
            path = ver_dir / label
            if not path.is_file():
                issues.append(("RUN_MANIFEST_MISMATCH", f"run_manifest.artefacts.{label}", f"Bound artefact missing: {label}."))
            elif compute_file_sha256(path) != exp_sha:
                issues.append(("RUN_MANIFEST_MISMATCH", f"run_manifest.artefacts.{label}", f"Artefact digest mismatch: {label}."))
    return issues


def _report_passes_gates(report: Any, expected_profile: str, expected_gate_ids: list[str]) -> bool:
    """Return True when a parsed matrix report passes profile, revision, and gate checks.

    @satisfies REQ-VG-016-05
    """
    if not isinstance(report, dict):
        return False
    header_ok = (
        report.get("status") == "PASS"
        and report.get("profile") == expected_profile
        and report.get("vanguard_revision") == resolve_vanguard_revision()
    )
    gates = report.get("gates")
    if not header_ok or not isinstance(gates, list):
        return False
    seen_ids: set[str] = set()
    for gate in gates:
        if not isinstance(gate, dict) or gate.get("status") != "PASS":
            return False
        gid = str(gate.get("id", "")).strip()
        if not gid or gid in seen_ids:
            return False
        seen_ids.add(gid)
    return seen_ids == set(expected_gate_ids)


def load_verified_test_matrix_report(
    config: VanguardConfig,
    build_dir: pathlib.Path | None,
    expected_profile: str,
    expected_gate_ids: list[str],
) -> dict[str, Any] | None:
    """Return a cached test matrix report only when provenance and manifest checks pass.

    @satisfies REQ-VG-016-05
    """
    if build_dir is None:
        return None
    report_path = build_dir.resolve() / "verification" / "test_matrix_report.json"
    if not report_path.is_file():
        return None
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not _report_passes_gates(report, expected_profile, expected_gate_ids):
        return None
    if not current(config, build_dir, report["gates"]):
        return None
    if verify_build_context(config, report, build_dir) or verify_run_manifest(build_dir, config, report):
        return None
    return report


_VOLATILE_KEYS: frozenset[str] = frozenset({
    "run_id",
    "timestamp",
    "timestamps",
    "seconds",
    "max_rss_kb",
    "duration_s",
    "host",
    "host_metadata",
    "summary_path",
})


def _strip_volatile(obj: Any, volatile: dict[str, Any], path: str) -> Any:
    """Recursively separate documented volatile execution fields from canonical content.

    @satisfies REQ-VG-016-06
    """
    if isinstance(obj, dict):
        clean: dict[str, Any] = {}
        for key in sorted(obj):
            child_path = f"{path}.{key}" if path else key
            if key in _VOLATILE_KEYS:
                volatile[child_path] = obj[key]
            else:
                clean[key] = _strip_volatile(obj[key], volatile, child_path)
        return clean
    if isinstance(obj, list):
        return [_strip_volatile(item, volatile, f"{path}[{idx}]") for idx, item in enumerate(obj)]
    return obj


def split_canonical_bundle(bundle: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Split a release bundle into canonical decision content and a linked execution record.

    @satisfies REQ-VG-016-06
    """
    volatile: dict[str, Any] = {}
    canonical = _strip_volatile(bundle, volatile, "")
    execution_record: dict[str, Any] = {
        "schema_version": _MANIFEST_SCHEMA_VERSION,
        "source_digest": bundle.get("source_digest", ""),
        "config_digest": bundle.get("config_digest", ""),
        "toolchain_identity": bundle.get("toolchain_identity", ""),
        "volatile_fields": volatile,
    }
    return canonical, execution_record


def write_execution_record(execution_record: dict[str, Any], output_path: pathlib.Path) -> pathlib.Path:
    """Write a linked execution record deterministically as sorted JSON.

    @satisfies REQ-VG-016-06
    """
    resolved = output_path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(execution_record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return resolved
