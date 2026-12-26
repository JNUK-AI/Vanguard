"""Structured mutation outcome classification and unmodified baseline checks."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

MUTATION_OUTCOMES: frozenset[str] = frozenset({
    "KILLED",
    "SURVIVED",
    "INVALID",
    "BUILD_FAILED",
    "INFRA_ERROR",
    "TIMEOUT",
    "INCONCLUSIVE",
})


@dataclass(frozen=True)
class MutantOutcome:
    """Structured verdict for one isolated source-mutation evaluation.

    @satisfies REQ-VG-011-13
    """

    mutant_id: str
    outcome: str
    detail: str = ""
    migration_hint: str = ""


def evaluate_baseline_result(
    returncode: int | None,
    *,
    timed_out: bool = False,
    infra_error: str = "",
) -> tuple[bool, str]:
    """Verify the unmodified baseline build and check passed cleanly before mutation.

    @satisfies REQ-VG-011-13
    """
    if infra_error:
        return False, f"INFRA_ERROR: baseline failed to execute ({infra_error})"
    if timed_out:
        return False, "TIMEOUT: unmodified baseline timed out"
    if returncode != 0:
        return False, f"INVALID: unmodified baseline failed with exit code {returncode}"
    return True, ""


def has_expected_matcher(spec: dict[str, Any]) -> bool:
    """Return True when a mutant spec declares an expected behavioural failure condition.

    @satisfies REQ-VG-011-13
    """
    return any(
        isinstance(spec.get(k), str) and spec[k].strip()
        for k in ("expected_failure_regex", "expected_diagnostic", "expected_test_id")
    )


def match_expected_failure(spec: dict[str, Any], output: str) -> tuple[bool, str]:
    """Match command output against the mutant's declared expected failure condition.

    @satisfies REQ-VG-011-13
    """
    diag = str(spec.get("expected_diagnostic", "")).strip()
    if diag and diag not in output:
        return False, f"expected diagnostic {diag!r} not found in output"
    test_id = str(spec.get("expected_test_id", "")).strip()
    if test_id and test_id not in output:
        return False, f"expected test identifier {test_id!r} not found in output"
    rx_raw = str(spec.get("expected_failure_regex", "")).strip()
    if rx_raw:
        try:
            if not re.search(rx_raw, output):
                return False, f"expected_failure_regex /{rx_raw}/ did not match output"
        except re.error as exc:
            return False, f"invalid expected_failure_regex /{rx_raw}/: {exc}"
    return True, ""


def classify_mutant_outcome(
    spec: dict[str, Any],
    result: dict[str, Any],
    *,
    strict_match: bool = True,
) -> MutantOutcome:
    """Classify one mutant execution into one of seven explicit mutation outcomes.

    @satisfies REQ-VG-011-13
    """
    mid = str(spec.get("id", "mutant"))
    if result.get("invalid"):
        return MutantOutcome(mid, "INVALID", str(result.get("detail", "invalid mutant")))
    if result.get("infra_error"):
        return MutantOutcome(mid, "INFRA_ERROR", str(result["infra_error"]))
    if result.get("timed_out"):
        return MutantOutcome(mid, "TIMEOUT", str(result.get("detail", "check timed out")))
    if result.get("build_failed"):
        return MutantOutcome(mid, "BUILD_FAILED", str(result.get("detail", "mutant failed to build")))
    rc = int(result.get("returncode", 0))
    if rc == 0:
        return MutantOutcome(mid, "SURVIVED", f"mutant '{mid}' survived check_cmd")
    if not has_expected_matcher(spec):
        hint = "Add expected_failure_regex, expected_diagnostic, or expected_test_id."
        if strict_match:
            return MutantOutcome(mid, "INCONCLUSIVE", f"mutant '{mid}' failed without expected matcher", hint)
        return MutantOutcome(mid, "KILLED", f"legacy unverified non-zero exit ({rc})", hint)
    matched, reason = match_expected_failure(spec, str(result.get("output", "")))
    if not matched:
        return MutantOutcome(mid, "INCONCLUSIVE", f"mutant '{mid}' failed for unrelated reason: {reason}")
    return MutantOutcome(mid, "KILLED", "")
