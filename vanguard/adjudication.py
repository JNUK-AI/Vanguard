"""Finding adjudication loader, validator, and strict unresolved-item partitioner."""

from __future__ import annotations

import datetime
import json
import pathlib
from typing import Any

VALID_ADJUDICATIONS: frozenset[str] = frozenset({
    "confirmed_defect",
    "false_positive",
    "duplicate",
    "intended_exception",
    "unresolved",
})

_REQUIRED_FIELDS: tuple[str, ...] = (
    "finding_id",
    "rule_id",
    "adjudication",
    "reviewer",
    "evidence",
    "vanguard_version",
    "date",
)


def _is_iso_date(value: str) -> bool:
    """Return True when value is a valid ISO YYYY-MM-DD calendar date.

    @satisfies REQ-VG-019-03
    """
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10


def load_adjudications(path: pathlib.Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load structured JSON finding adjudications without mutating source files.

    @satisfies REQ-VG-019-03
    """
    if not path.is_file():
        return [], [f"Missing adjudication file: {path.name}"]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"Unreadable adjudication JSON: {exc}"]
    entries = data.get("adjudications") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        return [], ["Adjudications must be a JSON list or an object with 'adjudications'."]
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            errors.append(f"adjudications[{idx}]: entry must be a JSON object")
            continue
        records.append(item)
    return records, errors


def validate_adjudication_record(record: dict[str, Any]) -> list[str]:
    """Validate reviewer, evidence, version, ISO date, and distinct adjudication class.

    @satisfies REQ-VG-019-03
    """
    fid = str(record.get("finding_id", "unknown"))
    errors = [
        f"{fid}: missing required field '{field}'"
        for field in _REQUIRED_FIELDS
        if not isinstance(record.get(field), str) or not str(record.get(field)).strip()
    ]
    adj = str(record.get("adjudication", ""))
    if adj and adj not in VALID_ADJUDICATIONS:
        errors.append(f"{fid}: invalid adjudication '{adj}'")
    date_val = str(record.get("date", "")).strip()
    if date_val and not _is_iso_date(date_val):
        errors.append(f"{fid}: date '{date_val}' must use ISO format YYYY-MM-DD")
    if adj == "false_positive" and not str(record.get("counterexample_preserved", "")).strip():
        errors.append(f"{fid}: false_positive adjudication requires counterexample_preserved reference")
    return errors


def partition_adjudicated_findings(
    records: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Partition findings by adjudication class while keeping unresolved items separate.

    @satisfies REQ-VG-019-03
    """
    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in sorted(VALID_ADJUDICATIONS)}
    seen_ids: set[str] = set()
    for rec in records:
        fid = str(rec.get("finding_id", "")).strip()
        if fid and fid in seen_ids:
            continue
        if fid:
            seen_ids.add(fid)
        adj = str(rec.get("adjudication", "unresolved"))
        target = adj if adj in VALID_ADJUDICATIONS else "unresolved"
        buckets[target].append(rec)
    return buckets
