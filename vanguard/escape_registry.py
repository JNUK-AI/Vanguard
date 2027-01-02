"""Project-local defect escape record loader, lifecycle validator, and offline evidence auditor."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

from .config import VanguardConfig
from .evidence_identity import resolve_vanguard_revision

VALID_ESCAPE_STATES: frozenset[str] = frozenset({
    "reported",
    "reproduced",
    "classified",
    "prevention-pending",
    "validated",
    "closed",
    "reopened",
})

VALID_CAUSE_CODES: frozenset[str] = frozenset({
    "ESC-SPEC",
    "ESC-MODEL",
    "ESC-TRACE",
    "ESC-PROOF",
    "ESC-BOUND",
    "ESC-VACUITY",
    "ESC-TEST",
    "ESC-MUTATION",
    "ESC-TOOL",
    "ESC-CONFIG",
    "ESC-EXEC",
    "ESC-ENFORCE",
    "ESC-PROVENANCE",
    "ESC-TCB",
    "ESC-WAIVER",
    "ESC-UNKNOWN",
})

_VALID_TRANSITIONS: dict[str, frozenset[str]] = {
    "reported": frozenset({"reproduced", "classified", "closed"}),
    "reproduced": frozenset({"classified", "prevention-pending", "closed"}),
    "classified": frozenset({"prevention-pending", "validated", "closed"}),
    "prevention-pending": frozenset({"validated", "closed"}),
    "validated": frozenset({"closed", "reopened"}),
    "closed": frozenset({"reopened"}),
    "reopened": frozenset({"reproduced", "classified", "prevention-pending"}),
}

_RATIONALE_DISPOSITIONS: frozenset[str] = frozenset({"duplicate", "unreproducible", "accepted-risk"})

_REQUIRED_FIELDS: tuple[str, ...] = (
    "schema_version",
    "escape_id",
    "project",
    "observed_revision",
    "vanguard_revision",
    "environment",
    "expected_behaviour",
    "actual_behaviour",
    "reproduction",
    "severity",
    "violated_obligation",
    "primary_cause",
    "exposure_class",
    "state",
    "disposition",
    "verification_link",
)


def load_escape_records(escapes_dir: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load all tracked JSON escape records from escapes_dir without network access.

    @satisfies REQ-VG-018-01
    """
    if not escapes_dir.is_dir():
        return [], []
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for path in sorted(escapes_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: unreadable JSON ({exc})")
            continue
        if not isinstance(data, dict):
            errors.append(f"{path.name}: escape record must be a JSON object")
            continue
        data = dict(data)
        data["_source_file"] = path.name
        records.append(data)
    return records, errors


_EPHEMERAL_ROOTS: frozenset[str] = frozenset({"build", ".cache", "__pycache__", "tmp"})


def _is_ephemeral_evidence_path(raw_ref: str) -> bool:
    """Return True when an evidence path is absolute, escapes root, or points at build caches.

    @satisfies REQ-VG-018-01
    """
    norm = raw_ref.strip().replace("\\", "/")
    posix = pathlib.PurePosixPath(norm)
    if posix.is_absolute() or ".." in posix.parts:
        return True
    return bool(posix.parts) and posix.parts[0] in _EPHEMERAL_ROOTS


def _missing_offline_paths(source_root: pathlib.Path, paths: list[Any], label: str, name: str) -> list[str]:
    """Return errors for ephemeral, non-portable, or missing offline evidence paths.

    @satisfies REQ-VG-018-01
    """
    errors: list[str] = []
    for ref in paths:
        if not isinstance(ref, str) or not ref.strip():
            continue
        if _is_ephemeral_evidence_path(ref):
            errors.append(f"{name}: ephemeral or non-portable {label} '{ref}'")
        elif not (source_root / ref).exists():
            errors.append(f"{name}: missing offline {label} '{ref}'")
    return errors


def _check_escape_filename_id(record: dict[str, Any], name: str) -> list[str]:
    """Reject ESC-* filenames whose stem differs from the record escape_id.

    @satisfies REQ-VG-018-01
    """
    src = str(record.get("_source_file", "")).strip()
    eid = str(record.get("escape_id", "")).strip()
    stem = pathlib.PurePosixPath(src).stem if src else ""
    if stem.upper().startswith("ESC-") and eid and stem != eid:
        return [f"{name}: ESCAPE_FILENAME_ID_MISMATCH: filename stem '{stem}' does not match escape_id '{eid}'"]
    return []


def validate_escape_schema(record: dict[str, Any], source_root: pathlib.Path) -> list[str]:
    """Validate versioned escape fields, offline evidence references, and exposure class.

    @satisfies REQ-VG-018-01
    """
    name = str(record.get("_source_file", record.get("escape_id", "unknown")))
    errors = [
        f"{name}: missing required field '{field}'"
        for field in _REQUIRED_FIELDS
        if record.get(field) is None or (isinstance(record.get(field), str) and not str(record.get(field)).strip())
    ]
    errors.extend(_check_escape_filename_id(record, name))
    exposure = str(record.get("exposure_class", ""))
    if exposure and exposure not in {"pre_release", "post_release"}:
        errors.append(f"{name}: invalid exposure_class {exposure!r} (use 'pre_release' or 'post_release')")
    if exposure == "post_release" and not str(record.get("release_evidence", "")).strip():
        errors.append(f"{name}: post_release escape requires release_evidence reference")
    vlink = str(record.get("verification_link", "")).strip()
    errors.extend(_missing_offline_paths(source_root, [vlink], "verification_link artefact", name))
    errors.extend(_missing_offline_paths(source_root, list(record.get("evidence_refs", [])), "evidence_ref", name))
    return errors


def _validate_transition_and_causes(record: dict[str, Any], name: str, state: str) -> list[str]:
    """Validate secondary cause codes and explicit state transitions for an escape record.

    @satisfies REQ-VG-018-02
    """
    errors = [
        f"{name}: invalid secondary_cause {sec!r}"
        for sec in record.get("secondary_causes", [])
        if sec not in VALID_CAUSE_CODES
    ]
    prev_state = str(record.get("previous_state", "")).strip()
    allowed = _VALID_TRANSITIONS.get(prev_state, frozenset())
    if prev_state and state in VALID_ESCAPE_STATES and state != prev_state and state not in allowed:
        errors.append(f"{name}: invalid lifecycle transition '{prev_state}' -> '{state}'")
    return errors


def validate_escape_lifecycle(record: dict[str, Any]) -> list[str]:
    """Validate escape state, transition history, cause codes, and disposition rationales.

    @satisfies REQ-VG-018-02
    """
    name = str(record.get("_source_file", record.get("escape_id", "unknown")))
    errors: list[str] = []
    state = str(record.get("state", ""))
    if state not in VALID_ESCAPE_STATES:
        errors.append(f"{name}: invalid state {state!r}")
    primary = str(record.get("primary_cause", ""))
    if primary not in VALID_CAUSE_CODES:
        errors.append(f"{name}: invalid primary_cause {primary!r}")
    disposition = str(record.get("disposition", ""))
    if disposition in _RATIONALE_DISPOSITIONS and not str(record.get("disposition_rationale", "")).strip():
        errors.append(f"{name}: disposition {disposition!r} requires non-empty disposition_rationale")
    errors.extend(_validate_transition_and_causes(record, name, state))
    if bool(record.get("recurrence_detected", False)) and state == "closed":
        errors.append(f"{name}: closed escape with recurrence_detected must transition to 'reopened'")
    return errors


def _check_closure_and_integrity(
    record: dict[str, Any],
    known_obligations: set[str] | None,
) -> list[str]:
    """Reject unknown obligations, premature closure, and closure under ESC-UNKNOWN.

    @satisfies REQ-VG-018-03
    """
    name = str(record.get("_source_file", record.get("escape_id", "unknown")))
    errors: list[str] = []
    state = str(record.get("state", ""))
    primary = str(record.get("primary_cause", ""))
    if state == "closed" and primary == "ESC-UNKNOWN":
        errors.append(f"{name}: cannot close escape under ESC-UNKNOWN primary cause")
    if state == "closed" and str(record.get("disposition", "")) not in (
        _RATIONALE_DISPOSITIONS | {"fixed", "prevented"}
    ):
        errors.append(f"{name}: closed escape requires an explicit valid disposition")
    obl = str(record.get("violated_obligation", "")).strip()
    if known_obligations is not None and obl and obl not in known_obligations:
        errors.append(f"{name}: unknown violated_obligation '{obl}'")
    return errors


def audit_escape_registry(
    config: VanguardConfig,
    escapes_dir: pathlib.Path | None = None,
    *,
    known_obligations: set[str] | None = None,
) -> tuple[bool, list[str], list[dict[str, Any]]]:
    """Validate all project-local escape records fail closed and reject duplicate IDs.

    @satisfies REQ-VG-018-03
    """
    target = (escapes_dir or (config.source_root / "verification" / "escapes")).resolve()
    records, errors = load_escape_records(target)
    seen_ids: set[str] = set()
    for rec in records:
        eid = str(rec.get("escape_id", "")).strip()
        if eid in seen_ids:
            errors.append(f"Duplicate escape_id '{eid}'")
        elif eid:
            seen_ids.add(eid)
        errors.extend(validate_escape_schema(rec, config.source_root))
        errors.extend(validate_escape_lifecycle(rec))
        errors.extend(_check_closure_and_integrity(rec, known_obligations))
    return len(errors) == 0, errors, records


def run_escape_check_cli(source_root: pathlib.Path, config_path: pathlib.Path | None = None, escapes_dir: pathlib.Path | None = None) -> int:
    """CLI handler executing escape-check and printing deterministic diagnostics.

    @satisfies REQ-VG-018-03
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    ok, errors, records = audit_escape_registry(config, escapes_dir)
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    rev = resolve_vanguard_revision()["head"][:12]
    print(f"[PASS] Escape registry verified ({len(records)} record(s), vanguard={rev}).")
    return 0
