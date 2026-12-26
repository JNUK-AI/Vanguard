"""Static security, structured JUnit/JSON report, usability, and accessibility drivers."""

from __future__ import annotations

import ast
import json
import math
import os
import pathlib
import re
import sys
import time
from typing import Any
import xml.etree.ElementTree as ET

from .config import VANGUARD_ROOT, VanguardConfig
from .ste100_check import check_british_english, check_metric_si_units
from .test_matrix_runtime import (
    _expand_cmd_args,
    _run_bounded,
    _validate_gate_budgets,
    _validate_report_provenance,
)

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


_BOX_DRAWING_RE = re.compile(r"[\u2500-\u257f]")


_INSECURE_HTTP_RE = re.compile(r"\bh" r"ttp://(?!(?:localhost|127\.0\.0\.1|example\.com)\b)", re.IGNORECASE)


_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN " r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\bAK" r"IA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgh" r"p_[A-Za-z0-9]{36}\b")),
)


_UNSAFE_C_RE = re.compile(r"\b(?:gets|strcpy|strcat|sprintf)\s*\(")


_DANGEROUS_PY_CALLS = {"eval", "exec"}


_DANGEROUS_MOD_CALLS = {("pickle", "loads"), ("marshal", "loads")}


def _uses_subprocess_shell_true(node: ast.Call) -> bool:
    """Return True when a subprocess AST call sets keyword shell=True.

    @satisfies REQ-VG-011-04
    """
    for kw in node.keywords:
        if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
            return True
    return False


def _inspect_python_call_node(node: ast.Call, rel: str, allow_dynamic: bool, findings: list[str]) -> None:
    """Inspect one Python AST call node for unsafe dynamic or shell invocation.

    @satisfies REQ-VG-011-04
    """
    func = node.func
    if isinstance(func, ast.Name):
        if not allow_dynamic and func.id in _DANGEROUS_PY_CALLS:
            findings.append(f"{rel}:{node.lineno}: forbidden dynamic call '{func.id}()'")
        return
    if not isinstance(func, ast.Attribute) or not isinstance(func.value, ast.Name):
        return
    pair = (func.value.id, func.attr)
    if not allow_dynamic and pair in _DANGEROUS_MOD_CALLS:
        findings.append(f"{rel}:{node.lineno}: forbidden deserialisation call '{pair[0]}.{pair[1]}()'")  # uk-compat
    if func.value.id == "subprocess" and _uses_subprocess_shell_true(node):
        findings.append(f"{rel}:{node.lineno}: subprocess call uses shell=True")


def _scan_python_security(path: pathlib.Path, rel: str, allow_dynamic: bool, findings: list[str]) -> None:
    """Inspect a Python AST for dangerous dynamic execution or shell-injection calls.

    @satisfies REQ-VG-011-03
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            _inspect_python_call_node(node, rel, allow_dynamic, findings)


def _check_sarif_file(path: pathlib.Path, disallowed_levels: set[str], findings: list[str]) -> int:
    """Validate a SARIF JSON report and reject disallowed severity levels.

    @satisfies REQ-VG-011-03
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    runs = payload.get("runs")
    if not isinstance(runs, list) or not runs:
        findings.append(f"{path.name}: SARIF report contains no runs")
        return 0
    results_seen = 0
    for run in runs:
        for res in run.get("results", []):
            results_seen += 1
            level = str(res.get("level", "warning")).lower()
            if level in disallowed_levels:
                rule_id = res.get("ruleId", "unknown")
                msg = res.get("message", {}).get("text", "")
                findings.append(f"{path.name}: SARIF {level} [{rule_id}] {msg}")
    return max(len(runs), results_seen)


def _collect_security_scan_files(root: pathlib.Path, scan_roots: list[str]) -> list[pathlib.Path]:
    """Collect deduplicated Python and C/C++ source files under configured scan roots.

    @satisfies REQ-VG-011-04
    """
    exts = {".py", ".c", ".cpp", ".cc", ".h", ".hpp"}
    seen: set[pathlib.Path] = set()
    files: list[pathlib.Path] = []
    for rel_root in scan_roots:
        base = root / rel_root
        if not base.exists():
            continue
        candidates = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in candidates:
            if not path.is_file() or path.suffix not in exts or "__pycache__" in path.parts or path in seen:
                continue
            seen.add(path)
            files.append(path)
    return files


def _scan_file_security_lines(path: pathlib.Path, rel: str, allow_dynamic: bool, findings: list[str]) -> None:
    """Scan one source file for unsafe Python AST calls, secrets, HTTP URLs, or C calls.

    @satisfies REQ-VG-011-04
    """
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        _scan_python_security(path, rel, allow_dynamic, findings)
    is_c_family = path.suffix in {".c", ".cpp", ".cc", ".h", ".hpp"}
    for lineno, line in enumerate(text.splitlines(), start=1):
        if "# sec-allow" in line or "// sec-allow" in line:
            continue
        if _INSECURE_HTTP_RE.search(line):
            findings.append(f"{rel}:{lineno}: insecure plain HTTP URL")
        for label, pattern in _SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(f"{rel}:{lineno}: potential hardcoded secret ({label})")
        if is_c_family and _UNSAFE_C_RE.search(line):
            findings.append(f"{rel}:{lineno}: unsafe C string function call")


def _run_static_security_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Run stdlib static security scans and optional SARIF report checks.

    @satisfies REQ-VG-011-03
    """
    del build_dir, timeout_s
    start = time.monotonic()
    root = config.source_root
    scan_roots = [str(r) for r in gate.get("scan_roots", [])]
    if not scan_roots:
        raise RuntimeError(f"Gate '{gate['id']}' (static_security) has empty 'scan_roots'")
    allow_dynamic = {str(p) for p in gate.get("allowed_dynamic_files", [])}
    findings: list[str] = []
    files = _collect_security_scan_files(root, scan_roots)
    scanned = len(files)
    for path in files:
        rel = path.relative_to(root).as_posix()
        _scan_file_security_lines(path, rel, rel in allow_dynamic, findings)
    disallowed = {str(lvl).lower() for lvl in gate.get("disallowed_sarif_levels", ["error"])}
    for sarif_rel in gate.get("sarif_files", []):
        sarif_path = root / str(sarif_rel)
        if not sarif_path.is_file():
            findings.append(f"Missing SARIF report: {sarif_rel}")
            continue
        if bool(gate.get("require_provenance", False)):
            _validate_report_provenance(config, gate, sarif_path)
        scanned += _check_sarif_file(sarif_path, disallowed, findings)
    if scanned < 1:
        raise RuntimeError(f"Gate '{gate['id']}' (static_security) scanned zero files")
    if findings:
        raise RuntimeError(f"Gate '{gate['id']}' (static_security) failed:\n" + "\n".join(findings[:20]))
    elapsed = round(time.monotonic() - start, 3)
    rss = 0
    _validate_gate_budgets(gate, elapsed, rss)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "static_security",
        "status": "PASS",
        "tests_run": scanned,
        "seconds": elapsed,
        "max_rss_kb": rss,
        "details": {"files_scanned": scanned, "rss_scope": "in_process_none"},
    }


def _is_junit_testcase_skipped(case: ET.Element) -> bool:
    """Return True when a JUnit testcase element represents a skipped or disabled test.

    @satisfies REQ-VG-011-06
    """
    if case.find("skipped") is not None:
        return True
    return case.attrib.get("status", "").strip().lower() in {"skipped", "disabled", "notrun"}


def _parse_non_negative_junit_int(raw: str, label: str) -> int:
    """Parse a non-negative integer attribute from a JUnit XML element.

    @satisfies REQ-VG-011-06
    """
    try:
        value = int(str(raw).strip())
    except ValueError as exc:
        raise RuntimeError(f"{label} is not a valid integer: {raw!r}") from exc
    if value < 0:
        raise RuntimeError(f"{label} must be non-negative, got {value}")
    return value


def _check_one_junit_suite_attrs(gid: str, elem: ET.Element) -> None:
    """Verify aggregate JUnit attributes match direct or nested testcase counts.

    @satisfies REQ-VG-011-06
    """
    has_child_suite = elem.find("testsuite") is not None
    direct_cases = elem.findall("testcase")
    sub_cases = list(elem.iter("testcase"))
    name = elem.attrib.get("name", elem.tag)

    def _allowed(direct_n: int, sub_n: int) -> set[int]:
        return {direct_n, sub_n} if has_child_suite else {sub_n}

    direct_fail = sum(1 for c in direct_cases if c.find("failure") is not None)
    sub_fail = sum(1 for c in sub_cases if c.find("failure") is not None)
    direct_err = sum(1 for c in direct_cases if c.find("error") is not None)
    sub_err = sum(1 for c in sub_cases if c.find("error") is not None)
    direct_skip = sum(1 for c in direct_cases if _is_junit_testcase_skipped(c))
    sub_skip = sum(1 for c in sub_cases if _is_junit_testcase_skipped(c))

    if "tests" in elem.attrib:
        declared = _parse_non_negative_junit_int(elem.attrib["tests"], f"Gate '{gid}' suite '{name}' tests")
        if declared not in _allowed(len(direct_cases), len(sub_cases)):
            raise RuntimeError(f"Gate '{gid}' JUnit suite '{name}' tests={declared} mismatches testcase count")
    if "failures" in elem.attrib:
        declared_f = _parse_non_negative_junit_int(elem.attrib["failures"], f"Gate '{gid}' suite '{name}' failures")
        if declared_f > 0 or declared_f not in _allowed(direct_fail, sub_fail):
            raise RuntimeError(f"Gate '{gid}' JUnit suite '{name}' failures={declared_f} inconsistent or non-zero")
    if "errors" in elem.attrib:
        declared_e = _parse_non_negative_junit_int(elem.attrib["errors"], f"Gate '{gid}' suite '{name}' errors")
        if declared_e > 0 or declared_e not in _allowed(direct_err, sub_err):
            raise RuntimeError(f"Gate '{gid}' JUnit suite '{name}' errors={declared_e} inconsistent or non-zero")
    if "skipped" in elem.attrib:
        declared_s = _parse_non_negative_junit_int(elem.attrib["skipped"], f"Gate '{gid}' suite '{name}' skipped")
        if declared_s not in _allowed(direct_skip, sub_skip):
            raise RuntimeError(f"Gate '{gid}' JUnit suite '{name}' skipped={declared_s} mismatches testcase count")


def _validate_junit_suite_consistency(gid: str, suites: list[ET.Element], xml_root: ET.Element) -> None:
    """Validate aggregate count consistency on every JUnit suite and root element.

    @satisfies REQ-VG-011-06
    """
    elements = [xml_root, *suites] if xml_root.tag == "testsuites" else suites
    for elem in elements:
        _check_one_junit_suite_attrs(gid, elem)


def _validate_junit_summary_only(gid: str, suites: list[ET.Element], min_tests: int) -> tuple[int, dict[str, Any]]:
    """Validate explicit summary-only JUnit XML using leaf suites without double-counting.

    @satisfies REQ-VG-011-06
    """
    leaf_suites = [suite for suite in suites if suite.find("testsuite") is None]
    total = 0
    skipped = 0
    failures = 0
    errors = 0
    for suite in leaf_suites:
        s_tests = _parse_non_negative_junit_int(suite.attrib.get("tests", "0"), f"Gate '{gid}' tests")
        s_fail = _parse_non_negative_junit_int(suite.attrib.get("failures", "0"), f"Gate '{gid}' failures")
        s_err = _parse_non_negative_junit_int(suite.attrib.get("errors", "0"), f"Gate '{gid}' errors")
        s_skip = _parse_non_negative_junit_int(suite.attrib.get("skipped", "0"), f"Gate '{gid}' skipped")
        s_dis = _parse_non_negative_junit_int(suite.attrib.get("disabled", "0"), f"Gate '{gid}' disabled")
        if s_skip + s_dis > s_tests:
            raise RuntimeError(f"Gate '{gid}' JUnit summary has skipped+disabled > tests")
        total += s_tests
        skipped += s_skip + s_dis
        failures += s_fail
        errors += s_err
    passed = total - skipped
    if failures or errors or passed < min_tests:
        raise RuntimeError(
            f"Gate '{gid}' JUnit summary failed: passed={passed} (min {min_tests}), "
            f"skipped={skipped}, failures={failures}, errors={errors}"
        )
    return passed, {
        "evidence_level": "summary_only",
        "passed": passed,
        "skipped": skipped,
        "failures": 0,
        "errors": 0,
    }


def _validate_junit_xml_report(gid: str, path: pathlib.Path, gate: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Validate a JUnit XML report at testcase level and return passed count and details.

    @satisfies REQ-VG-011-04
    """
    xml_root = ET.parse(path).getroot()
    if xml_root.tag not in {"testsuite", "testsuites"}:
        raise RuntimeError(f"Gate '{gid}' JUnit XML has invalid root tag: '{xml_root.tag}'")
    suites = [xml_root] if xml_root.tag == "testsuite" else list(xml_root.findall(".//testsuite"))
    if not suites:
        raise RuntimeError(f"Gate '{gid}' JUnit XML contains no testsuite entries")
    min_tests = int(gate.get("min_tests", 1))
    all_cases = list(xml_root.iter("testcase"))
    if not all_cases:
        if bool(gate.get("allow_summary_only", False)):
            return _validate_junit_summary_only(gid, suites, min_tests)
        raise RuntimeError(
            f"Gate '{gid}' JUnit XML contains no <testcase> records "
            "(set allow_summary_only = true to permit summary-only evidence)"
        )
    case_failures = sum(1 for c in all_cases if c.find("failure") is not None)
    case_errors = sum(1 for c in all_cases if c.find("error") is not None)
    case_skipped = sum(1 for c in all_cases if _is_junit_testcase_skipped(c))
    case_passed = sum(
        1
        for c in all_cases
        if c.find("failure") is None and c.find("error") is None and not _is_junit_testcase_skipped(c)
    )
    if case_failures or case_errors:
        raise RuntimeError(
            f"Gate '{gid}' JUnit XML failed: failures={case_failures}, errors={case_errors}, passed={case_passed}"
        )
    _validate_junit_suite_consistency(gid, suites, xml_root)
    if case_passed < min_tests:
        raise RuntimeError(
            f"Gate '{gid}' JUnit XML passed {case_passed} cases (min {min_tests}; skipped={case_skipped})"
        )
    return case_passed, {
        "evidence_level": "testcase",
        "passed": case_passed,
        "skipped": case_skipped,
        "failures": 0,
        "errors": 0,
    }


def _parse_finite_metric_number(raw: Any, label: str, *, allow_numeric_strings: bool = False) -> float:
    """Validate and convert a metric value or limit to a finite floating-point number.

    @satisfies REQ-VG-011-06
    """
    if raw is None or isinstance(raw, bool):
        raise RuntimeError(f"{label} must be a finite number, got {raw!r}")
    if isinstance(raw, (int, float)):
        value = float(raw)
    elif allow_numeric_strings and isinstance(raw, str):
        text = raw.strip()
        if not text:
            raise RuntimeError(f"{label} must be a finite number, got empty string")
        try:
            value = float(text)
        except ValueError as exc:
            raise RuntimeError(f"{label} is not numeric: {raw!r}") from exc
    else:
        raise RuntimeError(f"{label} must be a finite number, got {type(raw).__name__} ({raw!r})")
    if not math.isfinite(value):
        raise RuntimeError(f"{label} must be finite, got {raw!r}")
    return value


def _validate_metrics_json_report(gid: str, path: pathlib.Path, gate: dict[str, Any]) -> int:
    """Validate finite numeric upper and lower metric thresholds in a JSON report.

    @satisfies REQ-VG-011-04
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise RuntimeError(f"Gate '{gid}' metrics_json report must be a JSON object")
    allow_strings = bool(gate.get("allow_numeric_strings", False))
    max_limits = {
        key: _parse_finite_metric_number(lim, f"Gate '{gid}' max limit for '{key}'")
        for key, lim in gate.get("max_metrics", {}).items()
    }
    min_limits = {
        key: _parse_finite_metric_number(lim, f"Gate '{gid}' min limit for '{key}'")
        for key, lim in gate.get("min_metrics", {}).items()
    }
    for key in set(min_limits) & set(max_limits):
        if min_limits[key] > max_limits[key]:
            raise RuntimeError(
                f"Gate '{gid}' metric '{key}' has inverted bounds: min {min_limits[key]} > max {max_limits[key]}"
            )
    checked = 0
    for key, limit in max_limits.items():
        if key not in data:
            raise RuntimeError(f"Gate '{gid}' metric '{key}' missing from report")
        value = _parse_finite_metric_number(
            data[key], f"Gate '{gid}' metric '{key}'", allow_numeric_strings=allow_strings
        )
        if value > limit:
            raise RuntimeError(f"Gate '{gid}' metric '{key}' breached max {limit}: got {value}")
        checked += 1
    for key, limit in min_limits.items():
        if key not in data:
            raise RuntimeError(f"Gate '{gid}' metric '{key}' missing from report")
        value = _parse_finite_metric_number(
            data[key], f"Gate '{gid}' metric '{key}'", allow_numeric_strings=allow_strings
        )
        if value < limit:
            raise RuntimeError(f"Gate '{gid}' metric '{key}' below min {limit}: got {value}")
        checked += 1
    if checked < 1:
        raise RuntimeError(f"Gate '{gid}' metrics_json checked zero thresholds")
    return checked


def _validate_audit_json_report(gid: str, path: pathlib.Path, gate: dict[str, Any]) -> int:
    """Validate structured audit JSON metadata, status, and minimum check count.

    @satisfies REQ-VG-011-04
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    min_checks = int(gate.get("min_checks", 1))
    checks_passed = int(data.get("checks_passed", 0))
    failures = int(data.get("failures", 0))
    if (
        not str(data.get("protocol", "")).strip()
        or not str(data.get("auditor", "")).strip()
        or str(data.get("status", "")) != "PASS"
        or failures != 0
        or checks_passed < min_checks
    ):
        raise RuntimeError(
            f"Gate '{gid}' audit JSON invalid or failed (status={data.get('status')}, "
            f"checks_passed={checks_passed}, failures={failures})"
        )
    return checks_passed


def _run_structured_report_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Validate provenance and content of JUnit XML, SARIF, metrics, or audit JSON reports.

    @satisfies REQ-VG-011-03
    """
    del build_dir, timeout_s
    start, gid, fmt = time.monotonic(), str(gate["id"]), str(gate.get("format", ""))
    report_rel = str(gate.get("report_file", ""))
    if not report_rel:
        raise RuntimeError(f"Gate '{gid}' (structured_report) requires 'report_file'")
    path = config.source_root / report_rel
    if not path.is_file():
        raise RuntimeError(f"Gate '{gid}' missing structured report: {report_rel}")
    provenance = _validate_report_provenance(config, gate, path)
    extra_details: dict[str, Any] = {}
    if fmt == "junit_xml":
        tests_run, extra_details = _validate_junit_xml_report(gid, path, gate)
    elif fmt == "sarif_json":
        findings: list[str] = []
        disallowed = {str(lvl).lower() for lvl in gate.get("disallowed_levels", ["error"])}
        tests_run = _check_sarif_file(path, disallowed, findings)
        if findings:
            raise RuntimeError(f"Gate '{gid}' SARIF report failed:\n" + "\n".join(findings[:10]))
    elif fmt == "metrics_json":
        tests_run = _validate_metrics_json_report(gid, path, gate)
    elif fmt == "audit_json":
        tests_run = _validate_audit_json_report(gid, path, gate)
    else:
        raise RuntimeError(f"Gate '{gid}' unsupported structured_report format: '{fmt}'")
    details = {"format": fmt, "report_file": report_rel, "provenance": provenance, "rss_scope": "in_process_none", **extra_details}
    return {
        "id": gid, "category": str(gate["category"]), "driver": "structured_report",
        "status": "PASS", "tests_run": tests_run, "seconds": round(time.monotonic() - start, 3),
        "max_rss_kb": 0, "details": details,
    }


def _resolve_cli_cmd_prefix(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
) -> tuple[list[str], str]:
    """Resolve a Python or native executable CLI entrypoint for UX and a11y probes.

    @satisfies REQ-VG-011-03
    """
    gid = str(gate["id"])
    raw_entry = _expand_cmd_args([str(gate.get("entrypoint", "vanguard.py"))], config.source_root, build_dir)[0]
    entry = pathlib.Path(raw_entry)
    if not entry.is_absolute():
        entry = config.source_root / entry
    if not entry.is_file():
        raise RuntimeError(f"Gate '{gid}' missing CLI entrypoint: {entry}")
    prefix = [sys.executable, str(entry)] if entry.suffix == ".py" else [str(entry)]
    return prefix, entry.name


def _run_cli_usability_probes(
    config: VanguardConfig,
    gate: dict[str, Any],
    cmd_prefix: list[str],
    entry_name: str,
    timeout_s: float,
) -> tuple[int, float, int]:
    """Run CLI usability probes for help text, British English, SI units, and errors.

    @satisfies REQ-VG-011-04
    """
    gid = str(gate["id"])
    help_proc, total_elapsed, peak_rss = _run_bounded(
        [*cmd_prefix, "--help"], cwd=config.source_root, timeout_s=timeout_s
    )
    probes = 1
    if help_proc.returncode != 0 or not help_proc.stdout.strip():
        raise RuntimeError(f"Gate '{gid}' --help probe failed")
    uk_exempt = {str(x).lower() for x in gate.get("british_english_allowlist", [])}
    uk_issues = check_british_english(f"{entry_name} --help", help_proc.stdout, kind="prose", exempt_tokens=uk_exempt)
    if uk_issues:
        raise RuntimeError(f"Gate '{gid}' CLI help failed British English check:\n" + "\n".join(uk_issues[:10]))
    si_exempt = {str(x).lower() for x in gate.get("si_units_allowlist", [])}
    si_issues = check_metric_si_units(f"{entry_name} --help", help_proc.stdout, kind="prose", exempt_tokens=si_exempt)
    if si_issues:
        raise RuntimeError(f"Gate '{gid}' CLI help failed metric SI unit check:\n" + "\n".join(si_issues[:10]))
    for subcmd in gate.get("subcommands", []):
        sub_proc, elapsed, rss = _run_bounded(
            [*cmd_prefix, str(subcmd), "--help"], cwd=config.source_root, timeout_s=timeout_s
        )
        total_elapsed += elapsed
        peak_rss = max(peak_rss, rss)
        probes += 1
        if sub_proc.returncode != 0 or "usage:" not in sub_proc.stdout.lower():
            raise RuntimeError(f"Gate '{gid}' subcommand '{subcmd} --help' lacked usage text")
    bad_proc, elapsed, rss = _run_bounded(
        [*cmd_prefix, "__invalid_subcommand__"], cwd=config.source_root, timeout_s=timeout_s
    )
    total_elapsed += elapsed
    peak_rss = max(peak_rss, rss)
    probes += 1
    if bad_proc.returncode == 0 or "Traceback (most recent call last):" in bad_proc.stderr:
        raise RuntimeError(f"Gate '{gid}' invalid-command probe failed usability check")
    if not bad_proc.stderr.strip():
        raise RuntimeError(f"Gate '{gid}' invalid-command probe emitted empty diagnostic")
    return probes, total_elapsed, peak_rss


def _run_cli_accessibility_probes(
    config: VanguardConfig,
    gate: dict[str, Any],
    cmd_prefix: list[str],
    timeout_s: float,
) -> tuple[int, float, int]:
    """Run CLI accessibility probes for NO_COLOR plain-text and stream separation.

    @satisfies REQ-VG-011-04
    """
    gid = str(gate["id"])
    env = os.environ.copy()
    env["NO_COLOR"] = "1"  # uk-compat
    env["NO_COLOUR"] = "1"
    probe_specs = [
        (["--help"], True),
        *(([str(a) for a in raw], True) for raw in gate.get("extra_probes", [])),
        (["__invalid_subcommand__"], False),
    ]
    total_elapsed = 0.0
    peak_rss = 0
    for args, expect_ok in probe_specs:
        proc, elapsed, rss = _run_bounded([*cmd_prefix, *args], cwd=config.source_root, timeout_s=timeout_s, env=env)
        total_elapsed += elapsed
        peak_rss = max(peak_rss, rss)
        primary = proc.stdout if expect_ok else proc.stderr
        rc_ok = (proc.returncode == 0 and not proc.stderr.strip()) if expect_ok else (proc.returncode != 0)
        if not rc_ok or not primary.strip():
            raise RuntimeError(f"Gate '{gid}' accessibility probe {args} failed stream or exit check")
        if _ANSI_RE.search(primary) or _BOX_DRAWING_RE.search(primary):
            raise RuntimeError(f"Gate '{gid}' accessibility violation: ANSI or box-drawing output in {args}")
    return len(probe_specs), total_elapsed, peak_rss


def _run_cli_ux_a11y_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Verify CLI usability ergonomics or plain-text accessibility guarantees.

    @satisfies REQ-VG-011-03
    """
    gid = str(gate["id"])
    mode = str(gate.get("mode", "usability"))
    cmd_prefix, entry_name = _resolve_cli_cmd_prefix(config, gate, build_dir)
    if mode == "usability":
        probes, total_elapsed, peak_rss = _run_cli_usability_probes(config, gate, cmd_prefix, entry_name, timeout_s)
    elif mode == "accessibility":
        probes, total_elapsed, peak_rss = _run_cli_accessibility_probes(config, gate, cmd_prefix, timeout_s)
    else:
        raise RuntimeError(f"Gate '{gid}' unsupported cli_ux_a11y mode: '{mode}'")
    _validate_gate_budgets(gate, round(total_elapsed, 3), peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "cli_ux_a11y",
        "status": "PASS",
        "tests_run": probes,
        "seconds": round(total_elapsed, 3),
        "max_rss_kb": peak_rss,
        "details": {"mode": mode},
    }

