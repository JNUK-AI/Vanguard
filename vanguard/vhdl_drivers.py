"""`GHDL` `VHDL` simulation and Spartan-3E `FPGA` synthesis benchmark test-matrix drivers."""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import tempfile
from typing import Any

from .config import VanguardConfig
from .test_matrix_runtime import _run_bounded, _validate_gate_budgets

_DEFAULT_VHDL_PASS_RE = re.compile(r"VANGUARD_VHDL_TEST_PASS:\s*(\d+)")
_UTIL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ffs", re.compile(r"Number of Slice Flip Flops:\s*(\d+)\s+out of\s+(\d+)")),
    ("luts", re.compile(r"Number of 4 input LUTs:\s*(\d+)\s+out of\s+(\d+)")),
    ("slices", re.compile(r"Number of occupied Slices:\s*(\d+)\s+out of\s+(\d+)")),
    ("iobs", re.compile(r"Number of bonded IOBs:\s*(\d+)\s+out of\s+(\d+)")),
    ("brams", re.compile(r"Number of RAMB16s:\s*(\d+)\s+out of\s+(\d+)")),
    ("mults", re.compile(r"Number of MULT18X18SIOs:\s*(\d+)\s+out of\s+(\d+)")),
    ("bufgs", re.compile(r"Number of BUFGMUXs:\s*(\d+)\s+out of\s+(\d+)")),
    ("dcms", re.compile(r"Number of DCMs:\s*(\d+)\s+out of\s+(\d+)")),
)
_PERIOD_RE = re.compile(
    r"constraint PERIOD\s+([\d.]+)\s*ns on\s+\S+:\s*(met|NOT met)\s*\(period\s+([\d.]+)\s*ns,\s*slack\s+([-\d.]+)\s*ns\)"
)
_MIN_PERIOD_RE = re.compile(r"clock\s+\S+:\s*minimum period\s+([\d.]+)\s*ns\s*\(([\d.]+)\s*MHz\)")
_HOLD_RE = re.compile(r"hold,\s*clock\s+\S+:\s*(met|NOT met),\s*worst slack\s+([-\d.]+)\s*ns")


def _resolve_ghdl_workdir(build_dir: pathlib.Path | None, gate_id: str) -> pathlib.Path:
    """Create and return an isolated `GHDL` work directory for one test-matrix gate.

    @satisfies REQ-VG-040-06
    """
    base = build_dir / "ghdl" / gate_id if build_dir is not None else pathlib.Path(tempfile.mkdtemp(prefix=f"vg-ghdl-{gate_id}-"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _extract_vhdl_test_count(gate: dict[str, Any], combined: str) -> int:
    """Extract executed `VHDL` assertion test count from `GHDL` output and reject zero-test runs.

    @satisfies REQ-VG-040-06
    """
    pattern = re.compile(str(gate["tests_run_regex"])) if gate.get("tests_run_regex") else _DEFAULT_VHDL_PASS_RE
    matches = [int(m.group(1)) if m.groups() else 1 for m in pattern.finditer(combined)]
    total = sum(matches)
    minimum = max(1, int(gate.get("min_tests", 1)))
    if total < minimum:
        raise RuntimeError(f"Gate '{gate['id']}' (vhdl_ghdl) reported {total} tests (min {minimum})")
    return total


def _run_ghdl_target(
    cmd_base: tuple[str, str, pathlib.Path, pathlib.Path],
    target: str,
    gate: dict[str, Any],
    timeout_s: float,
) -> tuple[str, float, int | None]:
    """Elaborate and simulate one `VHDL` testbench entity inside `work_dir` with fail-closed assertions.

    @satisfies REQ-VG-040-06
    """
    ghdl_bin, std_flag, work_dir, source_root = cmd_base
    elab_cmd = [ghdl_bin, "-e", std_flag, f"--workdir={work_dir}", target]
    proc, elapsed_e, rss_e = _run_bounded(elab_cmd, cwd=work_dir, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gate['id']}' ghdl -e {target} failed: {(proc.stderr or proc.stdout).strip()[:400]}")
    run_cmd = [ghdl_bin, "-r", std_flag, f"--workdir={work_dir}", target, "--assert-level=error"]
    if gate.get("stop_time"):
        run_cmd.append(f"--stop-time={gate['stop_time']}")
    for opt, key in (("--vcd", "vcd_path"), ("--wave", "wave_path")):
        if gate.get(key):
            out_file = (source_root / str(gate[key])).resolve()
            out_file.parent.mkdir(parents=True, exist_ok=True)
            run_cmd.append(f"{opt}={out_file}")
    proc, elapsed_r, rss_r = _run_bounded(run_cmd, cwd=work_dir, timeout_s=timeout_s)
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gate['id']}' ghdl -r {target} failed: {combined.strip()[:500]}")
    peak_rss = max(filter(lambda x: x is not None, (rss_e, rss_r)), default=None)
    return combined, round(elapsed_e + elapsed_r, 3), peak_rss


def _run_vhdl_ghdl_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Compile, elaborate, and simulate `VHDL` testbenches via `GHDL` with non-vacuous checks.

    @satisfies REQ-VG-040-06
    """
    gid = str(gate["id"])
    sources = list(gate.get("vhdl_sources", [])) + list(gate.get("vhdl_testbenches", []))
    targets = list(gate.get("targets", []))
    if not sources or not targets:
        raise RuntimeError(f"Gate '{gid}' (vhdl_ghdl) requires non-empty sources and targets")
    ghdl_bin = str(gate.get("ghdl_bin", "ghdl"))
    std_flag = f"--std={gate.get('vhdl_std', '08')}"
    work_dir = _resolve_ghdl_workdir(build_dir, gid)
    extra = [str(f) for f in gate.get("ghdl_flags", [])]
    analyse_cmd = [ghdl_bin, "-a", std_flag, f"--workdir={work_dir}", *extra, *sources]
    proc, elapsed, peak_rss = _run_bounded(analyse_cmd, cwd=config.source_root, timeout_s=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gid}' ghdl -a failed: {(proc.stderr or proc.stdout).strip()[:500]}")
    outputs: list[str] = []
    cmd_base = (ghdl_bin, std_flag, work_dir, config.source_root)
    for target in targets:
        out, dt, rss = _run_ghdl_target(cmd_base, str(target), gate, timeout_s)
        outputs.append(out)
        elapsed = round(elapsed + dt, 3)
        if rss is not None:
            peak_rss = rss if peak_rss is None else max(peak_rss, rss)
    _validate_gate_budgets(gate, elapsed, peak_rss)
    tests_run = _extract_vhdl_test_count(gate, "\n".join(outputs))
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "vhdl_ghdl",
        "status": "PASS",
        "tests_run": tests_run,
        "seconds": elapsed,
        "max_rss_kb": peak_rss,
        "details": {"targets": targets, "std": str(gate.get("vhdl_std", "08"))},
    }


def parse_silinx_metrics(text: str, gate_id: str) -> dict[str, float]:
    """Parse utilisation and static timing metrics from `silinx-fpga` and reject unmet setup or hold timing.

    @satisfies REQ-VG-040-07
    """
    metrics: dict[str, float] = {}
    for key, pattern in _UTIL_PATTERNS:
        match = pattern.search(text)
        if match is not None:
            metrics[key] = float(match.group(1))
    for period_match in _PERIOD_RE.finditer(text):
        if period_match.group(2) != "met":
            raise RuntimeError(f"Gate '{gate_id}' setup timing constraint NOT met (period {period_match.group(3)} ns)")
        metrics["period_ns"] = float(period_match.group(3))
        metrics["slack_ns"] = float(period_match.group(4))
    min_match = _MIN_PERIOD_RE.search(text)
    if min_match is not None:
        metrics.setdefault("period_ns", float(min_match.group(1)))
        metrics["fmax_mhz"] = float(min_match.group(2))
    for hold_match in _HOLD_RE.finditer(text):
        if hold_match.group(1) != "met":
            raise RuntimeError(f"Gate '{gate_id}' hold timing constraint NOT met (slack {hold_match.group(2)} ns)")
        metrics["hold_slack_ns"] = float(hold_match.group(2))
    return metrics


def _check_fpga_budgets(gate: dict[str, Any], metrics: dict[str, float]) -> int:
    """Enforce declared `min_metrics` and `max_metrics` budgets on parsed `FPGA` metrics.

    @satisfies REQ-VG-040-07
    """
    gid = str(gate["id"])
    checked = 0
    for key, floor in dict(gate.get("min_metrics", {})).items():
        if key not in metrics:
            raise RuntimeError(f"Gate '{gid}' missing required FPGA metric '{key}'")
        if metrics[key] < float(floor):
            raise RuntimeError(f"Gate '{gid}' metric '{key}'={metrics[key]} below minimum {float(floor)}")
        checked += 1
    for key, ceil in dict(gate.get("max_metrics", {})).items():
        if key not in metrics:
            raise RuntimeError(f"Gate '{gid}' missing required FPGA metric '{key}'")
        if metrics[key] > float(ceil):
            raise RuntimeError(f"Gate '{gid}' metric '{key}'={metrics[key]} exceeds maximum {float(ceil)}")
        checked += 1
    return checked


def _run_ghdl_synth(
    config: VanguardConfig,
    gate: dict[str, Any],
    out_dir: pathlib.Path,
    timeout_s: float,
) -> tuple[pathlib.Path, float, int | None]:
    """Synthesise `VHDL` sources into a flat Verilog netlist using `GHDL`.

    @satisfies REQ-VG-040-07
    """
    gid = str(gate["id"])
    top = str(gate["top_entity"])
    ghdl_bin = str(gate.get("ghdl_bin", "ghdl"))
    std_flag = f"--std={gate.get('vhdl_std', '08')}"
    sources = [str(s) for s in gate["vhdl_sources"]]
    cmd = [ghdl_bin, "--synth", std_flag, "--out=verilog", *sources, "-e", top]
    proc, elapsed, rss = _run_bounded(cmd, cwd=config.source_root, timeout_s=timeout_s)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"Gate '{gid}' ghdl --synth failed: {(proc.stderr or proc.stdout).strip()[:500]}")
    verilog_path = out_dir / f"{top}.v"
    verilog_path.write_text(proc.stdout, encoding="utf-8")
    return verilog_path, elapsed, rss


def _build_silinx_command(
    source_root: pathlib.Path,
    gate: dict[str, Any],
    verilog_path: pathlib.Path,
    bit_path: pathlib.Path,
) -> list[str]:
    """Construct the `silinx-fpga` `CLI` build command for Spartan-3E place, route, and bitgen.

    @satisfies REQ-VG-040-07
    """
    out_dir = bit_path.parent
    silinx_bin = str(gate.get("silinx_bin", "./node_modules/.bin/silinx-fpga"))
    cmd = [
        silinx_bin,
        "build",
        str(verilog_path),
        "--part",
        str(gate["part"]),
        "--top",
        str(gate["top_entity"]),
        "-o",
        str(bit_path),
        "--out-dir",
        str(out_dir),
    ]
    if gate.get("ucf"):
        cmd.extend(["--ucf", str((source_root / str(gate["ucf"])).resolve())])
    if gate.get("effort"):
        cmd.extend(["--effort", str(gate["effort"])])
    if gate.get("seed") is not None:
        cmd.extend(["--seed", str(gate["seed"])])
    return cmd


def _write_fpga_benchmark_report(
    report_path: pathlib.Path,
    gate: dict[str, Any],
    bit_path: pathlib.Path,
    metrics: dict[str, float],
) -> str:
    """Compute bitstream `SHA-256` and write structured `FPGA` benchmark `JSON` report.

    @satisfies REQ-VG-040-07
    """
    sha = hashlib.sha256(bit_path.read_bytes()).hexdigest()
    payload = {
        "gate_id": str(gate["id"]),
        "part": str(gate["part"]),
        "top_entity": str(gate["top_entity"]),
        "bitstream_path": str(bit_path),
        "bitstream_sha256": sha,
        "metrics": metrics,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return sha


def _run_fpga_benchmark_driver(
    config: VanguardConfig,
    gate: dict[str, Any],
    build_dir: pathlib.Path | None,
    timeout_s: float,
) -> dict[str, Any]:
    """Synthesise `VHDL` to a Spartan-3E bitstream, parse timing and utilisation, and enforce budgets.

    @satisfies REQ-VG-040-07
    """
    gid = str(gate["id"])
    for key in ("vhdl_sources", "top_entity", "part"):
        if not gate.get(key):
            raise RuntimeError(f"Gate '{gid}' (fpga_benchmark) missing required '{key}'")
    base_dir = build_dir / "fpga" if build_dir is not None else (config.source_root / "build" / "fpga")
    bit_rel = str(gate.get("bitstream_out", "")).strip()
    bit_path = (config.source_root / bit_rel).resolve() if bit_rel else (base_dir / f"{gate['top_entity']}.bit").resolve()
    out_dir = bit_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    verilog_path, dt_s, rss_s = _run_ghdl_synth(config, gate, out_dir, timeout_s)
    silinx_cmd = _build_silinx_command(config.source_root, gate, verilog_path, bit_path)
    proc, dt_p, rss_p = _run_bounded(silinx_cmd, cwd=config.source_root, timeout_s=timeout_s)
    combined = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Gate '{gid}' silinx-fpga failed: {combined.strip()[:500]}")
    if not bit_path.is_file() or bit_path.stat().st_size == 0:
        raise RuntimeError(f"Gate '{gid}' produced missing or empty bitstream: {bit_path}")
    timing_path = out_dir / "timing.txt"
    timing_text = timing_path.read_text(encoding="utf-8") if timing_path.is_file() else ""
    metrics = parse_silinx_metrics(combined + "\n" + timing_text, gid)
    metrics["bitstream_bytes"] = float(bit_path.stat().st_size)
    checked = _check_fpga_budgets(gate, metrics)
    total_s = round(dt_s + dt_p, 3)
    peak_rss = max(filter(lambda x: x is not None, (rss_s, rss_p)), default=None)
    _validate_gate_budgets(gate, total_s, peak_rss)
    bench_rel = str(gate.get("benchmark_out", "")).strip()
    bench_path = (config.source_root / bench_rel).resolve() if bench_rel else (out_dir / "fpga_benchmark.json").resolve()
    sha = _write_fpga_benchmark_report(bench_path, gate, bit_path, metrics)
    return {
        "id": gid,
        "category": str(gate["category"]),
        "driver": "fpga_benchmark",
        "status": "PASS",
        "tests_run": checked + 1,
        "seconds": total_s,
        "max_rss_kb": peak_rss,
        "details": {"part": str(gate["part"]), "bitstream_sha256": sha, "metrics": metrics},
    }
