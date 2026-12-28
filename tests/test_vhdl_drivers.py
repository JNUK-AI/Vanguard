"""Unit and integration tests for `GHDL` simulation and `FPGA` benchmark test-matrix drivers."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from vanguard.config import VanguardConfig
from vanguard.vhdl_drivers import (
    _run_fpga_benchmark_driver,
    _run_vhdl_ghdl_driver,
    parse_silinx_metrics,
)
from vanguard.vhdl_external import _parse_ghdl_diagnostics, _parse_vsg_diagnostics, run_external_vhdl_analysers
from vanguard.vhdl_standards import default_vhdl_standards_config

_SAMPLE_SILINX_OUT = """Design summary (nextpnr):
  Number of Slice Flip Flops: 42 out of 9312 0%
  Number of 4 input LUTs: 67 out of 9312 1%
  Number of occupied Slices: 38 out of 4656 1%
  Number of bonded IOBs: 16 out of 232 7%
  Number of RAMB16s: 0 out of 20 0%
  Number of MULT18X18SIOs: 0 out of 20 0%
  Number of BUFGMUXs: 1 out of 24 4%
  Number of DCMs: 0 out of 4 0%
constraint PERIOD 20 ns on clk: met (period 5.500 ns, slack 14.500 ns)
clock clk: minimum period 5.500 ns (181.8 MHz)
hold, clock clk: met, worst slack 1.250 ns (shortest path)
"""

_PASSING_TB = """library ieee;
use ieee.std_logic_1164.all;
entity smoke_tb is
end entity smoke_tb;
architecture sim of smoke_tb is
begin
    process
    begin
        assert true report "ok" severity failure;
        report "VANGUARD_VHDL_TEST_PASS: 3" severity note;
        wait;
    end process;
end architecture sim;
"""

_ZERO_TEST_TB = """entity zero_tb is
end entity zero_tb;
architecture sim of zero_tb is
begin
    process begin wait; end process;
end architecture sim;
"""


class FpgaBenchmarkParserTests(unittest.TestCase):
    """Verify `silinx-fpga` metric parsing and fail-closed budget enforcement."""

    def test_parse_silinx_metrics_extracts_all_fields(self) -> None:
        metrics = parse_silinx_metrics(_SAMPLE_SILINX_OUT, "bench")
        self.assertEqual(metrics["ffs"], 42.0)
        self.assertEqual(metrics["luts"], 67.0)
        self.assertEqual(metrics["slices"], 38.0)
        self.assertEqual(metrics["iobs"], 16.0)
        self.assertEqual(metrics["fmax_mhz"], 181.8)
        self.assertEqual(metrics["slack_ns"], 14.5)
        self.assertEqual(metrics["hold_slack_ns"], 1.25)

    def test_parse_silinx_metrics_rejects_unmet_setup_and_hold(self) -> None:
        bad_setup = _SAMPLE_SILINX_OUT.replace("met (period", "NOT met (period")
        with self.assertRaisesRegex(RuntimeError, "setup timing constraint NOT met"):
            parse_silinx_metrics(bad_setup, "bench")
        bad_hold = _SAMPLE_SILINX_OUT.replace("hold, clock clk: met", "hold, clock clk: NOT met")
        with self.assertRaisesRegex(RuntimeError, "hold timing constraint NOT met"):
            parse_silinx_metrics(bad_hold, "bench")

    def test_fpga_benchmark_driver_writes_report_and_checks_budgets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "top.vhd"
            src.write_text("-- stub\n", encoding="utf-8")
            bit = root / "build" / "fpga" / "top.bit"
            report = root / "build" / "fpga" / "fpga_benchmark.json"

            def fake_run(cmd: list[str], cwd: pathlib.Path, timeout_s: float) -> tuple[subprocess.CompletedProcess[str], float, int]:
                _ = (cwd, timeout_s)
                if "ghdl" in cmd[0]:
                    return subprocess.CompletedProcess(cmd, 0, "module top(input clk); endmodule\n", ""), 0.1, 1000
                bit.parent.mkdir(parents=True, exist_ok=True)
                bit.write_bytes(b"\x01" * 1024)
                return subprocess.CompletedProcess(cmd, 0, _SAMPLE_SILINX_OUT, ""), 0.2, 2000

            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            gate = {
                "id": "bench_ok",
                "category": "performance",
                "vhdl_sources": ["top.vhd"],
                "top_entity": "top",
                "part": "xc3s500e-fg320-4",
                "bitstream_out": "build/fpga/top.bit",
                "benchmark_out": "build/fpga/fpga_benchmark.json",
                "min_metrics": {"fmax_mhz": 50.0, "bitstream_bytes": 512},
                "max_metrics": {"luts": 100, "period_ns": 20.0},
            }
            with mock.patch("vanguard.vhdl_drivers._run_bounded", side_effect=fake_run):
                res = _run_fpga_benchmark_driver(cfg, gate, root / "build", 30.0)
            self.assertEqual(res["status"], "PASS")
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(data["metrics"]["luts"], 67.0)
            self.assertEqual(len(data["bitstream_sha256"]), 64)

            gate["max_metrics"]["luts"] = 10
            with mock.patch("vanguard.vhdl_drivers._run_bounded", side_effect=fake_run):
                with self.assertRaisesRegex(RuntimeError, "exceeds maximum"):
                    _run_fpga_benchmark_driver(cfg, gate, root / "build", 30.0)

    def test_fpga_benchmark_driver_rejects_empty_bitstream_and_unmet_hold_without_budgets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "top.vhd").write_text("-- stub\n", encoding="utf-8")
            bit = root / "build" / "fpga" / "top.bit"

            def fake_empty(cmd: list[str], cwd: pathlib.Path, timeout_s: float) -> tuple[subprocess.CompletedProcess[str], float, int]:
                _ = (cwd, timeout_s)
                if "ghdl" in cmd[0]:
                    return subprocess.CompletedProcess(cmd, 0, "module top; endmodule\n", ""), 0.1, 1000
                bit.parent.mkdir(parents=True, exist_ok=True)
                bit.write_bytes(b"")
                return subprocess.CompletedProcess(cmd, 0, _SAMPLE_SILINX_OUT, ""), 0.1, 1000

            def fake_bad_hold(cmd: list[str], cwd: pathlib.Path, timeout_s: float) -> tuple[subprocess.CompletedProcess[str], float, int]:
                _ = (cwd, timeout_s)
                if "ghdl" in cmd[0]:
                    return subprocess.CompletedProcess(cmd, 0, "module top; endmodule\n", ""), 0.1, 1000
                bit.parent.mkdir(parents=True, exist_ok=True)
                bit.write_bytes(b"\x01" * 16)
                bad = _SAMPLE_SILINX_OUT.replace("hold, clock clk: met", "hold, clock clk: NOT met")
                return subprocess.CompletedProcess(cmd, 0, bad, ""), 0.1, 1000

            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            gate = {"id": "bench_fail", "category": "performance", "vhdl_sources": ["top.vhd"], "top_entity": "top", "part": "xc3s500e-fg320-4", "bitstream_out": "build/fpga/top.bit"}
            with mock.patch("vanguard.vhdl_drivers._run_bounded", side_effect=fake_empty):
                with self.assertRaisesRegex(RuntimeError, "empty bitstream"):
                    _run_fpga_benchmark_driver(cfg, gate, root / "build", 30.0)
            with mock.patch("vanguard.vhdl_drivers._run_bounded", side_effect=fake_bad_hold):
                with self.assertRaisesRegex(RuntimeError, "hold timing constraint NOT met"):
                    _run_fpga_benchmark_driver(cfg, gate, root / "build", 30.0)


@unittest.skipUnless(shutil.which("ghdl"), "ghdl is not installed")
class GhdlSimulationDriverIntegrationTests(unittest.TestCase):
    """Exercise the real `GHDL` simulator driver for pass, isolation, and fail-closed paths."""

    def test_ghdl_driver_passes_isolates_workdir_and_rejects_zero_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "smoke_tb.vhd").write_text(_PASSING_TB, encoding="utf-8")
            (root / "zero_tb.vhd").write_text(_ZERO_TEST_TB, encoding="utf-8")
            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            pass_gate = {
                "id": "sim_ok",
                "category": "unit",
                "vhdl_sources": [],
                "vhdl_testbenches": ["smoke_tb.vhd"],
                "targets": ["smoke_tb"],
                "min_tests": 3,
            }
            res = _run_vhdl_ghdl_driver(cfg, pass_gate, root / "build", 30.0)
            self.assertEqual(res["status"], "PASS")
            self.assertEqual(res["tests_run"], 3)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["build", "smoke_tb.vhd", "zero_tb.vhd"])

            zero_gate = {
                "id": "sim_zero",
                "category": "unit",
                "vhdl_sources": [],
                "vhdl_testbenches": ["zero_tb.vhd"],
                "targets": ["zero_tb"],
                "min_tests": 1,
            }
            with self.assertRaisesRegex(RuntimeError, "reported 0 tests"):
                _run_vhdl_ghdl_driver(cfg, zero_gate, root / "build", 30.0)


class VhdlExternalLinterTests(unittest.TestCase):
    """Verify `GHDL` `-Wall` and `VSG` syntastic parsing, ordering, and missing-tool fail-closed checks."""

    def test_parsers_and_missing_tool_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            f = root / "top.vhd"
            f.write_text("entity top is\nend entity top;\n", encoding="utf-8")
            g_hits = _parse_ghdl_diagnostics("top.vhd:2:5: warning: unused signal [-Wunused]\n", root)
            self.assertEqual([(h.rule_id, h.line) for h in g_hits], [("VHDL-GHDL-LINT", 2)])
            v_hits = _parse_vsg_diagnostics("ERROR: top.vhd(1)entity_008 -- Align entity keyword.\n", root)
            self.assertEqual([(h.rule_id, h.line) for h in v_hits], [("VHDL-VSG", 1)])
            cfg = default_vhdl_standards_config({
                "vhdl_run_ghdl_lint": True,
                "vhdl_ghdl_bin": "nonexistent_ghdl_bin_xyz",
                "vhdl_run_vsg": True,
                "vhdl_vsg_bin": "nonexistent_vsg_bin_xyz",
                "vhdl_require_external_tools": True,
            })
            missing = run_external_vhdl_analysers([f], root, cfg)
            self.assertEqual([h.rule_id for h in missing], ["VHDL-TOOL-MISSING", "VHDL-TOOL-MISSING"])

    @unittest.skipUnless(shutil.which("ghdl"), "ghdl is not installed")
    def test_ghdl_lint_orders_dependencies_and_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "sub.vhd").write_text(
                "library ieee; use ieee.std_logic_1164.all;\n"
                "entity sub is port (a : in std_logic; y : out std_logic); end entity sub;\n"
                "architecture rtl of sub is begin y <= a; end architecture rtl;\n",
                encoding="utf-8",
            )
            (root / "top.vhd").write_text(
                "library ieee; use ieee.std_logic_1164.all;\n"
                "entity top is port (a : in std_logic; y : out std_logic); end entity top;\n"
                "architecture rtl of top is begin u0 : entity work.sub port map (a => a, y => y); end architecture rtl;\n",
                encoding="utf-8",
            )
            cfg = default_vhdl_standards_config({"vhdl_run_ghdl_lint": True})
            hits = run_external_vhdl_analysers([root / "top.vhd", root / "sub.vhd"], root, cfg)
            self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
