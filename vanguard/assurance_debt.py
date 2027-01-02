"""Unified assurance debt inventory, supplemental metadata loader, and expiry blocker."""

from __future__ import annotations

import datetime
import json
import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .escape_registry import audit_escape_registry

_TCB_FILE_RE = re.compile(r"TCB_FILE:\s*`([^`]+)`")


def load_supplemental_debt_metadata(
    meta_path: pathlib.Path,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Load optional verification/assurance_debt.json metadata for owners and expiry dates.

    @satisfies REQ-VG-020-05
    """
    if not meta_path.is_file():
        return [], []
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"Unreadable assurance debt metadata: {exc}"]
    entries = data.get("exceptions") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return [], ["Assurance debt metadata must contain an 'exceptions' list."]
    return [e for e in entries if isinstance(e, dict)], []


def _collect_config_waiver_debt(config: VanguardConfig) -> list[dict[str, Any]]:
    """Collect proof, suppression-cap, and sanitiser-ignorelist waiver entries from manifest config.

    @satisfies REQ-VG-020-05
    """
    mandatory = bool(config.proofs.get("require_owned_proof_waivers", False))
    items: list[dict[str, Any]] = []
    proof_specs = (
        ("bmc_mutator_symbol_waivers", "BMC_SYM_WAIVER"),
        ("bmc_mutator_waivers", "BMC_WAIVER"),
        ("unwinding_waivers", "UNWIND_WAIVER"),
        ("bmc_overflow_waivers", "BMC_OVERFLOW_WAIVER"),
    )
    for key, prefix in proof_specs:
        for entry in config.proofs.get(key, []):
            items.append({
                "id": f"{prefix}:{entry}",
                "kind": "proof_waiver",
                "mandatory": mandatory,
                "owner": "",
                "review_date": "",
                "source": "vanguard.toml",
            })
    for rule, cap in sorted(config.code_standards.get("max_clean_allow_per_rule", {}).items()):
        items.append({
            "id": f"CLEAN_ALLOW_CAP:{rule}={cap}",
            "kind": "suppression_cap",
            "mandatory": mandatory,
            "owner": "",
            "review_date": "",
            "source": "vanguard.toml",
        })
    for entry in config.sanitisers.get("unsigned_overflow_ignorelist", []):
        if "/include/c++/" in str(entry):
            continue
        items.append({
            "id": f"OVERFLOW_IGNORE:{entry}",
            "kind": "sanitiser_ignorelist",
            "mandatory": mandatory,
            "owner": "",
            "review_date": "",
            "source": "vanguard.toml",
        })
    return items


def _merge_supplemental_debt(items: list[dict[str, Any]], extra: list[dict[str, Any]]) -> None:
    """Merge supplemental owner and review-date metadata into matching debt items.

    @satisfies REQ-VG-020-05
    """
    by_id = {str(it.get("id", "")): it for it in items if it.get("id")}
    for entry in extra:
        eid = str(entry.get("id", ""))
        if eid and eid in by_id:
            for field in ("owner", "review_date", "disposition", "mandatory"):
                if field in entry:
                    by_id[eid][field] = entry[field]
        else:
            items.append(entry)


def collect_debt_inventory(
    config: VanguardConfig,
    meta_path: pathlib.Path | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Inventory TCB files, waivers, open escapes, and supplemental owned debt records.

    @satisfies REQ-VG-020-05
    """
    items: list[dict[str, Any]] = []
    errors: list[str] = []
    tcb_path = config.source_root / "verification" / "TCB.md"
    if tcb_path.is_file():
        for match in _TCB_FILE_RE.findall(tcb_path.read_text(encoding="utf-8", errors="replace")):
            items.append({"id": f"TCB:{match}", "kind": "tcb_file", "mandatory": False, "source": "verification/TCB.md"})
    for idx, waiver in enumerate(config.testing.get("waivers", [])):
        if isinstance(waiver, dict):
            wid = str(waiver.get("gate", waiver.get("id", f"waiver-{idx}")))
            items.append({
                "id": f"WAIVER:{wid}",
                "kind": "waiver",
                "mandatory": bool(waiver.get("mandatory", True)),
                "owner": str(waiver.get("owner", "")),
                "review_date": str(waiver.get("expires", waiver.get("review_date", ""))),
                "disposition": str(waiver.get("disposition", "waived")),
                "source": "vanguard.toml",
            })
    items.extend(_collect_config_waiver_debt(config))
    _ok, _esc_errs, escapes = audit_escape_registry(config)
    for esc in escapes:
        if str(esc.get("state", "")) != "closed":
            items.append({
                "id": str(esc.get("escape_id", "ESC-UNKNOWN")),
                "kind": "open_escape",
                "mandatory": False,
                "owner": str(esc.get("owner", "unassigned")),
                "source": "verification/escapes",
            })
    target_meta = meta_path or (config.source_root / "verification" / "assurance_debt.json")
    extra, meta_errs = load_supplemental_debt_metadata(target_meta)
    errors.extend(meta_errs)
    _merge_supplemental_debt(items, extra)
    return items, errors


def check_exception_expiry(
    items: list[dict[str, Any]],
    *,
    as_of: datetime.date | None = None,
) -> list[str]:
    """Block readiness on expired mandatory exceptions without automatic renewal.

    @satisfies REQ-VG-020-06
    """
    today = as_of or datetime.date.today()
    blockers: list[str] = []
    for item in items:
        if not bool(item.get("mandatory", False)):
            continue
        iid = str(item.get("id", "unknown"))
        owner = str(item.get("owner", "")).strip()
        if not owner:
            blockers.append(f"{iid}: mandatory exception missing explicit owner")
        review_str = str(item.get("review_date", "")).strip()
        if not review_str:
            blockers.append(f"{iid}: mandatory exception missing explicit review_date")
            continue
        try:
            review_date = datetime.date.fromisoformat(review_str)
        except ValueError:
            blockers.append(f"{iid}: invalid ISO review_date '{review_str}'")
            continue
        if review_date < today:
            blockers.append(f"{iid}: mandatory exception expired on {review_str} (no auto-renewal)")
    return blockers


def audit_assurance_debt(
    config: VanguardConfig,
    meta_path: pathlib.Path | None = None,
    *,
    as_of: datetime.date | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Audit full assurance debt inventory and block expired mandatory exceptions.

    @satisfies REQ-VG-020-06
    """
    items, errors = collect_debt_inventory(config, meta_path)
    blockers = check_exception_expiry(items, as_of=as_of)
    errors.extend(blockers)
    summary = {
        "schema_version": 1,
        "item_count": len(items),
        "blocker_count": len(blockers),
        "items": items,
        "auto_renewal_allowed": False,
    }
    return len(errors) == 0, errors, summary


def run_assurance_debt_cli(
    source_root: pathlib.Path,
    config_path: pathlib.Path | None = None,
    meta_path: pathlib.Path | None = None,
) -> int:
    """CLI handler executing assurance-debt and returning non-zero on expired blockers.

    @satisfies REQ-VG-020-06
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    ok, errors, summary = audit_assurance_debt(config, meta_path)
    if not ok:
        for err in errors:
            print(f"[BLOCKER] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Assurance debt audited ({summary['item_count']} item(s), blockers=0).")
    return 0
