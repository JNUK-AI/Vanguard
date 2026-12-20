"""ASan/UBSan host test and bounded libFuzzer runner."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

from .config import VanguardConfig


def _run_step(label: str, cmd: list[str], env: dict[str, str] | None = None) -> None:
    """Implement _run_step.

    @satisfies REQ-VG-009
    """
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        print(f"[FAIL] {label}", file=sys.stderr)
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(1)
    print(f"[PASS] {label}")


def run_sanitizers_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Build and run configured libFuzzer targets and ASan/UBSan host test suites.

    @satisfies REQ-VG-009
    """
    root = config.source_root
    build_dir = build_dir.resolve()
    san_cfg = config.sanitizers
    compiler = str(san_cfg.get("compiler", "/usr/bin/clang++"))
    default_incs = [f"-I{root / inc}" for inc in san_cfg.get("include_dirs", ["include"])]

    for ft in san_cfg.get("fuzz_targets", []):
        name = str(ft.get("name", "fuzz_target"))
        out_bin = build_dir / name
        flags = list(ft.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=fuzzer,address,undefined"]))
        src = root / ft["source"]
        _run_step(f"build {name} (libFuzzer+ASan+UBSan)", [compiler, *flags, *default_incs, str(src), "-o", str(out_bin)])
        run_args = list(ft.get("run_args", ["-runs=5000", "-max_len=512", "-close_fd_mask=3"]))
        _run_step(f"run {name} ({' '.join(run_args)})", [str(out_bin), *run_args])

    for suite in san_cfg.get("test_suites", []):
        name = str(suite.get("name", "sanitizer_host_tests"))
        out_bin = build_dir / name
        flags = list(suite.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=address,undefined"]))
        sources = [str(root / s) for s in suite.get("sources", [])]
        libs = list(suite.get("libs", ["-lgtest", "-lgtest_main", "-lpthread"]))
        _run_step(f"build {name} (ASan+UBSan)", [compiler, *flags, *default_incs, *sources, *libs, "-o", str(out_bin)])
        env = os.environ.copy()
        for k, v in suite.get("env", {}).items():
            env[str(k)] = str(v)
        _run_step(f"run {name} (ASan+UBSan)", [str(out_bin)], env=env)

    return 0
