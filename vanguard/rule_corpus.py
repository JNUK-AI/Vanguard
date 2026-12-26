"""Manifest-driven rule corpus auditor, diagnostic matcher, and isolated fixture runner."""

from __future__ import annotations

import ast
import json
import pathlib
import shutil
import sys
import tempfile
from collections.abc import Callable
from typing import Any

from .config import VanguardConfig

CorpusDetector = Callable[[str, pathlib.Path], list[dict[str, Any]]]


def load_corpus_manifest(manifest_path: pathlib.Path) -> tuple[dict[str, Any], list[str]]:
    """Load and validate top-level structure of the rule corpus JSON manifest.

    @satisfies REQ-VG-019-01
    """
    if not manifest_path.is_file():
        return {}, [f"Missing corpus manifest: {manifest_path.name}"]
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {}, [f"Unreadable corpus manifest JSON: {exc}"]
    if not isinstance(data, dict) or not isinstance(data.get("fixtures"), list):
        return {}, ["Corpus manifest must be a JSON object with a 'fixtures' list."]
    return data, []


def _default_detector(rule_id: str, fixture_path: pathlib.Path) -> list[dict[str, Any]]:
    """Run deterministic built-in corpus checks for Python AST and JSON gate fixtures.

    @satisfies REQ-VG-019-01
    """
    text = fixture_path.read_text(encoding="utf-8")
    if rule_id == "CC-005":
        tree = ast.parse(text, filename=fixture_path.name)
        findings: list[dict[str, Any]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                findings.append({"rule_id": "CC-005", "file": fixture_path.name, "line": int(node.lineno)})
        return findings
    if rule_id == "MISSING_MANDATORY_GATE":
        data = json.loads(text)
        expected = set(data.get("expected_gates", []))
        executed = set(data.get("executed_gates", []))
        return [
            {"rule_id": "MISSING_MANDATORY_GATE", "file": fixture_path.name, "line": 1}
            for _gate in sorted(expected - executed)
        ]
    return []


def match_expected_diagnostic(
    actual_findings: list[dict[str, Any]],
    expected: dict[str, Any],
) -> bool:
    """Match an expected negative fixture diagnostic by exact rule ID and location.

    @satisfies REQ-VG-019-01
    """
    exp_rule = str(expected.get("rule_id", "")).strip()
    exp_line = expected.get("line")
    if not exp_rule:
        return False
    for finding in actual_findings:
        if str(finding.get("rule_id", "")).strip() != exp_rule:
            continue
        if exp_line is not None and int(finding.get("line", -1)) != int(exp_line):
            continue
        return True
    return False


def audit_corpus_inventory(
    source_root: pathlib.Path,
    manifest: dict[str, Any],
    corpus_dir: pathlib.Path | None = None,
) -> list[str]:
    """Reject missing, duplicate, undiscovered, or empty corpus fixture entries.

    @satisfies REQ-VG-019-02
    """
    fixtures = manifest.get("fixtures", [])
    if not fixtures:
        return ["Corpus manifest contains zero fixtures."]
    errors: list[str] = []
    seen_ids: set[str] = set()
    declared_paths: set[pathlib.Path] = set()
    for item in fixtures:
        fid = str(item.get("fixture_id", "")).strip()
        if not fid or fid in seen_ids:
            errors.append(f"Invalid or duplicate fixture_id '{fid}'")
        seen_ids.add(fid)
        rel = str(item.get("path", "")).strip()
        fpath = (source_root / rel).resolve()
        if not rel or not fpath.is_file():
            errors.append(f"{fid}: missing fixture file '{rel}'")
        else:
            declared_paths.add(fpath)
    root_dir = (corpus_dir or (source_root / "tests" / "rule_corpus")).resolve()
    on_disk = [p for p in sorted(root_dir.rglob("*")) if p.is_file() and p.name != ".gitkeep"] if root_dir.is_dir() else []
    errors.extend(
        f"Undiscovered corpus fixture file: {p.relative_to(source_root)}"
        for p in on_disk
        if p.resolve() not in declared_paths
    )
    return errors


def check_paired_controls(
    fixtures: list[dict[str, Any]],
    *,
    rule_id: str | None = None,
    profile: str | None = None,
) -> list[str]:
    """Verify every selected rule has at least one negative fixture and one legitimate control.

    @satisfies REQ-VG-019-02
    """
    selected = [
        f
        for f in fixtures
        if (rule_id is None or str(f.get("rule_id")) == rule_id)
        and (profile is None or profile in list(f.get("profiles", [])))
    ]
    if not selected:
        return ["No applicable corpus fixtures matched the requested selection."]
    by_rule: dict[str, dict[str, int]] = {}
    for item in selected:
        rid = str(item.get("rule_id", "")).strip()
        bucket = by_rule.setdefault(rid, {"positive": 0, "negative": 0})
        kind = str(item.get("kind", "")).strip()
        if kind in {"positive", "negative"}:
            bucket[kind] += 1
    errors: list[str] = []
    for rid, counts in sorted(by_rule.items()):
        if counts["negative"] < 1:
            errors.append(f"{rid}: missing negative failing corpus fixture")
        if counts["positive"] < 1:
            errors.append(f"{rid}: missing positive legitimate control fixture")
    return errors


def _execute_fixture_case(
    source_root: pathlib.Path,
    item: dict[str, Any],
    detector: CorpusDetector,
) -> list[str]:
    """Run one fixture inside a disposable temporary directory and assert expected outcome.

    @satisfies REQ-VG-019-01
    """
    fid = str(item.get("fixture_id", "unknown"))
    rid = str(item.get("rule_id", "")).strip()
    kind = str(item.get("kind", "")).strip()
    src = (source_root / str(item.get("path", ""))).resolve()
    with tempfile.TemporaryDirectory(prefix="vg_corpus_") as tmp:
        isolated = pathlib.Path(tmp) / src.name
        shutil.copy2(src, isolated)
        actual = detector(rid, isolated)
    if kind == "negative":
        expected = dict(item.get("expected", {}))
        expected.setdefault("rule_id", rid)
        if not match_expected_diagnostic(actual, expected):
            return [f"{fid}: negative fixture did not match expected diagnostic {expected}"]
    elif kind == "positive":
        if any(str(f.get("rule_id", "")) == rid for f in actual):
            return [f"{fid}: legitimate control unexpectedly triggered rule '{rid}'"]
    else:
        return [f"{fid}: invalid fixture kind '{kind}'"]
    return []


def run_rule_corpus(
    config: VanguardConfig,
    manifest_path: pathlib.Path | None = None,
    *,
    rule_id: str | None = None,
    profile: str | None = None,
    detector: CorpusDetector | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """Audit inventory, verify paired controls, and execute isolated rule corpus fixtures.

    @satisfies REQ-VG-019-01
    """
    target = (manifest_path or (config.source_root / "verification" / "rules" / "corpus_manifest.json")).resolve()
    manifest, errors = load_corpus_manifest(target)
    if errors:
        return False, errors, {"executed": 0, "passed": 0, "failed": 0}
    errors.extend(audit_corpus_inventory(config.source_root, manifest))
    fixtures = list(manifest.get("fixtures", []))
    errors.extend(check_paired_controls(fixtures, rule_id=rule_id, profile=profile))
    selected = [
        f
        for f in fixtures
        if (rule_id is None or str(f.get("rule_id")) == rule_id)
        and (profile is None or profile in list(f.get("profiles", [])))
    ]
    active_detector = detector or _default_detector
    failed = 0
    for item in selected:
        if not (config.source_root / str(item.get("path", ""))).is_file():
            failed += 1
            continue
        case_errors = _execute_fixture_case(config.source_root, item, active_detector)
        if case_errors:
            failed += 1
            errors.extend(case_errors)
    summary = {"executed": len(selected), "passed": len(selected) - failed, "failed": failed}
    return len(errors) == 0, errors, summary


def run_rule_test_cli(
    source_root: pathlib.Path,
    config_path: pathlib.Path | None = None,
    manifest_path: pathlib.Path | None = None,
    *,
    rule_id: str | None = None,
    profile: str | None = None,
) -> int:
    """CLI handler executing rule-test and printing deterministic diagnostics.

    @satisfies REQ-VG-019-01
    """
    from .config import load_config

    config = load_config(source_root, config_path)
    ok, errors, summary = run_rule_corpus(config, manifest_path, rule_id=rule_id, profile=profile)
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Rule corpus verified ({summary['passed']}/{summary['executed']} fixture(s)).")
    return 0
