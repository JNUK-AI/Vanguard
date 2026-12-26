"""Command, CTest, C++ coverage/sanitiser, Python unittest, coverage, and fuzz drivers."""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .coverage_check import meets_coverage_threshold
from .test_matrix_runtime import (
    _COLLECTOR_SENTINEL,
    _expand_cmd_args,
    _overlay_config_section,
    _parse_collector_json,
    _run_bounded,
    _run_gate_in_supervisor,
    _validate_gate_budgets,
)

_CTEST_TOTAL_RE = re.compile(r"\b(\d+)\s+tests?\s+failed\s+out\s+of\s+(\d+)\b|\b100%\s+tests\s+passed,\s+0\s+tests\s+failed\s+out\s+of\s+(\d+)\b")
_GTEST_PASSED_RE = re.compile(r"\[\s*PASSED\s*\]\s*(\d+)\s+tests?\.")


_PY_COV_HELPER = r'''
import ast, json, os, pathlib, sys, unittest

root = pathlib.Path(sys.argv[1]).resolve()
scope_dirs = json.loads(sys.argv[2])
targets = json.loads(sys.argv[3])
sys.path.insert(0, str(root))

scoped_files = {}
for rel_dir in scope_dirs:
    base = (root / rel_dir).resolve()
    candidates = [base] if base.is_file() else sorted(base.rglob("*.py"))
    for path in candidates:
        if path.suffix != ".py" or "__pycache__" in path.parts:
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        code = compile(source, str(path), "exec")
        exec_lines = set()
        funcs = set()
        branches = []

        def walk_code(obj):
            if getattr(obj, "co_name", "") == "__annotate__":
                return
            for _, _, lineno in obj.co_lines():
                if lineno is not None and lineno > 0:
                    exec_lines.add(lineno)
            for const in obj.co_consts:
                if hasattr(const, "co_lines"):
                    walk_code(const)

        walk_code(code)

        def collect_body_lines(stmts):
            lines = set()
            for stmt in stmts:
                for sub in ast.walk(stmt):
                    ln = getattr(sub, "lineno", None)
                    if ln is not None:
                        lines.add(ln)
            return lines

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.add(node.lineno)
            elif isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                if not node.body:
                    continue
                first_body = node.body[0].lineno
                cond_end = getattr(node.test, "end_lineno", node.lineno) if isinstance(node, (ast.If, ast.While)) else node.lineno
                cond_lines = set(range(node.lineno, max(node.lineno, cond_end) + 1))
                body_lines = collect_body_lines(node.body)
                if not body_lines:
                    body_lines = {first_body}
                branches.append((node.lineno, cond_lines, body_lines))

        scoped_files[str(path.resolve())] = {
            "rel": path.relative_to(root).as_posix(),
            "exec_lines": exec_lines,
            "funcs": funcs,
            "branches": branches,
        }

hit_lines = {k: set() for k in scoped_files}
hit_funcs = {k: set() for k in scoped_files}
edges = {k: set() for k in scoped_files}
last_line = {}
_path_cache = {}
_realpath = os.path.realpath

def tracer(frame, event, arg):
    raw_name = frame.f_code.co_filename
    fname = _path_cache.get(raw_name)
    if fname is None:
        if raw_name in _path_cache:
            return None
        resolved = _realpath(raw_name)
        fname = resolved if resolved in scoped_files else ""
        _path_cache[raw_name] = fname
    if not fname:
        return None
    if event == "call":
        hit_funcs[fname].add(frame.f_code.co_firstlineno)
        last_line[id(frame)] = None
        return tracer
    if event == "line":
        ln = frame.f_lineno
        hit_lines[fname].add(ln)
        prev = last_line.get(id(frame))
        if prev is not None and prev != ln:
            edges[fname].add((prev, ln))
        last_line[id(frame)] = ln
        return tracer
    if event == "return":
        prev = last_line.get(id(frame))
        if prev is not None:
            edges[fname].add((prev, 0))
        last_line.pop(id(frame), None)
        return None
    return tracer

class _CollectorResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = 0

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed += 1

sys.settrace(tracer)
try:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for target in targets:
        suite.addTests(loader.loadTestsFromName(target))
    result = _CollectorResult()
    suite.run(result)
finally:
    sys.settrace(None)

for label, entries in (("ERROR", result.errors), ("FAIL", result.failures)):
    for case, tb in entries:
        sys.stderr.write(f"{label}: {case}\n{tb}\n")

if not result.wasSuccessful():
    print("VANGUARD_TEST_COLLECTOR_JSON:" + json.dumps({
        "ok": False,
        "passed": result.passed,
        "skipped": len(result.skipped),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
        "total_run": result.testsRun,
        "tests_run": result.passed,
    }))
    sys.exit(1)

lines_total = 0
lines_hit = 0
funcs_total = 0
funcs_hit = 0
branches_total = 0
branches_hit = 0
per_file = {}

for fname, info in sorted(scoped_files.items(), key=lambda kv: kv[1]["rel"]):
    fl_total = len(info["exec_lines"])
    fl_hit = len(info["exec_lines"] & hit_lines[fname])
    ff_total = len(info["funcs"])
    ff_hit = len(info["funcs"] & hit_funcs[fname])
    fb_total = 0
    fb_hit = 0
    file_edges = edges[fname]
    for _, cond_lines, body_lines in info["branches"]:
        fb_total += 2
        true_seen = any(src in cond_lines and dst in body_lines for src, dst in file_edges)
        false_seen = any(src in cond_lines and dst not in cond_lines and dst not in body_lines for src, dst in file_edges)
        if true_seen:
            fb_hit += 1
        if false_seen:
            fb_hit += 1
    lines_total += fl_total
    lines_hit += fl_hit
    funcs_total += ff_total
    funcs_hit += ff_hit
    branches_total += fb_total
    branches_hit += fb_hit
    per_file[info["rel"]] = {
        "lines_covered": fl_hit,
        "lines_total": fl_total,
        "line_pct": None if fl_total == 0 else round(fl_hit * 100.0 / fl_total, 1),
        "functions_covered": ff_hit,
        "functions_total": ff_total,
        "function_pct": None if ff_total == 0 else round(ff_hit * 100.0 / ff_total, 1),
        "branches_covered": fb_hit,
        "branches_total": fb_total,
        "branch_pct": None if fb_total == 0 else round(fb_hit * 100.0 / fb_total, 1),
    }

print("VANGUARD_TEST_COLLECTOR_JSON:" + json.dumps({
    "ok": True,
    "passed": result.passed,
    "skipped": len(result.skipped),
    "failures": len(result.failures),
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "unexpected_successes": len(result.unexpectedSuccesses),
    "total_run": result.testsRun,
    "tests_run": result.passed,
    "lines_covered": lines_hit,
    "lines_total": lines_total,
    "line_pct": None if lines_total == 0 else round(lines_hit * 100.0 / lines_total, 1),
    "functions_covered": funcs_hit,
    "functions_total": funcs_total,
    "function_pct": None if funcs_total == 0 else round(funcs_hit * 100.0 / funcs_total, 1),
    "branches_covered": branches_hit,
    "branches_total": branches_total,
    "branch_pct": None if branches_total == 0 else round(branches_hit * 100.0 / branches_total, 1),
    "per_file": per_file,
}))
'''


_PY_UNITTEST_HELPER = r'''
import json, pathlib, sys, unittest

root = pathlib.Path(sys.argv[1]).resolve()
targets = json.loads(sys.argv[2])
sys.path.insert(0, str(root))

class _CollectorResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.passed = 0

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed += 1

loader = unittest.TestLoader()
suite = unittest.TestSuite()
for target in targets:
    suite.addTests(loader.loadTestsFromName(target))
result = _CollectorResult()
suite.run(result)
for label, entries in (("ERROR", result.errors), ("FAIL", result.failures)):
    for case, tb in entries:
        sys.stderr.write(f"{label}: {case}\n{tb}\n")
payload = {
    "ok": result.wasSuccessful(),
    "passed": result.passed,
    "skipped": len(result.skipped),
    "failures": len(result.failures),
    "errors": len(result.errors),
    "expected_failures": len(result.expectedFailures),
    "unexpected_successes": len(result.unexpectedSuccesses),
    "total_run": result.testsRun,
}
print("VANGUARD_TEST_COLLECTOR_JSON:" + json.dumps(payload))
sys.exit(0 if payload["ok"] else 1)
'''


_PY_FUZZ_HELPER = r'''
import importlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1]).resolve()
target = sys.argv[2]
iterations = int(sys.argv[3])
seed = int(sys.argv[4])
sys.path.insert(0, str(root))
mod_name, func_name = target.split(":", 1)
mod = importlib.import_module(mod_name)
fn = getattr(mod, func_name)
res = fn(iterations=iterations, seed=seed)
print(json.dumps(res))
'''


def _resolve_command_tests_run(gate: dict[str, Any], stdout: str) -> int:
    """Resolve executed test count from command output regex, GoogleTest, or config.

    @satisfies REQ-VG-011-02
    """
    gid = str(gate["id"])
    regex_raw = gate.get("tests_run_regex")
    if regex_raw:
        match = re.search(str(regex_raw), stdout)
        if match is None:
            raise RuntimeError(f"Gate '{gid}' tests_run_regex /{regex_raw}/ did not match stdout")
        count = int(match.group(1))
        if count < 1:
            raise RuntimeError(f"Gate '{gid}' reported zero tests run")
        return count
    gtest_match = _GTEST_PASSED_RE.search(stdout)
    if gtest_match is not None:
        actual = int(gtest_match.group(1))
        if actual < 1:
            raise RuntimeError(f"Gate '{gid}' GoogleTest summary reported zero passed tests")
        if "tests_run" in gate and int(gate["tests_run"]) > actual:
            raise RuntimeError(
                f"Gate '{gid}' declared tests_run={gate['tests_run']} exceeds GoogleTest passed={actual}"
            )
        return actual
    count = int(gate.get("tests_run", 1))
    if count < 1:
        raise RuntimeError(f"Gate '{gid}' reported zero tests run")
    return count


def _run_command_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Execute a declarative command gate with exit, regex, and budget checks.

    @satisfies REQ-VG-011-02
    """
    raw_cmd = list(gate.get("cmd", []))
    if not raw_cmd:
        raise RuntimeError(f"Gate '{gate['id']}' (command) has empty 'cmd'")
    cmd = _expand_cmd_args(raw_cmd, config.source_root, build_dir)
    env = os.environ.copy()
    for key, val in gate.get("env", {}).items():
        env[str(key)] = str(val)
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s, env=env)
    expected_rc = int(gate.get("expected_exit_code", 0))
    if proc.returncode != expected_rc:
        raise RuntimeError(
            f"Gate '{gate['id']}' exited with {proc.returncode} (expected {expected_rc}): "
            f"{(proc.stderr or proc.stdout).strip()[:400]}"
        )
    stdout_re = gate.get("stdout_regex")
    if stdout_re and not re.search(str(stdout_re), proc.stdout):
        raise RuntimeError(f"Gate '{gate['id']}' stdout did not match /{stdout_re}/")
    stderr_re = gate.get("stderr_regex")
    if stderr_re and not re.search(str(stderr_re), proc.stderr):
        raise RuntimeError(f"Gate '{gate['id']}' stderr did not match /{stderr_re}/")
    forbid_re = gate.get("forbid_stdout_regex")
    if forbid_re and re.search(str(forbid_re), proc.stdout):
        raise RuntimeError(f"Gate '{gate['id']}' stdout matched forbidden /{forbid_re}/")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    tests_run = _resolve_command_tests_run(gate, proc.stdout)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "command",
        "status": "PASS",
        "tests_run": tests_run,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"exit_code": proc.returncode, "rss_scope": "child_process_tree"},
    }


def _run_ctest_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Execute a CTest label suite and reject zero matched tests.

    @satisfies REQ-VG-011-02
    """
    target_dir = build_dir
    if gate.get("build_dir"):
        target_dir = (config.source_root / str(gate["build_dir"])).resolve()
    if target_dir is None or not target_dir.is_dir():
        raise RuntimeError(f"Gate '{gate['id']}' (ctest) missing build directory: {target_dir}")
    ctest_bin = str(gate.get("ctest_bin", "ctest"))
    cmd = [ctest_bin, "--test-dir", str(target_dir), "--output-on-failure", "--timeout", str(max(1, int(timeout_s)))]
    label = gate.get("label")
    if label:
        cmd.extend(["-L", str(label)])
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s + 5.0)
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gate['id']}' (ctest) failed:\n{combined[:500]}")
    if "No tests were found" in combined:
        raise RuntimeError(f"Gate '{gate['id']}' (ctest) matched zero tests (vacuous pass rejected)")
    total = 0
    match = _CTEST_TOTAL_RE.search(combined)
    if match:
        total = int(match.group(2) or match.group(3) or 0)
    if total < int(gate.get("min_tests", 1)):
        raise RuntimeError(f"Gate '{gate['id']}' (ctest) ran {total} tests (min {int(gate.get('min_tests', 1))})")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "ctest",
        "status": "PASS",
        "tests_run": total,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"label": label or ""},
    }


def _run_cpp_coverage_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Run C++ gcov line, function, and branch coverage through the matrix runner.

    @satisfies REQ-VG-011-02
    """
    gid = str(gate["id"])
    target_build = build_dir.resolve() if build_dir is not None else (config.source_root / "build").resolve()
    target_build.mkdir(parents=True, exist_ok=True)
    overrides = dict(gate)
    overrides["timeout_s"] = timeout_s
    overlaid = _overlay_config_section(config, "coverage", overrides)
    rc, elapsed, peak_rss, tail = _run_gate_in_supervisor("coverage", overlaid, target_build, timeout_s)
    if rc != 0:
        raise RuntimeError(f"Gate '{gid}' (cpp_coverage) failed with exit code {rc}:\n{tail}")
    summary_path = target_build / "coverage" / "coverage_summary.json"
    if not summary_path.is_file():
        raise RuntimeError(f"Gate '{gid}' (cpp_coverage) missing coverage_summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    per_file = summary.get("per_file", {})
    if int(summary.get("lines_total", 0)) < 1 or not per_file:
        raise RuntimeError(f"Gate '{gid}' (cpp_coverage) recorded zero covered files or lines")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "cpp_coverage",
        "status": "PASS",
        "tests_run": len(per_file),
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {
            "line_pct": summary["line_pct"],
            "function_pct": summary["function_pct"],
            "branch_pct": summary["branch_pct"],
            "rss_scope": "child_process_tree",
        },
    }


def _run_cpp_sanitisers_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Build and run C++ libFuzzer and ASan/UBSan suites through the matrix runner.

    @satisfies REQ-VG-011-02
    """
    gid = str(gate["id"])
    target_build = build_dir.resolve() if build_dir is not None else (config.source_root / "build").resolve()
    target_build.mkdir(parents=True, exist_ok=True)
    overrides = dict(gate)
    overrides["timeout_s"] = timeout_s
    overrides["allow_empty"] = False
    if "test_suites" in gate and "require_all_glob" not in gate and "require_all_globs" not in gate:
        overrides["require_all_glob"] = None
        overrides["require_all_globs"] = None
    overlaid = _overlay_config_section(config, "sanitisers", overrides)
    target_count = len(overlaid.sanitisers.get("fuzz_targets", [])) + len(
        overlaid.sanitisers.get("test_suites", [])
    )
    if target_count < 1:
        raise RuntimeError(f"Gate '{gid}' (cpp_sanitisers) configured zero fuzz targets or test suites")
    rc, elapsed, peak_rss, tail = _run_gate_in_supervisor("sanitisers", overlaid, target_build, timeout_s)
    if rc != 0:
        raise RuntimeError(f"Gate '{gid}' (cpp_sanitisers) failed with exit code {rc}:\n{tail}")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "cpp_sanitisers",
        "status": "PASS",
        "tests_run": target_count,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"targets_run": target_count, "rss_scope": "child_process_tree"},
    }


def _run_python_unittest_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Run Python unittest targets and count only passing test methods.

    @satisfies REQ-VG-011-02
    """
    del build_dir
    gid = str(gate["id"])
    targets = [str(t) for t in gate.get("targets", [])]
    if not targets:
        raise RuntimeError(f"Gate '{gid}' (python_unittest) has empty 'targets'")
    cmd = [sys.executable, "-c", _PY_UNITTEST_HELPER, str(config.source_root), json.dumps(targets)]
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s)
    payload = _parse_collector_json(proc.stdout, _COLLECTOR_SENTINEL, gid)
    failures, errors = int(payload.get("failures", 0)), int(payload.get("errors", 0))
    unexpected = int(payload.get("unexpected_successes", 0))
    if proc.returncode != 0 or not payload.get("ok") or failures or errors or unexpected:
        raise RuntimeError(f"Gate '{gid}' (python_unittest) failed:\n{(proc.stderr or proc.stdout)[-800:]}")
    passed = int(payload.get("passed", 0))
    skipped = int(payload.get("skipped", 0))
    expected_failures = int(payload.get("expected_failures", 0))
    min_tests = int(gate.get("min_tests", 1))
    if passed < min_tests:
        raise RuntimeError(
            f"Gate '{gid}' passed {passed} unit tests (min {min_tests}; "
            f"skipped={skipped}, expected_failures={expected_failures})"
        )
    _validate_gate_budgets(gate, elapsed, peak_rss)
    details = {
        "targets": targets,
        "passed": passed,
        "skipped": skipped,
        "failures": failures,
        "errors": errors,
        "expected_failures": expected_failures,
        "unexpected_successes": unexpected,
        "total_run": int(payload.get("total_run", passed)),
        "rss_scope": "child_process_tree",
    }
    return {
        "id": gid, "category": str(gate["category"]), "driver": "python_unittest",
        "status": "PASS", "tests_run": passed, "seconds": elapsed,
        "max_rss_kb": peak_rss, "details": details,
    }


def _check_python_per_file_coverage(gid: str, gate: dict[str, Any], summary: dict[str, Any]) -> None:
    """Verify optional per-file Python coverage floors across non-empty source files.

    @satisfies REQ-VG-011-02
    """
    min_line = gate.get("min_file_line_pct")
    min_func = gate.get("min_file_function_pct")
    min_branch = gate.get("min_file_branch_pct")
    if min_line is None and min_func is None and min_branch is None:
        return
    failures: list[str] = []
    for rel, metrics in sorted(summary.get("per_file", {}).items()):
        lt = int(metrics.get("lines_total", 0))
        if lt == 0:
            continue
        checks = (
            ("lines", int(metrics.get("lines_covered", 0)), lt, min_line, False),
            ("functions", int(metrics.get("functions_covered", 0)), int(metrics.get("functions_total", 0)), min_func, True),
            ("branches", int(metrics.get("branches_covered", 0)), int(metrics.get("branches_total", 0)), min_branch, True),
        )
        for label, cov, total, floor, zero_ok in checks:
            if floor is not None and not meets_coverage_threshold(cov, total, floor, zero_total_passes=zero_ok):
                pct = "n/a" if total == 0 else f"{round(cov * 100.0 / total, 1)}%"
                failures.append(f"{rel} {label} {cov}/{total} ({pct}, min {floor}%)")
    if failures:
        raise RuntimeError(f"Gate '{gid}' per-file coverage below floor:\n  " + "\n  ".join(failures))


def _check_python_coverage_thresholds(gid: str, gate: dict[str, Any], summary: dict[str, Any]) -> None:
    """Verify measured Python line, function, and branch coverage meets exact thresholds.

    @satisfies REQ-VG-011-02
    """
    min_line = gate.get("min_line_pct", 80.0)
    min_func = gate.get("min_function_pct", 85.0)
    min_branch = gate.get("min_branch_pct", 65.0)
    lc, lt = int(summary["lines_covered"]), int(summary["lines_total"])
    fc, ft = int(summary["functions_covered"]), int(summary["functions_total"])
    bc, bt = int(summary["branches_covered"]), int(summary["branches_total"])
    lines_ok = meets_coverage_threshold(lc, lt, min_line, zero_total_passes=False)
    funcs_ok = meets_coverage_threshold(fc, ft, min_func, zero_total_passes=False)
    branches_ok = meets_coverage_threshold(bc, bt, min_branch, zero_total_passes=True)
    if not (lines_ok and funcs_ok and branches_ok):
        line_txt = "n/a" if summary.get("line_pct") is None else f"{summary['line_pct']}%"
        func_txt = "n/a" if summary.get("function_pct") is None else f"{summary['function_pct']}%"
        branch_txt = "n/a" if summary.get("branch_pct") is None else f"{summary['branch_pct']}%"
        raise RuntimeError(
            f"Gate '{gid}' coverage below threshold: "
            f"lines {lc}/{lt} ({line_txt}, min {min_line}%), "
            f"functions {fc}/{ft} ({func_txt}, min {min_func}%), "
            f"branches {bc}/{bt} ({branch_txt}, min {min_branch}%)"
        )
    _check_python_per_file_coverage(gid, gate, summary)


def _run_python_coverage_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Measure Python line, function, and AST-branch coverage using stdlib tracing.

    @satisfies REQ-VG-011-02
    """
    gid = str(gate["id"])
    scope_dirs = [str(s) for s in gate.get("scope_dirs", [])]
    targets = [str(t) for t in gate.get("targets", [])]
    if not scope_dirs or not targets:
        raise RuntimeError(f"Gate '{gid}' (python_coverage) requires 'scope_dirs' and 'targets'")
    cmd = [sys.executable, "-c", _PY_COV_HELPER, str(config.source_root), json.dumps(scope_dirs), json.dumps(targets)]
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gid}' (python_coverage) tests failed:\n{(proc.stderr or proc.stdout)[-800:]}")
    summary = _parse_collector_json(proc.stdout, _COLLECTOR_SENTINEL, gid)
    passed = int(summary.get("passed", 0))
    min_tests = int(gate.get("min_tests", 1))
    if not summary.get("ok") or passed < min_tests:
        raise RuntimeError(
            f"Gate '{gid}' (python_coverage) passed {passed} tests (min {min_tests}; "
            f"skipped={int(summary.get('skipped', 0))})"
        )
    _check_python_coverage_thresholds(gid, gate, summary)
    if build_dir is not None:
        out_dir = build_dir / "verification"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "python_coverage_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "python_coverage",
        "status": "PASS",
        "tests_run": passed,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {
            "line_pct": summary["line_pct"],
            "function_pct": summary["function_pct"],
            "branch_pct": summary["branch_pct"],
            "passed": passed,
            "skipped": int(summary.get("skipped", 0)),
            "rss_scope": "child_process_tree",
        },
    }


def _run_python_fuzz_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Run a bounded Python fuzz callable inside an isolated child process.

    @satisfies REQ-VG-011-02
    """
    del build_dir
    target = str(gate.get("target", ""))
    if ":" not in target:
        raise RuntimeError(f"Gate '{gate['id']}' (python_fuzz) target must use 'module:callable'")
    iterations = int(gate.get("iterations", 200))
    min_iterations = int(gate.get("min_iterations", 100))
    seed = int(gate.get("seed", 1337))
    cmd = [sys.executable, "-c", _PY_FUZZ_HELPER, str(config.source_root), target, str(iterations), str(seed)]
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gate['id']}' (python_fuzz) crashed:\n{(proc.stderr or proc.stdout)[-800:]}")
    try:
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Gate '{gate['id']}' (python_fuzz) returned invalid JSON") from exc
    actual_iters = int(payload.get("iterations", 0))
    crashes = int(payload.get("crashes", 0))
    if crashes != 0:
        raise RuntimeError(f"Gate '{gate['id']}' (python_fuzz) found {crashes} crash(es)")
    if actual_iters < min_iterations:
        raise RuntimeError(
            f"Gate '{gate['id']}' (python_fuzz) ran {actual_iters} iterations (min {min_iterations})"
        )
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "python_fuzz",
        "status": "PASS",
        "tests_run": actual_iters,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"target": target, "seed": seed, "crashes": crashes},
    }

