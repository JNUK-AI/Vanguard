"""Controlled old-versus-candidate environment comparison, rollback verification, and lane reporting."""

from __future__ import annotations

from typing import Any

from .environment_identity import validate_image_ref

QUALIFICATION_LANES: tuple[str, ...] = (
    "native",
    "podman_rootless",
    "docker",
    "victorios_qemu_tcg",
    "independent_host",
    "kvm_or_hardware",
)


def classify_proof_deltas(
    baseline_proofs: dict[str, str],
    candidate_proofs: dict[str, str],
) -> tuple[list[dict[str, str]], bool]:
    """Classify per-proof status changes and flag regressions or inconclusive outcomes.

    @satisfies REQ-VG-017-07
    """
    deltas: list[dict[str, str]] = []
    hold_promotion = False
    for name in sorted(set(baseline_proofs) | set(candidate_proofs)):
        old_st = str(baseline_proofs.get(name, "MISSING"))
        new_st = str(candidate_proofs.get(name, "MISSING"))
        if old_st == new_st:
            continue
        if new_st in {"FAIL", "INCONCLUSIVE", "TIMEOUT", "MISSING"}:
            kind = "REGRESSION" if old_st == "PASS" else "UNRESOLVED"
            hold_promotion = True
        elif old_st != "PASS" and new_st == "PASS":
            kind = "IMPROVEMENT"
        else:
            kind = "CHANGED"
        deltas.append({"proof": name, "baseline": old_st, "candidate": new_st, "classification": kind})
    return deltas, hold_promotion


def compare_environment_runs(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    """Diff rule verdicts, proof outcomes, coverage counts, duration, and memory across images.

    @satisfies REQ-VG-017-06
    """
    base_rules = dict(baseline.get("rules", {}))
    cand_rules = dict(candidate.get("rules", {}))
    rule_deltas = [
        {"rule": rid, "baseline": base_rules.get(rid, "MISSING"), "candidate": cand_rules.get(rid, "MISSING")}
        for rid in sorted(set(base_rules) | set(cand_rules))
        if base_rules.get(rid) != cand_rules.get(rid)
    ]
    proof_deltas, hold = classify_proof_deltas(
        dict(baseline.get("proofs", {})),
        dict(candidate.get("proofs", {})),
    )
    base_cov = dict(baseline.get("coverage", {}))
    cand_cov = dict(candidate.get("coverage", {}))
    cov_delta = {
        key: int(cand_cov.get(key, 0)) - int(base_cov.get(key, 0))
        for key in ("lines_covered", "lines_total", "branches_covered", "branches_total")
    }
    return {
        "rule_deltas": rule_deltas,
        "proof_deltas": proof_deltas,
        "coverage_delta": cov_delta,
        "duration_delta_s": round(float(candidate.get("duration_s", 0.0)) - float(baseline.get("duration_s", 0.0)), 3),
        "peak_rss_delta_kb": int(candidate.get("peak_rss_kb", 0)) - int(baseline.get("peak_rss_kb", 0)),
        "hold_promotion": hold,
        "recommendation": "HOLD" if hold else "REVIEW_FOR_PROMOTION",
    }


def verify_rollback_digest(prior_digest: str, active_digest: str) -> tuple[bool, str]:
    """Confirm the rollback image digest is immutable and matches the retained prior image.

    @satisfies REQ-VG-017-07
    """
    ok_prior, err_prior = validate_image_ref(prior_digest)
    if not ok_prior:
        return False, f"Invalid rollback image digest: {err_prior}"
    if prior_digest != active_digest:
        return False, "Active image does not match retained rollback digest."
    return True, ""


def summarise_qualification_lanes(observed: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Summarise qualification lanes and mark any untested lane explicitly INCOMPLETE.

    @satisfies REQ-VG-017-07
    """
    lanes: dict[str, dict[str, Any]] = {}
    incomplete: list[str] = []
    for lane in QUALIFICATION_LANES:
        entry = observed.get(lane)
        if not isinstance(entry, dict) or entry.get("status") not in {"PASS", "FAIL", "BLOCKED"}:
            lanes[lane] = {"status": "INCOMPLETE", "evidence": "", "note": "Lane not executed."}
            incomplete.append(lane)
        else:
            lanes[lane] = {
                "status": str(entry["status"]),
                "evidence": str(entry.get("evidence", "")),
                "note": str(entry.get("note", "")),
            }
            if entry["status"] != "PASS":
                incomplete.append(lane)
    return {
        "lanes": lanes,
        "incomplete_lanes": incomplete,
        "all_lanes_passed": len(incomplete) == 0,
    }
