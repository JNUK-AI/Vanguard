"""Neutral qualification policy loader, campaign manifest validator, and independent identity checks."""

from __future__ import annotations

import hashlib
import pathlib
import re
from typing import Any

from .config import VANGUARD_ROOT
from .evidence_identity import resolve_vanguard_revision
from .incident_eval_evidence import ClosedSchemaError, MAX_REPETITION, parse_closed_json
from .incident_routing import COORDINATOR_SKILL

EVALUATOR_VERSION: str = "3.0.0"
POLICY_SCHEMA_VERSION: int = 2
RESULT_SCHEMA_VERSION: int = 3
REPORT_SCHEMA_VERSION: int = 3
CANONICAL_POLICY_ID: str = "incident-candidate-neutral-v2"
MAX_TOTAL_TRIALS: int = 500
_DEFAULT_CORPUS_DIR = VANGUARD_ROOT / "tests" / "incident_scenarios"
_POLICY_KEYS: frozenset[str] = frozenset({"schema_version", "policy_id", "guide_variant", "scenarios", "repetitions"})
_MANIFEST_KEYS: frozenset[str] = frozenset({"schema_version", "run_id", "policy_id", "identity", "expected_count", "trials"})
_MANIFEST_OPT_KEYS: frozenset[str] = frozenset({"predecessor_run_id"})
_MANIFEST_ROW_KEYS: frozenset[str] = frozenset({"trial_id", "guide_variant", "scenario_id", "repetition"})
_POLICY_ID_RE = re.compile(r"^[a-zA-Z0-9._-]{1,64}$")
_TOKEN_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,64}$")
_REQUIRED_IDENTITY_KEYS: tuple[str, ...] = (
    "evaluator_version",
    "policy_schema_version",
    "result_schema_version",
    "vanguard_head",
    "agents_md_sha256",
    "template_agents_sha256",
    "coordinator_skill_sha256",
    "coordinator_refs_sha256",
    "evaluator_code_sha256",
    "scenarios_sha256",
    "rubrics_sha256",
    "policy_sha256",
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


def _validate_policy_scenarios(scenarios: Any, reps_cfg: Any, guide: Any) -> list[str]:
    """Validate unique scenario identifiers, guide variant, and repetition overrides.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(scenarios, list) or not scenarios or not isinstance(reps_cfg, dict):
        raise ClosedSchemaError("invalid_policy_fields")
    if guide not in {"candidate", "prior"} or len(set(scenarios)) != len(scenarios):
        raise ClosedSchemaError("invalid_policy_fields")
    if any(not isinstance(s, str) or not s for s in scenarios):
        raise ClosedSchemaError("invalid_policy_fields")
    if set(reps_cfg) - set(scenarios) - {"default"}:
        raise ClosedSchemaError("unknown_repetition_override")
    return sorted(scenarios)


def _validate_policy_spec(data: Any) -> tuple[list[str], str, dict[str, Any]]:
    """Validate closed neutral policy schema version 2 fields and bounds.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(data, dict) or set(data) != _POLICY_KEYS:
        raise ClosedSchemaError("invalid_policy_schema")
    ver, pol_id = data["schema_version"], data["policy_id"]
    if not (is_strict_pos_int(ver) and ver == POLICY_SCHEMA_VERSION):
        raise ClosedSchemaError("unsupported_policy_schema_version")
    if not (isinstance(pol_id, str) and _POLICY_ID_RE.match(pol_id)):
        raise ClosedSchemaError("invalid_policy_id")
    scenarios = _validate_policy_scenarios(data["scenarios"], data["repetitions"], data["guide_variant"])
    default_rep = data["repetitions"].get("default", 1)
    if not is_strict_pos_int(default_rep) or default_rep > MAX_REPETITION:
        raise ClosedSchemaError("invalid_repetition_count")
    return scenarios, str(data["guide_variant"]), data["repetitions"]


def load_qualification_policy(
    corpus_dir: pathlib.Path | None = None,
    policy_path: pathlib.Path | None = None,
    *,
    rubrics: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Load a closed neutral policy file and expand unique 3-tuple expected trial keys.

    @satisfies REQ-VG-021-09
    """
    base = (corpus_dir or _DEFAULT_CORPUS_DIR).resolve()
    target = (policy_path or (base / "qualification_policy.json")).resolve()
    if not target.is_file():
        raise ClosedSchemaError("missing_policy_file")
    raw_bytes = target.read_bytes()
    data = parse_closed_json(raw_bytes)
    scenarios, guide, reps_cfg = _validate_policy_spec(data)
    if rubrics is not None and not set(scenarios).issubset(set(rubrics)):
        raise ClosedSchemaError("policy_scenario_missing_rubric")
    default_rep = reps_cfg.get("default", 1)
    expected_keys: list[tuple[str, str, int]] = []
    for sid in scenarios:
        rep_count = reps_cfg.get(sid, default_rep)
        if not is_strict_pos_int(rep_count) or rep_count > MAX_REPETITION:
            raise ClosedSchemaError("invalid_repetition_count")
        expected_keys.extend((guide, sid, rep) for rep in range(1, rep_count + 1))
        if len(expected_keys) > MAX_TOTAL_TRIALS:
            raise ClosedSchemaError("policy_trial_limit_exceeded")
    return {
        "schema_version": POLICY_SCHEMA_VERSION,
        "policy_id": str(data["policy_id"]),
        "guide_variant": guide,
        "scenarios": scenarios,
        "expected_keys": sorted(expected_keys),
        "expected_count": len(expected_keys),
        "policy_sha256": hashlib.sha256(raw_bytes).hexdigest(),
    }


def _hash_paths(paths: list[pathlib.Path]) -> str:
    """Compute a deterministic aggregate SHA-256 digest over ordered material input files.

    @satisfies REQ-VG-021-12
    """
    if not paths or any(not p.is_file() for p in paths):
        return "MISSING"
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.name):
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def compute_qualification_identity(
    source_root: pathlib.Path,
    corpus_dir: pathlib.Path | None = None,
    policy_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Compute SHA-256 identity digests over evaluator code, guide, skill, corpus, rubric, and policy.

    @satisfies REQ-VG-021-12
    """
    root = source_root.resolve()
    base = (corpus_dir or (root / "tests" / "incident_scenarios")).resolve()
    pol = (policy_path or (base / "qualification_policy.json")).resolve()
    skill_dir = root / ".agents" / "skills" / COORDINATOR_SKILL
    refs_dir = skill_dir / "references"
    ref_files = sorted(refs_dir.glob("*.md")) if refs_dir.is_dir() else []
    eval_files = [
        root / "vanguard" / "incident_eval.py",
        root / "vanguard" / "incident_eval_policy.py",
        root / "vanguard" / "incident_eval_evidence.py",
    ]
    single_targets = {
        "agents_md_sha256": root / "AGENTS.md",
        "template_agents_sha256": root / "templates" / "AGENTS.md.in",
        "coordinator_skill_sha256": skill_dir / "SKILL.md",
        "scenarios_sha256": base / "scenarios.json",
        "rubrics_sha256": base / "rubrics.json",
        "policy_sha256": pol,
    }
    digests = {
        key: hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "MISSING"
        for key, path in single_targets.items()
    }
    digests["coordinator_refs_sha256"] = _hash_paths(ref_files)
    digests["evaluator_code_sha256"] = _hash_paths(eval_files)
    rev = resolve_vanguard_revision(root)
    return {
        "evaluator_version": EVALUATOR_VERSION,
        "policy_schema_version": POLICY_SCHEMA_VERSION,
        "result_schema_version": RESULT_SCHEMA_VERSION,
        "vanguard_head": rev["head"],
        "vanguard_dirty": bool(rev["dirty"]),
        **digests,
    }


def _is_missing_digest(val: Any) -> bool:
    """Return True when an identity field is absent, empty, or marked MISSING.

    @satisfies REQ-VG-021-12
    """
    return val in (None, "", "MISSING")


def verify_qualification_identity(
    actual_identity: Any,
    expected_identity: Any,
    *,
    local_reference: dict[str, Any] | None = None,
) -> list[str]:
    """Verify complete actual and expected identities against an independent local reference.

    @satisfies REQ-VG-021-12
    """
    if not isinstance(actual_identity, dict):
        return ["missing_identity"]
    if not isinstance(expected_identity, dict):
        return ["incomplete_expected_identity"]
    errors: list[str] = []
    for key in _REQUIRED_IDENTITY_KEYS:
        exp_val, act_val = expected_identity.get(key), actual_identity.get(key)
        if _is_missing_digest(exp_val):
            errors.append(f"incomplete_expected_identity:{key}")
            continue
        ref_val = local_reference.get(key) if local_reference is not None else exp_val
        checks = (
            (local_reference is None or not _is_missing_digest(ref_val), f"missing_material_input:{key}"),
            (local_reference is None or _is_missing_digest(ref_val) or exp_val == ref_val, f"expected_identity_mismatch:{key}"),
            (not _is_missing_digest(act_val), f"missing_identity_field:{key}"),
            (_is_missing_digest(act_val) or act_val == exp_val, f"identity_mismatch:{key}"),
        )
        errors.extend(code for ok, code in checks if not ok)
    return sorted(set(errors))


def is_canonical_qualification_inputs(
    source_root: pathlib.Path,
    corpus_dir: pathlib.Path | None,
    policy_path: pathlib.Path | None,
    policy: dict[str, Any],
) -> bool:
    """Return True only when corpus, policy, and guide match the canonical candidate snapshot.

    @satisfies REQ-VG-021-12
    """
    root = source_root.resolve()
    canon_corpus = (root / "tests" / "incident_scenarios").resolve()
    eff_corpus = (corpus_dir or canon_corpus).resolve()
    eff_policy = (policy_path or (eff_corpus / "qualification_policy.json")).resolve()
    canon_policy = (canon_corpus / "qualification_policy.json").resolve()
    return (
        eff_corpus == canon_corpus
        and eff_policy == canon_policy
        and policy.get("policy_id") == CANONICAL_POLICY_ID
        and policy.get("guide_variant") == "candidate"
    )


def _extract_issued_trials(manifest_raw: dict[str, Any], expected_count: int) -> tuple[dict[str, tuple[str, str, int]], list[str]]:
    """Index unique issued trial IDs from a campaign manifest.

    @satisfies REQ-VG-021-09
    """
    m_trials = manifest_raw.get("trials")
    if not isinstance(m_trials, list) or len(m_trials) != expected_count:
        return {}, ["manifest_trial_count_mismatch"]
    issued: dict[str, tuple[str, str, int]] = {}
    for entry in m_trials:
        if not isinstance(entry, dict) or set(entry) != _MANIFEST_ROW_KEYS:
            return {}, ["invalid_manifest_trial_entry"]
        tid = entry["trial_id"]
        if not isinstance(tid, str) or tid in issued:
            return {}, ["duplicate_manifest_trial_id"]
        issued[tid] = (str(entry["guide_variant"]), str(entry["scenario_id"]), int(entry["repetition"]))
    return issued, []


def _check_results_against_issued(raw_results: Any, run_id: str, issued: dict[str, tuple[str, str, int]]) -> list[str]:
    """Verify submitted results carry the campaign run_id and matching issued trial_ids.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(raw_results, dict):
        return []
    errors = ["run_id_manifest_mismatch"] if raw_results.get("run_id") != run_id else []
    trials = raw_results.get("trials")
    if not isinstance(trials, list):
        return errors
    for row in (r for r in trials if isinstance(r, dict)):
        r_tid = row.get("trial_id")
        r_key = (row.get("guide_variant"), row.get("scenario_id"), row.get("repetition"))
        if not isinstance(r_tid, str) or r_tid not in issued:
            errors.append("unissued_trial_id")
        elif issued[r_tid] != r_key:
            errors.append("trial_id_key_mismatch")
    return errors


def validate_campaign_manifest(
    manifest_raw: Any,
    *,
    policy: dict[str, Any],
    local_identity: dict[str, Any],
    raw_results: Any,
) -> list[str]:
    """Bind campaign run_id, policy_id, identity, and unique issued trial_ids to submitted results.

    @satisfies REQ-VG-021-09
    """
    if not isinstance(manifest_raw, dict):
        return ["invalid_manifest_type"]
    keys = set(manifest_raw)
    valid_schema = (
        _MANIFEST_KEYS.issubset(keys)
        and not (keys - _MANIFEST_KEYS - _MANIFEST_OPT_KEYS)
        and manifest_raw.get("schema_version") == 1
        and isinstance(manifest_raw.get("run_id"), str)
    )
    if not valid_schema:
        return ["invalid_manifest_schema"]
    if not _TOKEN_ID_RE.match(manifest_raw["run_id"]):
        return ["invalid_manifest_run_id"]
    errors = ["manifest_policy_mismatch"] if manifest_raw.get("policy_id") != policy.get("policy_id") else []
    errors.extend(verify_qualification_identity(manifest_raw.get("identity"), local_identity))
    issued, m_errs = _extract_issued_trials(manifest_raw, int(policy.get("expected_count", 0)))
    errors.extend(m_errs)
    if issued:
        errors.extend(_check_results_against_issued(raw_results, manifest_raw["run_id"], issued))
    return sorted(set(errors))
