"""Static C++ stack-budget and isolated source-mutation test-matrix drivers."""

from __future__ import annotations

import os
import pathlib
import shutil
import tempfile
import time
from typing import Any

from .config import VanguardConfig
from .mutation_control import classify_mutant_outcome, evaluate_baseline_result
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


def _run_mutation_cmd(
    raw_cmd: list[str],
    work: pathlib.Path,
    mut_build: pathlib.Path,
    timeout_s: float,
    env: dict[str, str],
) -> tuple[dict[str, Any], float, int]:
    """Run one mutation build or check command and capture timeout or infra failures.

    @satisfies REQ-VG-011-08
    """
    cmd = _expand_cmd_args(raw_cmd, work, mut_build)
    try:
        proc, el, rss = _run_bounded(cmd, cwd=work, timeout_s=timeout_s, env=env)
        rss_val = 0 if rss is None else rss
        out = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
        return {"returncode": proc.returncode, "output": out}, el, rss_val
    except RuntimeError as exc:
        msg = str(exc)
        if "timed out" in msg.lower():
            return {"timed_out": True, "detail": msg}, 0.0, 0
        return {"infra_error": msg}, 0.0, 0
    except OSError as exc:
        return {"infra_error": f"{type(exc).__name__}: {exc}"}, 0.0, 0


def _run_mutation_baseline(
    spec: dict[str, Any],
    source_root: pathlib.Path,
    timeout_s: float,
    env: dict[str, str],
) -> tuple[str | None, float, int, str]:
    """Run unmodified baseline build and check in an isolated copy.

    @satisfies REQ-VG-011-08
    """
    base_build = list(spec.get("baseline_build_cmd") or spec.get("build_cmd", ()))
    base_check = list(spec.get("baseline_check_cmd") or spec.get("check_cmd", ()))
    elapsed = 0.0
    peak_rss = 0
    with tempfile.TemporaryDirectory(prefix="vanguard-mut-base-") as base_tmp:
        b_work = pathlib.Path(base_tmp) / "repo"
        b_build = pathlib.Path(base_tmp) / "build"
        b_build.mkdir(parents=True, exist_ok=True)
        _copy_workspace_for_mutant(source_root, b_work)
        for cmd in ([base_build] if base_build else []) + [base_check]:
            res, el, rss = _run_mutation_cmd(cmd, b_work, b_build, timeout_s, env)
            elapsed += el
            peak_rss = max(peak_rss, rss)
            ok, msg = evaluate_baseline_result(
                res.get("returncode"), timed_out=bool(res.get("timed_out")), infra_error=str(res.get("infra_error", ""))
            )
            if not ok:
                status = "TIMEOUT" if res.get("timed_out") else ("INFRA_ERROR" if res.get("infra_error") else "INVALID")
                return status, elapsed, peak_rss, msg
    return None, elapsed, peak_rss, ""


def _apply_and_verify_mutant(
    spec: dict[str, Any],
    source_root: pathlib.Path,
    default_timeout: float,
    *,
    strict_match: bool = True,
) -> tuple[str, float, int, str]:
    """Verify unmodified baseline, apply one mutant in a second copy, and classify outcome.

    @satisfies REQ-VG-011-08
    """
    mid = str(spec.get("id", "mutant"))
    rel_file = str(spec.get("file", ""))
    target = str(spec.get("target", ""))
    timeout_s = float(spec.get("timeout_s", default_timeout))
    env = {**os.environ, "CCACHE_DISABLE": "1"}
    check_raw = list(spec.get("check_cmd", ()))
    if not check_raw:
        return "INVALID", 0.0, 0, f"mutant '{mid}' lacks check_cmd"
    fail_status, total_elapsed, peak_rss, fail_msg = _run_mutation_baseline(spec, source_root, timeout_s, env)
    if fail_status is not None:
        return fail_status, total_elapsed, peak_rss, fail_msg
    with tempfile.TemporaryDirectory(prefix="vanguard-mut-") as tmpdir:
        work = pathlib.Path(tmpdir) / "repo"
        mut_build = pathlib.Path(tmpdir) / "build"
        mut_build.mkdir(parents=True, exist_ok=True)
        _copy_workspace_for_mutant(source_root, work)
        target_path = work / rel_file
        if not target_path.is_file():
            return "INVALID", total_elapsed, peak_rss, f"mutant '{mid}' target file missing: {rel_file}"
        text = target_path.read_text(encoding="utf-8")
        if not target or text.count(target) != 1:
            return "INVALID", total_elapsed, peak_rss, f"mutant '{mid}' expected 1 match in {rel_file}"
        target_path.write_text(text.replace(target, str(spec.get("replacement", "")), 1), encoding="utf-8")
        build_raw = list(spec.get("build_cmd", ()))
        if build_raw:
            bres, el, rss = _run_mutation_cmd(build_raw, work, mut_build, timeout_s, env)
            total_elapsed += el
            peak_rss = max(peak_rss, rss)
            if bres.get("timed_out") or bres.get("infra_error") or bres.get("returncode", 0) != 0:
                payload = bres if (bres.get("timed_out") or bres.get("infra_error")) else {"build_failed": True, "detail": bres.get("output", "")[:400]}
                res = classify_mutant_outcome(spec, payload, strict_match=strict_match)
                return res.outcome, total_elapsed, peak_rss, res.detail
        cres, el, rss = _run_mutation_cmd(check_raw, work, mut_build, timeout_s, env)
        res = classify_mutant_outcome(spec, cres, strict_match=strict_match)
        return res.outcome, total_elapsed + el, max(peak_rss, rss), res.detail


def _run_source_mutation_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Execute declarative source mutants in isolated workspaces and fail if any is not KILLED.

    @satisfies REQ-VG-011-08
    """
    _ = build_dir
    gid = str(gate["id"])
    mutants = list(gate.get("mutants", ()))
    if not mutants:
        raise RuntimeError(f"Gate '{gid}' (source_mutation) requires non-empty mutants list")
    strict_match = bool(gate.get("strict_mutation_match", False))
    start = time.monotonic()
    killed = 0
    peak_rss = 0
    outcomes: list[dict[str, str]] = []
    failures: list[str] = []
    for spec in mutants:
        outcome, _el, rss, msg = _apply_and_verify_mutant(spec, config.source_root, timeout_s, strict_match=strict_match)
        peak_rss = max(peak_rss, rss)
        outcomes.append({"id": str(spec.get("id", "mutant")), "outcome": outcome, "detail": msg})
        if outcome == "KILLED":
            killed += 1
        else:
            failures.append(f"{spec.get('id', 'mutant')}: {outcome} — {msg}")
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
        "details": {"killed": killed, "total": len(mutants), "passed": killed, "outcomes": outcomes},
    }
