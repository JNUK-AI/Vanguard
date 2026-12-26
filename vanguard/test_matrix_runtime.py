"""Isolated test subprocess execution, resource accounting, and report provenance helpers."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import platform
import re
try:
    import resource
except ImportError:  # pragma: no cover - non-POSIX platforms
    resource = None  # type: ignore[assignment]
import subprocess
import sys
import tempfile
import time
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig

_COLLECTOR_SENTINEL = "VANGUARD_TEST_COLLECTOR_JSON:"


_PROVENANCE_EXCLUDED_DIRS = frozenset({".git", "build", ".cache", "__pycache__"})


_PROVENANCE_SUFFIX = ".provenance.json"


_GATE_SUPERVISOR_HELPER = r'''
import json, pathlib, sys

vanguard_root = pathlib.Path(sys.argv[1]).resolve()
payload_path = pathlib.Path(sys.argv[2]).resolve()
sys.path.insert(0, str(vanguard_root))

from vanguard.config import VanguardConfig
from vanguard.coverage_check import run_coverage_check
from vanguard.sanitisers_check import run_sanitisers_check

payload = json.loads(payload_path.read_text(encoding="utf-8"))
cfg_path = pathlib.Path(payload["config_path"]) if payload.get("config_path") else None
cfg = VanguardConfig(
    source_root=pathlib.Path(payload["source_root"]),
    config_path=cfg_path,
    raw=payload["raw"],
)
build_dir = pathlib.Path(payload["build_dir"])
func = payload["func"]
if func == "coverage":
    sys.exit(run_coverage_check(cfg, build_dir))
if func == "sanitisers":
    sys.exit(run_sanitisers_check(cfg, build_dir))
raise SystemExit(f"Unsupported supervisor gate function: {func}")
'''


_WAIT4_SUPERVISOR_HELPER = r'''
import json, os, pathlib, subprocess, sys, threading

spec = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
timed_out = threading.Event()
with open(spec["stdout_path"], "wb") as out_f, open(spec["stderr_path"], "wb") as err_f:
    proc = subprocess.Popen(spec["cmd"], cwd=spec["cwd"], stdout=out_f, stderr=err_f, env=spec["env"])

    def _kill() -> None:
        timed_out.set()
        if proc.poll() is None:
            proc.kill()

    timer = threading.Timer(spec["timeout_s"], _kill)
    timer.daemon = True
    timer.start()
    ru_maxrss = None
    try:
        if hasattr(os, "wait4"):
            _, status, rusage = os.wait4(proc.pid, 0)
            rc = os.waitstatus_to_exitcode(status)
            ru_maxrss = int(rusage.ru_maxrss)
        else:
            rc = proc.wait()
    finally:
        timer.cancel()
print(json.dumps({"rc": int(rc), "ru_maxrss": ru_maxrss, "timed_out": timed_out.is_set()}))
'''


def _rss_to_si_kb(raw_rss: int) -> int:
    """Convert POSIX getrusage ru_maxrss to decimal SI kilobytes (1 kB = 1000 B).

    @satisfies REQ-VG-011-05
    """
    rss_bytes = raw_rss if sys.platform == "darwin" else raw_rss * 1024
    return (rss_bytes + 999) // 1000


def _run_subprocess_wait4(
    cmd: list[str],
    cwd: pathlib.Path,
    timeout_s: float,
    env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], int]:
    """Run one subprocess inside a fresh supervisor and return isolated peak RSS in SI kB.

    @satisfies REQ-VG-011-05
    """
    with tempfile.TemporaryDirectory(prefix="vanguard-wait4-") as tmpdir:
        tmp = pathlib.Path(tmpdir)
        out_path, err_path, spec_path = tmp / "stdout.bin", tmp / "stderr.bin", tmp / "spec.json"
        spec = {
            "cmd": cmd,
            "cwd": str(cwd),
            "timeout_s": timeout_s,
            "env": dict(os.environ if env is None else env),
            "stdout_path": str(out_path),
            "stderr_path": str(err_path),
        }
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        try:
            sup = subprocess.run(
                [sys.executable, "-c", _WAIT4_SUPERVISOR_HELPER, str(spec_path)],
                capture_output=True,
                text=True,
                timeout=timeout_s + 5.0,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"Command timed out after {timeout_s} s: {cmd[0]}") from exc
        if sup.returncode != 0 or not sup.stdout.strip():
            raise RuntimeError(f"Supervisor failed for {cmd[0]}: {(sup.stderr or sup.stdout).strip()[:400]}")
        meta = json.loads(sup.stdout.strip().splitlines()[-1])
        stdout = out_path.read_text(encoding="utf-8", errors="replace") if out_path.is_file() else ""
        stderr = err_path.read_text(encoding="utf-8", errors="replace") if err_path.is_file() else ""
    if meta.get("timed_out"):
        raise RuntimeError(f"Command timed out after {timeout_s} s: {cmd[0]}")
    raw_rss = meta.get("ru_maxrss")
    peak_rss = None if raw_rss is None else _rss_to_si_kb(int(raw_rss))
    return subprocess.CompletedProcess(cmd, int(meta.get("rc", 1)), stdout, stderr), peak_rss


def _run_bounded(
    cmd: list[str],
    *,
    cwd: pathlib.Path,
    timeout_s: float,
    env: dict[str, str] | None = None,
) -> tuple[subprocess.CompletedProcess[str], float, int | None]:
    """Run a subprocess with a timeout and return process, wall seconds, and peak RSS kB.

    @satisfies REQ-VG-011-05
    """
    start = time.monotonic()
    proc, peak_rss = _run_subprocess_wait4(cmd, cwd, timeout_s, env=env)
    elapsed = round(time.monotonic() - start, 3)
    return proc, elapsed, peak_rss


def _run_gate_in_supervisor(
    func_name: str,
    config: VanguardConfig,
    build_dir: pathlib.Path,
    timeout_s: float,
) -> tuple[int, float, int, str]:
    """Execute a C++ gate in a fresh supervisor process for isolated RSS accounting.

    @satisfies REQ-VG-011-05
    """
    with tempfile.TemporaryDirectory(prefix="vanguard-gate-") as tmpdir:
        payload_path = pathlib.Path(tmpdir) / "gate_payload.json"
        payload = {
            "func": func_name,
            "source_root": str(config.source_root),
            "config_path": str(config.config_path) if config.config_path is not None else None,
            "raw": config.raw,
            "build_dir": str(build_dir),
        }
        payload_path.write_text(json.dumps(payload, default=str), encoding="utf-8")
        cmd = [sys.executable, "-c", _GATE_SUPERVISOR_HELPER, str(VANGUARD_ROOT), str(payload_path)]
        proc, elapsed, peak_rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s + 5.0)
    tail = (proc.stderr or proc.stdout).strip()[-800:]
    return proc.returncode, elapsed, peak_rss, tail


def _parse_collector_json(stdout: str, sentinel: str, gid: str) -> dict[str, Any]:
    """Parse structured unittest outcome JSON emitted after a sentinel prefix.

    @satisfies REQ-VG-011-05
    """
    for line in reversed(stdout.splitlines()):
        if line.startswith(sentinel):
            raw_json = line[len(sentinel):]
            try:
                data = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                raise RuntimeError(f"Gate '{gid}' emitted invalid test collector JSON") from exc
            if isinstance(data, dict):
                return data
            raise RuntimeError(f"Gate '{gid}' test collector payload is not an object")
    raise RuntimeError(f"Gate '{gid}' emitted no test collector summary")


def _expand_cmd_args(
    raw_cmd: list[str],
    source_root: pathlib.Path,
    build_dir: pathlib.Path | None,
) -> list[str]:
    """Substitute standard path placeholders in a configured gate command list.

    @satisfies REQ-VG-011-05
    """
    bdir = str(build_dir) if build_dir is not None else str(source_root / "build")
    expanded: list[str] = []
    for part in raw_cmd:
        text = str(part)
        text = text.replace("{python}", sys.executable)
        text = text.replace("{source_root}", str(source_root))
        text = text.replace("{build_dir}", bdir)
        expanded.append(text)
    return expanded


def _validate_gate_budgets(gate: dict[str, Any], elapsed: float, peak_rss_kb: int | None) -> None:
    """Enforce optional wall-clock latency and peak RSS memory budgets on a gate.

    @satisfies REQ-VG-011-05
    """
    gid = str(gate["id"])
    max_wall = gate.get("max_wall_s", gate.get("max_wall_sec"))  # si-compat
    if max_wall is not None and elapsed > float(max_wall):
        raise RuntimeError(f"Gate '{gid}' exceeded wall-time budget: {elapsed} s > {float(max_wall)} s")
    max_rss = gate.get("max_rss_kb")
    if max_rss is None:
        return
    if peak_rss_kb is None:
        raise RuntimeError(
            f"Gate '{gid}' requires max_rss_kb budget enforcement but peak RSS measurement is unavailable"
        )
    if peak_rss_kb > int(max_rss):
        raise RuntimeError(f"Gate '{gid}' exceeded RSS budget: {peak_rss_kb} kB > {int(max_rss)} kB")


def _overlay_config_section(
    config: VanguardConfig,
    section_name: str,
    overrides: dict[str, Any],
) -> VanguardConfig:
    """Return a shallow VanguardConfig copy merging section_name with gate overrides.

    @satisfies REQ-VG-011-05
    """
    raw = dict(config.raw)
    merged = dict(config.section(section_name))
    ignored = {"id", "category", "driver", "max_wall_s", "max_wall_sec", "max_rss_kb"}  # si-compat
    for key, val in overrides.items():
        if key not in ignored:
            merged[key] = val
    raw[section_name] = merged
    return VanguardConfig(source_root=config.source_root, config_path=config.config_path, raw=raw)


def _compile_gate_regex(gid: str, key: str, pattern: str, *, require_group: bool = False) -> re.Pattern[str]:
    """Compile a configured gate regex and optionally require at least one capture group.

    @satisfies REQ-VG-011-05
    """
    try:
        compiled = re.compile(str(pattern))
    except re.error as exc:
        raise RuntimeError(f"Gate '{gid}' has invalid {key} /{pattern}/: {exc}") from exc
    if require_group and compiled.groups < 1:
        raise RuntimeError(f"Gate '{gid}' {key} /{pattern}/ must contain at least one capture group")
    return compiled


def _extract_regex_test_count(gate: dict[str, Any], stdout: str) -> int:
    """Parse and validate a positive integer test count matched by tests_run_regex.

    @satisfies REQ-VG-011-05
    """
    gid = str(gate["id"])
    raw = str(gate["tests_run_regex"])
    pat = _compile_gate_regex(gid, "tests_run_regex", raw, require_group=True)
    match = pat.search(stdout)
    if match is None:
        raise RuntimeError(f"Gate '{gid}' tests_run_regex /{raw}/ did not match stdout")
    raw_val = match.group(1)
    try:
        count = int(raw_val)
    except ValueError as exc:
        raise RuntimeError(f"Gate '{gid}' tests_run_regex captured non-integer count: {raw_val!r}") from exc
    if count < 1:
        raise RuntimeError(f"Gate '{gid}' reported {count} tests run (must be >= 1)")
    return count


def compute_file_sha256(path: pathlib.Path) -> str:
    """Compute the lowercase hexadecimal SHA-256 digest of a file's raw bytes.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_excluded_paths(config: VanguardConfig, extra: set[pathlib.Path] | None = None) -> set[pathlib.Path]:
    """Collect report, provenance, and manifest paths excluded from source digests.

    @satisfies REQ-VG-011-07
    """
    excluded: set[pathlib.Path] = {p.resolve() for p in (extra or set())}
    if config.config_path is not None:
        excluded.add(config.config_path.resolve())
    excluded.add((config.source_root / "vanguard.toml").resolve())
    for gate in config.testing.get("gates", []):
        for key in ("report_file", "provenance_file"):
            rel = str(gate.get(key, "")).strip()
            if rel:
                excluded.add((config.source_root / rel).resolve())
        for sarif_rel in gate.get("sarif_files", []):
            excluded.add((config.source_root / str(sarif_rel)).resolve())
    return excluded


def _hash_workspace_files(
    source_root: pathlib.Path,
    roots: list[str] | None,
    exclude_paths: set[pathlib.Path],
) -> str:
    """Hash sorted workspace file paths and bytes excluding cache and report paths.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    scan_bases = [source_root / r for r in roots] if roots else [source_root]
    candidates: list[pathlib.Path] = []
    for base in scan_bases:
        if not base.exists():
            continue
        items = [base] if base.is_file() else sorted(base.rglob("*"))
        for item in items:
            if not item.is_file():
                continue
            rel = item.relative_to(source_root)
            if any(part in _PROVENANCE_EXCLUDED_DIRS for part in rel.parts):
                continue
            if item.name.endswith(_PROVENANCE_SUFFIX) or item.resolve() in exclude_paths:
                continue
            candidates.append(item)
    for item in sorted(set(candidates)):
        digest.update(item.relative_to(source_root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def _parse_git_dirty_entries(
    root: pathlib.Path,
    status_stdout: str,
    excluded: set[pathlib.Path],
) -> list[str]:
    """Extract sorted non-excluded dirty or untracked paths from git status output.

    @satisfies REQ-VG-011-07
    """
    dirty: set[str] = set()
    for raw_line in status_stdout.splitlines():
        if len(raw_line) < 4:
            continue
        rel_str = raw_line[3:].split(" -> ")[-1].strip().strip('"')
        rel_path = pathlib.PurePosixPath(rel_str)
        if any(part in _PROVENANCE_EXCLUDED_DIRS for part in rel_path.parts):
            continue
        if rel_str.endswith(_PROVENANCE_SUFFIX) or (root / rel_str).resolve() in excluded:
            continue
        dirty.add(rel_str)
    return sorted(dirty)


def compute_source_digest(
    source_root: pathlib.Path,
    source_roots: list[str] | None = None,
    exclude_paths: set[pathlib.Path] | None = None,
) -> str:
    """Compute a deterministic source-tree digest from Git state or workspace files.

    @satisfies REQ-VG-011-07
    """
    root = source_root.resolve()
    excluded = {p.resolve() for p in (exclude_paths or set())}
    if source_roots or not (root / ".git").exists():
        return _hash_workspace_files(root, source_roots, excluded)
    head_proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    status_proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-uall"], cwd=root, capture_output=True, text=True
    )
    if head_proc.returncode != 0 or status_proc.returncode != 0:
        return _hash_workspace_files(root, None, excluded)
    digest = hashlib.sha256()
    digest.update(head_proc.stdout.strip().encode("utf-8"))
    digest.update(b"\0")
    for rel_str in _parse_git_dirty_entries(root, status_proc.stdout, excluded):
        full = root / rel_str
        digest.update(rel_str.encode("utf-8") + b"\0")
        digest.update((full.read_bytes() if full.is_file() else b"<deleted>") + b"\0")
    return digest.hexdigest()


def compute_config_digest(config: VanguardConfig, gate: dict[str, Any] | None = None) -> str:
    """Compute a deterministic SHA-256 digest of the manifest and optional gate config.

    @satisfies REQ-VG-011-07
    """
    payload = json.dumps({"config_raw": config.raw, "gate": gate or {}}, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_toolchain_identity(config: VanguardConfig) -> str:
    """Compute a deterministic SHA-256 toolchain identity from lockfile and Python runtime.

    @satisfies REQ-VG-011-07
    """
    digest = hashlib.sha256()
    lock_rel = str(config.section("toolchain").get("lock_file", "verification/toolchain.lock"))
    lock_path = config.source_root / lock_rel
    if lock_path.is_file():
        digest.update(lock_path.read_bytes())
    digest.update(f"\0{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}\0{sys.platform}".encode("utf-8"))
    return digest.hexdigest()


def write_report_provenance(
    config: VanguardConfig,
    report_path: pathlib.Path,
    run_id: str,
    gate: dict[str, Any] | None = None,
    provenance_path: pathlib.Path | None = None,
) -> pathlib.Path:
    """Write a signed-context provenance sidecar JSON file for an imported test report.

    @satisfies REQ-VG-011-07
    """
    clean_run_id = str(run_id).strip()
    if not clean_run_id:
        raise RuntimeError("Provenance run_id must be non-empty")
    resolved_report = report_path.resolve()
    target_prov = provenance_path or resolved_report.with_name(resolved_report.name + _PROVENANCE_SUFFIX)
    excluded = _collect_excluded_paths(config, {resolved_report, target_prov.resolve()})
    source_roots = gate.get("source_roots") if isinstance(gate, dict) else None
    manifest = {
        "schema_version": 1,
        "run_id": clean_run_id,
        "source_digest": compute_source_digest(config.source_root, source_roots, excluded),
        "config_digest": compute_config_digest(config, gate),
        "toolchain_identity": compute_toolchain_identity(config),
        "report_sha256": compute_file_sha256(resolved_report),
    }
    target_prov.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return target_prov


def _load_provenance_manifest(
    config: VanguardConfig,
    gate: dict[str, Any],
    report_path: pathlib.Path,
) -> tuple[pathlib.Path, dict[str, Any]]:
    """Load a report provenance sidecar JSON and verify all required fields exist.

    @satisfies REQ-VG-011-07
    """
    gid = str(gate["id"])
    prov_rel = str(gate.get("provenance_file", "")).strip()
    prov_path = (config.source_root / prov_rel) if prov_rel else report_path.with_name(report_path.name + _PROVENANCE_SUFFIX)
    if not prov_path.is_file():
        raise RuntimeError(f"Gate '{gid}' missing report provenance file: {prov_path.name}")
    try:
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Gate '{gid}' provenance file is invalid JSON: {prov_path.name}") from exc
    if not isinstance(prov, dict):
        raise RuntimeError(f"Gate '{gid}' provenance file must be a JSON object")
    for field in ("source_digest", "config_digest", "toolchain_identity", "run_id", "report_sha256"):
        if not str(prov.get(field, "")).strip():
            raise RuntimeError(f"Gate '{gid}' provenance missing required field '{field}'")
    return prov_path, prov


def _validate_report_provenance(
    config: VanguardConfig,
    gate: dict[str, Any],
    report_path: pathlib.Path,
) -> dict[str, Any]:
    """Verify report provenance digests and reuse policy against the active build context.

    @satisfies REQ-VG-011-07
    """
    gid = str(gate["id"])
    policy = str(gate.get("reuse_policy", config.testing.get("report_reuse_policy", "strict")))
    if policy not in {"strict", "cached", "unverified"}:
        raise RuntimeError(f"Gate '{gid}' unsupported reuse_policy: '{policy}'")
    if policy == "unverified":
        if not (bool(gate.get("allow_unverified_report", False)) and str(gate.get("unverified_rationale", "")).strip()):
            raise RuntimeError(f"Gate '{gid}' unverified reuse requires allow_unverified_report and rationale")
        return {"reuse_policy": "unverified", "verified": False}
    prov_path, prov = _load_provenance_manifest(config, gate, report_path)
    excluded = _collect_excluded_paths(config, {report_path.resolve(), prov_path.resolve()})
    expected = {
        "report_sha256": ("report digest", compute_file_sha256(report_path)),
        "source_digest": ("source digest", compute_source_digest(config.source_root, gate.get("source_roots"), excluded)),
        "config_digest": ("configuration digest", compute_config_digest(config, gate)),
        "toolchain_identity": ("toolchain identity", compute_toolchain_identity(config)),
    }
    for field, (label, exp_val) in expected.items():
        if str(prov[field]) != exp_val:
            raise RuntimeError(f"Gate '{gid}' {label} mismatch: provenance={prov[field][:12]}, expected={exp_val[:12]}")
    exp_run = str(gate.get("expected_run_id") or config.testing.get("run_id") or os.environ.get("VANGUARD_RUN_ID", "")).strip()
    if policy == "strict" and exp_run and str(prov["run_id"]) != exp_run:
        raise RuntimeError(f"Gate '{gid}' run identifier mismatch: provenance={prov['run_id']}, expected={exp_run}")
    return {
        "reuse_policy": policy, "verified": True, "run_id": str(prov["run_id"]),
        "source_digest": str(prov["source_digest"]), "config_digest": str(prov["config_digest"]),
        "toolchain_identity": str(prov["toolchain_identity"]), "report_sha256": str(prov["report_sha256"]),
    }

