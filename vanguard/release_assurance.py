"""Reproducible release assurance bundle builder and fail-closed readiness evaluator."""

from __future__ import annotations

import json
import pathlib
import subprocess
from typing import Any

from .config import VanguardConfig
from .evidence_identity import (
    compute_expected_context,
    resolve_vanguard_revision,
    verify_build_context,
    verify_run_manifest,
)
from .evidence_schema import (
    EvidenceIssue,
    reconcile_matrix_plan,
    validate_non_applicability,
    validate_section_evidence,
    validate_typed_counts,
)
from .test_matrix import resolve_test_matrix_plan

_SCHEMA_VERSION = 2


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


def _check_coverage_section(bundle: dict[str, Any]) -> list[EvidenceIssue]:
    """Validate mandatory coverage evidence using typed counts and explicit thresholds.

    @satisfies REQ-VG-006-09
    """
    cov = bundle.get("coverage")
    if not isinstance(cov, dict):
        return [EvidenceIssue("MISSING_EVIDENCE_SECTION", "coverage", "Missing mandatory coverage evidence.")]
    is_na, na_issues = validate_non_applicability(cov, "coverage")
    if is_na:
        return na_issues
    issues = validate_typed_counts(cov, ("lines_covered", "lines_total"), "coverage")
    if not issues and cov["lines_covered"] > cov["lines_total"]:
        issues.append(
            EvidenceIssue("INCONSISTENT_TOTALS", "coverage.lines_covered", "lines_covered exceeds lines_total.")
        )
    meets = cov.get("meets_thresholds")
    if not isinstance(meets, bool):
        issues.append(
            EvidenceIssue(
                "LEGACY_EVIDENCE_INCOMPLETE",
                "coverage.meets_thresholds",
                "Coverage summary lacks boolean meets_thresholds; regenerate with current producer.",
            )
        )
    elif not meets:
        issues.append(EvidenceIssue("COVERAGE_THRESHOLD_FAILED", "coverage.meets_thresholds", "Coverage thresholds are not met."))
    return issues


def _check_bundle_issues(
    bundle: dict[str, Any],
    config: VanguardConfig | None,
    build_dir: pathlib.Path | None,
) -> list[EvidenceIssue]:
    """Collect all structured readiness issues across matrix, sections, provenance, and manifest.

    @satisfies REQ-VG-006-09
    """
    issues: list[EvidenceIssue] = []
    matrix = bundle.get("test_matrix")
    if config is not None:
        try:
            profile, expected_gates, _ = resolve_test_matrix_plan(config)
            issues.extend(reconcile_matrix_plan(profile, expected_gates, matrix))
        except RuntimeError as exc:
            issues.append(EvidenceIssue("GATE_PLAN_MISMATCH", "test_matrix", str(exc)))
        for code, path, msg in verify_build_context(config, matrix, build_dir):
            issues.append(EvidenceIssue(code, path, msg))
        if build_dir is not None:
            for code, path, msg in verify_run_manifest(build_dir, config, matrix):
                issues.append(EvidenceIssue(code, path, msg))
    else:
        issues.extend(_check_standalone_matrix(matrix))

    if bundle.get("schema_version", 1) < _SCHEMA_VERSION or not isinstance(bundle.get("vanguard_revision"), dict):
        issues.append(
            EvidenceIssue(
                "LEGACY_EVIDENCE_INCOMPLETE",
                "schema_version",
                "Legacy bundle lacks v2 provenance and Vanguard identity; regenerate with release-bundle.",
            )
        )
    issues.extend(validate_section_evidence("traceability", bundle.get("traceability"), ("orphans",)))
    issues.extend(validate_section_evidence("formal_verification", bundle.get("formal_verification"), ("failed", "inconclusive")))
    issues.extend(validate_section_evidence("negative_fixtures", bundle.get("negative_fixtures"), ("unexpected_passes",)))
    issues.extend(_check_coverage_section(bundle))
    return issues


def _check_standalone_matrix(matrix: Any) -> list[EvidenceIssue]:
    """Validate a matrix report when evaluated standalone without a loaded config object.

    @satisfies REQ-VG-006-09
    """
    if not isinstance(matrix, dict):
        return [EvidenceIssue("MISSING_EVIDENCE_SECTION", "test_matrix", "Missing mandatory test_matrix report.")]
    issues: list[EvidenceIssue] = []
    if matrix.get("status") != "PASS":
        issues.append(EvidenceIssue("GATE_NOT_PASS", "test_matrix.status", f"Test matrix status is '{matrix.get('status')}' (expected 'PASS')."))
    gates = matrix.get("gates")
    if not isinstance(gates, list) or not gates:
        return [*issues, EvidenceIssue("MISSING_MANDATORY_GATE", "test_matrix.gates", "Gate result list is missing or empty.")]
    for idx, gate in enumerate(gates):
        if not (isinstance(gate, dict) and gate.get("status") == "PASS"):
            issues.append(EvidenceIssue("GATE_NOT_PASS", f"test_matrix.gates[{idx}].status", "Mandatory gate did not pass."))
    for idx, waiver in enumerate(matrix.get("waivers", [])):
        if not (isinstance(waiver, dict) and str(waiver.get("rationale", "")).strip()):
            issues.append(EvidenceIssue("MISSING_WAIVER_RATIONALE", f"test_matrix.waivers[{idx}].rationale", "Waiver has empty rationale."))
    return issues


def evaluate_release_readiness(
    bundle: dict[str, Any],
    *,
    config: VanguardConfig | None = None,
    build_dir: pathlib.Path | None = None,
) -> tuple[bool, list[str]]:
    """Evaluate a release assurance bundle fail closed and return (eligible, blockers).

    @satisfies REQ-VG-006-09
    """
    issues = _check_bundle_issues(bundle, config, build_dir)
    blockers = [issue.format_line() for issue in issues]
    return len(blockers) == 0, blockers


def build_release_bundle(
    config: VanguardConfig,
    build_dir: pathlib.Path,
    *,
    verification_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a canonical release assurance bundle from build artefacts and evidence.

    @satisfies REQ-VG-006-09
    """
    resolved_build = build_dir.resolve()
    ver_dir = resolved_build / "verification"
    extra = verification_evidence or {}
    ctx = compute_expected_context(config, resolved_build)
    matrix = _read_json_if_exists(ver_dir / "test_matrix_report.json")
    coverage = _read_json_if_exists(ver_dir / "python_coverage_summary.json")
    lock_data = _read_json_if_exists(config.source_root / config.toolchain_lock_file)
    bundle: dict[str, Any] = {
        "schema_version": _SCHEMA_VERSION,
        "project": config.project_name,
        "source_revision": _git_revision_info(config.source_root),
        "vanguard_revision": resolve_vanguard_revision(),
        "source_digest": ctx["source_digest"],
        "config_digest": ctx["config_digest"],
        "toolchain_identity": ctx["toolchain_identity"],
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
    issues = _check_bundle_issues(bundle, config, resolved_build)
    blockers = [issue.format_line() for issue in issues]
    bundle["readiness"] = {
        "eligible": len(blockers) == 0,
        "blockers": blockers,
        "reason_codes": sorted({issue.code for issue in issues}),
    }
    return bundle


def write_release_bundle(bundle: dict[str, Any], output_path: pathlib.Path) -> pathlib.Path:
    """Write a release assurance bundle deterministically as sorted JSON.

    @satisfies REQ-VG-006-09
    """
    resolved = output_path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return resolved
