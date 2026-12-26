"""Typed release evidence validation and matrix plan reconciliation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from .config import VanguardConfig
from .coverage_check import meets_coverage_threshold

REASON_CODES: frozenset[str] = frozenset({
    "MISSING_MANDATORY_GATE",
    "DUPLICATE_GATE_RESULT",
    "UNEXPECTED_GATE_RESULT",
    "GATE_PLAN_MISMATCH",
    "GATE_NOT_PASS",
    "INVALID_COUNTER_TYPE",
    "NON_FINITE_METRIC",
    "MISSING_EVIDENCE_SECTION",
    "INCONSISTENT_TOTALS",
    "MISSING_WAIVER_RATIONALE",
    "NON_APPLICABILITY_UNAUTHORISED",
    "LEGACY_EVIDENCE_INCOMPLETE",
    "STALE_PROVENANCE",
    "MISSING_RUN_MANIFEST",
    "RUN_MANIFEST_MISMATCH",
    "SOURCE_DRIFT_DETECTED",
    "MISSING_COVERAGE_PROVIDER",
    "COVERAGE_THRESHOLD_FAILED",
})

_NON_APPLICABLE_STATUS = "NOT_APPLICABLE"


@dataclass(frozen=True)
class EvidenceIssue:
    """Structured diagnostic issue produced during release evidence validation.

    @satisfies REQ-VG-016-02
    """

    code: str
    path: str
    message: str

    def format_line(self) -> str:
        """Render the issue as a stable machine- and human-readable diagnostic string.

        @satisfies REQ-VG-016-02
        """
        return f"[{self.code}] {self.path}: {self.message}"


def _is_non_negative_int(value: Any) -> bool:
    """Return True when value is an exact non-negative int and not a boolean.

    @satisfies REQ-VG-016-02
    """
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_typed_counts(
    record: dict[str, Any],
    required_fields: tuple[str, ...],
    path_prefix: str,
) -> list[EvidenceIssue]:
    """Validate that required counter fields exist as exact non-negative integers.

    @satisfies REQ-VG-016-02
    """
    issues: list[EvidenceIssue] = []
    for field in required_fields:
        fpath = f"{path_prefix}.{field}"
        if field not in record:
            issues.append(EvidenceIssue("INVALID_COUNTER_TYPE", fpath, "Missing required integer counter."))
            continue
        val = record[field]
        if not _is_non_negative_int(val):
            issues.append(
                EvidenceIssue(
                    "INVALID_COUNTER_TYPE",
                    fpath,
                    f"Expected non-negative integer, got {type(val).__name__} ({val!r}).",
                )
            )
    return issues


def validate_finite_metric(value: Any, path: str) -> list[EvidenceIssue]:
    """Reject boolean, non-numeric, NaN, or infinite numeric metric values.

    @satisfies REQ-VG-016-02
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return [EvidenceIssue("NON_FINITE_METRIC", path, f"Expected finite number, got {type(value).__name__}.")]
    if not math.isfinite(float(value)):
        return [EvidenceIssue("NON_FINITE_METRIC", path, f"Metric value is not finite ({value!r}).")]
    if float(value) < 0.0:
        return [EvidenceIssue("NON_FINITE_METRIC", path, f"Metric value must be non-negative ({value!r}).")]
    return []


def validate_non_applicability(section: dict[str, Any], path: str) -> tuple[bool, list[EvidenceIssue]]:
    """Validate explicit policy rationale when a section declares NOT_APPLICABLE.

    @satisfies REQ-VG-016-02
    """
    if section.get("status") != _NON_APPLICABLE_STATUS:
        return False, []
    rationale = section.get("policy_rationale")
    if not isinstance(rationale, str) or not rationale.strip():
        issue = EvidenceIssue(
            "NON_APPLICABILITY_UNAUTHORISED",
            f"{path}.policy_rationale",
            "NOT_APPLICABLE status requires an explicit non-empty policy_rationale.",
        )
        return True, [issue]
    return True, []


def _check_gate_attributes(
    gid: str,
    actual: dict[str, Any],
    expected: dict[str, Any],
    idx: int,
) -> list[EvidenceIssue]:
    """Compare one actual gate entry's status, driver, category, and metrics against plan.

    @satisfies REQ-VG-016-01
    """
    issues: list[EvidenceIssue] = []
    base = f"test_matrix.gates[{idx}]"
    if actual.get("status") != "PASS":
        issues.append(
            EvidenceIssue("GATE_NOT_PASS", f"{base}.status", f"Mandatory gate '{gid}' status is {actual.get('status')!r}.")
        )
    for attr in ("driver", "category"):
        exp_val = str(expected.get(attr, ""))
        act_val = str(actual.get(attr, ""))
        if exp_val and act_val != exp_val:
            issues.append(
                EvidenceIssue(
                    "GATE_PLAN_MISMATCH",
                    f"{base}.{attr}",
                    f"Gate '{gid}' {attr} mismatch: actual={act_val!r}, expected={exp_val!r}.",
                )
            )
    if "tests_run" in actual and not _is_non_negative_int(actual["tests_run"]):
        issues.append(EvidenceIssue("INVALID_COUNTER_TYPE", f"{base}.tests_run", "tests_run must be a non-negative integer."))
    for mkey in ("seconds", "max_rss_kb"):
        if mkey in actual and actual[mkey] is not None:
            issues.extend(validate_finite_metric(actual[mkey], f"{base}.{mkey}"))
    return issues


def _reconcile_gate_entries(
    raw_gates: list[Any],
    expected_by_id: dict[str, dict[str, Any]],
) -> tuple[set[str], list[EvidenceIssue]]:
    """Validate individual gate entries against the expected map and track seen IDs.

    @satisfies REQ-VG-016-01
    """
    issues: list[EvidenceIssue] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw_gates):
        if not isinstance(entry, dict):
            issues.append(EvidenceIssue("GATE_PLAN_MISMATCH", f"test_matrix.gates[{idx}]", "Gate entry must be an object."))
            continue
        gid = str(entry.get("id", "")).strip()
        if not gid:
            issues.append(EvidenceIssue("GATE_PLAN_MISMATCH", f"test_matrix.gates[{idx}].id", "Gate entry lacks id."))
            continue
        if gid in seen_ids:
            issues.append(EvidenceIssue("DUPLICATE_GATE_RESULT", f"test_matrix.gates[{idx}].id", f"Duplicate gate result '{gid}'."))
            continue
        seen_ids.add(gid)
        if gid not in expected_by_id:
            issues.append(EvidenceIssue("UNEXPECTED_GATE_RESULT", f"test_matrix.gates[{idx}].id", f"Unexpected gate '{gid}'."))
            continue
        issues.extend(_check_gate_attributes(gid, entry, expected_by_id[gid], idx))
    return seen_ids, issues


def reconcile_matrix_plan(
    expected_profile: str,
    expected_gates: list[dict[str, Any]],
    matrix_report: dict[str, Any] | None,
) -> list[EvidenceIssue]:
    """Reconcile executed test-matrix gate results against the resolved plan fail closed.

    @satisfies REQ-VG-016-01
    """
    if not isinstance(matrix_report, dict):
        return [EvidenceIssue("MISSING_EVIDENCE_SECTION", "test_matrix", "Missing mandatory test_matrix report.")]
    issues: list[EvidenceIssue] = []
    if matrix_report.get("status") != "PASS":
        issues.append(
            EvidenceIssue("GATE_NOT_PASS", "test_matrix.status", f"Matrix status is {matrix_report.get('status')!r} (expected 'PASS').")
        )
    act_profile = matrix_report.get("profile")
    if act_profile is not None and str(act_profile) != expected_profile:
        issues.append(
            EvidenceIssue("GATE_PLAN_MISMATCH", "test_matrix.profile", f"Profile mismatch: actual={act_profile!r}, expected={expected_profile!r}.")
        )
    raw_gates = matrix_report.get("gates")
    if not isinstance(raw_gates, list) or not raw_gates:
        issues.append(EvidenceIssue("MISSING_MANDATORY_GATE", "test_matrix.gates", "Gate result list is missing or empty."))
        return issues
    expected_by_id = {str(g["id"]): g for g in expected_gates}
    seen_ids, entry_issues = _reconcile_gate_entries(raw_gates, expected_by_id)
    issues.extend(entry_issues)
    for gid in sorted(expected_by_id):
        if gid not in seen_ids:
            issues.append(EvidenceIssue("MISSING_MANDATORY_GATE", "test_matrix.gates", f"Missing mandatory gate '{gid}'."))
    issues.extend(_validate_waivers(matrix_report.get("waivers", [])))
    return issues


def _validate_waivers(raw_waivers: Any) -> list[EvidenceIssue]:
    """Verify every testing waiver carries a non-empty rationale string.

    @satisfies REQ-VG-016-01
    """
    if not isinstance(raw_waivers, list):
        return [EvidenceIssue("MISSING_WAIVER_RATIONALE", "test_matrix.waivers", "Waivers field must be a list.")]
    issues: list[EvidenceIssue] = []
    for idx, waiver in enumerate(raw_waivers):
        if not isinstance(waiver, dict):
            issues.append(EvidenceIssue("MISSING_WAIVER_RATIONALE", f"test_matrix.waivers[{idx}]", "Waiver must be an object."))
            continue
        if not isinstance(waiver.get("rationale"), str) or not waiver["rationale"].strip():
            cat = waiver.get("category", "unknown")
            issues.append(
                EvidenceIssue(
                    "MISSING_WAIVER_RATIONALE",
                    f"test_matrix.waivers[{idx}].rationale",
                    f"Waiver for category '{cat}' has empty rationale.",
                )
            )
    return issues


def validate_section_evidence(
    name: str,
    section: Any,
    required_counters: tuple[str, ...],
) -> list[EvidenceIssue]:
    """Validate a mandatory evidence section (traceability, proofs, or negative fixtures).

    @satisfies REQ-VG-016-02
    """
    if not isinstance(section, dict):
        return [EvidenceIssue("MISSING_EVIDENCE_SECTION", name, f"Missing mandatory {name} evidence section.")]
    is_na, na_issues = validate_non_applicability(section, name)
    if is_na:
        return na_issues
    issues: list[EvidenceIssue] = []
    if section.get("status") != "PASS":
        issues.append(
            EvidenceIssue("GATE_NOT_PASS", f"{name}.status", f"Mandatory {name} status is {section.get('status')!r} (expected 'PASS').")
        )
    counter_issues = validate_typed_counts(section, required_counters, name)
    issues.extend(counter_issues)
    if not counter_issues:
        for field in required_counters:
            if section[field] > 0:
                issues.append(
                    EvidenceIssue("INCONSISTENT_TOTALS", f"{name}.{field}", f"Non-zero blocking count {field}={section[field]}.")
                )
    return issues


def normalise_coverage_summary(
    provider: str,
    raw: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> tuple[dict[str, Any], list[EvidenceIssue]]:
    """Normalise a Python or C++ coverage summary using unrounded integer counts.

    @satisfies REQ-VG-016-03
    """
    issues = validate_typed_counts(raw, ("lines_covered", "lines_total"), f"coverage.{provider}")
    if issues:
        return {}, issues
    lc, lt = raw["lines_covered"], raw["lines_total"]
    if lc > lt:
        return {}, [EvidenceIssue("INCONSISTENT_TOTALS", f"coverage.{provider}.lines_covered", "lines_covered exceeds lines_total.")]
    fc, ft = raw.get("functions_covered", 0), raw.get("functions_total", 0)
    bc, bt = raw.get("branches_covered", 0), raw.get("branches_total", 0)
    extra_issues = validate_typed_counts(
        {"functions_covered": fc, "functions_total": ft, "branches_covered": bc, "branches_total": bt},
        ("functions_covered", "functions_total", "branches_covered", "branches_total"),
        f"coverage.{provider}",
    )
    if extra_issues:
        return {}, extra_issues
    floors = thresholds or {}
    meets = (
        meets_coverage_threshold(lc, lt, floors.get("min_line_pct", 0.0), zero_total_passes=False)
        and meets_coverage_threshold(fc, ft, floors.get("min_function_pct", 0.0), zero_total_passes=True)
        and meets_coverage_threshold(bc, bt, floors.get("min_branch_pct", 0.0), zero_total_passes=True)
    )
    if isinstance(raw.get("meets_thresholds"), bool):
        meets = meets and raw["meets_thresholds"]
    norm = {
        "provider": provider,
        "scope": str(raw.get("scope", "")),
        "lines_covered": lc,
        "lines_total": lt,
        "functions_covered": fc,
        "functions_total": ft,
        "branches_covered": bc,
        "branches_total": bt,
        "thresholds": floors,
        "meets_thresholds": meets,
        "result": "PASS" if meets else "FAIL",
    }
    if not meets:
        issues.append(EvidenceIssue("COVERAGE_THRESHOLD_FAILED", f"coverage.{provider}", f"Coverage threshold failed for '{provider}'."))
    return norm, issues


def check_coverage_providers(
    expected_providers: list[str],
    present_providers: dict[str, dict[str, Any]],
) -> list[EvidenceIssue]:
    """Reject any missing applicable coverage provider unless explicitly excluded.

    @satisfies REQ-VG-016-03
    """
    issues: list[EvidenceIssue] = []
    for provider in sorted(set(expected_providers)):
        if provider not in present_providers:
            issues.append(
                EvidenceIssue(
                    "MISSING_COVERAGE_PROVIDER",
                    f"coverage.{provider}",
                    f"Missing required coverage provider summary for '{provider}'.",
                )
            )
    return issues
