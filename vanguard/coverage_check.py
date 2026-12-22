"""gcov host test coverage checker."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

from .config import VanguardConfig


def _pct(covered: int, total: int) -> float:
    """Compute a percentage rounded to one decimal place.

    @satisfies REQ-VG-009-03
    """
    return 100.0 if total == 0 else round((covered * 100.0) / total, 1)


def _run_checked(cmd: list[str], timeout_s: float) -> subprocess.CompletedProcess[str] | None:
    """Run a coverage subprocess with a timeout, printing failures on timeout.

    @satisfies REQ-VG-009-03
    """
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        print(f"Coverage subprocess timed out after {timeout_s} s: {cmd[0]}", file=sys.stderr)
        return None


def run_coverage_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Compile host tests with --coverage, run them, and verify gcov thresholds.

    @satisfies REQ-VG-009-03
    """
    root = config.source_root
    build_dir = build_dir.resolve()
    cov_cfg = config.coverage
    timeout_s = float(cov_cfg.get("timeout_s", cov_cfg.get("timeout_sec", 120.0)))  # si-compat
    cov_dir = build_dir / "coverage"
    if cov_dir.exists():
        shutil.rmtree(cov_dir)
    cov_dir.mkdir(parents=True, exist_ok=True)

    test_glob = str(cov_cfg.get("test_glob", "tests/host/*.cpp"))
    test_files = sorted(root.glob(test_glob))
    if not test_files:
        print(f"No host test files found matching {test_glob}.", file=sys.stderr)
        return 1

    compiler = str(cov_cfg.get("compiler", "/usr/bin/g++"))
    flags = list(cov_cfg.get("flags", ["-std=c++23", "--coverage", "-O0", "-g", "-Wall", "-Wextra", "-Werror", "-Wpedantic"]))
    inc_flags = [f"-I{root / inc}" for inc in cov_cfg.get("include_dirs", ["include"])]
    libs = list(cov_cfg.get("libs", ["-lgtest", "-lgtest_main", "-lpthread"]))
    bin_name = str(cov_cfg.get("binary_name", f"{config.project_name}_host_cov"))

    obj_files: list[pathlib.Path] = []
    for tf in test_files:
        obj = cov_dir / f"{tf.stem}.o"
        obj_files.append(obj)
        proc = _run_checked([compiler, *flags, *inc_flags, "-c", str(tf), "-o", str(obj)], timeout_s)
        if proc is None:
            return 1
        if proc.returncode != 0:
            sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
            return proc.returncode

    cov_bin = cov_dir / bin_name
    link_proc = _run_checked(
        [compiler, "--coverage", *[str(o) for o in obj_files], *libs, "-o", str(cov_bin)],
        timeout_s,
    )
    if link_proc is None:
        return 1
    if link_proc.returncode != 0:
        sys.stderr.write(link_proc.stdout)
        sys.stderr.write(link_proc.stderr)
        return link_proc.returncode

    run_proc = _run_checked([str(cov_bin)], timeout_s)
    if run_proc is None:
        return 1
    if run_proc.returncode != 0:
        sys.stderr.write(run_proc.stdout)
        sys.stderr.write(run_proc.stderr)
        return run_proc.returncode

    scope_rel = str(cov_cfg.get("scope_dir", "include"))
    scope_dir = (root / scope_rel).resolve()
    gcov_bin = str(cov_cfg.get("gcov_bin", "/usr/bin/gcov"))

    line_counts: dict[tuple[str, int], int] = {}
    func_counts: dict[tuple[str, str], int] = {}
    branch_counts: dict[tuple[str, int, int], int] = {}

    for obj in obj_files:
        gcov_proc = _run_checked([gcov_bin, "-b", "-j", "-t", str(obj)], timeout_s)
        if gcov_proc is None:
            return 1
        if gcov_proc.returncode != 0:
            sys.stderr.write(gcov_proc.stderr)
            return gcov_proc.returncode
        for raw_line in gcov_proc.stdout.splitlines():
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            data = json.loads(raw_line)
            for fentry in data.get("files", ()):
                fpath_raw = fentry.get("file", "")
                if not fpath_raw:
                    continue
                try:
                    resolved = pathlib.Path(fpath_raw).resolve()
                except OSError:
                    continue
                if scope_dir != resolved and scope_dir not in resolved.parents:
                    continue
                rel = str(resolved.relative_to(root))
                for lentry in fentry.get("lines", ()):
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
                for fcentry in fentry.get("functions", ()):
                    fname = str(fcentry.get("name", ""))
                    fcnt = int(fcentry.get("execution_count", 0))
                    fkey = (rel, fname)
                    if fcnt > func_counts.get(fkey, -1):
                        func_counts[fkey] = fcnt

    if not line_counts:
        print(f"No gcov coverage records found under {scope_rel}/.", file=sys.stderr)
        return 1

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

    lc_all = sum(1 for c in line_counts.values() if c > 0)
    lt_all = len(line_counts)
    fc_all = sum(1 for c in func_counts.values() if c > 0)
    ft_all = len(func_counts)
    bc_all = sum(1 for c in branch_counts.values() if c > 0)
    bt_all = len(branch_counts)
    line_pct = _pct(lc_all, lt_all)
    func_pct = _pct(fc_all, ft_all)
    branch_pct = _pct(bc_all, bt_all)

    summary = {
        "scope": f"{scope_rel}/",
        "lines_covered": lc_all,
        "lines_total": lt_all,
        "line_pct": line_pct,
        "functions_covered": fc_all,
        "functions_total": ft_all,
        "function_pct": func_pct,
        "branches_covered": bc_all,
        "branches_total": bt_all,
        "branch_pct": branch_pct,
        "per_file": per_file,
    }
    (cov_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    min_line = float(cov_cfg.get("min_line_pct", 90.0))
    min_func = float(cov_cfg.get("min_function_pct", 95.0))
    min_branch = float(cov_cfg.get("min_branch_pct", 0.0))
    min_file_line = float(cov_cfg.get("min_file_line_pct", 0.0))
    min_file_branch = float(cov_cfg.get("min_file_branch_pct", 0.0))
    if line_pct < min_line or func_pct < min_func or branch_pct < min_branch:
        print(
            f"Coverage below threshold: lines {line_pct}% (min {min_line}%), "
            f"functions {func_pct}% (min {min_func}%), "
            f"branches {branch_pct}% (min {min_branch}%).",
            file=sys.stderr,
        )
        return 1

    if min_file_line > 0.0 or min_file_branch > 0.0:
        file_violations: list[str] = []
        for rel, stats in per_file.items():
            f_lines_total = int(stats["lines_total"])
            f_branches_total = int(stats["branches_total"])
            f_line_pct = float(stats["line_pct"])
            f_branch_pct = float(stats["branch_pct"])
            if min_file_line > 0.0 and f_lines_total > 0 and f_line_pct < min_file_line:
                file_violations.append(
                    f"  - {rel}: lines {f_line_pct}% (min {min_file_line}%)"
                )
            if min_file_branch > 0.0 and f_branches_total > 0 and f_branch_pct < min_file_branch:
                file_violations.append(
                    f"  - {rel}: branches {f_branch_pct}% (min {min_file_branch}%)"
                )
        if file_violations:
            print(
                f"Per-file coverage below threshold ({len(file_violations)} violation(s)):",
                file=sys.stderr,
            )
            for item in file_violations:
                print(item, file=sys.stderr)
            return 1

    print(
        f"Host test coverage passed: lines {lc_all}/{lt_all} ({line_pct}%), "
        f"functions {fc_all}/{ft_all} ({func_pct}%), "
        f"branches {bc_all}/{bt_all} ({branch_pct}%)."
    )
    return 0
