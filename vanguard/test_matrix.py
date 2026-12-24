"""Full-spectrum software testing taxonomy, bounded execution, and closure engine."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .coverage_check import meets_coverage_threshold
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

_COLLECTOR_SENTINEL = "VANGUARD_TEST_COLLECTOR_JSON:"
_PROVENANCE_EXCLUDED_DIRS = frozenset({".git", "build", ".cache", "__pycache__"})
_PROVENANCE_SUFFIX = ".provenance.json"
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


_GATE_SUPERVISOR_HELPER = r'''
import json, pathlib, sys

vanguard_root = pathlib.Path(sys.argv[1]).resolve()
payload_path = pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, str(vanguard_root))

from vanguard.config import VanguardConfig
from vanguard.coverage_check import run_coverage_check
from vanguard.sanitisers_check import run_sanitisers_check

payload = json.loads(payload_path.read_text(encoding="utf-8"))
cfg_path = pathlib.Path(payload["config_path"]) if payload.get("config_path") else None
cfg = VanguardConfig(
    source_root=pathlib.Path(payload["source_root"]),
    config_path=cfg_path,
    raw=payload["raw"],
)
build_dir = pathlib.Path(payload["build_dir"])
func = payload["func"]
if func == "coverage":
    sys.exit(run_coverage_check(cfg, build_dir))
if func == "sanitisers":
    sys.exit(run_sanitisers_check(cfg, build_dir))
raise SystemExit(f"Unsupported supervisor gate function: {func}")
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


_WAIT4_SUPERVISOR_HELPER = r'''
import json, os, pathlib, subprocess, sys, threading

spec = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
timed_out = threading.Event()
with open(spec["stdout_path"], "wb") as out_f, open(spec["stderr_path"], "wb") as err_f:
    proc = subprocess.Popen(spec["cmd"], cwd=spec["cwd"], stdout=out_f, stderr=err_f, env=spec["env"])

    def _kill() -> None:
        timed_out.set()
        if proc.poll() is None:
            proc.kill()

    timer = threading.Timer(spec["timeout_s"], _kill)
    timer.daemon = True
    timer.start()
    ru_maxrss = 0
    try:
        if hasattr(os, "wait4"):
            _, status, rusage = os.wait4(proc.pid, 0)
            rc = os.waitstatus_to_exitcode(status)
            ru_maxrss = int(rusage.ru_maxrss)
        else:
            rc = proc.wait()
    finally:
        timer.cancel()
print(json.dumps({"rc": int(rc), "ru_maxrss": ru_maxrss, "timed_out": timed_out.is_set()}))
'''


def _run_subprocess_wait4(
    cmd: list[str],
    cwd: pathlib.Path,
    timeout_s: float,
    env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], int]:
    """Run one subprocess inside a fresh supervisor and return isolated peak RSS in SI kB.

    @satisfies REQ-VG-011-05
    """
    with tempfile.TemporaryDirectory(prefix="vanguard-wait4-") as tmpdir:
        tmp = pathlib.Path(tmpdir)
        out_path, err_path, spec_path = tmp / "stdout.bin", tmp / "stderr.bin", tmp / "spec.json"
        spec = {
            "cmd": cmd,
            "cwd": str(cwd),
            "timeout_s": timeout_s,
            "env": dict(os.environ if env is None else env),
            "stdout_path": str(out_path),
            "stderr_path": str(err_path),
        }
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        try:
            sup = subprocess.run(
                [sys.executable, "-c", _WAIT4_SUPERVISOR_HELPER, str(spec_path)],
                capture_output=True,
                text=True,
                timeout=timeout_s + 5.0,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Command timed out after {timeout_s} s: {cmd[0]}") from exc
        if sup.returncode != 0 or not sup.stdout.strip():
            raise RuntimeError(f"Supervisor failed for {cmd[0]}: {(sup.stderr or sup.stdout).strip()[:400]}")
        meta = json.loads(sup.stdout.strip().splitlines()[-1])
        stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.is_file() else ""
        stderr = err_path.read_text(encoding="utf-8", errors="replace") if err_path.is_file() else ""
    if meta.get("timed_out"):
        raise RuntimeError(f"Command timed out after {timeout_s} s: {cmd[0]}")
    peak_rss = _rss_to_si_kb(int(meta.get("ru_maxrss", 0)))
    return subprocess.CompletedProcess(cmd, int(meta.get("rc", 1)), stdout, stderr), peak_rss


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
    start = time.monotonic()
    proc, peak_rss = _run_subprocess_wait4(cmd, cwd, timeout_s, env=env)
    elapsed = round(time.monotonic() - start, 3)
    return proc, elapsed, peak_rss


def _run_gate_in_supervisor(
    func_name: str,
    config: VanguardConfig,
    build_dir: pathlib.Path,
    timeout_s: float,
) -> tuple[int, float, int, str]:
    """Execute a C++ gate in a fresh supervisor process for isolated RSS accounting.

    @satisfies REQ-VG-011-05
    """
    with tempfile.TemporaryDirectory(prefix="vanguard-gate-") as tmpdir:
        payload_path = pathlib.Path(tmpdir) / "gate_payload.json"
        payload = {
            "func": func_name,
            "source_root": str(config.source_root),
            "config_path": str(config.config_path) if config.config_path is not None else None,
            "raw": config.raw,
            "build_dir": str(build_dir),
        }
        payload_path.write_text(json.dumps(payload, default=str), encoding="utf-8")
        cmd = [sys.executable, "-c", _GATE_SUPERVISOR_HELPER, str(VANGUARD_ROOT), str(payload_path)]
        proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s + 5.0)
    tail = (proc.stderr or proc.stdout).strip()[-800:]
    return proc.returncode, elapsed, peak_rss, tail


def _parse_collector_json(stdout: str, sentinel: str, gid: str) -> dict[str, Any]:
    """Parse structured unittest outcome JSON emitted after a sentinel prefix.

    @satisfies REQ-VG-011-05
    """
    for line in reversed(stdout.splitlines()):
        if line.startswith(sentinel):
            raw_json = line[len(sentinel):]
            try:
                data = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Gate '{gid}' emitted invalid test collector JSON") from exc
            if isinstance(data, dict):
                return data
            raise RuntimeError(f"Gate '{gid}' test collector payload is not an object")
    raise RuntimeError(f"Gate '{gid}' emitted no test collector summary")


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


def compute_file_sha256(path: pathlib.Path) -> str:
    """Compute the lowercase hexadecimal SHA-256 digest of a file's raw bytes.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_excluded_paths(config: VanguardConfig, extra: set[pathlib.Path] | None = None) -> set[pathlib.Path]:
    """Collect report, provenance, and manifest paths excluded from source digests.

    @satisfies REQ-VG-011-07
    """
    excluded: set[pathlib.Path] = {p.resolve() for p in (extra or set())}
    if config.config_path is not None:
        excluded.add(config.config_path.resolve())
    excluded.add((config.source_root / "vanguard.toml").resolve())
    for gate in config.testing.get("gates", []):
        for key in ("report_file", "provenance_file"):
            rel = str(gate.get(key, "")).strip()
            if rel:
                excluded.add((config.source_root / rel).resolve())
        for sarif_rel in gate.get("sarif_files", []):
            excluded.add((config.source_root / str(sarif_rel)).resolve())
    return excluded


def _hash_workspace_files(
    source_root: pathlib.Path,
    roots: list[str] | None,
    exclude_paths: set[pathlib.Path],
) -> str:
    """Hash sorted workspace file paths and bytes excluding cache and report paths.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    scan_bases = [source_root / r for r in roots] if roots else [source_root]
    candidates: list[pathlib.Path] = []
    for base in scan_bases:
        if not base.exists():
            continue
        items = [base] if base.is_file() else sorted(base.rglob("*"))
        for item in items:
            if not item.is_file():
                continue
            rel = item.relative_to(source_root)
            if any(part in _PROVENANCE_EXCLUDED_DIRS for part in rel.parts):
                continue
            if item.name.endswith(_PROVENANCE_SUFFIX) or item.resolve() in exclude_paths:
                continue
            candidates.append(item)
    for item in sorted(set(candidates)):
        digest.update(item.relative_to(source_root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _parse_git_dirty_entries(
    root: pathlib.Path,
    status_stdout: str,
    excluded: set[pathlib.Path],
) -> list[str]:
    """Extract sorted non-excluded dirty or untracked paths from git status output.

    @satisfies REQ-VG-011-07
    """
    dirty: set[str] = set()
    for raw_line in status_stdout.splitlines():
        if len(raw_line) < 4:
            continue
        rel_str = raw_line[3:].split(" -> ")[-1].strip().strip('"')
        rel_path = pathlib.PurePosixPath(rel_str)
        if any(part in _PROVENANCE_EXCLUDED_DIRS for part in rel_path.parts):
            continue
        if rel_str.endswith(_PROVENANCE_SUFFIX) or (root / rel_str).resolve() in excluded:
            continue
        dirty.add(rel_str)
    return sorted(dirty)


def compute_source_digest(
    source_root: pathlib.Path,
    source_roots: list[str] | None = None,
    exclude_paths: set[pathlib.Path] | None = None,
) -> str:
    """Compute a deterministic source-tree digest from Git state or workspace files.

    @satisfies REQ-VG-011-07
    """
    root = source_root.resolve()
    excluded = {p.resolve() for p in (exclude_paths or set())}
    if source_roots or not (root / ".git").exists():
        return _hash_workspace_files(root, source_roots, excluded)
    head_proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    status_proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=root, capture_output=True, text=True
    )
    if head_proc.returncode != 0 or status_proc.returncode != 0:
        return _hash_workspace_files(root, None, excluded)
    digest = hashlib.sha256()
    digest.update(head_proc.stdout.strip().encode("utf-8"))
    digest.update(b"\0")
    for rel_str in _parse_git_dirty_entries(root, status_proc.stdout, excluded):
        full = root / rel_str
        digest.update(rel_str.encode("utf-8") + b"\0")
        digest.update((full.read_bytes() if full.is_file() else b"<deleted>") + b"\0")
    return digest.hexdigest()


def compute_config_digest(config: VanguardConfig, gate: dict[str, Any] | None = None) -> str:
    """Compute a deterministic SHA-256 digest of the manifest and optional gate config.

    @satisfies REQ-VG-011-07
    """
    payload = json.dumps({"config_raw": config.raw, "gate": gate or {}}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_toolchain_identity(config: VanguardConfig) -> str:
    """Compute a deterministic SHA-256 toolchain identity from lockfile and Python runtime.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    lock_rel = str(config.section("toolchain").get("lock_file", "verification/toolchain.lock"))
    lock_path = config.source_root / lock_rel
    if lock_path.is_file():
        digest.update(lock_path.read_bytes())
    digest.update(f"\0{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}\0{sys.platform}".encode("utf-8"))
    return digest.hexdigest()


def write_report_provenance(
    config: VanguardConfig,
    report_path: pathlib.Path,
    run_id: str,
    gate: dict[str, Any] | None = None,
    provenance_path: pathlib.Path | None = None,
) -> pathlib.Path:
    """Write a signed-context provenance sidecar JSON file for an imported test report.

    @satisfies REQ-VG-011-07
    """
    clean_run_id = str(run_id).strip()
    if not clean_run_id:
        raise RuntimeError("Provenance run_id must be non-empty")
    resolved_report = report_path.resolve()
    target_prov = provenance_path or resolved_report.with_name(resolved_report.name + _PROVENANCE_SUFFIX)
    excluded = _collect_excluded_paths(config, {resolved_report, target_prov.resolve()})
    source_roots = gate.get("source_roots") if isinstance(gate, dict) else None
    manifest = {
        "schema_version": 1,
        "run_id": clean_run_id,
        "source_digest": compute_source_digest(config.source_root, source_roots, excluded),
        "config_digest": compute_config_digest(config, gate),
        "toolchain_identity": compute_toolchain_identity(config),
        "report_sha256": compute_file_sha256(resolved_report),
    }
    target_prov.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return target_prov


def _load_provenance_manifest(
    config: VanguardConfig,
    gate: dict[str, Any],
    report_path: pathlib.Path,
) -> tuple[pathlib.Path, dict[str, Any]]:
    """Load a report provenance sidecar JSON and verify all required fields exist.

    @satisfies REQ-VG-011-07
    """
    gid = str(gate["id"])
    prov_rel = str(gate.get("provenance_file", "")).strip()
    prov_path = (config.source_root / prov_rel) if prov_rel else report_path.with_name(report_path.name + _PROVENANCE_SUFFIX)
    if not prov_path.is_file():
        raise RuntimeError(f"Gate '{gid}' missing report provenance file: {prov_path.name}")
    try:
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Gate '{gid}' provenance file is invalid JSON: {prov_path.name}") from exc
    if not isinstance(prov, dict):
        raise RuntimeError(f"Gate '{gid}' provenance file must be a JSON object")
    for field in ("source_digest", "config_digest", "toolchain_identity", "run_id", "report_sha256"):
        if not str(prov.get(field, "")).strip():
            raise RuntimeError(f"Gate '{gid}' provenance missing required field '{field}'")
    return prov_path, prov


def _validate_report_provenance(
    config: VanguardConfig,
    gate: dict[str, Any],
    report_path: pathlib.Path,
) -> dict[str, Any]:
    """Verify report provenance digests and reuse policy against the active build context.

    @satisfies REQ-VG-011-07
    """
    gid = str(gate["id"])
    policy = str(gate.get("reuse_policy", config.testing.get("report_reuse_policy", "strict")))
    if policy not in {"strict", "cached", "unverified"}:
        raise RuntimeError(f"Gate '{gid}' unsupported reuse_policy: '{policy}'")
    if policy == "unverified":
        if not (bool(gate.get("allow_unverified_report", False)) and str(gate.get("unverified_rationale", "")).strip()):
            raise RuntimeError(f"Gate '{gid}' unverified reuse requires allow_unverified_report and rationale")
        return {"reuse_policy": "unverified", "verified": False}
    prov_path, prov = _load_provenance_manifest(config, gate, report_path)
    excluded = _collect_excluded_paths(config, {report_path.resolve(), prov_path.resolve()})
    expected = {
        "report_sha256": ("report digest", compute_file_sha256(report_path)),
        "source_digest": ("source digest", compute_source_digest(config.source_root, gate.get("source_roots"), excluded)),
        "config_digest": ("configuration digest", compute_config_digest(config, gate)),
        "toolchain_identity": ("toolchain identity", compute_toolchain_identity(config)),
    }
    for field, (label, exp_val) in expected.items():
        if str(prov[field]) != exp_val:
            raise RuntimeError(f"Gate '{gid}' {label} mismatch: provenance={prov[field][:12]}, expected={exp_val[:12]}")
    exp_run = str(gate.get("expected_run_id") or config.testing.get("run_id") or os.environ.get("VANGUARD_RUN_ID", "")).strip()
    if policy == "strict" and exp_run and str(prov["run_id"]) != exp_run:
        raise RuntimeError(f"Gate '{gid}' run identifier mismatch: provenance={prov['run_id']}, expected={exp_run}")
    return {
        "reuse_policy": policy, "verified": True, "run_id": str(prov["run_id"]),
        "source_digest": str(prov["source_digest"]), "config_digest": str(prov["config_digest"]),
        "toolchain_identity": str(prov["toolchain_identity"]), "report_sha256": str(prov["report_sha256"]),
    }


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
    excluded = _collect_excluded_paths(config)
    report: dict[str, Any] = {
        "status": "PASS",
        "profile": profile,
        "build_context": {
            "source_digest": compute_source_digest(config.source_root, None, excluded),
            "config_digest": compute_config_digest(config),
            "toolchain_identity": compute_toolchain_identity(config),
        },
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
        if g.get("status") == "PASS"
        and int(g.get("tests_run", 0)) > 0
        and int(g.get("details", {}).get("passed", g.get("tests_run", 0))) > 0
    }
    cats_passed = {str(g["category"]) for g in gates_by_id.values()}
    errors: list[str] = []
    for row in trace_rows:
        _check_requirement_test_closure(row, gates_by_id, cats_passed, errors)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError("Requirement executed-test closure failed")
