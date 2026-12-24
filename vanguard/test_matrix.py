"""Full-spectrum software testing taxonomy, bounded execution, and closure engine."""

from __future__ import annotations

import ast
import json
import os
import pathlib
import re
import resource
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

from .config import VanguardConfig
from .coverage_check import run_coverage_check
from .sanitisers_check import run_sanitisers_check
from .ste100_check import check_british_english, check_metric_si_units

CANONICAL_TEST_CATEGORIES: tuple[str, ...] = (
    "unit",
    "smoke",
    "integration",
    "system",
    "coverage",
    "fuzz",
    "performance",
    "security",
    "resilience",
    "usability",
    "accessibility",
)

PROFILE_REQUIRED_CATEGORIES: dict[str, tuple[str, ...]] = {
    "full": CANONICAL_TEST_CATEGORIES,
    "application": CANONICAL_TEST_CATEGORIES,
    "cli_tool": CANONICAL_TEST_CATEGORIES,
    "service": (
        "unit",
        "smoke",
        "integration",
        "system",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
    "library": (
        "unit",
        "smoke",
        "integration",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
    "embedded": (
        "unit",
        "smoke",
        "integration",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
}

_UNITTEST_RAN_RE = re.compile(r"\bRan\s+(\d+)\s+tests?\b")
_CTEST_TOTAL_RE = re.compile(r"\b(\d+)\s+tests?\s+failed\s+out\s+of\s+(\d+)\b|\b100%\s+tests\s+passed,\s+0\s+tests\s+failed\s+out\s+of\s+(\d+)\b")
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

sys.settrace(tracer)
try:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for target in targets:
        suite.addTests(loader.loadTestsFromName(target))
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(suite)
finally:
    sys.settrace(None)

if not result.wasSuccessful():
    print(json.dumps({"ok": False, "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors)}))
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
        "line_pct": 100.0 if fl_total == 0 else round(fl_hit * 100.0 / fl_total, 1),
        "functions_covered": ff_hit,
        "functions_total": ff_total,
        "function_pct": 100.0 if ff_total == 0 else round(ff_hit * 100.0 / ff_total, 1),
        "branches_covered": fb_hit,
        "branches_total": fb_total,
        "branch_pct": 100.0 if fb_total == 0 else round(fb_hit * 100.0 / fb_total, 1),
    }

print(json.dumps({
    "ok": True,
    "tests_run": result.testsRun,
    "lines_covered": lines_hit,
    "lines_total": lines_total,
    "line_pct": 100.0 if lines_total == 0 else round(lines_hit * 100.0 / lines_total, 1),
    "functions_covered": funcs_hit,
    "functions_total": funcs_total,
    "function_pct": 100.0 if funcs_total == 0 else round(funcs_hit * 100.0 / funcs_total, 1),
    "branches_covered": branches_hit,
    "branches_total": branches_total,
    "branch_pct": 100.0 if branches_total == 0 else round(branches_hit * 100.0 / branches_total, 1),
    "per_file": per_file,
}))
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


def _rss_to_si_kb(raw_rss: int) -> int:
    """Convert POSIX getrusage ru_maxrss to decimal SI kilobytes (1 kB = 1000 B).

    @satisfies REQ-VG-011-01
    """
    rss_bytes = raw_rss if sys.platform == "darwin" else raw_rss * 1024
    return (rss_bytes + 999) // 1000


def _run_bounded(
    cmd: list[str],
    *,
    cwd: pathlib.Path,
    timeout_s: float,
    env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], float, int]:
    """Run a subprocess with a timeout and return process, wall seconds, and peak RSS kB.

    @satisfies REQ-VG-011-01
    """
    before_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    start = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Command timed out after {timeout_s} s: {cmd[0]}") from exc
    elapsed = round(time.monotonic() - start, 3)
    after_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    peak_rss = max(after_rss, before_rss)
    return proc, elapsed, peak_rss


def _expand_cmd_args(
    raw_cmd: list[str],
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
) -> list[str]:
    """Substitute standard path placeholders in a configured gate command list.

    @satisfies REQ-VG-011-01
    """
    bdir = str(build_dir) if build_dir is not None else str(source_root / "build")
    expanded: list[str] = []
    for part in raw_cmd:
        text = str(part)
        text = text.replace("{python}", sys.executable)
        text = text.replace("{source_root}", str(source_root))
        text = text.replace("{build_dir}", bdir)
        expanded.append(text)
    return expanded


def _validate_gate_budgets(gate: dict[str, Any], elapsed: float, peak_rss_kb: int) -> None:
    """Enforce optional wall-clock latency and peak RSS memory budgets on a gate.

    @satisfies REQ-VG-011-01
    """
    gid = str(gate["id"])
    max_wall = gate.get("max_wall_s", gate.get("max_wall_sec"))  # si-compat
    if max_wall is not None and elapsed > float(max_wall):
        raise RuntimeError(f"Gate '{gid}' exceeded wall-time budget: {elapsed} s > {float(max_wall)} s")
    max_rss = gate.get("max_rss_kb")
    if max_rss is not None and peak_rss_kb > int(max_rss):
        raise RuntimeError(f"Gate '{gid}' exceeded RSS budget: {peak_rss_kb} kB > {int(max_rss)} kB")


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
    tests_run = int(gate.get("tests_run", 1))
    if tests_run < 1:
        raise RuntimeError(f"Gate '{gate['id']}' reported zero tests run")
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "command",
        "status": "PASS",
        "tests_run": tests_run,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"exit_code": proc.returncode},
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


def _overlay_config_section(
    config: VanguardConfig,
    section_name: str,
    overrides: dict[str, Any],
) -> VanguardConfig:
    """Return a shallow VanguardConfig copy merging section_name with gate overrides.

    @satisfies REQ-VG-011-01
    """
    raw = dict(config.raw)
    merged = dict(config.section(section_name))
    ignored = {"id", "category", "driver", "max_wall_s", "max_wall_sec", "max_rss_kb"}  # si-compat
    for key, val in overrides.items():
        if key not in ignored:
            merged[key] = val
    raw[section_name] = merged
    return VanguardConfig(source_root=config.source_root, config_path=config.config_path, raw=raw)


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
    before_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    start = time.monotonic()
    rc = run_coverage_check(overlaid, target_build)
    elapsed = round(time.monotonic() - start, 3)
    after_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    peak_rss = max(after_rss, before_rss)
    if rc != 0:
        raise RuntimeError(f"Gate '{gid}' (cpp_coverage) failed with exit code {rc}")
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
    before_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    start = time.monotonic()
    rc = run_sanitisers_check(overlaid, target_build)
    elapsed = round(time.monotonic() - start, 3)
    after_rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    peak_rss = max(after_rss, before_rss)
    if rc != 0:
        raise RuntimeError(f"Gate '{gid}' (cpp_sanitisers) failed with exit code {rc}")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "cpp_sanitisers",
        "status": "PASS",
        "tests_run": target_count,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"targets_run": target_count},
    }


def _run_python_unittest_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Run Python unittest targets with a minimum executed test count.

    @satisfies REQ-VG-011-02
    """
    del build_dir
    targets = [str(t) for t in gate.get("targets", [])]
    if not targets:
        raise RuntimeError(f"Gate '{gate['id']}' (python_unittest) has empty 'targets'")
    cmd = [sys.executable, "-m", "unittest", *targets, "-v"]
    proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s)
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gate['id']}' (python_unittest) failed:\n{combined[-800:]}")
    match = _UNITTEST_RAN_RE.search(combined)
    ran = int(match.group(1)) if match else 0
    min_tests = int(gate.get("min_tests", 1))
    if ran < min_tests:
        raise RuntimeError(f"Gate '{gate['id']}' ran {ran} unit tests (min {min_tests})")
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "python_unittest",
        "status": "PASS",
        "tests_run": ran,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"targets": targets},
    }


def _check_python_coverage_thresholds(gid: str, gate: dict[str, Any], summary: dict[str, Any]) -> None:
    """Verify measured Python line, function, and branch coverage meets thresholds.

    @satisfies REQ-VG-011-02
    """
    min_line = float(gate.get("min_line_pct", 80.0))
    min_func = float(gate.get("min_function_pct", 85.0))
    min_branch = float(gate.get("min_branch_pct", 65.0))
    if (
        float(summary["line_pct"]) < min_line
        or float(summary["function_pct"]) < min_func
        or float(summary["branch_pct"]) < min_branch
    ):
        raise RuntimeError(
            f"Gate '{gid}' coverage below threshold: "
            f"lines {summary['line_pct']}% (min {min_line}%), "
            f"functions {summary['function_pct']}% (min {min_func}%), "
            f"branches {summary['branch_pct']}% (min {min_branch}%)"
        )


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
    try:
        summary = json.loads(proc.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Gate '{gid}' emitted invalid coverage JSON") from exc
    if not summary.get("ok") or int(summary.get("tests_run", 0)) < 1:
        raise RuntimeError(f"Gate '{gid}' executed zero coverage tests")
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
        "tests_run": int(summary["tests_run"]),
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {
            "line_pct": summary["line_pct"],
            "function_pct": summary["function_pct"],
            "branch_pct": summary["branch_pct"],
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
        scanned += _check_sarif_file(sarif_path, disallowed, findings)
    if scanned < 1:
        raise RuntimeError(f"Gate '{gate['id']}' (static_security) scanned zero files")
    if findings:
        raise RuntimeError(f"Gate '{gate['id']}' (static_security) failed:\n" + "\n".join(findings[:20]))
    elapsed = round(time.monotonic() - start, 3)
    rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    _validate_gate_budgets(gate, elapsed, rss)
    return {
        "id": str(gate["id"]),
        "category": str(gate["category"]),
        "driver": "static_security",
        "status": "PASS",
        "tests_run": scanned,
        "seconds": elapsed,
        "max_rss_kb": rss,
        "details": {"files_scanned": scanned},
    }


def _validate_junit_xml_report(gid: str, path: pathlib.Path, gate: dict[str, Any]) -> int:
    """Validate a JUnit XML report and return executed test count.

    @satisfies REQ-VG-011-04
    """
    xml_root = ET.parse(path).getroot()
    suites = [xml_root] if xml_root.tag == "testsuite" else list(xml_root.findall(".//testsuite"))
    if not suites:
        raise RuntimeError(f"Gate '{gid}' JUnit XML contains no testsuite entries")
    tests_run = 0
    failures = 0
    errors = 0
    for suite in suites:
        tests_run += int(suite.attrib.get("tests", 0))
        failures += int(suite.attrib.get("failures", 0))
        errors += int(suite.attrib.get("errors", 0))
    min_tests = int(gate.get("min_tests", 1))
    if failures or errors or tests_run < min_tests:
        raise RuntimeError(
            f"Gate '{gid}' JUnit XML failed: tests={tests_run} (min {min_tests}), failures={failures}, errors={errors}"
        )
    return tests_run


def _validate_metrics_json_report(gid: str, path: pathlib.Path, gate: dict[str, Any]) -> int:
    """Validate numeric upper and lower metric thresholds in a JSON report.

    @satisfies REQ-VG-011-04
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    checked = 0
    for key, limit in gate.get("max_metrics", {}).items():
        if key not in data or float(data[key]) > float(limit):
            raise RuntimeError(f"Gate '{gid}' metric '{key}' breached max {limit}: got {data.get(key)}")
        checked += 1
    for key, limit in gate.get("min_metrics", {}).items():
        if key not in data or float(data[key]) < float(limit):
            raise RuntimeError(f"Gate '{gid}' metric '{key}' below min {limit}: got {data.get(key)}")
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
    """Validate structured JUnit XML, SARIF JSON, metrics JSON, or audit JSON reports.

    @satisfies REQ-VG-011-03
    """
    del build_dir, timeout_s
    start = time.monotonic()
    gid = str(gate["id"])
    fmt = str(gate.get("format", ""))
    report_rel = str(gate.get("report_file", ""))
    if not report_rel:
        raise RuntimeError(f"Gate '{gid}' (structured_report) requires 'report_file'")
    path = config.source_root / report_rel
    if not path.is_file():
        raise RuntimeError(f"Gate '{gid}' missing structured report: {report_rel}")
    if fmt == "junit_xml":
        tests_run = _validate_junit_xml_report(gid, path, gate)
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
    elapsed = round(time.monotonic() - start, 3)
    rss = _rss_to_si_kb(int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "structured_report",
        "status": "PASS",
        "tests_run": tests_run,
        "seconds": elapsed,
        "max_rss_kb": rss,
        "details": {"format": fmt, "report_file": report_rel},
    }


def _run_cli_usability_probes(
    config: VanguardConfig,
    gate: dict[str, Any],
    entry: pathlib.Path,
    timeout_s: float,
) -> tuple[int, float, int]:
    """Run CLI usability probes for help text, British English, SI units, and errors.

    @satisfies REQ-VG-011-04
    """
    gid = str(gate["id"])
    help_proc, total_elapsed, peak_rss = _run_bounded(
        [sys.executable, str(entry), "--help"], cwd=config.source_root, timeout_s=timeout_s
    )
    probes = 1
    if help_proc.returncode != 0 or not help_proc.stdout.strip():
        raise RuntimeError(f"Gate '{gid}' --help probe failed")
    uk_exempt = {str(x).lower() for x in gate.get("british_english_allowlist", [])}
    uk_issues = check_british_english(f"{entry.name} --help", help_proc.stdout, kind="prose", exempt_tokens=uk_exempt)
    if uk_issues:
        raise RuntimeError(f"Gate '{gid}' CLI help failed British English check:\n" + "\n".join(uk_issues[:10]))
    si_exempt = {str(x).lower() for x in gate.get("si_units_allowlist", [])}
    si_issues = check_metric_si_units(f"{entry.name} --help", help_proc.stdout, kind="prose", exempt_tokens=si_exempt)
    if si_issues:
        raise RuntimeError(f"Gate '{gid}' CLI help failed metric SI unit check:\n" + "\n".join(si_issues[:10]))
    for subcmd in gate.get("subcommands", []):
        sub_proc, elapsed, rss = _run_bounded(
            [sys.executable, str(entry), str(subcmd), "--help"], cwd=config.source_root, timeout_s=timeout_s
        )
        total_elapsed += elapsed
        peak_rss = max(peak_rss, rss)
        probes += 1
        if sub_proc.returncode != 0 or "usage:" not in sub_proc.stdout.lower():
            raise RuntimeError(f"Gate '{gid}' subcommand '{subcmd} --help' lacked usage text")
    bad_proc, elapsed, rss = _run_bounded(
        [sys.executable, str(entry), "__invalid_subcommand__"], cwd=config.source_root, timeout_s=timeout_s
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
    entry: pathlib.Path,
    timeout_s: float,
) -> tuple[int, float, int]:
    """Run CLI accessibility probes for NO_COLOR plain-text and stream separation.

    @satisfies REQ-VG-011-04
    """
    gid = str(gate["id"])
    env = os.environ.copy()
    env["NO_COLOR"] = "1"  # uk-compat
    env["NO_COLOUR"] = "1"
    help_proc, total_elapsed, peak_rss = _run_bounded(
        [sys.executable, str(entry), "--help"], cwd=config.source_root, timeout_s=timeout_s, env=env
    )
    if help_proc.returncode != 0 or not help_proc.stdout.strip():
        raise RuntimeError(f"Gate '{gid}' accessibility --help probe failed")
    if help_proc.stderr.strip():
        raise RuntimeError(f"Gate '{gid}' accessibility violation: --help wrote to stderr")
    if _ANSI_RE.search(help_proc.stdout) or _BOX_DRAWING_RE.search(help_proc.stdout):
        raise RuntimeError(f"Gate '{gid}' accessibility violation: ANSI or box-drawing output under NO_COLOR=1")  # uk-compat
    err_proc, elapsed, rss = _run_bounded(
        [sys.executable, str(entry), "__invalid_subcommand__"], cwd=config.source_root, timeout_s=timeout_s, env=env
    )
    total_elapsed += elapsed
    peak_rss = max(peak_rss, rss)
    if err_proc.returncode == 0 or not err_proc.stderr.strip():
        raise RuntimeError(f"Gate '{gid}' accessibility error probe failed stream check")
    if _ANSI_RE.search(err_proc.stderr) or _BOX_DRAWING_RE.search(err_proc.stderr):
        raise RuntimeError(f"Gate '{gid}' accessibility violation: ANSI or box-drawing output in stderr")
    return 2, total_elapsed, peak_rss


def _run_cli_ux_a11y_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None = None,
    timeout_s: float = 60.0,
) -> dict[str, Any]:
    """Verify CLI usability ergonomics or plain-text accessibility guarantees.

    @satisfies REQ-VG-011-03
    """
    del build_dir
    gid = str(gate["id"])
    mode = str(gate.get("mode", "usability"))
    entry = config.source_root / str(gate.get("entrypoint", "vanguard.py"))
    if not entry.is_file():
        raise RuntimeError(f"Gate '{gid}' missing CLI entrypoint: {entry}")
    if mode == "usability":
        probes, total_elapsed, peak_rss = _run_cli_usability_probes(config, gate, entry, timeout_s)
    elif mode == "accessibility":
        probes, total_elapsed, peak_rss = _run_cli_accessibility_probes(config, gate, entry, timeout_s)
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


_DRIVER_DISPATCH: dict[
    str,
    Callable[[VanguardConfig, dict[str, Any], pathlib.Path | None, float], dict[str, Any]],
] = {
    "command": _run_command_driver,
    "ctest": _run_ctest_driver,
    "cpp_coverage": _run_cpp_coverage_driver,
    "cpp_sanitisers": _run_cpp_sanitisers_driver,
    "cpp_sanitizers": _run_cpp_sanitisers_driver,  # uk-compat
    "python_unittest": _run_python_unittest_driver,
    "python_coverage": _run_python_coverage_driver,
    "python_fuzz": _run_python_fuzz_driver,
    "static_security": _run_static_security_driver,
    "structured_report": _run_structured_report_driver,
    "cli_ux_a11y": _run_cli_ux_a11y_driver,
}


def _parse_testing_waivers(raw_waivers: list[dict[str, Any]]) -> tuple[list[dict[str, str]], set[str]]:
    """Validate and normalise explicit testing-category waivers.

    @satisfies REQ-VG-011-01
    """
    waivers: list[dict[str, str]] = []
    waived_cats: set[str] = set()
    for waiver in raw_waivers:
        cat = str(waiver.get("category", "")).strip()
        rationale = str(waiver.get("rationale", "")).strip()
        if cat not in CANONICAL_TEST_CATEGORIES:
            raise RuntimeError(f"Waiver uses unknown testing category: '{cat}'")
        if not rationale:
            raise RuntimeError(f"Waiver for '{cat}' is missing required non-empty rationale")
        if cat in waived_cats:
            raise RuntimeError(f"Duplicate waiver for testing category: '{cat}'")
        waived_cats.add(cat)
        waivers.append(
            {
                "category": cat,
                "rationale": rationale,
                "scope": str(waiver.get("scope", "project")),
                "approved_by": str(waiver.get("approved_by", "")),
            }
        )
    return waivers, waived_cats


def resolve_test_matrix_plan(config: VanguardConfig) -> tuple[str, list[dict[str, Any]], list[dict[str, str]]]:
    """Validate [testing] profile, gates, and waivers against the 11-discipline taxonomy.

    @satisfies REQ-VG-011-01
    """
    cfg = config.testing
    profile = str(cfg.get("profile", "full"))
    if profile not in PROFILE_REQUIRED_CATEGORIES:
        raise RuntimeError(f"Unknown [testing] profile: '{profile}'")
    require_explicit = bool(cfg.get("require_explicit_waivers", True))
    gates = list(cfg.get("gates", []))
    seen_ids: set[str] = set()
    covered_cats: set[str] = set()
    for gate in gates:
        gid = str(gate.get("id", "")).strip()
        cat = str(gate.get("category", "")).strip()
        driver = str(gate.get("driver", "")).strip()
        if not gid or gid in seen_ids:
            raise RuntimeError(f"Invalid or duplicate test gate id: '{gid}'")
        if cat not in CANONICAL_TEST_CATEGORIES:
            raise RuntimeError(f"Gate '{gid}' uses unknown category '{cat}'")
        if not driver:
            raise RuntimeError(f"Gate '{gid}' is missing driver")
        seen_ids.add(gid)
        covered_cats.add(cat)
    waivers, waived_cats = _parse_testing_waivers(list(cfg.get("waivers", [])))
    expected = CANONICAL_TEST_CATEGORIES if require_explicit else PROFILE_REQUIRED_CATEGORIES[profile]
    missing = [cat for cat in expected if cat not in covered_cats and cat not in waived_cats]
    if missing:
        raise RuntimeError(
            f"Testing taxonomy incomplete for profile '{profile}'; missing gates or explicit waivers for: {missing}"
        )
    return profile, gates, waivers


def run_test_matrix(config: VanguardConfig, build_dir: pathlib.Path | None = None) -> dict[str, Any]:
    """Execute all configured testing-matrix gates and emit a structured summary report.

    @satisfies REQ-VG-011-01
    """
    profile, gates, waivers = resolve_test_matrix_plan(config)
    default_timeout = float(
        config.testing.get("default_timeout_s", config.testing.get("default_timeout_sec", 60.0))  # si-compat
    )
    results: list[dict[str, Any]] = []
    for gate in gates:
        driver = str(gate["driver"])
        timeout_s = float(gate.get("timeout_s", gate.get("timeout_sec", default_timeout)))  # si-compat
        handler = _DRIVER_DISPATCH.get(driver)
        if handler is None:
            raise RuntimeError(f"Gate '{gate['id']}' uses unsupported driver: '{driver}'")
        res = handler(config, gate, build_dir, timeout_s)
        print(
            f"[PASS] TEST [{res['category']}] {res['id']} "
            f"({res['tests_run']} checks, {res['seconds']} s, {res['max_rss_kb']} kB RSS)"
        )
        results.append(res)
    categories_passed = sorted({r["category"] for r in results if r["status"] == "PASS" and r["tests_run"] > 0})
    report: dict[str, Any] = {
        "status": "PASS",
        "profile": profile,
        "categories_canonical": list(CANONICAL_TEST_CATEGORIES),
        "categories_passed": categories_passed,
        "waivers": waivers,
        "gates": results,
    }
    if build_dir is not None:
        out_dir = build_dir.resolve() / "verification"
        out_dir.mkdir(parents=True, exist_ok=True)
        report_path = out_dir / "test_matrix_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote test matrix report to {report_path}")
    print(
        f"[PASS] Test matrix passed (profile={profile}, gates={len(results)}, "
        f"categories={len(categories_passed)}/{len(CANONICAL_TEST_CATEGORIES)}, waivers={len(waivers)})"
    )
    return report


def _check_requirement_test_closure(
    row: dict[str, Any],
    gates_by_id: dict[str, dict[str, Any]],
    cats_passed: set[str],
    errors: list[str],
) -> None:
    """Validate declared test categories and targets for one traced requirement row.

    @satisfies REQ-VG-011-01
    """
    rid = row["id"]
    req_cats = list(row.get("test_categories", []))
    req_targets = list(row.get("test_targets", []))
    for cat in req_cats:
        if cat not in cats_passed:
            errors.append(f"{rid}: test category '{cat}' has no executed passing gate")
    target_cats: set[str] = set()
    for target in req_targets:
        gate = gates_by_id.get(target)
        if gate is None:
            errors.append(f"{rid}: test target '{target}' did not execute with >0 checks")
            continue
        target_cats.add(str(gate["category"]))
        if req_cats and str(gate["category"]) not in req_cats:
            errors.append(
                f"{rid}: test target '{target}' has category '{gate['category']}' not listed in testCategories"
            )
    if req_cats and req_targets:
        for cat in req_cats:
            if cat not in target_cats:
                errors.append(
                    f"{rid}: test category '{cat}' is not covered by any declared testTarget in {req_targets}"
                )


def verify_executed_test_closure(trace_rows: list[dict[str, Any]], matrix_report: dict[str, Any]) -> None:
    """Verify every requirement's declared test categories and targets executed with >0 checks.

    @satisfies REQ-VG-011-01
    """
    gates_by_id = {
        str(g["id"]): g
        for g in matrix_report.get("gates", [])
        if g.get("status") == "PASS" and int(g.get("tests_run", 0)) > 0
    }
    cats_passed = {str(g["category"]) for g in gates_by_id.values()}
    errors: list[str] = []
    for row in trace_rows:
        _check_requirement_test_closure(row, gates_by_id, cats_passed, errors)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError("Requirement executed-test closure failed")
