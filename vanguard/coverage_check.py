"""gcov host test coverage checker."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal, InvalidOperation
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading

from .build_cache import (
    compile_cached_batch,
    is_build_cache_enabled,
    link_cached_binary,
    prune_stale_cache_files,
)
from .config import VanguardConfig

_COV_OUTPUT_LOCK = threading.Lock()


def _resolve_coverage_workers(cov_cfg: dict[str, object]) -> int:
    """Resolve the bounded worker count for coverage builds and gcov runs.

    @satisfies REQ-VG-009-03
    """
    raw = int(cov_cfg.get("workers", 0))  # type: ignore[arg-type]
    return raw if raw > 0 else max(1, min(4, os.cpu_count() or 1))


def _pct(covered: int, total: int) -> float | None:
    """Compute a display percentage rounded to one decimal place, or None for zero total.

    @satisfies REQ-VG-009-03
    """
    return None if total == 0 else round((covered * 100.0) / total, 1)


def meets_coverage_threshold(
    covered: int,
    total: int,
    min_pct: float | int | str | Decimal,
    *,
    zero_total_passes: bool = False,
) -> bool:
    """Compare raw covered and total counts against a decimal percentage threshold.

    @satisfies REQ-VG-009-05
    """
    if isinstance(min_pct, bool):
        raise RuntimeError(f"Coverage threshold must be numeric, got boolean {min_pct!r}")
    try:
        min_dec = min_pct if isinstance(min_pct, Decimal) else Decimal(str(min_pct))
    except InvalidOperation as exc:
        raise RuntimeError(f"Invalid coverage threshold: {min_pct!r}") from exc
    if not min_dec.is_finite() or min_dec < Decimal(0) or min_dec > Decimal(100):
        raise RuntimeError(f"Coverage threshold must lie in [0, 100], got {min_pct!r}")
    if total == 0:
        return min_dec == Decimal(0) or zero_total_passes
    return Decimal(100) * Decimal(covered) >= min_dec * Decimal(total)


def _format_coverage_ratio(covered: int, total: int, pct: float | None) -> str:
    """Format a coverage ratio and display percentage, marking zero totals explicitly.

    @satisfies REQ-VG-009-05
    """
    if total == 0 or pct is None:
        return "n/a (0/0)"
    return f"{covered}/{total} ({pct}%)"


def _check_aggregate_thresholds(summary: dict[str, object], cov_cfg: dict[str, object]) -> int:
    """Enforce exact aggregate line, function, and branch coverage thresholds.

    @satisfies REQ-VG-009-05
    """
    lc, lt = int(summary["lines_covered"]), int(summary["lines_total"])
    fc, ft = int(summary["functions_covered"]), int(summary["functions_total"])
    bc, bt = int(summary["branches_covered"]), int(summary["branches_total"])
    min_line = cov_cfg.get("min_line_pct", 90.0)
    min_func = cov_cfg.get("min_function_pct", 95.0)
    min_branch = cov_cfg.get("min_branch_pct", 0.0)
    lines_ok = meets_coverage_threshold(lc, lt, min_line, zero_total_passes=False)
    funcs_ok = meets_coverage_threshold(fc, ft, min_func, zero_total_passes=False)
    branches_ok = meets_coverage_threshold(bc, bt, min_branch, zero_total_passes=True)
    if lines_ok and funcs_ok and branches_ok:
        return 0
    line_txt = _format_coverage_ratio(lc, lt, summary["line_pct"])  # type: ignore[arg-type]
    func_txt = _format_coverage_ratio(fc, ft, summary["function_pct"])  # type: ignore[arg-type]
    branch_txt = _format_coverage_ratio(bc, bt, summary["branch_pct"])  # type: ignore[arg-type]
    print(
        f"Coverage below threshold: lines {line_txt} (min {min_line}%), "
        f"functions {func_txt} (min {min_func}%), "
        f"branches {branch_txt} (min {min_branch}%).",
        file=sys.stderr,
    )
    return 1


def _run_checked(cmd: list[str], timeout_s: float) -> subprocess.CompletedProcess[str] | None:
    """Run a coverage subprocess with a timeout, printing failures on timeout.

    @satisfies REQ-VG-009-03
    """
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        with _COV_OUTPUT_LOCK:
            print(f"Coverage subprocess timed out after {timeout_s} s: {cmd[0]}", file=sys.stderr)
        return None


def _run_step(
    cmd: list[str],
    timeout_s: float,
    write_stdout: bool = True,
) -> tuple[int, subprocess.CompletedProcess[str] | None]:
    """Execute one coverage command step and emit diagnostics on failure.

    @satisfies REQ-VG-009-03
    """
    proc = _run_checked(cmd, timeout_s)
    if proc is None:
        return 1, None
    if proc.returncode != 0:
        with _COV_OUTPUT_LOCK:
            if write_stdout:
                sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
        return proc.returncode, None
    return 0, proc


def _build_and_run_tests(
    config: VanguardConfig,
    cov_dir: pathlib.Path,
    timeout_s: float,
) -> tuple[int, list[pathlib.Path]]:
    """Compile host tests with coverage instrumentation, link, and execute them.

    @satisfies REQ-VG-009-03
    """
    root = config.source_root
    cov_cfg = config.coverage
    test_glob = str(cov_cfg.get("test_glob", "tests/host/*.cpp"))
    test_files = sorted(root.glob(test_glob))
    if not test_files:
        print(f"No host test files found matching {test_glob}.", file=sys.stderr)
        return 1, []

    compiler = str(cov_cfg.get("compiler", "/usr/bin/g++"))
    flags = list(cov_cfg.get("flags", ["-std=c++23", "--coverage", "-O0", "-g", "-Wall", "-Wextra", "-Werror", "-Wpedantic"]))
    inc_flags = [f"-I{root / inc}" for inc in cov_cfg.get("include_dirs", ["include"])]
    libs = list(cov_cfg.get("libs", ["-lgtest", "-lgtest_main", "-lpthread"]))
    bin_name = str(cov_cfg.get("binary_name", f"{config.project_name}_host_cov"))

    obj_files = [cov_dir / f"{idx}_{tf.stem}.o" for idx, tf in enumerate(test_files)]
    use_cache = is_build_cache_enabled(cov_cfg)
    if use_cache:
        prune_stale_cache_files(cov_dir, {o.stem for o in obj_files}, (".gcda",))
    jobs = [
        ([compiler, *flags, *inc_flags, "-c", str(tf), "-o", str(obj)], obj,
         {"enabled": use_cache, "required_siblings": (obj.with_suffix(".gcno"),), "label": obj.name, "timeout_s": timeout_s})
        for tf, obj in zip(test_files, obj_files)
    ]
    runner = lambda _lbl, cmd, tmo: _run_step(cmd, tmo)[0] == 0
    ok, rebuilt_any = compile_cached_batch(jobs, _resolve_coverage_workers(cov_cfg), runner)
    if not ok:
        return 1, []
    cov_bin = cov_dir / bin_name
    link_cmd = [compiler, "--coverage", *[str(o) for o in obj_files], *libs, "-o", str(cov_bin)]
    if not link_cached_binary(link_cmd, cov_bin, {"enabled": use_cache, "rebuilt_any": rebuilt_any, "label": bin_name, "timeout_s": timeout_s}, runner):
        return 1, []
    rc, _ = _run_step([str(cov_bin)], timeout_s)
    return (0, obj_files) if rc == 0 else (rc, [])


def _merge_gcov_file_entry(
    fentry: dict[str, object],
    root: pathlib.Path,
    scope_dir: pathlib.Path,
    counters: tuple[dict[tuple[str, int], int], dict[tuple[str, str], int], dict[tuple[str, int, int], int]],
) -> None:
    """Merge line, branch, and function execution counts for one gcov file entry.

    @satisfies REQ-VG-009-03
    """
    line_counts, func_counts, branch_counts = counters
    fpath_raw = str(fentry.get("file", ""))
    if not fpath_raw:
        return
    try:
        resolved = pathlib.Path(fpath_raw).resolve()
    except OSError:
        return
    if scope_dir != resolved and scope_dir not in resolved.parents:
        return
    rel = str(resolved.relative_to(root))
    for lentry in fentry.get("lines", ()):  # type: ignore[union-attr]
        lno = int(lentry["line_number"])
        cnt = int(lentry.get("count", 0))
        lkey = (rel, lno)
        if cnt > line_counts.get(lkey, -1):
            line_counts[lkey] = cnt
        for bidx, bentry in enumerate(lentry.get("branches", ())):
            bcnt = int(bentry.get("count", 0))
            bkey = (rel, lno, bidx)
            if bcnt > branch_counts.get(bkey, -1):
                branch_counts[bkey] = bcnt
    for fcentry in fentry.get("functions", ()):  # type: ignore[union-attr]
        fname = str(fcentry.get("name", ""))
        fcnt = int(fcentry.get("execution_count", 0))
        fkey = (rel, fname)
        if fcnt > func_counts.get(fkey, -1):
            func_counts[fkey] = fcnt


def _collect_gcov_counters(
    config: VanguardConfig,
    obj_files: list[pathlib.Path],
    timeout_s: float,
) -> tuple[int, dict[tuple[str, int], int], dict[tuple[str, str], int], dict[tuple[str, int, int], int]]:
    """Run gcov across compiled object files and aggregate scoped counters.

    @satisfies REQ-VG-009-03
    """
    root = config.source_root
    cov_cfg = config.coverage
    scope_rel = str(cov_cfg.get("scope_dir", "include"))
    scope_dir = (root / scope_rel).resolve()
    gcov_bin = str(cov_cfg.get("gcov_bin", "/usr/bin/gcov"))

    line_counts: dict[tuple[str, int], int] = {}
    func_counts: dict[tuple[str, str], int] = {}
    branch_counts: dict[tuple[str, int, int], int] = {}
    counters = (line_counts, func_counts, branch_counts)

    gcov_cmds = [[gcov_bin, "-b", "-j", "-t", str(obj)] for obj in obj_files]
    workers = min(_resolve_coverage_workers(cov_cfg), len(gcov_cmds))
    if workers > 1 and len(gcov_cmds) > 1:
        pool = ThreadPoolExecutor(max_workers=workers)
        try:
            futs = [pool.submit(_run_step, cmd, timeout_s, False) for cmd in gcov_cmds]
            for fut in as_completed(futs):
                rc, proc = fut.result()
                if rc != 0 or proc is None:
                    pool.shutdown(wait=True, cancel_futures=True)
                    return rc, line_counts, func_counts, branch_counts
            gcov_results = [fut.result() for fut in futs]
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
    else:
        gcov_results = [_run_step(cmd, timeout_s, write_stdout=False) for cmd in gcov_cmds]

    for rc, gcov_proc in gcov_results:
        if rc != 0 or gcov_proc is None:
            return rc, line_counts, func_counts, branch_counts
        for raw_line in gcov_proc.stdout.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            data = json.loads(stripped)
            for fentry in data.get("files", ()):
                _merge_gcov_file_entry(fentry, root, scope_dir, counters)
    return 0, line_counts, func_counts, branch_counts


def _build_coverage_summary(
    scope_rel: str,
    line_counts: dict[tuple[str, int], int],
    func_counts: dict[tuple[str, str], int],
    branch_counts: dict[tuple[str, int, int], int],
) -> dict[str, object]:
    """Compute per-file and aggregate coverage percentages from gcov counters.

    @satisfies REQ-VG-009-03
    """
    per_file: dict[str, dict[str, object]] = {}
    for rel in sorted({r for r, _ in line_counts}):
        f_lines = [c for (f, _), c in line_counts.items() if f == rel]
        f_funcs = [c for (f, _), c in func_counts.items() if f == rel]
        f_branches = [c for (f, _, _), c in branch_counts.items() if f == rel]
        lc, lt = sum(1 for c in f_lines if c > 0), len(f_lines)
        fc, ft = sum(1 for c in f_funcs if c > 0), len(f_funcs)
        bc, bt = sum(1 for c in f_branches if c > 0), len(f_branches)
        per_file[rel] = {
            "lines_covered": lc,
            "lines_total": lt,
            "line_pct": _pct(lc, lt),
            "functions_covered": fc,
            "functions_total": ft,
            "function_pct": _pct(fc, ft),
            "branches_covered": bc,
            "branches_total": bt,
            "branch_pct": _pct(bc, bt),
        }

    lc_all, lt_all = sum(1 for c in line_counts.values() if c > 0), len(line_counts)
    fc_all, ft_all = sum(1 for c in func_counts.values() if c > 0), len(func_counts)
    bc_all, bt_all = sum(1 for c in branch_counts.values() if c > 0), len(branch_counts)
    return {
        "scope": f"{scope_rel}/",
        "lines_covered": lc_all,
        "lines_total": lt_all,
        "line_pct": _pct(lc_all, lt_all),
        "functions_covered": fc_all,
        "functions_total": ft_all,
        "function_pct": _pct(fc_all, ft_all),
        "branches_covered": bc_all,
        "branches_total": bt_all,
        "branch_pct": _pct(bc_all, bt_all),
        "per_file": per_file,
    }


def _check_per_file_thresholds(
    per_file: dict[str, dict[str, object]],
    min_file_line: float,
    min_file_branch: float,
) -> int:
    """Enforce optional exact per-file line and branch coverage minimums.

    @satisfies REQ-VG-009-03
    """
    if min_file_line <= 0.0 and min_file_branch <= 0.0:
        return 0
    file_violations: list[str] = []
    for rel, stats in per_file.items():
        lc, lt = int(stats["lines_covered"]), int(stats["lines_total"])
        bc, bt = int(stats["branches_covered"]), int(stats["branches_total"])
        if min_file_line > 0.0 and not meets_coverage_threshold(lc, lt, min_file_line, zero_total_passes=True):
            line_txt = _format_coverage_ratio(lc, lt, stats["line_pct"])  # type: ignore[arg-type]
            file_violations.append(f"  - {rel}: lines {line_txt} (min {min_file_line}%)")
        if min_file_branch > 0.0 and not meets_coverage_threshold(bc, bt, min_file_branch, zero_total_passes=True):
            branch_txt = _format_coverage_ratio(bc, bt, stats["branch_pct"])  # type: ignore[arg-type]
            file_violations.append(f"  - {rel}: branches {branch_txt} (min {min_file_branch}%)")
    if not file_violations:
        return 0
    print(f"Per-file coverage below threshold ({len(file_violations)} violation(s)):", file=sys.stderr)
    for item in file_violations:
        print(item, file=sys.stderr)
    return 1


def run_coverage_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Compile host tests with --coverage, run them, and verify gcov thresholds.

    @satisfies REQ-VG-009-03
    """
    build_dir = build_dir.resolve()
    cov_cfg = config.coverage
    timeout_s = float(cov_cfg.get("timeout_s", cov_cfg.get("timeout_sec", 120.0)))  # si-compat
    cov_dir = build_dir / "coverage"
    if not is_build_cache_enabled(cov_cfg) and cov_dir.exists():
        shutil.rmtree(cov_dir)
    cov_dir.mkdir(parents=True, exist_ok=True)
    (cov_dir / "coverage_summary.json").unlink(missing_ok=True)

    rc, obj_files = _build_and_run_tests(config, cov_dir, timeout_s)
    if rc != 0:
        return rc
    rc, line_counts, func_counts, branch_counts = _collect_gcov_counters(config, obj_files, timeout_s)
    if rc != 0:
        return rc

    scope_rel = str(cov_cfg.get("scope_dir", "include"))
    if not line_counts:
        print(f"No gcov coverage records found under {scope_rel}/.", file=sys.stderr)
        return 1

    summary = _build_coverage_summary(scope_rel, line_counts, func_counts, branch_counts)
    (cov_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if _check_aggregate_thresholds(summary, cov_cfg) != 0:
        return 1
    min_file_line = float(cov_cfg.get("min_file_line_pct", 0.0))
    min_file_branch = float(cov_cfg.get("min_file_branch_pct", 0.0))
    per_file = summary["per_file"]
    if isinstance(per_file, dict) and _check_per_file_thresholds(per_file, min_file_line, min_file_branch) != 0:
        return 1
    line_txt = _format_coverage_ratio(int(summary["lines_covered"]), int(summary["lines_total"]), summary["line_pct"])  # type: ignore[arg-type]
    func_txt = _format_coverage_ratio(int(summary["functions_covered"]), int(summary["functions_total"]), summary["function_pct"])  # type: ignore[arg-type]
    branch_txt = _format_coverage_ratio(int(summary["branches_covered"]), int(summary["branches_total"]), summary["branch_pct"])  # type: ignore[arg-type]
    print(f"Host test coverage passed: lines {line_txt}, functions {func_txt}, branches {branch_txt}.")
    return 0
