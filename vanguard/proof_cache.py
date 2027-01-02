"""Content-addressed proof result cache for Z3 SMT, TLA+/TLC, and ESBMC runners."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig

_CACHE_SCHEMA_VERSION = 1
_CACHE_FILENAME = "proof_cache.json"
_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.MULTILINE)
_PY_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][A-Za-z0-9_]*)", re.MULTILINE)
_TLA_EXTENDS_RE = re.compile(r"^\s*EXTENDS\s+([^\n]+)", re.MULTILINE)


def is_proof_cache_enabled(proofs_cfg: dict[str, Any]) -> bool:
    """Return True when proof caching is enabled and not bypassed by environment flag.

    @satisfies REQ-VG-005-10
    """
    return os.environ.get("VANGUARD_NO_CACHE") != "1" and bool(proofs_cfg.get("cache", False))


def load_proof_cache(build_dir: pathlib.Path | None) -> dict[str, Any]:
    """Load the proof cache JSON from build_dir or return an empty schema-v1 dict.

    @satisfies REQ-VG-005-10
    """
    empty: dict[str, Any] = {"schema_version": _CACHE_SCHEMA_VERSION, "entries": {}}
    if build_dir is None:
        return empty
    cache_path = build_dir / ".vanguard_cache" / _CACHE_FILENAME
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


def save_proof_cache(build_dir: pathlib.Path | None, cache: dict[str, Any]) -> None:
    """Write the proof cache JSON atomically beneath build_dir.

    @satisfies REQ-VG-005-10
    """
    if build_dir is None:
        return
    cache_dir = build_dir / ".vanguard_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / _CACHE_FILENAME
    tmp = cache_dir / f".{_CACHE_FILENAME}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def _collect_bmc_dependencies(
    harness: pathlib.Path,
    config: VanguardConfig,
    extra_sources: list[str],
) -> list[pathlib.Path] | None:
    """Collect a BMC harness, extra sources, and all transitive quoted local headers.

    @satisfies REQ-VG-005-10
    """
    root = config.source_root
    search_dirs: list[pathlib.Path] = [harness.parent, *(root / i for i in config.proofs.get("bmc_include_dirs", ["include"]))]
    comp_root = harness.parent.parent.parent if len(harness.parts) >= 4 else root
    if comp_root != root and harness.parent.name == "bmc":
        search_dirs.extend([comp_root / "include", comp_root])
    extras = [pathlib.Path(raw).resolve() for raw in extra_sources]
    if any(not p.is_file() for p in extras):
        return None
    queue: list[pathlib.Path] = [harness.resolve(), *extras]
    seen: set[pathlib.Path] = set()
    while queue:
        cur = queue.pop()
        if cur in seen:
            continue
        if not cur.is_file():
            return None
        seen.add(cur)
        for inc in _INCLUDE_RE.findall(cur.read_text(encoding="utf-8", errors="ignore")):
            resolved = next((d / inc for d in (cur.parent, *search_dirs) if (d / inc).is_file()), None)
            if resolved is None:
                return None
            queue.append(resolved.resolve())
    return sorted(seen)


def _collect_proof_inputs(
    kind: str,
    target: pathlib.Path,
    config: VanguardConfig,
    extra_sources: list[str],
) -> list[pathlib.Path] | None:
    """Collect all local input files contributing to one SMT, TLA+, or BMC proof verdict.

    @satisfies REQ-VG-005-10
    """
    if kind == "bmc":
        return _collect_bmc_dependencies(target, config, extra_sources)
    if not target.is_file():
        return None
    files: set[pathlib.Path] = {target.resolve()}
    text = target.read_text(encoding="utf-8", errors="ignore")
    if kind == "smt":
        files.update((target.parent / f"{m}.py").resolve() for m in _PY_IMPORT_RE.findall(text) if (target.parent / f"{m}.py").is_file())
        driver = (VANGUARD_ROOT / "verification" / "check_obligation.py").resolve()
        if bool(config.proofs.get("per_requirement", False)):
            if not driver.is_file():
                return None
            files.add(driver)
        return sorted(files)
    cfg = target.with_suffix(".cfg")
    if kind != "tla" or not cfg.is_file():
        return None
    files.add(cfg.resolve())
    mods = [t.strip() for ln in _TLA_EXTENDS_RE.findall(text) for t in ln.split(",") if t.strip()]
    files.update((target.parent / f"{m}.tla").resolve() for m in mods if (target.parent / f"{m}.tla").is_file())
    return sorted(files)


def compute_proof_cache_key(
    kind: str,
    target: pathlib.Path,
    config: VanguardConfig,
    extra_sources: tuple[str, ...] = (),
) -> str | None:
    """Compute a fail-closed SHA-256 cache key over toolchain, config, and input files.

    @satisfies REQ-VG-005-10
    """
    lock_path = config.source_root / config.toolchain_lock_file
    if not lock_path.is_file():
        return None
    inputs = _collect_proof_inputs(kind, target, config, list(extra_sources))
    if not inputs:
        return None
    digest = hashlib.sha256()
    digest.update(f"v{_CACHE_SCHEMA_VERSION}:{kind}\0".encode("utf-8"))
    digest.update(lock_path.read_bytes())
    digest.update(b"\0")
    relevant_keys = (
        "bmc_cpp_std",
        "bmc_include_dirs",
        "bmc_overflow_check",
        "bmc_unsigned_overflow_check",
        "bmc_max_mem_mb",
        "per_requirement",
        "smt_max_mem_mb",
        "tla_max_heap",
        "min_tla_distinct_states",
        "vacuity_macro",
        "vacuity_probe_id",
    )
    cfg_snap = {k: config.proofs.get(k) for k in relevant_keys}
    digest.update(json.dumps(cfg_snap, sort_keys=True).encode("utf-8"))
    root_res = config.source_root.resolve()
    for path in inputs:
        rel = str(path.relative_to(root_res)) if path.is_relative_to(root_res) else str(path)
        digest.update(f"\0{rel}\0".encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def lookup_cached_proof(cache: dict[str, Any], rel: str, key: str | None) -> dict[str, Any] | None:
    """Return a copy of a cached PASS proof result when key matches, or None on miss.

    @satisfies REQ-VG-005-10
    """
    if not key:
        return None
    entries = cache.get("entries")
    if not isinstance(entries, dict):
        return None
    record = entries.get(rel)
    if not isinstance(record, dict) or record.get("key") != key:
        return None
    result = record.get("result")
    if not isinstance(result, dict) or result.get("status") != "PASS":
        return None
    return dict(result)


def store_cached_proof(cache: dict[str, Any], rel: str, key: str | None, result: dict[str, Any]) -> None:
    """Store a passing proof result in the in-memory cache dictionary.

    @satisfies REQ-VG-005-10
    """
    if not key or result.get("status") != "PASS":
        return
    entries = cache.setdefault("entries", {})
    if isinstance(entries, dict):
        entries[rel] = {"key": key, "result": dict(result)}
