"""Formal proof runners for Z3 SMT, TLA+/TLC, and ESBMC bounded model checking."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import time
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .toolchain import resolve_tool_path


def _collect_files(
    source_root: pathlib.Path,
    dirs: list[str],
    globs: list[str],
    suffix: str,
) -> list[pathlib.Path]:
    """Implement _collect_files.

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
    cwd: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Execute one formal proof subprocess with a mandatory timeout.

    @satisfies REQ-VG-005-01
    """
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"{label} timed out after {timeout_s} s") from exc


def run_smt_proofs(config: VanguardConfig, tools: dict[str, Any]) -> list[dict[str, Any]]:
    """Run all configured Z3 SMT proof scripts.

    @satisfies REQ-VG-005-01
    """
    proofs_cfg = config.proofs
    timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", 120.0)))  # si-compat
    scripts = _collect_files(
        config.source_root,
        list(proofs_cfg.get("smt_dirs", [])),
        list(proofs_cfg.get("smt_globs", [])),
        ".py",
    )
    if not scripts:
        if proofs_cfg.get("smt_dirs"):
            raise RuntimeError(f"No SMT proofs found in {proofs_cfg.get('smt_dirs')}")
        return []
    z3_py = resolve_tool_path(config.source_root, tools["z3"]["python"])
    results: list[dict[str, Any]] = []
    scoped = proofs_cfg.get("per_requirement", False)
    for script in scripts:
        rel = str(script.relative_to(config.source_root))
        start = time.monotonic()
        command = [str(z3_py)]
        if scoped:
            command.append(str(VANGUARD_ROOT / "verification" / "check_obligation.py"))
        proc = _run_proof_cmd([*command, str(script)], f"SMT proof {rel}", timeout_s)
        elapsed = round(time.monotonic() - start, 3)
        if proc.returncode != 0:
            sys.stderr.write(proc.stdout)
            sys.stderr.write(proc.stderr)
            raise RuntimeError(f"SMT proof failed: {rel}")
        evidence = {}
        if scoped:
            try:
                evidence = json.loads(proc.stdout)
            except ValueError as exc:
                raise RuntimeError(f"Missing SMT evidence for {rel}") from exc
            expected = {"counterexample": "unsat", "witness": "sat", "mutant": "sat"}
            if (
                not isinstance(evidence, dict)
                or not isinstance(evidence.get("smt2"), dict)
                or any(
                    evidence.get(key) != outcome or not evidence["smt2"].get(key)
                    for key, outcome in expected.items()
                )
            ):
                raise RuntimeError(f"Incomplete SMT evidence for {rel}")
        print(f"[PASS] SMT {rel} ({elapsed} s)")
        results.append({**evidence, "file": rel, "seconds": elapsed, "status": "PASS"})
    return results


def run_tla_checks(config: VanguardConfig, tools: dict[str, Any]) -> list[dict[str, Any]]:
    """Run TLC model checking on all configured TLA+ specs with sibling .cfg files.

    @satisfies REQ-VG-005-01
    """
    proofs_cfg = config.proofs
    timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", 120.0)))  # si-compat
    specs = _collect_files(
        config.source_root,
        list(proofs_cfg.get("tla_dirs", [])),
        list(proofs_cfg.get("tla_globs", [])),
        ".tla",
    )
    if not specs:
        if proofs_cfg.get("tla_dirs"):
            raise RuntimeError(f"No TLA+ specs found in {proofs_cfg.get('tla_dirs')}")
        return []
    java_path = resolve_tool_path(config.source_root, tools["tlc"]["java"])
    jar_path = resolve_tool_path(config.source_root, tools["tlc"]["jar"])
    results: list[dict[str, Any]] = []
    for spec in specs:
        cfg = spec.with_suffix(".cfg")
        if not cfg.exists():
            continue
        rel = str(spec.relative_to(config.source_root))
        start = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="vanguard-tlc-") as tmpdir:
            cmd = [
                str(java_path),
                "-XX:+UseParallelGC",
                "-cp",
                str(jar_path),
                "tlc2.TLC",
                "-workers",
                "1",
                "-cleanup",
                "-metadir",
                tmpdir,
                "-config",
                str(cfg),
                str(spec),
            ]
            proc = _run_proof_cmd(cmd, f"TLA+ model check {rel}", timeout_s, cwd=tmpdir)
        elapsed = round(time.monotonic() - start, 3)
        combined = proc.stdout + "\n" + proc.stderr
        if proc.returncode != 0 or "No error has been found." not in combined:
            sys.stderr.write(combined)
            raise RuntimeError(f"TLA+ model check failed: {rel}")
        print(f"[PASS] TLA+ {rel} ({elapsed} s)")
        results.append({"file": rel, "seconds": elapsed, "status": "PASS"})
    return results


def run_bmc_proofs(config: VanguardConfig, tools: dict[str, Any]) -> list[dict[str, Any]]:
    """Run ESBMC harnesses with mandatory vacuity probes.

    @satisfies REQ-VG-005-01
    """
    source_root = config.source_root
    proofs_cfg = config.proofs
    timeout_s = float(proofs_cfg.get("timeout_s", proofs_cfg.get("timeout_sec", 120.0)))  # si-compat
    harnesses = _collect_files(
        source_root,
        list(proofs_cfg.get("bmc_dirs", [])),
        list(proofs_cfg.get("bmc_globs", [])),
        ".cpp",
    )
    if not harnesses:
        if proofs_cfg.get("bmc_dirs"):
            raise RuntimeError(f"No BMC harnesses found in {proofs_cfg.get('bmc_dirs')}")
        return []
    esbmc_bin = resolve_tool_path(source_root, tools["esbmc"]["executable"])
    vacuity_macro = str(proofs_cfg.get("vacuity_macro", "BMC_VACUITY_PROBE"))
    base_includes = list(proofs_cfg.get("bmc_include_dirs", ["include"]))
    cpp_std = str(proofs_cfg.get("bmc_cpp_std", "c++23"))

    results: list[dict[str, Any]] = []
    for harness in harnesses:
        rel = str(harness.relative_to(source_root))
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

        include_flags = [f"-I{source_root / inc}" for inc in base_includes]
        if len(harness.parts) >= 4 and harness.parent.name == "bmc" and harness.parent.parent.name == "verification":
            comp_root = harness.parent.parent.parent
            if comp_root != source_root:
                comp_inc = comp_root / "include"
                if comp_inc.is_dir():
                    include_flags.append(f"-I{comp_inc}")
                include_flags.append(f"-I{comp_root}")

        base_cmd = [str(esbmc_bin), "--z3"]
        if use_irep2_adjust:
            base_cmd.append("--clang-cpp-irep2-adjust-only")
        base_cmd.extend(["--std", cpp_std, *include_flags, *extra_flags])

        start = time.monotonic()
        normal_proc = _run_proof_cmd([*base_cmd, str(harness), *extra_sources], f"BMC proof {rel}", timeout_s)
        normal_out = normal_proc.stdout + "\n" + normal_proc.stderr
        if normal_proc.returncode != 0 or "VERIFICATION SUCCESSFUL" not in normal_out:
            sys.stderr.write(normal_out)
            raise RuntimeError(f"BMC proof failed: {rel}")

        vac_proc = _run_proof_cmd(
            [*base_cmd, f"-D{vacuity_macro}", str(harness), *extra_sources],
            f"BMC vacuity probe {rel}",
            timeout_s,
        )
        vac_out = vac_proc.stdout + "\n" + vac_proc.stderr
        if vac_proc.returncode == 0 or "VERIFICATION FAILED" not in vac_out:
            sys.stderr.write(vac_out)
            raise RuntimeError(f"BMC vacuity check FAILED (harness may be vacuous): {rel}")

        elapsed = round(time.monotonic() - start, 3)
        print(f"[PASS] BMC {rel} + vacuity probe ({elapsed} s)")
        results.append({"file": rel, "seconds": elapsed, "status": "PASS", "vacuity_probe": "FAILED_AS_EXPECTED"})
    return results


def verify_executed_proofs(trace_rows: list[dict[str, Any]], executed_files: set[str]) -> None:
    """Verify every requirement's proof artefacts actually executed.

    @satisfies REQ-VG-005-01
    """
    missing: list[str] = []
    for row in trace_rows:
        if row["status"] != "verified":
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
