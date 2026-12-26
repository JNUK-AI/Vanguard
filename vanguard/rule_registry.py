"""Machine-readable verification rule registry loader, namespace auditor, and lifecycle validator."""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .escape_registry import audit_escape_registry

VALID_RULE_STATUSES: frozenset[str] = frozenset({
    "proposed",
    "experimental",
    "advisory",
    "enforced",
    "deprecated",
    "retired",
})

_VALID_RULE_TRANSITIONS: dict[str, frozenset[str]] = {
    "proposed": frozenset({"experimental", "advisory", "retired"}),
    "experimental": frozenset({"advisory", "enforced", "deprecated", "retired"}),
    "advisory": frozenset({"enforced", "experimental", "deprecated", "retired"}),
    "enforced": frozenset({"advisory", "deprecated", "retired"}),
    "deprecated": frozenset({"retired", "advisory"}),
    "retired": frozenset(),
}

_REQUIRED_RULE_FIELDS: tuple[str, ...] = (
    "rule_id",
    "purpose",
    "severity",
    "applicability",
    "owner",
    "implementation",
    "requirements",
    "limitations",
    "status",
    "origin",
)

_REQ_ID_RE = re.compile(r"^REQ-[A-Z0-9]+-\d+(?:-\d+)?$")
_ESC_ID_RE = re.compile(r"^ESC-\d{4}-\d+$")


def load_rule_registry(registry_path: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load the JSON verification rule registry and return (rules, errors).

    @satisfies REQ-VG-018-04
    """
    if not registry_path.is_file():
        return [], [f"Missing rule registry: {registry_path.name}"]
    try:
        data = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"Unreadable rule registry JSON: {exc}"]
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        return [], ["Rule registry must be a JSON object with a 'rules' list."]
    errors: list[str] = []
    rules: list[dict[str, Any]] = []
    for idx, entry in enumerate(data["rules"]):
        if not isinstance(entry, dict):
            errors.append(f"rules[{idx}]: entry must be a JSON object")
            continue
        for field in _REQUIRED_RULE_FIELDS:
            val = entry.get(field)
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"rules[{idx}]: missing required field '{field}'")
        rules.append(entry)
    return rules, errors


def check_namespace_disjointness(
    rules: list[dict[str, Any]],
    req_ids: set[str],
    escape_ids: set[str],
) -> list[str]:
    """Ensure rule identifiers remain strictly disjoint from requirement and escape namespaces.

    @satisfies REQ-VG-018-05
    """
    errors: list[str] = []
    for rule in rules:
        rid = str(rule.get("rule_id", "")).strip()
        if not rid:
            continue
        if _REQ_ID_RE.match(rid) or rid in req_ids:
            errors.append(f"Rule ID '{rid}' collides with requirement namespace")
        if _ESC_ID_RE.match(rid) or rid in escape_ids:
            errors.append(f"Rule ID '{rid}' collides with escape namespace")
    return errors


def discover_fixture_counts(source_root: pathlib.Path, rule: dict[str, Any]) -> dict[str, int]:
    """Derive fixture counts dynamically from declared existing fixture paths.

    @satisfies REQ-VG-018-05
    """
    pos = [p for p in rule.get("positive_fixtures", []) if isinstance(p, str) and (source_root / p).exists()]
    neg = [p for p in rule.get("negative_fixtures", []) if isinstance(p, str) and (source_root / p).exists()]
    return {"positive": len(pos), "negative": len(neg)}


def verify_bidirectional_links(
    source_root: pathlib.Path,
    rules: list[dict[str, Any]],
    req_ids: set[str],
    escape_ids: set[str],
) -> list[str]:
    """Verify every rule links to existing implementations, requirements, and escape records.

    @satisfies REQ-VG-018-05
    """
    errors: list[str] = []
    for rule in rules:
        rid = str(rule.get("rule_id", "unknown"))
        impl = str(rule.get("implementation", "")).strip()
        if impl and not (source_root / impl).exists():
            errors.append(f"{rid}: missing implementation file '{impl}'")
        for req in rule.get("requirements", []):
            if req_ids and req not in req_ids:
                errors.append(f"{rid}: references unknown requirement '{req}'")
        for esc in rule.get("escapes", []):
            if escape_ids and esc not in escape_ids:
                errors.append(f"{rid}: references unknown escape '{esc}'")
    return errors


def _validate_single_rule_lifecycle(
    source_root: pathlib.Path,
    rule: dict[str, Any],
    rid: str,
    allowed_owners: set[str] | None,
) -> list[str]:
    """Check owner allowlist, valid lifecycle state, transitions, and enforced fixtures.

    @satisfies REQ-VG-018-06
    """
    errors: list[str] = []
    owner = str(rule.get("owner", "")).strip()
    if allowed_owners is not None and owner and owner not in allowed_owners:
        errors.append(f"{rid}: unknown owner '{owner}'")
    status = str(rule.get("status", ""))
    if status not in VALID_RULE_STATUSES:
        errors.append(f"{rid}: invalid rule status {status!r}")
    prev = str(rule.get("previous_status", "")).strip()
    allowed = _VALID_RULE_TRANSITIONS.get(prev, frozenset())
    if prev and status in VALID_RULE_STATUSES and status != prev and status not in allowed:
        errors.append(f"{rid}: invalid rule transition '{prev}' -> '{status}'")
    if status == "enforced":
        counts = discover_fixture_counts(source_root, rule)
        if counts["positive"] < 1 or counts["negative"] < 1:
            errors.append(f"{rid}: enforced rule requires at least 1 positive and 1 negative fixture")
    return errors


def validate_rule_transitions(
    source_root: pathlib.Path,
    rules: list[dict[str, Any]],
    allowed_owners: set[str] | None = None,
) -> list[str]:
    """Reject duplicate rule IDs, unknown owners, invalid transitions, and unverified promotions.

    @satisfies REQ-VG-018-06
    """
    errors: list[str] = []
    seen_ids: set[str] = set()
    for rule in rules:
        rid = str(rule.get("rule_id", "")).strip()
        if rid in seen_ids:
            errors.append(f"Duplicate rule_id '{rid}'")
        elif rid:
            seen_ids.add(rid)
        errors.extend(_validate_single_rule_lifecycle(source_root, rule, rid, allowed_owners))
    return errors


def _collect_repo_req_ids(config: VanguardConfig) -> set[str]:
    """Collect requirement identifiers declared under configured SysML roots.

    @satisfies REQ-VG-018-05
    """
    req_ids: set[str] = set()
    pat = re.compile(r"requirement\s+def\s+<'([A-Za-z0-9_-]+)'>")
    for rel in config.sysml.get("roots", ["models/sysml"]):
        base = config.source_root / str(rel)
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.sysml")):
            req_ids.update(pat.findall(f.read_text(encoding="utf-8", errors="replace")))
    return req_ids


def audit_rule_registry(
    config: VanguardConfig,
    registry_path: pathlib.Path | None = None,
    *,
    allowed_owners: set[str] | None = None,
) -> tuple[bool, list[str], list[dict[str, Any]]]:
    """Run complete schema, namespace, bidirectional link, and lifecycle audits on rule registry.

    @satisfies REQ-VG-018-06
    """
    target = (registry_path or (config.source_root / "verification" / "rules" / "registry.json")).resolve()
    rules, errors = load_rule_registry(target)
    if errors and not rules:
        return False, errors, []
    req_ids = _collect_repo_req_ids(config)
    _, _, escapes = audit_escape_registry(config)
    escape_ids = {str(e.get("escape_id", "")) for e in escapes if e.get("escape_id")}
    errors.extend(check_namespace_disjointness(rules, req_ids, escape_ids))
    errors.extend(verify_bidirectional_links(config.source_root, rules, req_ids, escape_ids))
    errors.extend(validate_rule_transitions(config.source_root, rules, allowed_owners))
    return len(errors) == 0, errors, rules


def run_rule_audit_cli(source_root: pathlib.Path, config_path: pathlib.Path | None = None, registry_path: pathlib.Path | None = None) -> int:
    """CLI handler executing rule-audit and printing deterministic diagnostics.

    @satisfies REQ-VG-018-06
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    ok, errors, rules = audit_rule_registry(config, registry_path)
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Rule registry verified ({len(rules)} rule(s)).")
    return 0
