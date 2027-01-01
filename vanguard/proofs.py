"""Formal proof runners for Z3 SMT, TLA+/TLC, and ESBMC bounded model checking."""

from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import pathlib
import re
try:
    import resource
except ImportError:  # pragma: no cover - non-POSIX platforms
    resource = None  # type: ignore[assignment]
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any, Callable

from .config import VANGUARD_ROOT, VanguardConfig
from .proof_cache import (
    compute_proof_cache_key,
    is_proof_cache_enabled,
    load_proof_cache,
    lookup_cached_proof,
    save_proof_cache,
    store_cached_proof,
)
from .toolchain import resolve_tool_path

DEFAULT_SMT_MAX_MEM_MB = 4096
DEFAULT_TLA_MAX_HEAP = "2g"  # si-compat
DEFAULT_BMC_MAX_MEM_MB = 6144
DEFAULT_PROOF_TIMEOUT_S = 120.0
DEFAULT_VACUITY_PROBE_ID = "VANGUARD_VACUITY_PROBE"
_PROOF_OUTPUT_LOCK = threading.Lock()
_ESBMC_INCONCLUSIVE_MARKERS: tuple[str, ...] = (
    "Timed out", "VERIFICATION UNKNOWN", "VERIFICATION ERROR", "INTERNAL ERROR",
    "Out of memory", "std::bad_alloc", "PARSING ERROR", "CONVERSION ERROR",
    "ERROR: ", "[ERROR]", "Segmentation fault",
)


def _make_rlimit_as_preexec(max_mem_mb: int) -> Callable[[], None] | None:
    """Return a POSIX preexec hook that caps virtual address space (RLIMIT_AS).

    @satisfies REQ-VG-005-01
    """
    if max_mem_mb <= 0 or resource is None or not hasattr(resource, "RLIMIT_AS"):
        return None
    limit_bytes = max_mem_mb * 1024 * 1024

    def _apply() -> None:
        _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
        new_hard = limit_bytes if hard == resource.RLIM_INFINITY else min(limit_bytes, hard)
        new_soft = min(limit_bytes, new_hard)
        resource.setrlimit(resource.RLIMIT_AS, (new_soft, new_hard))

    return _apply


def _collect_files(
    source_root: pathlib.Path,
    dirs: list[str],
    globs: list[str],
    suffix: str,
) -> list[pathlib.Path]:
    """Collect sorted unique proof files matching configured directories and globs.

    @satisfies REQ-VG-005-01
    """
    seen: set[pathlib.Path] = set()
    found: list[pathlib.Path] = []
    for d in dirs:
        base = source_root / d
        if base.is_dir():
            for p in sorted(base.glob(f"*{suffix}")):
                if p not in seen:
                    seen.add(p)
                    found.append(p)
    for pattern in globs:
        for p in sorted(source_root.glob(pattern)):
            if p.is_file() and p not in seen:
                seen.add(p)
                found.append(p)
    return found


def _run_proof_cmd(
    cmd: list[str],
    label: str,
    timeout_s: float,
    *,
    max_mem_mb: int = 0,
    cwd: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute one formal proof subprocess with timeout and thread-safe RLIMIT_AS cap.

    @satisfies REQ-VG-005-01
    """
    timeout = timeout_s if timeout_s > 0 else None
    run_cmd = cmd
    preexec: Callable[[], None] | None = None
    has_rlimit = max_mem_mb > 0 and resource is not None and hasattr(resource, "RLIMIT_AS")
    if has_rlimit:
        if threading.current_thread() is threading.main_thread():
            preexec = _make_rlimit_as_preexec(max_mem_mb)
        else:
            limit_bytes = max_mem_mb * 1024 * 1024
            _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
            new_hard = limit_bytes if hard == resource.RLIM_INFINITY else min(limit_bytes, hard)
            new_soft = min(limit_bytes, new_hard)
            prlimit_bin = shutil.which("prlimit")
            run_cmd = (
                [prlimit_bin, f"--as={new_soft}:{new_hard}", "--", *cmd]
                if prlimit_bin
                else ["/bin/sh", "-c", f'ulimit -v {max(1, new_soft // 1024)} && exec "$@"', "_", *cmd]
            )
    try:
        return subprocess.run(run_cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, preexec_fn=preexec)
    except subprocess.TimeoutExpired as exc:
        with _PROOF_OUTPUT_LOCK:
            for stream in (exc.stdout, exc.stderr):
                sys.stderr.write(stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else (stream or ""))
        raise RuntimeError(f"{label} timed out after {timeout_s} s") from exc


def _parse_smt_evidence(stdout: str, rel: str) -> dict[str, Any]:
    """Parse and validate scoped Z3 SMT evidence JSON emitted by check_obligation.

    @satisfies REQ-VG-005-03
    """
    try:
        evidence = json.loads(stdout)
    except ValueError as exc:
        raise RuntimeError(f"Missing SMT evidence for {rel}") from exc
    expected = {"counterexample": "unsat", "witness": "sat", "mutant": "sat"}
    if not isinstance(evidence, dict) or not isinstance(evidence.get("smt2"), dict):
        raise RuntimeError(f"Incomplete SMT evidence for {rel}")
    for key, outcome in expected.items():
        if evidence.get(key) != outcome or not evidence["smt2"].get(key):
            raise RuntimeError(f"Incomplete SMT evidence for {rel}")
    return evidence


def _build_tlc_command(
    java_path: pathlib.Path, jar_path: pathlib.Path, spec: pathlib.Path, tmpdir: str, heap_and_workers: str | tuple[str, int]
) -> list[str]:
    """Build the Java command line for executing TLC on one TLA+ specification.

    @satisfies REQ-VG-005-03
    """
    max_heap, workers = heap_and_workers if isinstance(heap_and_workers, tuple) else (heap_and_workers, 1)
    cmd = [str(java_path), f"-Djava.io.tmpdir={tmpdir}", *([f"-Xmx{max_heap}"] if max_heap else [])]
    cmd.extend([
        "-XX:+UseParallelGC", "-cp", str(jar_path), "tlc2.TLC",
        "-workers", str(max(1, int(workers))), "-cleanup",
        "-metadir", tmpdir, "-config", str(spec.with_suffix(".cfg")), str(spec),
    ])
    return cmd


def _parse_bmc_directives(
    harness: pathlib.Path,
    source_root: pathlib.Path,
) -> tuple[bool, list[str], list[str]]:
    """Parse inline @esbmc-* directives from the header comments of a BMC harness.

    @satisfies REQ-VG-005-03
    """
    head_lines = harness.read_text(encoding="utf-8").splitlines()[:8]
    use_irep2_adjust = not any("@esbmc-no-irep2-adjust" in line for line in head_lines)
    extra_flags: list[str] = []
    extra_sources: list[str] = []
    for line in head_lines:
        if "@esbmc-extra-flags:" in line:
            raw_flags = line.split("@esbmc-extra-flags:", 1)[1].strip()
            if raw_flags:
                extra_flags.extend(raw_flags.split())
        if "@esbmc-sources:" in line:
            raw_sources = line.split("@esbmc-sources:", 1)[1].strip()
            if raw_sources:
                extra_sources.extend(str(source_root / s) for s in raw_sources.split())
    return use_irep2_adjust, extra_flags, extra_sources


def _build_bmc_base_cmd(
    esbmc_bin: pathlib.Path,
    harness: pathlib.Path,
    config: VanguardConfig,
    max_mem_mb: int,
    timeout_int: int,
) -> tuple[list[str], list[str]]:
    """Construct the base ESBMC command line and extra source paths for one harness.

    @satisfies REQ-VG-005-03
    """
    source_root = config.source_root
    proofs_cfg = config.proofs
    base_includes = list(proofs_cfg.get("bmc_include_dirs", ["include"]))
    cpp_std = str(proofs_cfg.get("bmc_cpp_std", "c++23"))
    use_irep2_adjust, extra_flags, extra_sources = _parse_bmc_directives(harness, source_root)

    include_flags = [f"-I{source_root / inc}" for inc in base_includes]
    if len(harness.parts) >= 4 and harness.parent.name == "bmc" and harness.parent.parent.name == "verification":
        comp_root = harness.parent.parent.parent
        if comp_root != source_root:
            comp_inc = comp_root / "include"
            if comp_inc.is_dir():
                include_flags.append(f"-I{comp_inc}")
            include_flags.append(f"-I{comp_root}")

    limit_flags: list[str] = []
    if max_mem_mb > 0 and not any(f.split("=", 1)[0] == "--memlimit" for f in extra_flags):
        limit_flags.extend(["--memlimit", f"{max_mem_mb}m"])  # si-compat
    if timeout_int > 0 and not any(f.split("=", 1)[0] == "--timeout" for f in extra_flags):
        limit_flags.extend(["--timeout", f"{timeout_int}s"])  # si-compat

    base_cmd = [str(esbmc_bin), "--z3"]
    if use_irep2_adjust:
        base_cmd.append("--clang-cpp-irep2-adjust-only")
    overflow_pairs = (
        ("bmc_overflow_check", "--overflow-check"),
        ("bmc_unsigned_overflow_check", "--unsigned-overflow-check"),
    )
    base_cmd.extend(flag for key, flag in overflow_pairs if bool(proofs_cfg.get(key, False)) and flag not in extra_flags)
    base_cmd.extend(["--std", cpp_std, *include_flags, *limit_flags, *extra_flags])
    return base_cmd, extra_sources


def _parse_bmc_probe_id(harness: pathlib.Path, config: VanguardConfig) -> str:
    """Resolve the expected vacuity probe identifier for one ESBMC harness.

    @satisfies REQ-VG-005-04
    """
    head_lines = harness.read_text(encoding="utf-8").splitlines()[:8]
    for line in head_lines:
        if "@esbmc-vacuity-probe-id:" in line:
            probe_id = line.split("@esbmc-vacuity-probe-id:", 1)[1].strip()
            if not probe_id:
                raise RuntimeError(f"Empty @esbmc-vacuity-probe-id directive in {harness}")
            return probe_id
    default_id = str(config.proofs.get("vacuity_probe_id", DEFAULT_VACUITY_PROBE_ID)).strip()
    if not default_id:
        raise RuntimeError(f"Empty vacuity_probe_id configured for {harness}")
    return default_id


def _has_esbmc_inconclusive_marker(output: str) -> bool:
    """Return True when ESBMC output reports a solver error, crash, or timeout.

    @satisfies REQ-VG-005-04
    """
    return any(marker in output for marker in _ESBMC_INCONCLUSIVE_MARKERS)


def _extract_esbmc_violated_properties(output: str) -> list[str]:
    """Extract every violated property block reported by ESBMC output.

    @satisfies REQ-VG-005-04
    """
    lines = output.splitlines()
    blocks: list[str] = []
    idx = 0
    stop_prefixes = ("VERIFICATION FAILED", "Counterexample:", "[Counterexample]", "** Results:", "Violated property:")
    while idx < len(lines):
        if lines[idx].strip().startswith("Violated property:"):
            parts, idx = [], idx + 1
            while idx < len(lines):
                stripped = lines[idx].strip()
                if not stripped or any(stripped.startswith(prefix) for prefix in stop_prefixes):
                    break
                parts.append(stripped)
                idx += 1
            if parts:
                blocks.append("\n".join(parts))
            continue
        idx += 1
    return blocks


def _extract_esbmc_counterexample(output: str) -> str:
    """Extract the counterexample section from ESBMC failure output when present.

    @satisfies REQ-VG-005-04
    """
    lines = output.splitlines()
    captured: list[str] = []
    active = False
    for line in lines:
        stripped = line.strip()
        if not active:
            if stripped.startswith("Counterexample:") or stripped.startswith("[Counterexample]"):
                active = True
                captured.append(line.rstrip())
            continue
        if stripped.startswith("Violated property:") or stripped.startswith("VERIFICATION FAILED"):
            break
        captured.append(line.rstrip())
    return "\n".join(captured).strip()


def _verify_bmc_vacuity_output(
    vac_proc: subprocess.CompletedProcess[str],
    vac_out: str,
    probe_id: str,
    rel: str,
) -> tuple[str, str]:
    """Validate that an ESBMC vacuity run failed on the expected probe identifier.

    @satisfies REQ-VG-005-04
    """
    if vac_proc.returncode == 0 or "VERIFICATION SUCCESSFUL" in vac_out:
        raise RuntimeError(f"BMC vacuity check FAILED (harness may be vacuous): {rel}")
    if vac_proc.returncode < 0 or _has_esbmc_inconclusive_marker(vac_out):
        raise RuntimeError(f"BMC vacuity probe inconclusive (solver error, crash, or timeout): {rel}")
    if "VERIFICATION FAILED" not in vac_out:
        raise RuntimeError(f"BMC vacuity probe inconclusive (missing VERIFICATION FAILED): {rel}")
    props = _extract_esbmc_violated_properties(vac_out)
    if len(props) != 1:
        raise RuntimeError(
            f"BMC vacuity probe inconclusive (expected 1 violated property, found {len(props)}): {rel}"
        )
    token_re = rf"(?<![A-Za-z0-9_]){re.escape(probe_id)}(?![A-Za-z0-9_])"
    if not re.search(token_re, props[0]):
        raise RuntimeError(
            f"BMC vacuity probe violated wrong property (expected '{probe_id}'): {rel}"
        )
    return props[0], _extract_esbmc_counterexample(vac_out)


def _run_bmc_normal_and_vac_tasks(
    harness: pathlib.Path,
    esbmc_bin: pathlib.Path,
    config: VanguardConfig,
    limits: tuple[float, int],
    is_vacuity: bool,
) -> tuple[subprocess.CompletedProcess[str], str, float]:
    """Run either the normal or vacuity ESBMC invocation for one harness.

    @satisfies REQ-VG-005-04
    """
    bmc_timeout_s, max_mem_mb = limits
    rel = str(harness.relative_to(config.source_root))
    outer_timeout_s = bmc_timeout_s + 15.0 if bmc_timeout_s > 0 else 0.0
    base_cmd, extra_sources = _build_bmc_base_cmd(esbmc_bin, harness, config, max_mem_mb, int(bmc_timeout_s))
    extra_flag = [f"-D{config.proofs.get('vacuity_macro', 'BMC_VACUITY_PROBE')}"] if is_vacuity else []
    label = f"BMC vacuity probe {rel}" if is_vacuity else f"BMC proof {rel}"
    t0 = time.monotonic()
    proc = _run_proof_cmd([*base_cmd, *extra_flag, str(harness), *extra_sources], label, outer_timeout_s, max_mem_mb=max_mem_mb)
    return proc, proc.stdout + "\n" + proc.stderr, round(time.monotonic() - t0, 3)


def _finalise_bmc_pair(
    harness: pathlib.Path,
    config: VanguardConfig,
    normal_res: tuple[subprocess.CompletedProcess[str], str, float],
    vac_res: tuple[subprocess.CompletedProcess[str], str, float],
    max_mem_mb: int,
) -> dict[str, Any]:
    """Validate paired normal and vacuity ESBMC results and emit a PASS record.

    @satisfies REQ-VG-005-04
    """
    rel = str(harness.relative_to(config.source_root))
    probe_id = _parse_bmc_probe_id(harness, config)
    normal_proc, normal_out, norm_s = normal_res
    vac_proc, vac_out, vac_s = vac_res
    if normal_proc.returncode != 0 or "VERIFICATION SUCCESSFUL" not in normal_out:
        with _PROOF_OUTPUT_LOCK:
            sys.stderr.write(normal_out)
        if max_mem_mb > 0 and ("Out of memory" in normal_out or "std::bad_alloc" in normal_out or normal_proc.returncode < 0):
            raise RuntimeError(f"BMC proof exceeded memory limit ({max_mem_mb} MB; check loop --unwind bounds): {rel}")
        raise RuntimeError(f"BMC proof failed: {rel}")
    try:
        violated_property, counterexample = _verify_bmc_vacuity_output(vac_proc, vac_out, probe_id, rel)
    except RuntimeError:
        with _PROOF_OUTPUT_LOCK:
            sys.stderr.write(vac_out)
        raise
    elapsed = round(max(norm_s, vac_s), 3)
    with _PROOF_OUTPUT_LOCK:
        print(f"[PASS] BMC {rel} + vacuity probe '{probe_id}' ({elapsed} s)")
    return {
        "file": rel, "seconds": elapsed, "status": "PASS", "vacuity_probe": "FAILED_AS_EXPECTED",
        "vacuity_probe_id": probe_id, "violated_property": violated_property, "counterexample": counterexample,
    }


def _run_single_bmc_harness(
    harness: pathlib.Path,
    esbmc_bin: pathlib.Path,
    config: VanguardConfig,
    bmc_timeout_s: float,
    max_mem_mb: int,
) -> dict[str, Any]:
    """Execute one ESBMC harness followed by its mandatory vacuity probe.

    @satisfies REQ-VG-005-03
    """
    limits = (bmc_timeout_s, max_mem_mb)
    normal_res = _run_bmc_normal_and_vac_tasks(harness, esbmc_bin, config, limits, False)
    vac_res = _run_bmc_normal_and_vac_tasks(harness, esbmc_bin, config, limits, True)
    return _finalise_bmc_pair(harness, config, normal_res, vac_res, max_mem_mb)


def _resolve_proof_workers(proofs_cfg: dict[str, Any]) -> int:
    """Resolve the bounded worker count for formal proof runners.

    @satisfies REQ-VG-005-01
    """
    raw = int(proofs_cfg.get("workers", 0))
    return raw if raw > 0 else max(1, min(4, os.cpu_count() or 1))


def _run_pool_fail_fast(fn: Callable[[Any], Any], items: list[Any], workers: int) -> list[Any]:
    """Execute items in parallel, cancel remaining work on failure, and preserve order.

    @satisfies REQ-VG-005-01
    """
    if workers <= 1 or len(items) <= 1:
        return [fn(item) for item in items]
    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        futures = [pool.submit(fn, item) for item in items]
        for fut in as_completed(futures):
            fut.result()
        return [fut.result() for fut in futures]
    except BaseException:
        pool.shutdown(wait=True, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)


def _run_single_smt_script(
    script: pathlib.Path,
    z3_py: pathlib.Path,
    config: VanguardConfig,
    timeout_s: float,
    max_mem_mb: int,
) -> dict[str, Any]:
    """Execute one Z3 SMT proof script and validate optional obligation evidence.

    @satisfies REQ-VG-005-03
    """
    rel = str(script.relative_to(config.source_root))
    scoped = bool(config.proofs.get("per_requirement", False))
    start = time.monotonic()
    command = [str(z3_py)]
    if scoped:
        command.append(str(VANGUARD_ROOT / "verification" / "check_obligation.py"))
    proc = _run_proof_cmd([*command, str(script)], f"SMT proof {rel}", timeout_s, max_mem_mb=max_mem_mb)
    elapsed = round(time.monotonic() - start, 3)
    if proc.returncode != 0:
        with _PROOF_OUTPUT_LOCK:
            sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
        combined = proc.stdout + "\n" + proc.stderr
        if max_mem_mb > 0 and ("MemoryError" in combined or proc.returncode < 0):
            raise RuntimeError(f"SMT proof exceeded memory limit ({max_mem_mb} MB): {rel}")
        raise RuntimeError(f"SMT proof failed: {rel}")
    evidence = _parse_smt_evidence(proc.stdout, rel) if scoped else {}
    with _PROOF_OUTPUT_LOCK:
        print(f"[PASS] SMT {rel} ({elapsed} s)")
    return {**evidence, "file": rel, "seconds": elapsed, "status": "PASS"}


def _run_single_tla_spec(
    spec: pathlib.Path,
    tlc_paths: tuple[pathlib.Path, pathlib.Path],
    config: VanguardConfig,
    timeout_s: float,
    max_heap: str,
) -> dict[str, Any]:
    """Execute TLC on one TLA+ specification and reject degenerate state spaces.

    @satisfies REQ-VG-005-03
    """
    java_path, jar_path = tlc_paths
    rel = str(spec.relative_to(config.source_root))
    tla_workers = max(1, int(config.proofs.get("tla_workers", 1)))
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="vanguard-tlc-") as tmpdir:
        cmd = _build_tlc_command(java_path, jar_path, spec, tmpdir, (max_heap, tla_workers))
        # OpenJDK reserves multi-GB virtual address space; cap heap with -Xmx instead of RLIMIT_AS.
        proc = _run_proof_cmd(cmd, f"TLA+ model check {rel}", timeout_s, max_mem_mb=0, cwd=tmpdir)
    elapsed = round(time.monotonic() - start, 3)
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0 or "No error has been found." not in combined:
        with _PROOF_OUTPUT_LOCK:
            sys.stderr.write(combined)
        raise RuntimeError(f"TLA+ model check failed: {rel}")
    states_match = re.search(r"(\d+)\s+distinct states found", combined)
    if states_match is not None:
        distinct_states = int(states_match.group(1))
        min_states = int(config.proofs.get("min_tla_distinct_states", 2))
        if distinct_states < min_states:
            raise RuntimeError(
                f"TLA+ model check explored degenerate state space ({distinct_states} distinct states): {rel}"
            )
    with _PROOF_OUTPUT_LOCK:
        print(f"[PASS] TLA+ {rel} ({elapsed} s)")
    return {"file": rel, "seconds": elapsed, "status": "PASS"}


def run_smt_proofs(
    config: VanguardConfig,
    tools: dict[str, Any],
    build_dir: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    """Run all configured Z3 SMT proof scripts.

    @satisfies REQ-VG-005-01
    """
    proofs_cfg = config.proofs
    default_timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", DEFAULT_PROOF_TIMEOUT_S)))  # si-compat
    timeout_s = float(proofs_cfg.get("smt_timeout_s", proofs_cfg.get("smt_timeout_sec", default_timeout_s)))  # si-compat
    max_mem_mb = int(proofs_cfg.get("smt_max_mem_mb", DEFAULT_SMT_MAX_MEM_MB))
    scripts = _collect_files(config.source_root, list(proofs_cfg.get("smt_dirs", [])), list(proofs_cfg.get("smt_globs", [])), ".py")
    if not scripts:
        if proofs_cfg.get("smt_dirs"):
            raise RuntimeError(f"No SMT proofs found in {proofs_cfg.get('smt_dirs')}")
        return []
    z3_py = resolve_tool_path(config.source_root, tools["z3"]["python"])
    use_cache = build_dir is not None and is_proof_cache_enabled(proofs_cfg)
    cache = load_proof_cache(build_dir) if use_cache else {}

    def _exec(script: pathlib.Path) -> dict[str, Any]:
        rel = str(script.relative_to(config.source_root))
        key = compute_proof_cache_key("smt", script, config) if use_cache else None
        hit = lookup_cached_proof(cache, rel, key) if use_cache else None
        if hit is not None:
            with _PROOF_OUTPUT_LOCK:
                print(f"[PASS] SMT {rel} (cached)")
            return hit
        res = _run_single_smt_script(script, z3_py, config, timeout_s, max_mem_mb)
        if use_cache:
            with _PROOF_OUTPUT_LOCK:
                store_cached_proof(cache, rel, key, res)
        return res

    results = _run_pool_fail_fast(_exec, scripts, min(_resolve_proof_workers(proofs_cfg), len(scripts)))
    if use_cache:
        save_proof_cache(build_dir, cache)
    return results


def _partition_and_sort_proofs(
    kind: str,
    targets: list[pathlib.Path],
    config: VanguardConfig,
    cache: dict[str, Any],
    use_cache: bool,
) -> tuple[dict[int, dict[str, Any]], list[tuple[int, pathlib.Path, str, str | None]]]:
    """Split proofs into cached hits and LPT-ordered uncached items preserving indices.

    @satisfies REQ-VG-005-04
    """
    hits: dict[int, dict[str, Any]] = {}
    uncached: list[tuple[int, pathlib.Path, str, str | None]] = []
    label = kind.upper() if kind != "tla" else "TLA+"
    for idx, target in enumerate(targets):
        rel = str(target.relative_to(config.source_root))
        extras = _parse_bmc_directives(target, config.source_root)[2] if (use_cache and kind == "bmc") else []
        key = compute_proof_cache_key(kind, target, config, tuple(extras)) if use_cache else None
        hit = lookup_cached_proof(cache, rel, key) if use_cache else None
        if hit is not None:
            with _PROOF_OUTPUT_LOCK:
                print(f"[PASS] {label} {rel} (cached)")
            hits[idx] = hit
        else:
            uncached.append((idx, target, rel, key))
    entries = cache.get("entries", {}) if isinstance(cache, dict) else {}
    uncached.sort(
        key=lambda it: (float((entries.get(it[2], {}).get("result") or {}).get("seconds", 0.0)), it[1].stat().st_size),
        reverse=True,
    )
    return hits, uncached


def _run_bmc_uncached_batch(
    uncached: list[tuple[int, pathlib.Path, str, str | None]],
    esbmc_bin: pathlib.Path,
    config: VanguardConfig,
    limits: tuple[float, int],
    workers: int,
) -> list[tuple[int, str, str | None, dict[str, Any]]]:
    """Run uncached BMC harnesses with paired normal/vacuity tasks in one bounded pool.

    @satisfies REQ-VG-005-04
    """
    bmc_timeout_s, max_mem_mb = limits
    if not uncached:
        return []
    if workers <= 1:
        return [
            (idx, rel, key, _run_single_bmc_harness(h, esbmc_bin, config, bmc_timeout_s, max_mem_mb))
            for idx, h, rel, key in uncached
        ]
    pool = ThreadPoolExecutor(max_workers=min(workers, len(uncached) * 2))
    try:
        pairs = [
            (idx, h, rel, key, pool.submit(_run_bmc_normal_and_vac_tasks, h, esbmc_bin, config, limits, False),
             pool.submit(_run_bmc_normal_and_vac_tasks, h, esbmc_bin, config, limits, True))
            for idx, h, rel, key in uncached
        ]
        return [(idx, rel, key, _finalise_bmc_pair(h, config, nf.result(), vf.result(), max_mem_mb)) for idx, h, rel, key, nf, vf in pairs]
    except BaseException:
        pool.shutdown(wait=True, cancel_futures=True)
        raise
    else:
        pool.shutdown(wait=True)


def run_tla_checks(
    config: VanguardConfig,
    tools: dict[str, Any],
    build_dir: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    """Run TLC model checking on all configured TLA+ specs with sibling .cfg files.

    @satisfies REQ-VG-005-01
    """
    proofs_cfg = config.proofs
    default_timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", DEFAULT_PROOF_TIMEOUT_S)))  # si-compat
    timeout_s = float(proofs_cfg.get("tla_timeout_s", proofs_cfg.get("tla_timeout_sec", default_timeout_s)))  # si-compat
    max_heap = str(proofs_cfg.get("tla_max_heap", DEFAULT_TLA_MAX_HEAP)).strip()
    specs = _collect_files(config.source_root, list(proofs_cfg.get("tla_dirs", [])), list(proofs_cfg.get("tla_globs", [])), ".tla")
    if not specs:
        if proofs_cfg.get("tla_dirs"):
            raise RuntimeError(f"No TLA+ specs found in {proofs_cfg.get('tla_dirs')}")
        return []
    cfg_specs = [spec for spec in specs if spec.with_suffix(".cfg").exists()]
    if not cfg_specs:
        return []
    tlc_paths = (resolve_tool_path(config.source_root, tools["tlc"]["java"]), resolve_tool_path(config.source_root, tools["tlc"]["jar"]))
    use_cache = build_dir is not None and is_proof_cache_enabled(proofs_cfg)
    cache = load_proof_cache(build_dir) if use_cache else {}

    results_by_idx, uncached = _partition_and_sort_proofs("tla", cfg_specs, config, cache, use_cache)

    def _exec(item: tuple[int, pathlib.Path, str, str | None]) -> tuple[int, str, str | None, dict[str, Any]]:
        idx, spec, rel, key = item
        return idx, rel, key, _run_single_tla_spec(spec, tlc_paths, config, timeout_s, max_heap)

    for idx, rel, key, res in _run_pool_fail_fast(_exec, uncached, min(_resolve_proof_workers(proofs_cfg), len(uncached) or 1)):
        results_by_idx[idx] = res
        if use_cache:
            with _PROOF_OUTPUT_LOCK:
                store_cached_proof(cache, rel, key, res)
    if use_cache:
        save_proof_cache(build_dir, cache)
    return [results_by_idx[i] for i in range(len(cfg_specs))]


def run_bmc_proofs(
    config: VanguardConfig,
    tools: dict[str, Any],
    build_dir: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    """Run ESBMC harnesses with mandatory vacuity probes.

    @satisfies REQ-VG-005-01
    """
    proofs_cfg = config.proofs
    default_timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", DEFAULT_PROOF_TIMEOUT_S)))  # si-compat
    bmc_timeout_s = float(proofs_cfg.get("bmc_timeout_s", proofs_cfg.get("bmc_timeout_sec", default_timeout_s)))  # si-compat
    max_mem_mb = int(proofs_cfg.get("bmc_max_mem_mb", DEFAULT_BMC_MAX_MEM_MB))
    harnesses = _collect_files(config.source_root, list(proofs_cfg.get("bmc_dirs", [])), list(proofs_cfg.get("bmc_globs", [])), ".cpp")
    if not harnesses:
        if proofs_cfg.get("bmc_dirs"):
            raise RuntimeError(f"No BMC harnesses found in {proofs_cfg.get('bmc_dirs')}")
        return []
    esbmc_bin = resolve_tool_path(config.source_root, tools["esbmc"]["executable"])
    use_cache = build_dir is not None and is_proof_cache_enabled(proofs_cfg)
    cache = load_proof_cache(build_dir) if use_cache else {}

    results_by_idx, uncached = _partition_and_sort_proofs("bmc", harnesses, config, cache, use_cache)
    for idx, rel, key, res in _run_bmc_uncached_batch(uncached, esbmc_bin, config, (bmc_timeout_s, max_mem_mb), _resolve_proof_workers(proofs_cfg)):
        results_by_idx[idx] = res
        if use_cache:
            store_cached_proof(cache, rel, key, res)
    if use_cache:
        save_proof_cache(build_dir, cache)
    return [results_by_idx[i] for i in range(len(harnesses))]


def verify_executed_proofs(
    trace_rows: list[dict[str, Any]],
    executed_files: set[str],
    allow_proofless: bool = False,
) -> None:
    """Verify every requirement's proof artefacts actually executed.

    @satisfies REQ-VG-005-01
    """
    missing: list[str] = []
    for row in trace_rows:
        if row["status"] != "verified":
            continue
        if not allow_proofless and not row["proofs"]:
            missing.append(f"{row['id']}: verified trace lists no formal proof artefact")
            continue
        for proof_file in row["proofs"]:
            if proof_file not in executed_files:
                missing.append(f"{row['id']}: verified proof did not execute: {proof_file}")
    if missing:
        for item in missing:
            print(f"[FAIL] {item}", file=sys.stderr)
        raise RuntimeError("Verified requirements reference unexecuted proof artefacts")


def check_smt_coverage(rows: list[dict[str, Any]], results: list[dict[str, Any]]) -> None:
    """Require a bijection between model IDs and executed, scope-matched obligations.

    @satisfies REQ-VG-005-01
    """
    pending = {item["file"]: item.get("scope") for item in results}
    if not rows or len(pending) != len(results):
        raise RuntimeError("Empty requirements or duplicate SMT results")
    for row in rows:
        scripts = [name for name in row["proofs"] if name.endswith(".py")]
        if (
            row["status"] != "verified"
            or len(scripts) != 1
            or pathlib.Path(scripts[0]).stem != row["id"]
            or not row.get("proof_scope", "").strip()
            or pending.pop(scripts[0], None) != row["proof_scope"]
        ):
            raise RuntimeError(f"{row['id']}: missing or mismatched SMT obligation")
    if pending:
        raise RuntimeError(f"Unassigned SMT obligations: {sorted(pending)}")


_TLA_BLOCK_COMMENT_RE = re.compile(r"\(\*.*?\*\)", re.DOTALL)
_TLA_LINE_COMMENT_RE = re.compile(r"\\\*[^\n]*")
_TLA_TOP_DEF_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)\s*(?:\([^)]*\))?\s*==[^\n]*(?:\n[ \t]+[^\n]*)*",
    re.MULTILINE,
)


def _extract_active_py_text(path: pathlib.Path) -> str:
    """Return unparsed Python AST excluding docstrings and unreferenced module assignments.

    @satisfies REQ-VG-005-03
    """
    raw = path.read_text(encoding="utf-8", errors="ignore")
    try:
        tree = ast.parse(raw, filename=str(path))
    except SyntaxError:
        return raw
    loaded: set[str] = {
        node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
    }
    kept: list[ast.stmt] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            continue
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            if stmt.targets[0].id not in loaded and isinstance(stmt.value, (ast.Constant, ast.Tuple, ast.List, ast.Set, ast.Dict)):
                continue
        kept.append(stmt)
    return "\n".join(ast.unparse(stmt) for stmt in kept)


def _extract_active_tla_text(path: pathlib.Path) -> str:
    """Return TLA+ specification text excluding comments and unreferenced operator definitions.

    @satisfies REQ-VG-005-03
    """
    raw = path.read_text(encoding="utf-8", errors="ignore")
    cleaned = _TLA_LINE_COMMENT_RE.sub("", _TLA_BLOCK_COMMENT_RE.sub("", raw))
    kept_parts: list[str] = []
    pos = 0
    for match in _TLA_TOP_DEF_RE.finditer(cleaned):
        kept_parts.append(cleaned[pos : match.start()])
        name = match.group(1)
        occurrences = len(re.findall(rf"\b{re.escape(name)}\b", cleaned))
        if occurrences > 1 or name in {"Init", "Next", "Spec", "TypeOK"}:
            kept_parts.append(match.group(0))
        pos = match.end()
    kept_parts.append(cleaned[pos:])
    return "".join(kept_parts)


def _extract_active_formal_text(path: pathlib.Path) -> str:
    """Extract active solver-visible content from a Python SMT script or TLA+ spec.

    @satisfies REQ-VG-005-03
    """
    if path.suffix == ".py":
        return _extract_active_py_text(path)
    if path.suffix == ".tla":
        return _extract_active_tla_text(path)
    return path.read_text(encoding="utf-8", errors="ignore")
