"""Content-addressed cache for C++ AST analysis results using transitive include digests."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shlex
import subprocess
from typing import Any

_CACHE_SCHEMA_VERSION = 2
_VALUE_INC_FLAGS = frozenset({"-I", "-isystem", "-iquote", "-idirafter"})


def is_ast_cache_enabled(section_cfg: dict[str, Any]) -> bool:
    """Return True when AST result caching is enabled and not bypassed.

    @satisfies REQ-VG-009-08
    """
    return os.environ.get("VANGUARD_NO_CACHE") != "1" and bool(section_cfg.get("cache", False))


def load_ast_cache(build_dir: pathlib.Path | None, filename: str) -> dict[str, Any]:
    """Load an AST cache JSON file from build_dir or return an empty current-schema dict.

    @satisfies REQ-VG-009-08
    """
    empty: dict[str, Any] = {"schema_version": _CACHE_SCHEMA_VERSION, "entries": {}}
    if build_dir is None:
        return empty
    cache_path = build_dir / ".vanguard_cache" / filename
    if not cache_path.is_file():
        return empty
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    if not isinstance(data, dict) or data.get("schema_version") != _CACHE_SCHEMA_VERSION:
        return empty
    if not isinstance(data.get("entries"), dict):
        return empty
    return data


def save_ast_cache(build_dir: pathlib.Path | None, filename: str, cache: dict[str, Any]) -> None:
    """Atomically persist an AST cache JSON file beneath build_dir.

    @satisfies REQ-VG-009-08
    """
    if build_dir is None:
        return
    cache_dir = build_dir / ".vanguard_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / filename
    tmp = cache_dir / f".{filename}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(cache, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def extract_include_dirs(flags: list[str], source_root: pathlib.Path) -> list[pathlib.Path]:
    """Extract resolved include search directories from compiler flag tokens.

    @satisfies REQ-VG-009-09
    """
    dirs: list[pathlib.Path] = []
    idx = 0
    while idx < len(flags):
        tok = flags[idx]
        raw: str | None = None
        if tok in _VALUE_INC_FLAGS and idx + 1 < len(flags):
            raw = flags[idx + 1]
            idx += 2
        elif tok.startswith("-I") and len(tok) > 2:
            raw = tok[2:]
            idx += 1
        else:
            idx += 1
            continue
        cand = pathlib.Path(raw)
        resolved = cand if cand.is_absolute() else (source_root / cand).resolve()
        if resolved not in dirs:
            dirs.append(resolved)
    return dirs


def compiler_dependencies(
    target: pathlib.Path, flags: list[str], root: pathlib.Path, compiler: str = "clang++",
) -> list[pathlib.Path] | None:
    """Ask the same driver for active dependencies, including system and forced headers.

    @satisfies REQ-VG-009-09
    """
    source = target.resolve()
    cmd = [compiler, *flags, "-M", "-MT", "vanguard", "-MF", "-", str(source)]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=30, check=True)
        rule = proc.stdout.replace("\\\n", " ").strip()
        if not rule.startswith("vanguard: ") or "\n" in rule:
            return None
        names = shlex.split(rule[len("vanguard: "):], comments=False)
        paths = [(root / name.replace("$$", "$")).absolute() for name in names]
        if not paths or paths[0] != source:
            return None
        return paths
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def digest_dependencies(
    paths: list[pathlib.Path] | None,
    memo: dict[pathlib.Path, tuple[str, list[str]]],
) -> list[pathlib.Path] | None:
    """Share content digests only within one analysis run. @satisfies REQ-VG-009-09"""
    if not paths:
        return None
    try:
        for path in paths:
            if path not in memo:
                memo[path] = (hashlib.sha256(path.read_bytes()).hexdigest(), [])
    except OSError:
        return None
    return paths


def collect_transitive_includes(
    target: pathlib.Path,
    include_dirs: list[pathlib.Path],
    include_memo: dict[pathlib.Path, tuple[str, list[str]]],
    resolve_memo: dict[tuple[pathlib.Path, str, tuple[pathlib.Path, ...]], pathlib.Path | None] | None = None,
) -> list[pathlib.Path] | None:
    """Resolve a plain include path list with the default driver. @satisfies REQ-VG-009-09"""
    paths = compiler_dependencies(target, [f"-I{d}" for d in include_dirs], target.parent)
    if paths and resolve_memo is not None:
        for path in paths[1:]:
            resolve_memo[(target.parent, str(path), tuple(include_dirs))] = path
    files = digest_dependencies(paths, include_memo)
    return sorted(files) if files else None


def hash_ast_cache_key(
    gate: str,
    flags: list[str],
    extra: dict[str, Any],
    files: list[pathlib.Path] | None,
    include_memo: dict[pathlib.Path, tuple[str, list[str]]],
) -> str | None:
    """Hash gate, flags, extras, and pre-collected include digests into a cache key.

    @satisfies REQ-VG-009-08
    """
    if not files:
        return None
    digest = hashlib.sha256()
    digest.update(f"v{_CACHE_SCHEMA_VERSION}:{gate}\0".encode("utf-8"))
    digest.update(json.dumps(flags).encode("utf-8"))
    digest.update(b"\0")
    digest.update(json.dumps(extra, sort_keys=True).encode("utf-8"))
    for path in sorted(files):
        digest.update(f"\0{path}\0{include_memo[path][0]}".encode("utf-8"))
    return digest.hexdigest()


def compute_ast_cache_key(
    gate: str,
    target: pathlib.Path,
    flags: list[str],
    extra: dict[str, Any],
    include_memo: dict[pathlib.Path, tuple[str, list[str]]],
) -> str | None:
    """Compute a fail-closed SHA-256 key over gate, flags, extras, and transitive includes.

    @satisfies REQ-VG-009-08
    """
    source_root = pathlib.Path(str(extra.get("source_root", target.parent))).resolve()
    files = digest_dependencies(compiler_dependencies(target, flags, source_root), include_memo)
    return hash_ast_cache_key(gate, flags, extra, files, include_memo)


def lookup_ast_entry(cache: dict[str, Any], entry_id: str, key: str | None) -> dict[str, Any] | None:
    """Return a cached AST entry payload when key matches, or None on miss.

    @satisfies REQ-VG-009-08
    """
    if not key:
        return None
    entries = cache.get("entries")
    if not isinstance(entries, dict):
        return None
    record = entries.get(entry_id)
    if not isinstance(record, dict) or record.get("key") != key:
        return None
    payload = record.get("payload")
    return payload if isinstance(payload, dict) else None


def store_ast_entry(cache: dict[str, Any], entry_id: str, key: str | None, payload: dict[str, Any]) -> None:
    """Store one AST entry payload keyed by digest inside the in-memory cache dictionary.

    @satisfies REQ-VG-009-08
    """
    if not key:
        return
    entries = cache.setdefault("entries", {})
    if isinstance(entries, dict):
        entries[entry_id] = {"key": key, "payload": payload}


def file_identity_token(path_str: str | None) -> str:
    """Return a compact path, byte size, and mtime_ns identity token for a tool binary.

    @satisfies REQ-VG-009-08
    """
    if not path_str:
        return ""
    try:
        st = os.stat(path_str)
    except OSError:
        return path_str
    return f"{path_str}:{st.st_size}:{st.st_mtime_ns}"
