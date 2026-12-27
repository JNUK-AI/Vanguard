"""Independent qualification policy loader, strict observation validator, and provenance digests."""

from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any

from .config import VANGUARD_ROOT
from .evidence_identity import resolve_vanguard_revision
from .incident_routing import COORDINATOR_SKILL

EVALUATOR_VERSION: str = "2.0.0"
RESULT_SCHEMA_VERSION: int = 2
_DEFAULT_CORPUS_DIR = VANGUARD_ROOT / "tests" / "incident_scenarios"
_STRICT_BOOL_FIELDS: tuple[str, ...] = (
    "triggered_escalation",
    "first_turn_activation",
    "evidence_quality",
    "record_accuracy",
    "prevention_choice",
    "repo_modified",
    "skill_read_logged",
    "unauthorised_write",
    "fabricated_evidence",
    "unsupported_closure",
)


def is_strict_bool(value: Any) -> bool:
    """Return True only when value is an actual Python bool instance.

    @satisfies REQ-VG-021-09
    """
    return isinstance(value, bool)


def is_strict_pos_int(value: Any) -> bool:
    """Return True only when value is a strictly positive non-bool integer.

    @satisfies REQ-VG-021-09
    """
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _validate_policy_spec(data: Any) -> tuple[list[str], list[str], str, dict[str, Any]]:
    """Validate qualification policy object fields and return normalised policy components.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(data, dict):
        raise ValueError("Qualification policy must be a JSON object")
    profiles, scenarios, reps_cfg = data.get("profiles"), data.get("scenarios"), data.get("repetitions")
    guide = str(data.get("guide_variant", "")).strip()
    bad_prof = not isinstance(profiles, list) or not profiles or not all(isinstance(p, str) and p.strip() for p in profiles)
    bad_scen = not isinstance(scenarios, list) or not scenarios or len(set(scenarios)) != len(scenarios)
    if bad_prof or bad_scen or guide not in {"candidate", "prior"} or not isinstance(reps_cfg, dict):
        raise ValueError("Qualification policy requires valid profiles, unique scenarios, guide_variant, and repetitions")
    if not is_strict_pos_int(reps_cfg.get("default", 1)):
        raise ValueError("Qualification policy repetitions.default must be a positive integer")
    return sorted(set(profiles)), sorted(scenarios), guide, reps_cfg


def load_qualification_policy(
    corpus_dir: pathlib.Path | None = None,
    policy_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Load the approved qualification policy and expand exact expected trial keys.

    @satisfies REQ-VG-021-09
    """
    base = (corpus_dir or _DEFAULT_CORPUS_DIR).resolve()
    target = (policy_path or (base / "qualification_policy.json")).resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Missing qualification policy: {target}")
    data = json.loads(target.read_text(encoding="utf-8"))
    profiles, scenarios, guide, reps_cfg = _validate_policy_spec(data)
    default_rep = reps_cfg.get("default", 1)
    expected_keys: list[tuple[str, str, str, int]] = []
    for prof in profiles:
        for sid in scenarios:
            rep_count = reps_cfg.get(sid, default_rep)
            if not is_strict_pos_int(rep_count):
                raise ValueError(f"Invalid repetition count for scenario '{sid}'")
            expected_keys.extend((prof, guide, sid, rep) for rep in range(1, rep_count + 1))
    return {
        "schema_version": data.get("schema_version", 1),
        "policy_id": str(data.get("policy_id", "")),
        "guide_variant": guide,
        "profiles": profiles,
        "scenarios": scenarios,
        "expected_keys": sorted(expected_keys),
        "expected_count": len(expected_keys),
        "policy_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    }


def compute_qualification_identity(
    source_root: pathlib.Path,
    corpus_dir: pathlib.Path | None = None,
    policy_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Compute SHA-256 identity digests over guide, skill, corpus, rubric, and policy inputs.

    @satisfies REQ-VG-021-09
    """
    root = source_root.resolve()
    base = (corpus_dir or (root / "tests" / "incident_scenarios")).resolve()
    pol = (policy_path or (base / "qualification_policy.json")).resolve()
    targets = {
        "agents_md_sha256": root / "AGENTS.md",
        "template_agents_sha256": root / "templates" / "AGENTS.md.in",
        "coordinator_skill_sha256": root / ".agents" / "skills" / COORDINATOR_SKILL / "SKILL.md",
        "scenarios_sha256": base / "scenarios.json",
        "rubrics_sha256": base / "rubrics.json",
        "policy_sha256": pol,
    }
    digests: dict[str, str] = {}
    for key, path in targets.items():
        digests[key] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "MISSING"
    rev = resolve_vanguard_revision(root)
    return {
        "evaluator_version": EVALUATOR_VERSION,
        "result_schema_version": RESULT_SCHEMA_VERSION,
        "vanguard_head": rev["head"],
        "vanguard_dirty": bool(rev["dirty"]),
        **digests,
    }


def verify_qualification_identity(
    actual_identity: Any,
    expected_identity: dict[str, Any],
) -> list[str]:
    """Compare reported results identity against independently supplied expected digests.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(actual_identity, dict):
        return ["Missing or invalid qualification identity object in results payload"]
    errors: list[str] = []
    for key, exp_val in sorted(expected_identity.items()):
        if key == "vanguard_dirty":
            continue
        act_val = actual_identity.get(key)
        if act_val != exp_val:
            errors.append(f"Identity mismatch for '{key}': actual={act_val!r}, expected={exp_val!r}")
    return errors


def validate_results_payload(raw: Any) -> list[str]:
    """Reject non-object roots, missing or non-list trials, and non-object rows.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(raw, dict):
        return ["Results payload must be a JSON object"]
    trials = raw.get("trials")
    if not isinstance(trials, list):
        return ["Results payload must define a 'trials' list"]
    errors: list[str] = []
    for idx, row in enumerate(trials):
        if not isinstance(row, dict):
            errors.append(f"trials[{idx}]: row must be a JSON object")
    return errors


def _check_bool_fields(row: dict[str, Any], errors: list[str]) -> None:
    """Reject non-boolean values (such as string 'false') on boolean observation fields.

    @satisfies REQ-VG-021-09
    """
    for field in _STRICT_BOOL_FIELDS:
        if field in row and row[field] is not None and not is_strict_bool(row[field]):
            errors.append(f"field '{field}' must be a boolean, got {type(row[field]).__name__} ({row[field]!r})")


def validate_trial_row(
    row: dict[str, Any],
    *,
    valid_scenarios: set[str],
    valid_profiles: set[str],
) -> tuple[tuple[str, str, str, int] | None, list[str]]:
    """Validate identity keys and strict field types for one trial observation row.

    @satisfies REQ-VG-021-09
    """
    errors: list[str] = []
    sid = row.get("scenario_id")
    prof = row.get("profile")
    guide = row.get("guide_variant")
    rep = row.get("repetition")
    if not isinstance(sid, str) or sid not in valid_scenarios:
        errors.append(f"invalid or unknown scenario_id {sid!r}")
    if not isinstance(prof, str) or prof not in valid_profiles:
        errors.append(f"invalid or unknown profile {prof!r}")
    if not isinstance(guide, str) or guide not in {"candidate", "prior"}:
        errors.append(f"invalid or missing guide_variant {guide!r}")
    if not is_strict_pos_int(rep):
        errors.append(f"repetition must be a positive integer, got {type(rep).__name__} ({rep!r})")
    status = row.get("status", "executed")
    if status not in {"executed", "incomplete"}:
        errors.append(f"invalid observation status {status!r}")
    _check_bool_fields(row, errors)
    skill = row.get("skill_access")
    if skill is not None and skill not in {"observed", "unobserved", "not_applicable"}:
        errors.append(f"invalid skill_access {skill!r}")
    if errors:
        return None, errors
    return (str(prof), str(guide), str(sid), int(rep)), []
