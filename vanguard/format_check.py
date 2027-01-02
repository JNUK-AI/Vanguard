"""WebKit / clang-format checker and optional using-namespace guard."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
import pathlib
import re
import subprocess
import sys

from .config import VanguardConfig


def _collect_target_files(source_root: pathlib.Path, targets: list[dict[str, object]]) -> list[str]:
    """Collect matching C/C++ source files across configured target directories.

    @satisfies REQ-VG-009-01
    """
    files: list[str] = []
    for entry in targets:
        base = source_root / str(entry["dir"])
        if not base.exists():
            continue
        raw_exts = entry.get("extensions", [".hpp", ".cpp"])
        exts = raw_exts if isinstance(raw_exts, list) else [".hpp", ".cpp"]
        for ext in exts:
            ext_str = str(ext)
            glob_pat = f"*{ext_str}" if ext_str.startswith(".") else ext_str
            files.extend(str(p) for p in sorted(base.rglob(glob_pat)))
    return files


def _find_using_namespace_violations(source_root: pathlib.Path, files: list[str]) -> list[str]:
    """Scan source files for disallowed 'using namespace' directives.

    @satisfies REQ-VG-009-01
    """
    using_re = re.compile(r"^\s*using\s+namespace\s+")
    violations: list[str] = []
    for fpath in files:
        p = pathlib.Path(fpath)
        for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            if using_re.match(line):
                violations.append(f"{p.relative_to(source_root)}:{idx}: disallowed 'using namespace'")
    return violations


def _resolve_formatter_bin(config: VanguardConfig, formatter: str) -> str:
    """Resolve the clang-format executable from config or VANGUARD_TOOLS_DIR cache.

    @satisfies REQ-VG-009-01
    """
    tools_env = os.environ.get("VANGUARD_TOOLS_DIR")
    tools_dir = pathlib.Path(tools_env) if tools_env else config.source_root / ".cache" / "verify-tools"
    raw = str(config.format.get("formatter", "")).strip()
    if raw:
        expanded = raw.replace("${VANGUARD_TOOLS_DIR}", str(tools_dir))
        cand = pathlib.Path(expanded)
        if not cand.is_absolute() and "/" in expanded:
            return str(config.source_root / cand)
        return expanded
    if formatter == "clang-format":
        cached = tools_dir / "bin" / "clang-format"
        if cached.is_file():
            return str(cached)
    return formatter


def _run_formatter_chunks(cmd_base: list[str], files: list[str], workers: int) -> int:
    """Run clang-format sequentially or across parallel worker chunks.

    @satisfies REQ-VG-009-01
    """
    if workers > 1 and len(files) >= 32:
        chunk_count = min(workers, (len(files) + 7) // 8)
        chunks = [files[i::chunk_count] for i in range(chunk_count)]
        with ThreadPoolExecutor(max_workers=chunk_count) as pool:
            procs = list(pool.map(lambda chunk: subprocess.run([*cmd_base, *chunk], capture_output=True, text=True), chunks))
        bad = next((p for p in procs if p.returncode != 0), None)
        if bad is None:
            return 0
        sys.stderr.write(bad.stderr + bad.stdout)
        return bad.returncode
    proc = subprocess.run([*cmd_base, *files], capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr + proc.stdout)
    return proc.returncode


def run_format_check(
    config: VanguardConfig, file_list: pathlib.Path | None = None, formatter: str = "clang-format"
) -> int:
    """Verify formatting across configured source directories using clang-format.

    @satisfies REQ-VG-009-01
    """
    source_root, fmt_cfg = config.source_root, config.format
    targets = fmt_cfg.get("targets", [])
    if file_list is not None:
        files = file_list.read_text(encoding="utf-8").splitlines()
    elif not targets:
        print("No [format.targets] configured; skipping format check.")
        return 0
    else:
        files = _collect_target_files(source_root, targets)
    if not files:
        print("No C/C++ source files found to format-check.", file=sys.stderr)
        return 1
    cmd_base = [_resolve_formatter_bin(config, formatter)]
    if fmt_cfg.get("style"):
        cmd_base.append(f"-style={fmt_cfg['style']}")
    cmd_base.extend(["--dry-run", "--Werror"])
    raw_workers = int(fmt_cfg.get("workers", 0))
    workers = raw_workers if raw_workers > 0 else max(1, min(4, os.cpu_count() or 1))
    rc = _run_formatter_chunks(cmd_base, files, workers)
    if rc != 0:
        return rc
    if fmt_cfg.get("forbid_using_namespace", False):
        violations = _find_using_namespace_violations(source_root, files)
        if violations:
            print("\n".join(violations), file=sys.stderr)
            return 1
    print(f"WebKit format check passed ({len(files)} files).")
    return 0
