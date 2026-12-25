"""Commit engineering report gate orchestration across staged, commit, and standalone inputs."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
from typing import Any

from .commit_report_scaffold import (
    CommitClassification,
    FileDiffStat,
    _run_git,
    classify_commit_changes,
    collect_diff_stats,
    format_classification_summary,
    parse_exempt_trailer,
    render_diff_profile_svg,
    render_mermaid_charts,
    scaffold_commit_report,
)
from .commit_report_validate import (
    ReportValidationResult,
    resolve_report_config,
    validate_report_file,
    validate_report_text,
)
from .config import VanguardConfig

def _emit_report_json(json_out: pathlib.Path | None, payload: dict[str, Any]) -> None:
    """Write a commit report verification JSON payload to disk when requested.

    @satisfies REQ-VG-012-05
    """
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _check_standalone_report_file(
    config: VanguardConfig,
    report_file: pathlib.Path,
    json_out: pathlib.Path | None,
) -> int:
    """Validate one standalone engineering report file and emit diagnostics.

    @satisfies REQ-VG-012-05
    """
    target = report_file if report_file.is_absolute() else (config.source_root / report_file)
    res = validate_report_file(target, config)
    payload = {
        "mode": "report_file",
        "status": "PASS" if res.passed else "FAIL",
        "report": res.__dict__,
    }
    _emit_report_json(json_out, payload)
    if res.passed:
        print(
            f"[PASS] Engineering report '{res.path}' verified "
            f"(summary={res.executive_summary_words} words, visuals={res.visual_count}, math={res.math_block_count})"
        )
        return 0
    print(f"[FAIL] Engineering report '{res.path}' failed validation:")
    for err in res.errors:
        print(f"  - {err}")
    return 1


def _resolve_expected_commit_date(
    source_root: pathlib.Path,
    target_staged: bool,
    target_rev: str | None,
) -> str:
    """Return the expected ISO 8601 date string for staged changes or a target commit.

    @satisfies REQ-VG-012-05
    """
    if target_staged:
        return dt.date.today().isoformat()
    return _run_git(
        source_root,
        ["show", "--no-patch", "--format=%cs", target_rev or "HEAD"],
    ).strip()


def _check_single_commit_report(
    config: VanguardConfig,
    target_staged: bool,
    target_rev: str | None,
    msg_override: str | None,
) -> dict[str, Any]:
    """Classify and validate engineering reports for one staged diff or Git commit.

    @satisfies REQ-VG-012-05
    """
    stats, git_msg = collect_diff_stats(config.source_root, staged=target_staged, rev=target_rev)
    effective_msg = msg_override if msg_override is not None else git_msg
    rev_label = target_rev or "STAGED"
    try:
        cls = classify_commit_changes(config, stats, effective_msg)
    except ValueError as exc:
        return {"rev": rev_label, "status": "FAIL", "error": str(exc)}

    if not cls.required:
        return {"rev": rev_label, "status": "EXEMPT", "classification": cls.__dict__, "reports": []}

    if not cls.report_files:
        return {
            "rev": rev_label,
            "status": "FAIL",
            "classification": cls.__dict__,
            "reports": [],
            "error": (
                "No engineering report file found in this substantive commit. "
                "Generate one with: python3 vanguard.py commit-report . --init --staged --slug <topic>"
            ),
        }

    expected_date = _resolve_expected_commit_date(config.source_root, target_staged, target_rev)
    report_results = [
        validate_report_file(config.source_root / rel_rep, config, expected_date=expected_date)
        for rel_rep in cls.report_files
    ]
    any_pass = any(r.passed for r in report_results)
    return {
        "rev": rev_label,
        "status": "PASS" if any_pass else "FAIL",
        "classification": cls.__dict__,
        "reports": [r.__dict__ for r in report_results],
    }


def _print_commit_report_outcomes(outcomes: list[dict[str, Any]]) -> None:
    """Print human-readable PASS, EXEMPT, or FAIL diagnostics for commit report outcomes.

    @satisfies REQ-VG-012-05
    """
    for out in outcomes:
        rev_val = out["rev"]
        tag = rev_val[:10] if len(rev_val) > 10 and rev_val != "STAGED" else rev_val
        status = out["status"]
        if status == "EXEMPT":
            cls_info = out.get("classification", {})
            print(f"[EXEMPT] {tag} ({cls_info.get('category', 'exempt')}): {cls_info.get('reason', '')}")
            continue
        if status == "PASS":
            print(f"[PASS] {tag}: substantive commit verified with valid engineering report.")
            continue
        print(f"[FAIL] {tag}: {out.get('error', 'Engineering report validation failed.')}")
        for rep in out.get("reports", []):
            if rep.get("passed"):
                continue
            print(f"  Report '{rep.get('path')}':")
            for err in rep.get("errors", []):
                print(f"    - {err}")


# clean-allow: CC-002
def run_commit_report_check(
    config: VanguardConfig,
    *,
    staged: bool = False,
    rev: str | None = None,
    rev_range: str | None = None,
    commit_msg_file: pathlib.Path | None = None,
    commit_msg: str | None = None,
    report_file: pathlib.Path | None = None,
    json_out: pathlib.Path | None = None,
) -> int:
    """Execute fail-closed commit engineering report verification and emit optional JSON output.

    @satisfies REQ-VG-012-05
    """
    if report_file is not None:
        return _check_standalone_report_file(config, report_file, json_out)

    msg_text = commit_msg
    if msg_text is None and commit_msg_file is not None and commit_msg_file.is_file():
        msg_text = commit_msg_file.read_text(encoding="utf-8")

    outcomes: list[dict[str, Any]] = []
    if rev_range:
        revs = [
            r.strip()
            for r in _run_git(config.source_root, ["rev-list", "--reverse", rev_range]).splitlines()
            if r.strip()
        ]
        if not revs:
            outcomes.append({
                "rev": rev_range,
                "status": "EXEMPT",
                "classification": {"category": "empty_range", "reason": "No commits in range."},
            })
        for item_rev in revs:
            outcomes.append(_check_single_commit_report(config, False, item_rev, None))
    else:
        outcomes.append(_check_single_commit_report(config, staged, rev, msg_text))

    overall_pass = all(o["status"] in ("PASS", "EXEMPT") for o in outcomes)
    _emit_report_json(json_out, {"status": "PASS" if overall_pass else "FAIL", "results": outcomes})
    _print_commit_report_outcomes(outcomes)
    return 0 if overall_pass else 1

