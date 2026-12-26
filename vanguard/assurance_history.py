"""Immutable assurance history storage, order-independent deduplication, and operational metrics."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from typing import Any

from .config import VanguardConfig


def _canonical_digest(record: dict[str, Any]) -> str:
    """Return a stable SHA-256 hex digest of a canonicalised JSON observation record.

    @satisfies REQ-VG-019-04
    """
    payload = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def deduplicate_records(
    records: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Deduplicate identical observations and reject conflicting IDs order independently.

    @satisfies REQ-VG-019-04
    """
    by_id: dict[str, tuple[str, dict[str, Any]]] = {}
    errors: list[str] = []
    for rec in records:
        oid = str(rec.get("observation_id", "")).strip()
        if not oid:
            errors.append("Observation record missing non-empty 'observation_id'.")
            continue
        digest = _canonical_digest(rec)
        if oid in by_id:
            if by_id[oid][0] != digest:
                errors.append(f"Conflicting duplicate observation_id '{oid}'.")
            continue
        by_id[oid] = (digest, rec)
    ordered = [by_id[k][1] for k in sorted(by_id)]
    return ordered, errors


def import_observations(
    history_dir: pathlib.Path,
    incoming: list[dict[str, Any]],
) -> tuple[bool, list[str], list[dict[str, Any]]]:
    """Persist immutable observation JSON records under history_dir without overwrites.

    @satisfies REQ-VG-019-04
    """
    existing: list[dict[str, Any]] = []
    errors: list[str] = []
    if history_dir.is_dir():
        for path in sorted(history_dir.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    existing.append(data)
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"{path.name}: unreadable history observation ({exc})")
    merged, dup_errors = deduplicate_records([*existing, *incoming])
    errors.extend(dup_errors)
    if errors:
        return False, errors, existing
    history_dir.mkdir(parents=True, exist_ok=True)
    for rec in merged:
        oid = str(rec["observation_id"]).strip()
        safe = hashlib.sha256(oid.encode("utf-8")).hexdigest()[:24]
        dest = history_dir / f"{safe}.json"
        if not dest.exists():
            dest.write_text(json.dumps(rec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return True, [], merged


def format_ratio_metric(
    name: str,
    numerator: int | float,
    denominator: int | float,
    unit: str = "ratio",
    *,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Format one metric with numerator, denominator, SI unit, and explicit unavailability.

    @satisfies REQ-VG-019-05
    """
    available = denominator > 0
    value = round(float(numerator) / float(denominator), 6) if available else None
    entry: dict[str, Any] = {
        "name": name,
        "numerator": numerator,
        "denominator": denominator,
        "unit": unit,
        "available": available,
        "status": "measured" if available else "unavailable",
        "value": value,
    }
    if meta:
        entry.update(meta)
    return entry


def compute_operational_metrics(
    records: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Compute eleven operational assurance measures without any composite score.

    @satisfies REQ-VG-019-05
    """
    def _sum(key: str) -> float:
        return sum(float(r.get(key, 0)) for r in records if isinstance(r.get(key), (int, float)) and not isinstance(r.get(key), bool))

    def _int_sum(key: str) -> int:
        return sum(int(r.get(key, 0)) for r in records if isinstance(r.get(key), int) and not isinstance(r.get(key), bool))

    esc_total = _int_sum("escapes_total")
    esc_prev = _int_sum("escapes_prevented")
    esc_closed = _int_sum("escapes_closed")
    esc_reopened = _int_sum("escapes_reopened")
    neg_total = _int_sum("negative_fixtures_total")
    neg_killed = _int_sum("negative_fixtures_killed")
    confirmed = _int_sum("confirmed_defects")
    false_pos = _int_sum("false_positives")
    mut_killed = _int_sum("mutants_killed")
    mut_survived = _int_sum("mutants_survived")
    prev_s_samples = _int_sum("prevention_samples")
    cost_samples = _int_sum("cost_samples")
    cons_total = _int_sum("consumers_eligible")
    cons_hit = _int_sum("consumers_detecting")
    debt_open = _int_sum("debt_open")
    obl_exp = _int_sum("obligations_expected")
    obl_done = _int_sum("obligations_completed")
    return {
        "escapes": {"name": "escapes", "value": esc_total, "unit": "count", "available": True, "status": "measured"},
        "automated_prevention": format_ratio_metric("automated_prevention", esc_prev, esc_total),
        "recurrence": format_ratio_metric("recurrence", esc_reopened, esc_closed),
        "rule_effectiveness": format_ratio_metric("rule_effectiveness", neg_killed, neg_total),
        "false_positive_proportion": format_ratio_metric("false_positive_proportion", false_pos, confirmed + false_pos),
        "mutation_score": format_ratio_metric("mutation_score", mut_killed, mut_killed + mut_survived),
        "time_to_prevention": format_ratio_metric("time_to_prevention", round(_sum("time_to_prevention_s"), 3), prev_s_samples, "s"),
        "execution_cost": {
            "name": "execution_cost",
            "wall_time": format_ratio_metric("execution_wall_time", round(_sum("wall_time_s"), 3), cost_samples, "s"),
            "peak_rss": format_ratio_metric("execution_peak_rss", round(_sum("peak_rss_kb"), 3), cost_samples, "kB"),
            "available": cost_samples > 0,
            "status": "measured" if cost_samples > 0 else "unavailable",
        },
        "cross_project_yield": format_ratio_metric("cross_project_yield", cons_hit, cons_total),
        "assurance_debt": {"name": "assurance_debt", "value": debt_open, "unit": "count", "available": True, "status": "measured"},
        "completeness": format_ratio_metric("completeness", obl_done, obl_exp),
    }


def summarise_history(
    config: VanguardConfig,
    history_dir: pathlib.Path | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Replay immutable observations under history_dir and produce deterministic metrics.

    @satisfies REQ-VG-019-05
    """
    target = (history_dir or (config.source_root / "build" / "verification" / "history")).resolve()
    ok, errors, records = import_observations(target, []) if target.is_dir() else (True, [], [])
    if not ok:
        return False, errors, {"observation_count": 0, "metrics": {}}
    return True, [], {
        "schema_version": 1,
        "observation_count": len(records),
        "composite_score_enabled": False,
        "metrics": compute_operational_metrics(records),
    }


def run_assurance_history_cli(
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None = None,
    *,
    config_path: pathlib.Path | None = None,
    history_dir: pathlib.Path | None = None,
) -> int:
    """CLI handler executing assurance-history and reporting explicit operational measures.

    @satisfies REQ-VG-019-05
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    default_dir = (build_dir.resolve() / "verification" / "history") if build_dir else None
    ok, errors, summary = summarise_history(config, history_dir or default_dir)
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Assurance history summarised ({summary['observation_count']} observation(s), {len(summary['metrics'])} metric(s)).")
    return 0
