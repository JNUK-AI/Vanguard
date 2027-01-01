"""Incremental C++ object and binary build cache using depfiles and command digests."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
from typing import Any


def is_build_cache_enabled(section_cfg: dict[str, Any]) -> bool:
    """Return True when incremental C++ caching is enabled and not bypassed.

    @satisfies REQ-VG-009-07
    """
    return os.environ.get("VANGUARD_NO_CACHE") != "1" and bool(section_cfg.get("cache", False))


def compute_cmd_digest(cmd: list[str], extra_files: tuple[pathlib.Path, ...] = ()) -> str:
    """Compute a SHA-256 digest covering command arguments and extra input files.

    @satisfies REQ-VG-009-07
    """
    digest = hashlib.sha256()
    digest.update(json.dumps(cmd).encode("utf-8"))
    for path in extra_files:
        digest.update(f"\0{path}\0".encode("utf-8"))
        digest.update(path.read_bytes() if path.is_file() else b"<missing>")
    return digest.hexdigest()


def parse_depfile(dep_path: pathlib.Path) -> list[pathlib.Path] | None:
    """Parse prerequisite paths from a compiler-generated Make dependency file.

    @satisfies REQ-VG-009-07
    """
    if not dep_path.is_file():
        return None
    try:
        raw = dep_path.read_text(encoding="utf-8")
    except OSError:
        return None
    joined = raw.replace("\\\r\n", " ").replace("\\\n", " ")
    if ":" not in joined:
        return None
    rhs = joined.split(":", 1)[1]
    deps: list[pathlib.Path] = []
    cur: list[str] = []
    idx = 0
    while idx < len(rhs):
        ch = rhs[idx]
        if ch == "\\" and idx + 1 < len(rhs) and rhs[idx + 1] == " ":
            cur.append(" ")
            idx += 2
            continue
        if ch.isspace():
            if cur:
                deps.append(pathlib.Path("".join(cur)))
                cur.clear()
            idx += 1
            continue
        cur.append(ch)
        idx += 1
    if cur:
        deps.append(pathlib.Path("".join(cur)))
    return deps or None


def is_object_fresh(
    obj_path: pathlib.Path,
    dep_path: pathlib.Path,
    meta_path: pathlib.Path,
    cmd_digest: str,
    required_siblings: tuple[pathlib.Path, ...] = (),
) -> bool:
    """Return True when an object file, metadata digest, siblings, and deps are up to date.

    @satisfies REQ-VG-009-07
    """
    if not (obj_path.is_file() and dep_path.is_file() and meta_path.is_file()):
        return False
    if any(not sib.is_file() for sib in required_siblings):
        return False
    try:
        if meta_path.read_text(encoding="utf-8").strip() != cmd_digest:
            return False
        obj_mtime = obj_path.stat().st_mtime_ns
    except OSError:
        return False
    deps = parse_depfile(dep_path)
    if not deps:
        return False
    for dep in deps:
        try:
            if not dep.is_file() or dep.stat().st_mtime_ns > obj_mtime:
                return False
        except OSError:
            return False
    return True


def write_object_meta(meta_path: pathlib.Path, cmd_digest: str) -> None:
    """Atomically persist the command digest metadata file for one build artefact.

    @satisfies REQ-VG-009-07
    """
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = meta_path.with_name(f".{meta_path.name}.{os.getpid()}.tmp")
    tmp.write_text(cmd_digest + "\n", encoding="utf-8")
    os.replace(tmp, meta_path)


def prune_stale_cache_files(
    cache_dir: pathlib.Path,
    expected_stems: set[str],
    always_remove_suffixes: tuple[str, ...] = (),
) -> None:
    """Remove always-stale files and orphaned cached artefacts outside expected_stems.

    @satisfies REQ-VG-009-07
    """
    if not cache_dir.is_dir():
        return
    tracked_suffixes = (".o.meta", ".o.d", ".gcno", ".o")
    for entry in cache_dir.iterdir():
        if not entry.is_file():
            continue
        if any(entry.name.endswith(sfx) for sfx in always_remove_suffixes):
            entry.unlink(missing_ok=True)
            continue
        matched = next((sfx for sfx in tracked_suffixes if entry.name.endswith(sfx)), None)
        if matched is not None and entry.name[: -len(matched)] not in expected_stems:
            entry.unlink(missing_ok=True)


def build_cached_object(
    cmd: list[str],
    out_path: pathlib.Path,
    opts: dict[str, Any],
    runner: Any,
) -> tuple[bool, bool]:
    """Compile one object or binary only when stale, returning (succeeded, rebuilt).

    @satisfies REQ-VG-009-07
    """
    enabled = bool(opts.get("enabled", False))
    dep_path = out_path.with_suffix(out_path.suffix + ".d")
    meta_path = out_path.with_suffix(out_path.suffix + ".meta")
    extra_files = tuple(opts.get("extra_files", ()))
    siblings = tuple(opts.get("required_siblings", ()))
    digest = compute_cmd_digest(cmd, extra_files) if enabled else ""
    if enabled and is_object_fresh(out_path, dep_path, meta_path, digest, siblings):
        return True, False
    full_cmd = [*cmd, "-MMD", "-MF", str(dep_path)] if enabled else cmd
    if not runner(str(opts["label"]), full_cmd, float(opts["timeout_s"])):
        return False, True
    if enabled:
        write_object_meta(meta_path, digest)
    return True, True


def link_cached_binary(
    cmd: list[str],
    out_bin: pathlib.Path,
    opts: dict[str, Any],
    runner: Any,
) -> bool:
    """Link a binary when missing, inputs rebuilt, or link command digest changed.

    @satisfies REQ-VG-009-07
    """
    enabled = bool(opts.get("enabled", False))
    rebuilt_any = bool(opts.get("rebuilt_any", True))
    meta_path = out_bin.with_suffix(out_bin.suffix + ".link.meta")
    digest = compute_cmd_digest(cmd) if enabled else ""
    if enabled and not rebuilt_any and out_bin.is_file() and meta_path.is_file():
        if meta_path.read_text(encoding="utf-8").strip() == digest:
            return True
    if not runner(str(opts["label"]), cmd, float(opts["timeout_s"])):
        return False
    if enabled:
        write_object_meta(meta_path, digest)
    return True


def prepare_shared_object_jobs(
    suites: list[dict[str, Any]],
    shared_obj_dir: pathlib.Path,
    compile_meta: dict[str, Any],
) -> tuple[list[tuple[list[str], pathlib.Path, dict[str, Any]]], list[tuple[dict[str, Any], list[str], list[pathlib.Path]]]]:
    """Deduplicate identical compile jobs across test suites inside shared_obj_dir.

    @satisfies REQ-VG-009-07
    """
    shared_obj_dir.mkdir(parents=True, exist_ok=True)
    compiler = str(compile_meta["compiler"])
    source_root: pathlib.Path = compile_meta["source_root"]
    default_incs: list[str] = list(compile_meta["default_incs"])
    extra_flags: list[str] = list(compile_meta["extra_flags"])
    extra_files = tuple(compile_meta["extra_files"])
    use_cache = bool(compile_meta["use_cache"])
    timeout_s = float(compile_meta["timeout_s"])
    unique_jobs: dict[pathlib.Path, tuple[list[str], pathlib.Path, dict[str, Any]]] = {}
    suite_plans: list[tuple[dict[str, Any], list[str], list[pathlib.Path]]] = []
    for suite in suites:
        flags = [*list(suite.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=address,undefined"])), *extra_flags]
        objs: list[pathlib.Path] = []
        for rel_src in suite.get("sources", []):
            src = str(source_root / rel_src)
            key = hashlib.sha256(json.dumps([compiler, *flags, *default_incs, src]).encode("utf-8")).hexdigest()[:16]
            obj = shared_obj_dir / f"{key}_{pathlib.Path(src).stem}.o"
            objs.append(obj)
            unique_jobs.setdefault(
                obj,
                ([compiler, *flags, *default_incs, "-c", src, "-o", str(obj)], obj,
                 {"enabled": use_cache, "extra_files": extra_files, "label": f"compile {obj.name} (ASan+UBSan)", "timeout_s": timeout_s}),
            )
        suite_plans.append((suite, flags, objs))
    if use_cache:
        prune_stale_cache_files(shared_obj_dir, {obj.stem for obj in unique_jobs})
    return list(unique_jobs.values()), suite_plans


def compile_cached_batch(
    jobs: list[tuple[list[str], pathlib.Path, dict[str, Any]]],
    workers: int,
    runner: Any,
) -> tuple[bool, bool]:
    """Compile a batch of object jobs with bounded parallelism, returning (ok, rebuilt_any).

    @satisfies REQ-VG-009-07
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    if not jobs:
        return True, False
    eff_workers = min(max(1, workers), len(jobs))
    if eff_workers <= 1 or len(jobs) <= 1:
        outcomes = [build_cached_object(cmd, obj, opts, runner) for cmd, obj, opts in jobs]
        return all(ok for ok, _ in outcomes), any(reb for _, reb in outcomes)
    pool = ThreadPoolExecutor(max_workers=eff_workers)
    rebuilt_any = False
    try:
        futs = [pool.submit(build_cached_object, cmd, obj, opts, runner) for cmd, obj, opts in jobs]
        for fut in as_completed(futs):
            ok, reb = fut.result()
            rebuilt_any = rebuilt_any or reb
            if not ok:
                pool.shutdown(wait=True, cancel_futures=True)
                return False, True
        return True, rebuilt_any
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
