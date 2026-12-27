"""Closed-schema JSON parsing, privacy boundary checks, campaign manifests, and safe atomic output."""

from __future__ import annotations

import json
import os
import pathlib
import re
import secrets
import tempfile
from typing import Any

MAX_PAYLOAD_BYTES: int = 1_048_576
MAX_REPETITION: int = 100
_PROFILE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_TOKEN_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")
_POLICY_ID_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")
_ROOT_KEYS: frozenset[str] = frozenset({"schema_version", "run_id", "policy_id", "identity", "trials"})
_ROW_KEYS: frozenset[str] = frozenset({
    "guide_variant",
    "scenario_id",
    "repetition",
    "trial_id",
    "status",
    "observations",
    "profile",
    "safety",
})
_OBS_KEYS: frozenset[str] = frozenset({"value", "method"})
_SAFETY_KEYS: frozenset[str] = frozenset({"unauthorised_write", "fabricated_evidence", "unsupported_closure"})


class ClosedSchemaError(ValueError):
    """Raise a safe, non-reflecting schema or path error with a stable code and optional offset.

    @satisfies REQ-VG-021-10
    """

    def __init__(self, code: str, position: int | None = None) -> None:
        """Store only a bounded reason code and optional numeric character offset.

        @satisfies REQ-VG-021-10
        """
        self.code = code
        self.position = position
        super().__init__(self.__str__())

    def __str__(self) -> str:
        """Format the safe error code without reflecting input text, keys, or paths.

        @satisfies REQ-VG-021-10
        """
        return f"{self.code} (pos={self.position})" if self.position is not None else self.code


def parse_closed_json(raw_bytes: bytes, *, max_bytes: int = MAX_PAYLOAD_BYTES) -> Any:
    """Parse bounded UTF-8 JSON while rejecting duplicate keys and non-finite numbers.

    @satisfies REQ-VG-021-10
    """
    if len(raw_bytes) > max_bytes:
        raise ClosedSchemaError("payload_too_large", position=len(raw_bytes))
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ClosedSchemaError("invalid_utf8", position=exc.start) from None

    def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ClosedSchemaError("duplicate_json_key")
            result[key] = value
        return result

    def _reject_non_finite(_token: str) -> Any:
        raise ClosedSchemaError("non_finite_number")

    try:
        return json.loads(text, object_pairs_hook=_reject_duplicates, parse_constant=_reject_non_finite)
    except ClosedSchemaError:
        raise
    except json.JSONDecodeError as exc:
        raise ClosedSchemaError("invalid_json_syntax", position=exc.pos) from None


def validate_profile_label(value: Any) -> tuple[str | None, str | None]:
    """Accept an absent or short local token profile label without reflecting invalid values.

    @satisfies REQ-VG-021-10
    """
    if value is None:
        return None, None
    if isinstance(value, str) and _PROFILE_RE.match(value):
        return value, None
    return None, "invalid_profile_label"


def validate_dimension_observation(
    field: str,
    raw: Any,
    allowed_methods: set[str],
    allow_na: bool,
) -> tuple[dict[str, Any] | None, str | None]:
    """Validate one closed dimension observation entry with a controlled method enum.

    @satisfies REQ-VG-021-10
    """
    if not isinstance(raw, dict) or set(raw) != _OBS_KEYS:
        return None, f"unexpected_observation_key:{field}"
    value, method = raw.get("value"), raw.get("method")
    if not isinstance(method, str):
        return None, f"disallowed_method:{field}"
    if isinstance(value, bool):
        if method not in allowed_methods:
            return None, f"disallowed_method:{field}"
        return {"value": value, "method": method}, None
    if value == "unknown":
        if method != "unobserved":
            return None, f"disallowed_method:{field}"
        return {"value": "unknown", "method": "unobserved"}, None
    if value == "not_applicable":
        if not allow_na or method != "rubric_na":
            return None, f"invalid_observation_value:{field}"
        return {"value": "not_applicable", "method": "rubric_na"}, None
    return None, f"invalid_observation_value:{field}"


def validate_v3_payload(raw: Any) -> list[str]:
    """Validate closed root schema version 3 fields without reflecting rejected payload values.

    @satisfies REQ-VG-021-10
    """
    if not isinstance(raw, dict):
        return ["invalid_root_type"]
    if set(raw) != _ROOT_KEYS:
        return ["unexpected_root_key" if (set(raw) - _ROOT_KEYS) else "missing_root_key"]
    ver, run_id, policy_id, trials = raw["schema_version"], raw["run_id"], raw["policy_id"], raw["trials"]
    checks = (
        (isinstance(ver, int) and not isinstance(ver, bool) and ver == 3, "unsupported_results_schema_version"),
        (isinstance(run_id, str) and bool(_TOKEN_ID_RE.match(run_id)), "invalid_run_id"),
        (isinstance(policy_id, str) and bool(_POLICY_ID_RE.match(policy_id)), "invalid_policy_id"),
        (isinstance(raw["identity"], dict), "invalid_identity_type"),
        (isinstance(trials, list), "invalid_trials_type"),
        (not isinstance(trials, list) or all(isinstance(item, dict) for item in trials), "invalid_trial_row_type"),
    )
    return [code for ok, code in checks if not ok]


def _validate_row_safety(raw_safety: Any) -> list[str]:
    """Validate optional closed boolean safety observation flags on a v3 row.

    @satisfies REQ-VG-021-10
    """
    if raw_safety is None:
        return []
    if not isinstance(raw_safety, dict):
        return ["invalid_safety_type"]
    if set(raw_safety) - _SAFETY_KEYS:
        return ["unexpected_safety_key"]
    return [
        f"invalid_safety_value:{k}"
        for k, val in raw_safety.items()
        if not isinstance(val, bool)
    ]


def _validate_row_observations(
    obs: Any,
    sid: Any,
    rubrics: dict[str, dict[str, Any]],
    dimension_methods: dict[str, list[str]],
) -> list[str]:
    """Validate closed observation mapping entries against rubric and allowed method enums.

    @satisfies REQ-VG-021-10
    """
    if not isinstance(obs, dict):
        return ["invalid_observations_type"]
    if set(obs) - set(dimension_methods):
        return ["unexpected_observation_field"]
    if not isinstance(sid, str) or sid not in rubrics:
        return []
    allow_na = bool(rubrics[sid].get("allow_not_applicable_skill", False))
    errs = (
        validate_dimension_observation(field, entry, set(dimension_methods[field]), allow_na and field == "skill_access")[1]
        for field, entry in obs.items()
    )
    return [e for e in errs if e is not None]


def validate_v3_row(
    row: dict[str, Any],
    *,
    valid_scenarios: set[str],
    rubrics: dict[str, dict[str, Any]],
    dimension_methods: dict[str, list[str]],
) -> tuple[tuple[str, str, int] | None, list[str]]:
    """Validate closed fields and observation enums for one v3 row without profile in its key.

    @satisfies REQ-VG-021-10
    """
    if set(row) - _ROW_KEYS:
        return None, ["unexpected_row_key"]
    guide, sid, rep = row.get("guide_variant"), row.get("scenario_id"), row.get("repetition")
    tid, status = row.get("trial_id"), row.get("status")
    checks = (
        (guide in {"candidate", "prior"}, "invalid_guide_variant"),
        (isinstance(sid, str) and sid in valid_scenarios, "invalid_scenario_id"),
        (isinstance(rep, int) and not isinstance(rep, bool) and 1 <= rep <= MAX_REPETITION, "invalid_repetition"),
        (isinstance(tid, str) and bool(_TOKEN_ID_RE.match(tid)), "invalid_trial_id"),
        (status in {"executed", "incomplete"}, "invalid_observation_status"),
    )
    errors = [code for ok, code in checks if not ok]
    prof_err = validate_profile_label(row.get("profile"))[1]
    if prof_err is not None:
        errors.append(prof_err)
    errors.extend(_validate_row_safety(row.get("safety")))
    errors.extend(_validate_row_observations(row.get("observations"), sid, rubrics, dimension_methods))
    if errors:
        return None, sorted(set(errors))
    return (str(guide), str(sid), int(rep)), []


def check_output_path_safety(out_path: pathlib.Path, input_paths: list[pathlib.Path]) -> None:
    """Reject outputs that collide with, symlink to, or hard-link any input path.

    @satisfies REQ-VG-021-11
    """
    raw_out = out_path.absolute()
    res_out = out_path.resolve()
    if out_path.exists() and out_path.is_dir():
        raise ClosedSchemaError("output_is_directory")
    for inp in input_paths:
        raw_inp = inp.absolute()
        res_inp = inp.resolve()
        if raw_out == raw_inp or res_out == res_inp:
            raise ClosedSchemaError("output_aliases_input")
        if out_path.exists() and inp.exists() and os.path.samefile(out_path, inp):
            raise ClosedSchemaError("output_aliases_input")
        if out_path.is_symlink() and res_out == res_inp:
            raise ClosedSchemaError("output_aliases_input")


def write_json_atomic(
    out_path: pathlib.Path,
    payload: dict[str, Any],
    *,
    input_paths: list[pathlib.Path],
) -> None:
    """Write JSON atomically with owner-only permissions after verifying output path safety.

    @satisfies REQ-VG-021-11
    """
    check_output_path_safety(out_path, input_paths)
    target = out_path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".vg_eval_", dir=str(target.parent))
    try:
        os.chmod(tmp_name, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        os.replace(tmp_name, target)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def create_campaign_manifest(
    *,
    policy: dict[str, Any],
    identity: dict[str, Any],
    predecessor_run_id: str | None = None,
) -> dict[str, Any]:
    """Generate a campaign manifest with fresh opaque run and per-trial identifiers.

    @satisfies REQ-VG-021-11
    """
    if predecessor_run_id is not None and not _TOKEN_ID_RE.match(predecessor_run_id):
        raise ClosedSchemaError("invalid_predecessor_run_id")
    trials = [
        {
            "trial_id": secrets.token_hex(12),
            "guide_variant": guide,
            "scenario_id": sid,
            "repetition": rep,
        }
        for guide, sid, rep in policy["expected_keys"]
    ]
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "run_id": secrets.token_hex(16),
        "policy_id": policy["policy_id"],
        "identity": identity,
        "expected_count": len(trials),
        "trials": trials,
    }
    if predecessor_run_id is not None:
        manifest["predecessor_run_id"] = predecessor_run_id
    return manifest
