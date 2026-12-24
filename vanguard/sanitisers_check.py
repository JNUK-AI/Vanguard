"""ASan/UBSan host test and bounded libFuzzer runner."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
from typing import Any

from .config import VanguardConfig


def _run_step(
    label: str,
    cmd: list[str],
    timeout_s: float,
    env: dict[str, str] | None = None,
    cwd: pathlib.Path | None = None,
) -> bool:
    """Execute one sanitiser or fuzzing command with a mandatory timeout.

    @satisfies REQ-VG-009-04
    """
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        print(f"[FAIL] {label}: timed out after {timeout_s} s", file=sys.stderr)
        return False
    if proc.returncode != 0:
        print(f"[FAIL] {label}", file=sys.stderr)
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        return False
    print(f"[PASS] {label}")
    return True


def _check_suite_completeness(
    root: pathlib.Path, raw_globs: Any, test_suites: list[dict[str, Any]]
) -> bool:
    """Verify configured sanitiser test suites cover all files matched by require_all_globs.

    @satisfies REQ-VG-009-04
    """
    globs = [raw_globs] if isinstance(raw_globs, str) else [str(g) for g in raw_globs]
    matched = sorted(
        {
            p.relative_to(root).as_posix()
            for g in globs
            for p in root.glob(g)
            if p.is_file()
        }
    )
    configured = {
        pathlib.PurePosixPath(str(s)).as_posix()
        for suite in test_suites
        for s in suite.get("sources", [])
    }
    missing = [rel for rel in matched if rel not in configured]
    if missing:
        print(
            f"[FAIL] Sanitiser test suites omit {len(missing)} file(s) matched by require_all_glob:",
            file=sys.stderr,
        )
        for rel in missing:
            print(f"  - {rel}", file=sys.stderr)
        return False
    print(f"[PASS] Sanitiser suite completeness verified ({len(matched)}/{len(matched)} files)")
    return True


def _run_fuzz_targets(
    config: VanguardConfig, build_dir: pathlib.Path, default_incs: list[str], timeout_s: float
) -> bool:
    """Build and execute all configured libFuzzer targets under ASan and UBSan.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    san_cfg = config.sanitisers
    compiler = str(san_cfg.get("compiler", "/usr/bin/clang++"))
    for ft in san_cfg.get("fuzz_targets", []):
        name = str(ft.get("name", "fuzz_target"))
        out_bin = build_dir / name
        flags = list(ft.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=fuzzer,address,undefined"]))
        src = root / ft["source"]
        if not _run_step(
            f"build {name} (libFuzzer+ASan+UBSan)",
            [compiler, *flags, *default_incs, str(src), "-o", str(out_bin)],
            timeout_s,
        ):
            return False
        run_args = list(ft.get("run_args", ["-runs=5000", "-max_len=512", "-close_fd_mask=3"]))
        if not _run_step(
            f"run {name} ({' '.join(run_args)})",
            [str(out_bin), *run_args],
            timeout_s,
            cwd=build_dir,
        ):
            return False
    return True


def _run_test_suites(
    config: VanguardConfig, build_dir: pathlib.Path, default_incs: list[str], timeout_s: float
) -> bool:
    """Build and execute all configured ASan/UBSan host test suites.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    san_cfg = config.sanitisers
    compiler = str(san_cfg.get("compiler", "/usr/bin/clang++"))
    for suite in san_cfg.get("test_suites", []):
        name = str(suite.get("name", "sanitiser_host_tests"))
        out_bin = build_dir / name
        flags = list(suite.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=address,undefined"]))
        sources = [str(root / s) for s in suite.get("sources", [])]
        libs = list(suite.get("libs", ["-lgtest", "-lgtest_main", "-lpthread"]))
        if not _run_step(
            f"build {name} (ASan+UBSan)",
            [compiler, *flags, *default_incs, *sources, *libs, "-o", str(out_bin)],
            timeout_s,
        ):
            return False
        env = os.environ.copy()
        for k, v in suite.get("env", {}).items():
            env[str(k)] = str(v)
        if not _run_step(f"run {name} (ASan+UBSan)", [str(out_bin)], timeout_s, env=env):
            return False
    return True


def run_sanitisers_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Build and run configured libFuzzer targets and ASan/UBSan host test suites.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    build_dir = build_dir.resolve()
    san_cfg = config.sanitisers
    fuzz_targets = list(san_cfg.get("fuzz_targets", []))
    test_suites = list(san_cfg.get("test_suites", []))
    allow_empty = bool(san_cfg.get("allow_empty", False))
    timeout_s = float(san_cfg.get("timeout_s", san_cfg.get("timeout_sec", 120.0)))  # si-compat

    if not fuzz_targets and not test_suites and not allow_empty:
        print(
            "[FAIL] No fuzz_targets or test_suites configured for sanitisers gate (vacuous pass rejected).",
            file=sys.stderr,
        )
        return 1

    raw_globs = san_cfg.get("require_all_globs", san_cfg.get("require_all_glob"))
    if raw_globs and not _check_suite_completeness(root, raw_globs, test_suites):
        return 1

    default_incs = [f"-I{root / inc}" for inc in san_cfg.get("include_dirs", ["include"])]
    if not _run_fuzz_targets(config, build_dir, default_incs, timeout_s):
        return 1
    if not _run_test_suites(config, build_dir, default_incs, timeout_s):
        return 1
    return 0
