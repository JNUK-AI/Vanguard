"""WebKit / clang-format checker and optional using-namespace guard."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

from .config import VanguardConfig


def run_format_check(
    config: VanguardConfig, file_list: pathlib.Path | None = None, formatter: str = "clang-format"
) -> int:
    """Verify formatting across configured source directories using clang-format.

    @satisfies REQ-VG-009-01
    """
    source_root = config.source_root
    fmt_cfg = config.format
    targets = fmt_cfg.get("targets", [])
    if file_list is not None:
        files = file_list.read_text(encoding="utf-8").splitlines()
        targets = []
    elif not targets:
        print("No [format.targets] configured; skipping format check.")
        return 0
    else:
        files = []
    for entry in targets:
        base = source_root / entry["dir"]
        if not base.exists():
            continue
        for ext in entry.get("extensions", [".hpp", ".cpp"]):
            glob_pat = f"*{ext}" if ext.startswith(".") else ext
            files.extend(str(p) for p in sorted(base.rglob(glob_pat)))

    if not files:
        print("No C/C++ source files found to format-check.", file=sys.stderr)
        return 1

    cmd = [formatter]
    style = fmt_cfg.get("style")
    if style:
        cmd.append(f"-style={style}")
    cmd.extend(["--dry-run", "--Werror", *files])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.stderr.write(proc.stdout)
        return proc.returncode

    if fmt_cfg.get("forbid_using_namespace", False):
        using_re = re.compile(r"^\s*using\s+namespace\s+")
        violations: list[str] = []
        for fpath in files:
            p = pathlib.Path(fpath)
            for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
                if using_re.match(line):
                    violations.append(f"{p.relative_to(source_root)}:{idx}: disallowed 'using namespace'")
        if violations:
            for v in violations:
                print(v, file=sys.stderr)
            return 1

    print(f"WebKit format check passed ({len(files)} files).")
    return 0
