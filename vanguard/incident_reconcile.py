"""Investigation finding reconciliation and closure evidence checks reusing escape_registry."""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .escape_registry import audit_escape_registry

_REQ_DEF_RE = re.compile(r"requirement\s+def\s+<'([A-Za-z0-9_-]+)'>")
_REQUIRED_FINDING_FIELDS: tuple[str, ...] = (
    "finding_id",
    "severity",
    "evidence_status",
    "violated_obligation",
    "first_failed_layer",
    "owner",
    "project_action",
    "prevention_action",
    "next_check",
    "disposition",
)
_VALID_EVIDENCE_STATUSES: frozenset[str] = frozenset({"reported", "reproduced", "confirmed", "resolved"})


def collect_obligation_catalogue(config: VanguardConfig) -> set[str]:
    """Collect real requirement obligation identifiers declared beneath configured SysML roots.

    @satisfies REQ-VG-021-05
    """
    obligations: set[str] = set()
    for rel in config.sysml.get("roots", ["models/sysml"]):
        base = config.source_root / str(rel)
        if not base.is_dir():
            continue
        for sysml_file in sorted(base.rglob("*.sysml")):
            obligations.update(_REQ_DEF_RE.findall(sysml_file.read_text(encoding="utf-8", errors="replace")))
    return obligations


def load_investigation_manifest(manifest_path: pathlib.Path) -> tuple[dict[str, Any], list[str]]:
    """Load an investigation manifest JSON file and validate top-level schema keys.

    @satisfies REQ-VG-021-05
    """
    if not manifest_path.is_file():
        return {}, [f"Missing investigation manifest: {manifest_path}"]
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, [f"Unreadable investigation manifest JSON: {exc}"]
    if not isinstance(data, dict):
        return {}, ["Investigation manifest must be a JSON object"]
    findings = data.get("source_findings")
    if not isinstance(findings, list):
        return {}, ["Investigation manifest must contain a 'source_findings' list"]
    if not str(data.get("investigation_id", "")).strip():
        return {}, ["Investigation manifest missing 'investigation_id'"]
    return data, []


def _validate_single_finding_row(
    row: dict[str, Any],
    fid: str,
    catalogue: set[str],
    errors: list[str],
    unresolved_links: list[str],
) -> None:
    """Validate required fields, status, obligation, and cross-project link for one finding row.

    @satisfies REQ-VG-021-05
    """
    errors.extend(f"{fid}: missing required field '{f}'" for f in _REQUIRED_FINDING_FIELDS if not str(row.get(f, "")).strip())
    status = str(row.get("evidence_status", "")).strip()
    if status and status not in _VALID_EVIDENCE_STATUSES:
        errors.append(f"{fid}: invalid evidence_status '{status}'")
    obl = str(row.get("violated_obligation", "")).strip()
    if catalogue and obl and obl not in {"UNRESOLVED", "UNKNOWN"} and obl not in catalogue:
        errors.append(f"{fid}: unknown violated_obligation '{obl}'")
    link = row.get("cross_project_link")
    if isinstance(link, str) and link.strip():
        unresolved_links.append(f"{fid}: free-text cross-project origin '{link.strip()}' is unresolved")
    elif isinstance(link, dict):
        missing = [k for k in ("project", "revision", "escape_id") if not str(link.get(k, "")).strip()]
        if missing:
            errors.append(f"{fid}: cross_project_link missing keys {missing}")


def _validate_finding_rows(
    findings: list[dict[str, Any]],
    catalogue: set[str],
    errors: list[str],
    unresolved_links: list[str],
) -> tuple[set[str], dict[str, dict[str, Any]]]:
    """Validate individual finding rows and reject duplicate identifiers or non-object entries.

    @satisfies REQ-VG-021-05
    """
    seen_ids: set[str] = set()
    by_id: dict[str, dict[str, Any]] = {}
    for idx, row in enumerate(findings):
        if not isinstance(row, dict):
            errors.append(f"source_findings[{idx}]: entry must be a JSON object")
            continue
        fid = str(row.get("finding_id", "")).strip()
        if not fid:
            errors.append(f"source_findings[{idx}]: missing 'finding_id'")
            continue
        if fid in seen_ids:
            errors.append(f"Duplicate finding_id '{fid}' or duplicate disposition")
            continue
        seen_ids.add(fid)
        by_id[fid] = row
        _validate_single_finding_row(row, fid, catalogue, errors, unresolved_links)
    return seen_ids, by_id


def _check_duplicate_dispositions(manifest: dict[str, Any], errors: list[str]) -> None:
    """Reject duplicate disposition entries inside an investigation manifest.

    @satisfies REQ-VG-021-05
    """
    dispositions = manifest.get("dispositions")
    if not isinstance(dispositions, list):
        return
    seen: set[str] = set()
    for item in dispositions:
        dfid = str(item.get("finding_id", "")).strip() if isinstance(item, dict) else ""
        if dfid in seen:
            errors.append(f"Duplicate disposition entry for '{dfid}'")
        elif dfid:
            seen.add(dfid)


def _reconcile_cross_project_and_records(
    manifest: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    actual_ids: set[str],
    errors: list[str],
) -> None:
    """Reconcile source finding dispositions, duplicates, and expected escape record coverage.

    @satisfies REQ-VG-021-05
    """
    expected_ids = {str(e).strip() for e in manifest.get("expected_escape_ids", []) if str(e).strip()}
    declared_sources = {str(f).strip() for f in manifest.get("source_finding_ids", []) if str(f).strip()}
    errors.extend(f"Omitted source finding disposition for '{fid}'" for fid in sorted(declared_sources - set(by_id)))
    _check_duplicate_dispositions(manifest, errors)
    for fid, row in sorted(by_id.items()):
        dup = str(row.get("duplicate_of", "")).strip()
        if dup and dup not in by_id and dup not in actual_ids:
            errors.append(f"{fid}: duplicate_of target '{dup}' not found")
        if str(row.get("disposition", "")) == "duplicate" and not dup:
            errors.append(f"{fid}: duplicate disposition requires duplicate_of target")
        rec_ref = str(row.get("record_ref", "")).strip()
        if rec_ref.startswith("ESC-") and rec_ref not in actual_ids:
            errors.append(f"{fid}: persisted record_ref '{rec_ref}' missing from escape registry")
    if expected_ids and not actual_ids:
        errors.append("Empty escape registry cannot establish coverage for a non-empty investigation")
    errors.extend(f"Expected escape record '{e}' missing from escape registry" for e in sorted(expected_ids - actual_ids))


def reconcile_investigation_findings(
    config: VanguardConfig,
    manifest: dict[str, Any],
    *,
    escapes_dir: pathlib.Path | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Reconcile investigation findings against escape records, obligations, and closure evidence.

    @satisfies REQ-VG-021-05
    """
    catalogue = collect_obligation_catalogue(config)
    esc_ok, esc_errors, records = audit_escape_registry(
        config,
        escapes_dir,
        known_obligations=catalogue or None,
    )
    errors: list[str] = list(esc_errors) if not esc_ok else []
    unresolved_links: list[str] = []
    seen_ids, by_id = _validate_finding_rows(manifest.get("source_findings", []), catalogue, errors, unresolved_links)
    actual_ids = {str(r.get("escape_id", "")).strip() for r in records if str(r.get("escape_id", "")).strip()}
    _reconcile_cross_project_and_records(manifest, by_id, actual_ids, errors)
    for rec in records:
        errors.extend(validate_escape_closure_evidence(rec, config.source_root))
    summary = {
        "investigation_id": str(manifest.get("investigation_id", "")),
        "finding_count": len(seen_ids),
        "escape_record_count": len(actual_ids),
        "unresolved_cross_project_links": unresolved_links,
        "actual_escape_ids": sorted(actual_ids),
    }
    return len(errors) == 0, errors, summary


def _check_fixed_or_prevented(record: dict[str, Any], source_root: pathlib.Path, name: str) -> list[str]:
    """Verify fixed or prevented escapes carry reproduction, correction, and regression evidence.

    @satisfies REQ-VG-021-06
    """
    errs: list[str] = []
    if not str(record.get("reproduction", "")).strip():
        errs.append(f"{name}: fixed/prevented escape requires reproduction evidence")
    corr_ref = str(record.get("correction_ref", "")).strip()
    ev_refs = [str(r).strip() for r in record.get("evidence_refs", []) if str(r).strip()]
    if not corr_ref and not ev_refs:
        errs.append(f"{name}: fixed/prevented escape requires correction_ref or evidence_refs")
    if corr_ref and not (source_root / corr_ref).exists():
        errs.append(f"{name}: missing correction_ref path '{corr_ref}'")
    vlink = str(record.get("verification_link", "")).strip()
    if not vlink or not (source_root / vlink).exists():
        errs.append(f"{name}: fixed/prevented escape requires existing regression verification_link")
    return errs


def validate_escape_closure_evidence(record: dict[str, Any], source_root: pathlib.Path) -> list[str]:
    """Enforce closure evidence, accepted-risk approval, non-fix labels, and reopening history.

    @satisfies REQ-VG-021-06
    """
    name = str(record.get("_source_file", record.get("escape_id", "unknown")))
    state = str(record.get("state", "")).strip()
    disp = str(record.get("disposition", "")).strip()
    primary = str(record.get("primary_cause", "")).strip()
    errs: list[str] = []
    if state == "reopened":
        prior = str(record.get("prior_closure_evidence", record.get("previous_closure_ref", ""))).strip()
        if not prior:
            errs.append(f"{name}: reopened escape must preserve prior_closure_evidence")
    if disp in {"duplicate", "unreproducible"} and bool(record.get("verified_fix", False)):
        errs.append(f"{name}: {disp} disposition cannot claim verified_fix=True")
    if state != "closed":
        return errs
    if primary == "ESC-UNKNOWN":
        errs.append(f"{name}: cannot close escape with ESC-UNKNOWN primary cause")
    if disp in {"fixed", "prevented"}:
        errs.extend(_check_fixed_or_prevented(record, source_root, name))
    elif disp == "accepted-risk":
        if not str(record.get("approved_by", "")).strip():
            errs.append(f"{name}: accepted-risk closure requires maintainer approved_by")
        if not str(record.get("residual_risk", "")).strip():
            errs.append(f"{name}: accepted-risk closure requires residual_risk")
    return errs


def run_investigation_reconcile_cli(
    source_root: pathlib.Path,
    config_path: pathlib.Path | None,
    escapes_dir: pathlib.Path | None,
    investigation_path: pathlib.Path,
) -> int:
    """CLI handler validating an investigation manifest against project escape records.

    @satisfies REQ-VG-021-06
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    manifest, load_errs = load_investigation_manifest(investigation_path.resolve())
    if load_errs:
        for err in load_errs:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    ok, errors, summary = reconcile_investigation_findings(config, manifest, escapes_dir=escapes_dir)
    for note in summary["unresolved_cross_project_links"]:
        print(f"[UNRESOLVED] {note}", file=sys.stderr)
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(
        f"[PASS] Investigation '{summary['investigation_id']}' reconciled "
        f"(findings={summary['finding_count']}, escapes={summary['escape_record_count']})."
    )
    return 0
