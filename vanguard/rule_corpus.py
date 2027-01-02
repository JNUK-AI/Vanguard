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

from .code_standards import (
    analyse_cpp_misra_clang_ast,
    analyse_python_clean_code,
    resolve_code_standards_config,
)
from .code_standards_misra import check_standalone_headers
from .config import VanguardConfig
from .config_schema import ManifestSchemaError, _validate_doxygen_ast_profiles
from .cpp_parser import parse_cpp_source
from .escape_registry import _check_escape_filename_id, _is_ephemeral_evidence_path
from .libclang_ast import check_clang_thread_safety_file
from .misra_extra import check_maybe_unused_discarded_calls, check_sentinel_only_enum_guards
from .proof_hygiene import _audit_bmc_harnesses, _audit_bmc_source_linkage, _is_implication_tautology
from .sanitisers_check import _check_required_fuzz_symbols, _check_target_module_calls
from .smt_hygiene import _callee_name, _has_vacuous_mutant_pattern, _is_tautological_bindings, _top_level_bindings
from .test_matrix import _check_python_runtime_test_targets
from .traceability import _check_normative_uri_sentences, _parse_sysml_requirements

CorpusDetector = Callable[[str, pathlib.Path], list[dict[str, Any]]]


def _detect_bmc_corpus(data: dict[str, Any], fixture_name: str) -> list[dict[str, Any]]:
    """Evaluate BMC_UNLINKED_IMPL_SOURCE inside a disposable component tree.

    @satisfies REQ-VG-019-01
    """
    comp_rel = str(data.get("component_rel", "comp/src/driver.cpp"))
    directive = str(data.get("source_directive", ""))
    with tempfile.TemporaryDirectory(prefix="vg_bmc_corpus_") as td:
        root = pathlib.Path(td)
        src_file = root / comp_rel
        src_file.parent.mkdir(parents=True, exist_ok=True)
        src_file.write_text("int step(int x) { return x; }\n", encoding="utf-8")
        bmc_file = src_file.parent.parent / "verification" / "bmc" / "driver_bmc.cpp"
        bmc_file.parent.mkdir(parents=True, exist_ok=True)
        bmc_file.write_text(f"{directive}\nint main() {{ return 0; }}\n", encoding="utf-8")
        cfg = VanguardConfig(root, root / "vanguard.toml", {"proofs": {"require_bmc_source_linkage": True}})
        rows = [{"id": "REQ-CORPUS-BMC", "status": "verified", "is_parent": False, "component": comp_rel, "proofs": [bmc_file.relative_to(root).as_posix()]}]
        findings = _audit_bmc_source_linkage(cfg, [bmc_file], rows)
    return [{"rule_id": "BMC_UNLINKED_IMPL_SOURCE", "file": fixture_name, "line": 1} for _ in findings]


def _detect_hygiene_or_fuzz_corpus(rule_id: str, data: dict[str, Any], fixture_name: str) -> list[dict[str, Any]]:
    """Evaluate BMC_MISSING_OVERFLOW_CHECK and FUZZ_UNUSED_PROJECT_INCLUDE inside a temporary tree.

    @satisfies REQ-VG-019-07
    """
    with tempfile.TemporaryDirectory(prefix="vg_hygiene_corpus_") as td:
        root = pathlib.Path(td)
        if rule_id == "BMC_MISSING_OVERFLOW_CHECK":
            bmc_file = root / "bmc" / "probe_bmc.cpp"
            bmc_file.parent.mkdir(parents=True, exist_ok=True)
            directive = str(data.get("directive", ""))
            bmc_file.write_text(f"{directive}\nextern unsigned nondet_uint(void);\nint main() {{ return (int)nondet_uint(); }}\n", encoding="utf-8")
            proofs_cfg = {"require_bmc_overflow_checks": True, "bmc_overflow_check": bool(data.get("bmc_overflow_check", False)), "bmc_overflow_waivers": list(data.get("waivers", [])), "forbid_orphan_bmc": False}
            cfg = VanguardConfig(root, root / "vanguard.toml", {"proofs": proofs_cfg})
            findings = _audit_bmc_harnesses(cfg, [bmc_file], [])
            return [{"rule_id": rule_id, "file": fixture_name, "line": 1} for _ in findings]
        inc_dir = root / "include" / "demo"
        inc_dir.mkdir(parents=True, exist_ok=True)
        (inc_dir / "used.hpp").write_text("int used_fn();\n", encoding="utf-8")
        (inc_dir / "unused.hpp").write_text("int unused_fn();\n", encoding="utf-8")
        inc_lines = "\n".join(f'#include "{inc}"' for inc in data.get("includes", []))
        fz = root / "fuzz.cpp"
        fz.write_text(f"{inc_lines}\n{data.get('body', '')}\n", encoding="utf-8")
        _, unused = _check_target_module_calls(root, {"include_dirs": ["include"]}, fz)
        return [{"rule_id": rule_id, "file": fixture_name, "line": 1} for _ in unused]


def _detect_extended_rule(rule_id: str, text: str, fixture_name: str) -> list[dict[str, Any]]:
    """Run real Vanguard validators for extended corpus fixture rule IDs.

    @satisfies REQ-VG-019-07
    """
    if rule_id == "TLA_IMPLICATION_TAUTOLOGY":
        return [{"rule_id": rule_id, "file": fixture_name, "line": 1}] if _is_implication_tautology(text) else []
    data = json.loads(text)
    if rule_id in {"BMC_MISSING_OVERFLOW_CHECK", "FUZZ_UNUSED_PROJECT_INCLUDE"}:
        return _detect_hygiene_or_fuzz_corpus(rule_id, data, fixture_name)
    if rule_id == "DUPLICATE_DOXYGEN_AST_PROFILE_DIR":
        try:
            _validate_doxygen_ast_profiles(list(data.get("ast_profiles", [])))
        except ManifestSchemaError:
            return [{"rule_id": rule_id, "file": fixture_name, "line": 1}]
        return []
    if rule_id == "EPHEMERAL_ESCAPE_EVIDENCE_PATH":
        return [{"rule_id": rule_id, "file": fixture_name, "line": 1}] if _is_ephemeral_evidence_path(str(data.get("evidence_ref", ""))) else []
    if rule_id == "BMC_UNLINKED_IMPL_SOURCE":
        return _detect_bmc_corpus(data, fixture_name)
    if rule_id == "UNEXECUTED_PYTHON_RUNTIME_TEST":
        errors: list[str] = []
        _check_python_runtime_test_targets(dict(data.get("row", {})), dict(data.get("gates_by_id", {})), errors)
        return [{"rule_id": rule_id, "file": fixture_name, "line": 1} for _ in errors]
    return []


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


def _detect_extended_rules(rule_id: str, fixture_path: pathlib.Path) -> list[dict[str, Any]]:
    """Run real Vanguard detectors on isolated corpus fixtures for extended rule IDs.

    @satisfies REQ-VG-019-07
    """
    text = fixture_path.read_text(encoding="utf-8")
    if rule_id == "SMT_TAUTOLOGICAL_PROVE_CALL":
        tree = ast.parse(text, filename=fixture_path.name)
        bindings = _top_level_bindings(tree)
        if not (_is_tautological_bindings(bindings, tree) or _has_vacuous_mutant_pattern(tree, bindings)):
            return []
        line = next((int(n.lineno) for n in ast.walk(tree) if isinstance(n, ast.Call) and _callee_name(n.func) in {"prove", "And"}), 1)
        return [{"rule_id": rule_id, "file": fixture_path.name, "line": line}]
    data = json.loads(text)
    if rule_id == "NORMATIVE_URI_SENTENCE_MATCH":
        (fixture_path.parent / data["uri"]).write_text(data["profile"], encoding="utf-8")
        errs: list[str] = []
        reqs = _parse_sysml_requirements("model.sysml", data["sysml"], ["standard", "volume", "clause", "normType", "uri"], set(), errs)
        _check_normative_uri_sentences(fixture_path.parent, reqs, errs)
        return [{"rule_id": rule_id, "file": fixture_path.name, "line": 1} for _err in errs]
    if rule_id == "STATEFUL_FUZZ_SYMBOL_COVERAGE":
        ok = _check_required_fuzz_symbols(fixture_path.name, data["source"], {"required_symbols": data["required_symbols"]})
        return [] if ok else [{"rule_id": rule_id, "file": fixture_path.name, "line": 1}]
    if rule_id == "HEADER_SELF_CONTAINMENT":
        for name, content in data.get("extra_headers", {}).items():
            (fixture_path.parent / name).write_text(content, encoding="utf-8")
        hdr = fixture_path.parent / data["header_name"]
        hdr.write_text(data["header_content"], encoding="utf-8")
        clang_bin = shutil.which("clang++") or "/usr/bin/clang++"
        hits = check_standalone_headers([hdr], fixture_path.parent, None, {"clang_bin": clang_bin, "cpp_standard": "c++23", "include_dirs": ["."], "clang_timeout_s": 30.0})
        return [{"rule_id": rule_id, "file": fixture_path.name, "line": 1} for _hit in hits]
    return []


def _detect_standards_or_escape_rule(rule_id: str, fixture_path: pathlib.Path) -> list[dict[str, Any]]:
    """Run code-standards or escape filename validators against isolated corpus fixtures.

    @satisfies REQ-VG-019-07
    """
    text = fixture_path.read_text(encoding="utf-8")
    if rule_id == "ESCAPE_FILENAME_ID_MISMATCH":
        data = json.loads(text)
        errs = _check_escape_filename_id({"_source_file": data["source_file"], "escape_id": data["escape_id"]}, fixture_path.name)
        return [{"rule_id": rule_id, "file": fixture_path.name, "line": 1} for _ in errs]
    cfg = resolve_code_standards_config(VanguardConfig(fixture_path.parent, None, {}))
    suffix = ".cpp" if rule_id == "CPP_THROW_OBJECT_SLICING" else ".py"
    sample = fixture_path.parent / f"sample{suffix}"
    sample.write_text(text, encoding="utf-8")
    hits = (
        analyse_cpp_misra_clang_ast([sample], fixture_path.parent, cfg, {})
        if suffix == ".cpp"
        else analyse_python_clean_code(sample, fixture_path.parent, cfg)
    )
    return [{"rule_id": h.rule_id, "file": fixture_path.name, "line": h.line} for h in hits if h.rule_id == rule_id]


def _default_detector(rule_id: str, fixture_path: pathlib.Path) -> list[dict[str, Any]]:
    """Run deterministic built-in corpus checks for Python AST and JSON gate fixtures.

    @satisfies REQ-VG-019-01
    """
    text = fixture_path.read_text(encoding="utf-8")
    if rule_id in {
        "CPP_THROW_OBJECT_SLICING",
        "PY_ARCHIVE_PATH_TRAVERSAL",
        "PY_UNBOUNDED_NETWORK_CALL",
        "ESCAPE_FILENAME_ID_MISMATCH",
    }:
        return _detect_standards_or_escape_rule(rule_id, fixture_path)
    if rule_id == "CC-005":
        tree = ast.parse(text, filename=fixture_path.name)
        return [{"rule_id": "CC-005", "file": fixture_path.name, "line": int(node.lineno)} for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler) and node.type is None]
    if rule_id == "MISSING_MANDATORY_GATE":
        data = json.loads(text)
        expected = set(data.get("expected_gates", []))
        executed = set(data.get("executed_gates", []))
        return [{"rule_id": "MISSING_MANDATORY_GATE", "file": fixture_path.name, "line": 1} for _gate in sorted(expected - executed)]
    if rule_id == "MISRA-M23-044":
        unit = parse_cpp_source(text)
        return [{"rule_id": rid, "file": fixture_path.name, "line": line} for line, rid, _msg in check_maybe_unused_discarded_calls(list(unit.masked_lines))]
    if rule_id == "MISRA-M23-045":
        unit = parse_cpp_source(text)
        return [{"rule_id": rid, "file": fixture_path.name, "line": line} for line, rid, _msg in check_sentinel_only_enum_guards(list(unit.masked_lines))]
    if rule_id == "CPP-TS-001":
        return check_clang_thread_safety_file(fixture_path)
    if rule_id in {"SMT_TAUTOLOGICAL_PROVE_CALL", "NORMATIVE_URI_SENTENCE_MATCH", "STATEFUL_FUZZ_SYMBOL_COVERAGE", "HEADER_SELF_CONTAINMENT"}:
        return _detect_extended_rules(rule_id, fixture_path)
    return _detect_extended_rule(rule_id, text, fixture_path.name)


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
