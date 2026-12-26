"""Reproducible release assurance bundle builder and readiness evaluator."""

from __future__ import annotations

import json
import pathlib
import subprocess
from typing import Any

from .config import VanguardConfig
from .test_matrix_runtime import (
    _collect_excluded_paths,
    compute_config_digest,
    compute_source_digest,
    compute_toolchain_identity,
)

_SCHEMA_VERSION = 1


def _read_json_if_exists(path: pathlib.Path) -> dict[str, Any] | None:
    """Load a JSON object from path when present, or return None.

    @satisfies REQ-VG-006-09
    """
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _git_revision_info(source_root: pathlib.Path) -> dict[str, Any]:
    """Return current Git HEAD revision and dirty state when inside a repository.

    @satisfies REQ-VG-006-09
    """
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=source_root, capture_output=True, text=True)
    if head.returncode != 0:
        return {"head": "unknown", "dirty": True}
    status = subprocess.run(["git", "status", "--porcelain=v1"], cwd=source_root, capture_output=True, text=True)
    dirty = status.returncode != 0 or bool(status.stdout.strip())
    return {"head": head.stdout.strip(), "dirty": dirty}


def _check_test_matrix_blockers(test_matrix: dict[str, Any] | None, blockers: list[str]) -> None:
    """Append readiness blockers for missing or failed test-matrix gates and waivers.

    @satisfies REQ-VG-006-09
    """
    if not isinstance(test_matrix, dict):
        blockers.append("Missing mandatory test_matrix report.")
        return
    if test_matrix.get("status") != "PASS":
        blockers.append(f"Test matrix status is '{test_matrix.get('status')}' (expected 'PASS').")
    for gate in test_matrix.get("gates", []):
        if gate.get("status") != "PASS":
            blockers.append(f"Mandatory gate '{gate.get('id', 'unknown')}' did not pass.")
    for waiver in test_matrix.get("waivers", []):
        if not str(waiver.get("rationale", "")).strip():
            blockers.append(f"Waiver for category '{waiver.get('category', 'unknown')}' has empty rationale.")


def _check_verification_blockers(bundle: dict[str, Any], blockers: list[str]) -> None:
    """Append blockers for traceability, formal proof, negative fixture, and coverage evidence.

    @satisfies REQ-VG-006-09
    """
    sections = (
        ("traceability", (("orphans", "Unresolved traceability orphans"),)),
        ("formal_verification", (("failed", "Failed required formal proofs"), ("inconclusive", "Inconclusive required solver results"))),
        ("negative_fixtures", (("unexpected_passes", "Unexpected negative-fixture passes"),)),
    )
    for name, counters in sections:
        sec = bundle.get(name)
        if not isinstance(sec, dict) or sec.get("status") != "PASS":
            blockers.append(f"Missing or non-PASS mandatory {name} evidence.")
            continue
        for field, label in counters:
            if int(sec.get(field, 0)) > 0:
                blockers.append(f"{label}: {sec[field]}.")

    cov = bundle.get("coverage")
    if not isinstance(cov, dict):
        blockers.append("Missing mandatory coverage evidence.")
    elif cov.get("meets_thresholds") is False:
        blockers.append("Coverage thresholds are not met.")


def evaluate_release_readiness(bundle: dict[str, Any]) -> tuple[bool, list[str]]:
    """Evaluate a release assurance bundle fail closed and return (eligible, blockers).

    @satisfies REQ-VG-006-09
    """
    blockers: list[str] = []
    _check_test_matrix_blockers(bundle.get("test_matrix"), blockers)
    _check_verification_blockers(bundle, blockers)
    return len(blockers) == 0, blockers


def build_release_bundle(
    config: VanguardConfig,
    build_dir: pathlib.Path,
    *,
    verification_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a deterministic release assurance bundle from build artefacts and evidence.

    @satisfies REQ-VG-006-09
    """
    resolved_build = build_dir.resolve()
    ver_dir = resolved_build / "verification"
    extra = verification_evidence or {}
    excluded = _collect_excluded_paths(config)
    matrix = _read_json_if_exists(ver_dir / "test_matrix_report.json")
    coverage = _read_json_if_exists(ver_dir / "python_coverage_summary.json")
    lock_data = _read_json_if_exists(config.source_root / config.toolchain_lock_file)
    bundle: dict[str, Any] = {
        "schema_version": _SCHEMA_VERSION,
        "project": config.project_name,
        "source_revision": _git_revision_info(config.source_root),
        "source_digest": compute_source_digest(config.source_root, None, excluded),
        "config_digest": compute_config_digest(config),
        "toolchain_identity": compute_toolchain_identity(config),
        "toolchain_tools": sorted((lock_data or {}).get("tools", {}).keys()),
        "test_matrix": matrix,
        "coverage": coverage,
        "traceability": extra.get("traceability"),
        "formal_verification": extra.get("formal_verification"),
        "negative_fixtures": extra.get("negative_fixtures"),
        "compatibility": extra.get("compatibility", {}),
        "limitations": list(extra.get("limitations", [])),
        "waivers": list((matrix or {}).get("waivers", [])),
    }
    eligible, blockers = evaluate_release_readiness(bundle)
    bundle["readiness"] = {"eligible": eligible, "blockers": blockers}
    return bundle


def write_release_bundle(bundle: dict[str, Any], output_path: pathlib.Path) -> pathlib.Path:
    """Write a release assurance bundle deterministically as sorted JSON.

    @satisfies REQ-VG-006-09
    """
    resolved = output_path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return resolved
