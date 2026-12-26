"""Static C++ stack-budget and isolated source-mutation test-matrix drivers."""

from __future__ import annotations

import os
import pathlib
import shutil
import tempfile
import time
from typing import Any

from .config import VanguardConfig
from .test_matrix_runtime import _expand_cmd_args, _run_bounded, _validate_gate_budgets

_SKIP_COPY_DIRS = frozenset({".git", "build", ".cache", "__pycache__"})


def _parse_su_file(su_path: pathlib.Path) -> list[tuple[str, int, str]]:
    """Parse GCC `-fstack-usage` `.su` rows into `(symbol, bytes, qualifier)` tuples.

    @satisfies REQ-VG-011-08
    """
    rows: list[tuple[str, int, str]] = []
    for raw in su_path.read_text(encoding="utf-8").splitlines():
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        loc_and_sig = parts[0]
        sep_idx = loc_and_sig.find(":", loc_and_sig.find(":") + 1)
        symbol = loc_and_sig[sep_idx + 1 :] if sep_idx >= 0 else loc_and_sig
        colon_after_col = symbol.find(":")
        symbol = symbol[colon_after_col + 1 :] if colon_after_col >= 0 else symbol
        rows.append((symbol.strip(), int(parts[1]), parts[2].strip()))
    return rows


def _check_stack_row(
    row: tuple[str, int, str],
    default_limit: int,
    overrides: dict[str, int],
    forbid_dynamic: bool,
) -> str | None:
    """Validate one `.su` stack-usage record against dynamic and byte-budget limits.

    @satisfies REQ-VG-011-08
    """
    symbol, used_bytes, qualifier = row
    if forbid_dynamic and qualifier == "dynamic":
        return f"Unbounded dynamic stack frame in '{symbol}' ({used_bytes} B, {qualifier})"
    limit = default_limit
    for key, cap in overrides.items():
        if key in symbol:
            limit = int(cap)
            break
    if used_bytes > limit:
        return f"Stack frame budget exceeded in '{symbol}': {used_bytes} B > {limit} B"
    return None


def _run_cpp_stack_budget_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Compile probe sources with `-fstack-usage` and enforce per-function stack byte budgets.

    @satisfies REQ-VG-011-08
    """
    gid = str(gate["id"])
    sources = [str(s) for s in gate.get("stack_sources", ())]
    if not sources:
        raise RuntimeError(f"Gate '{gid}' (cpp_stack_budget) requires non-empty stack_sources")
    compiler = str(gate.get("compiler", "/usr/bin/g++"))
    default_limit = int(gate.get("max_function_stack_bytes", 4096))
    overrides = {str(k): int(v) for k, v in dict(gate.get("stack_overrides", {})).items()}
    forbid_dynamic = bool(gate.get("forbid_dynamic_stack", True))
    extra_flags = [str(f) for f in gate.get("flags", ["-std=c++23", "-O2", "-Wall", "-Wextra"])]
    inc_flags = [f"-I{config.source_root / d}" for d in gate.get("include_dirs", ["include"])]
    env = {**os.environ, "CCACHE_DISABLE": "1"}
    audited = 0
    max_seen = 0
    total_elapsed = 0.0
    peak_rss = 0
    violations: list[str] = []
    with tempfile.TemporaryDirectory(prefix="vanguard-stack-") as tmpdir:
        tmp = pathlib.Path(tmpdir)
        for idx, rel in enumerate(sources):
            src = config.source_root / rel
            obj = tmp / f"probe_{idx}.o"
            cmd = [compiler, *extra_flags, "-fstack-usage", *inc_flags, "-c", str(src), "-o", str(obj)]
            proc, elapsed, rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s, env=env)
            total_elapsed += elapsed
            peak_rss = max(peak_rss, rss)
            if proc.returncode != 0:
                raise RuntimeError(f"Gate '{gid}' failed compiling {rel}:\n{(proc.stderr or proc.stdout).strip()[:800]}")
            su_path = obj.with_suffix(".su")
            if not su_path.is_file():
                raise RuntimeError(f"Gate '{gid}' produced no .su report for {rel}")
            for row in _parse_su_file(su_path):
                audited += 1
                max_seen = max(max_seen, row[1])
                err = _check_stack_row(row, default_limit, overrides, forbid_dynamic)
                if err is not None:
                    violations.append(err)
    if audited < 1 or violations:
        detail = "\n".join(violations) if violations else "zero functions audited"
        raise RuntimeError(f"Gate '{gid}' (cpp_stack_budget) failed:\n{detail}")
    _validate_gate_budgets(gate, round(total_elapsed, 3), peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "cpp_stack_budget",
        "status": "PASS",
        "tests_run": audited,
        "seconds": round(total_elapsed, 3),
        "max_rss_kb": peak_rss,
        "details": {"max_stack_bytes": max_seen, "default_limit_bytes": default_limit, "passed": audited},
    }


def _copy_workspace_for_mutant(source_root: pathlib.Path, dst_root: pathlib.Path) -> None:
    """Copy project sources into an isolated temporary workspace excluding build caches.

    @satisfies REQ-VG-011-08
    """

    def _ignore(_cur: str, names: list[str]) -> set[str]:
        return {name for name in names if name in _SKIP_COPY_DIRS}

    shutil.copytree(source_root, dst_root, ignore=_ignore, symlinks=True)


def _apply_and_verify_mutant(
    spec: dict[str, Any],
    source_root: pathlib.Path,
    default_timeout: float,
) -> tuple[bool, float, int, str]:
    """Apply one source mutant in an isolated copy and verify that the check kills it.

    @satisfies REQ-VG-011-08
    """
    mid = str(spec.get("id", "mutant"))
    rel_file = str(spec.get("file", ""))
    target = str(spec.get("target", ""))
    replacement = str(spec.get("replacement", ""))
    timeout_s = float(spec.get("timeout_s", default_timeout))
    env = {**os.environ, "CCACHE_DISABLE": "1"}
    with tempfile.TemporaryDirectory(prefix="vanguard-mut-") as tmpdir:
        work = pathlib.Path(tmpdir) / "repo"
        mut_build = pathlib.Path(tmpdir) / "build"
        mut_build.mkdir(parents=True, exist_ok=True)
        _copy_workspace_for_mutant(source_root, work)
        target_path = work / rel_file
        if not target_path.is_file():
            return False, 0.0, 0, f"mutant '{mid}' target file missing: {rel_file}"
        text = target_path.read_text(encoding="utf-8")
        count = text.count(target)
        if not target or count != 1:
            return False, 0.0, 0, f"mutant '{mid}' expected exactly 1 match in {rel_file}, found {count}"
        target_path.write_text(text.replace(target, replacement, 1), encoding="utf-8")
        total_elapsed = 0.0
        peak_rss = 0
        build_raw = list(spec.get("build_cmd", ()))
        if build_raw:
            build_cmd = _expand_cmd_args(build_raw, work, mut_build)
            b_proc, b_el, b_rss = _run_bounded(build_cmd, cwd=work, timeout_s=timeout_s, env=env)
            total_elapsed += b_el
            peak_rss = max(peak_rss, b_rss)
            if b_proc.returncode != 0:
                return False, total_elapsed, peak_rss, f"mutant '{mid}' failed to compile:\n{(b_proc.stderr or b_proc.stdout).strip()[:400]}"
        check_cmd = _expand_cmd_args(list(spec.get("check_cmd", ())), work, mut_build)
        if not check_cmd:
            return False, total_elapsed, peak_rss, f"mutant '{mid}' lacks check_cmd"
        c_proc, c_el, c_rss = _run_bounded(check_cmd, cwd=work, timeout_s=timeout_s, env=env)
        total_elapsed += c_el
        peak_rss = max(peak_rss, c_rss)
        if c_proc.returncode == 0:
            return False, total_elapsed, peak_rss, f"mutant '{mid}' SURVIVED check_cmd"
        return True, total_elapsed, peak_rss, ""


def _run_source_mutation_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Execute declarative source mutants in isolated workspaces and fail if any survives.

    @satisfies REQ-VG-011-08
    """
    _ = build_dir
    gid = str(gate["id"])
    mutants = list(gate.get("mutants", ()))
    if not mutants:
        raise RuntimeError(f"Gate '{gid}' (source_mutation) requires non-empty mutants list")
    start = time.monotonic()
    killed = 0
    peak_rss = 0
    failures: list[str] = []
    for spec in mutants:
        ok, _el, rss, msg = _apply_and_verify_mutant(spec, config.source_root, timeout_s)
        peak_rss = max(peak_rss, rss)
        if ok:
            killed += 1
        else:
            failures.append(msg)
    elapsed = round(time.monotonic() - start, 3)
    if failures:
        raise RuntimeError(f"Gate '{gid}' (source_mutation) failed ({len(failures)}/{len(mutants)}):\n" + "\n".join(failures))
    _validate_gate_budgets(gate, elapsed, peak_rss)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "source_mutation",
        "status": "PASS",
        "tests_run": killed,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"killed": killed, "total": len(mutants), "passed": killed},
    }
