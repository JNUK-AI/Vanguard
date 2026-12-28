"""Unit tests for `VHDL` schema keys, symbol traceability, code standards, and project bootstrap."""

from __future__ import annotations

import pathlib
import re
import tempfile
import tomllib
import unittest

from vanguard.code_standards import evaluate_code_standards
from vanguard.config import VanguardConfig
from vanguard.config_schema import validate_manifest_schema
from vanguard.config_schema_tables import get_vhdl_schema_keys
from vanguard.project_init import InitOptions, build_project_files, init_project
from vanguard.traceability_audit import _SymbolAuditContext
from vanguard.vhdl_parser import (
    audit_vhdl_symbols,
    extract_vhdl_processes,
    extract_vhdl_symbols,
    strip_vhdl_comments_and_strings,
)
from vanguard.vhdl_standards import analyse_vhdl_file, default_vhdl_standards_config

_CLEAN_VHDL = """library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

-- Sample entity documentation.
-- @satisfies REQ-EX-001-01

entity sample is
    port (
        clk : in  std_logic;
        sel : in  std_logic_vector(1 downto 0);
        q   : out std_logic
    );
end entity sample;

-- Sample RTL architecture.
-- @satisfies REQ-EX-001-02

architecture rtl of sample is
begin
    main_proc : process (clk)
    begin
        if rising_edge(clk) then
            case sel is
                when "00" => q <= '0';
                when others => q <= '1';
            end case;
        end if;
    end process main_proc;
end architecture rtl;
"""


class VhdlParserAndTraceabilityTests(unittest.TestCase):
    """Verify `VHDL` schema keys, declaration extraction, and `@satisfies` auditing."""

    def test_vhdl_schema_keys_helper_covers_all_sections(self) -> None:
        keys = get_vhdl_schema_keys()
        self.assertEqual(keys["traceability"], ("vhdl_symbol_roots",))
        self.assertEqual(keys["ste100"], ("vhdl_roots",))
        self.assertIn("vhdl_run_vsg", keys["code_standards"])
        self.assertIn("bitstream_out", keys["gates"])
        self.assertIn("vhdl_sources", keys["gates"])

    def test_strip_comments_and_strings_preserves_lines(self) -> None:
        raw = 'a <= "entity fake is"; -- comment\nentity real is\n'
        masked = strip_vhdl_comments_and_strings(raw)
        self.assertEqual(masked.count("\n"), raw.count("\n"))
        self.assertNotIn("fake", masked)
        self.assertNotIn("comment", masked)
        self.assertIn("entity real is", masked)

    def test_extract_symbols_and_processes_tolerates_vsg_blank_lines(self) -> None:
        syms = extract_vhdl_symbols(_CLEAN_VHDL)
        self.assertEqual([(s.kind, s.name) for s in syms], [("entity", "sample"), ("architecture", "rtl(sample)")])
        self.assertEqual(syms[0].port_count, 3)
        self.assertIn("REQ-EX-001-01", syms[0].doc_comment)
        self.assertIn("REQ-EX-001-02", syms[1].doc_comment)
        procs = extract_vhdl_processes(_CLEAN_VHDL)
        self.assertEqual(len(procs), 1)
        self.assertEqual(procs[0]["name"], "main_proc")
        self.assertEqual(procs[0]["nesting"], 2)

    def test_audit_vhdl_symbols_detects_orphan_dangling_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            src = root / "src"
            src.mkdir()
            (src / "ok.vhd").write_text(_CLEAN_VHDL, encoding="utf-8")
            (src / "bad.vhd").write_text(
                "entity orphan is\nend entity orphan;\n"
                "-- @satisfies REQ-EX-999-99\narchitecture rtl of orphan is\nend architecture rtl;\n"
                "-- @satisfies REQ-EX-001-01\npackage wrong_comp is\nend package wrong_comp;\n",
                encoding="utf-8",
            )
            ctx = _SymbolAuditContext(
                root,
                {"REQ-EX-001-01", "REQ-EX-001-02"},
                re.compile(r"\bREQ-EX-\d+(?:-\d+)?\b"),
                {"REQ-EX-001-01": {"src/ok.vhd"}, "REQ-EX-001-02": {"src/ok.vhd"}},
                {},
                True,
            )
            checked, orphans, dangling, mismatches, counts = audit_vhdl_symbols(
                [src / "ok.vhd", src / "bad.vhd"], ctx
            )
            self.assertEqual(checked, 5)
            self.assertEqual(len(orphans), 1)
            self.assertEqual(len(dangling), 1)
            self.assertEqual(len(mismatches), 1)
            self.assertEqual(counts["REQ-EX-001-01"], 2)


class VhdlStandardsAndBootstrapTests(unittest.TestCase):
    """Verify `VHDL` `RTL` standards rules, suppressions, and `init-project --profile vhdl`."""

    def test_clean_vhdl_passes_all_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            f = root / "sample.vhd"
            f.write_text(_CLEAN_VHDL, encoding="utf-8")
            cfg = default_vhdl_standards_config({})
            cfg["max_commented_code_lines"] = 3
            self.assertEqual(analyse_vhdl_file(f, root, cfg), [])

    def test_dirty_vhdl_flags_expected_rules_and_honours_suppression(self) -> None:
        dirty = (
            "use ieee.std_logic_arith.all;\n"
            "entity big is\nport (a, b, c : in std_logic);\nend entity big;\n"
            "architecture rtl of big is\nbegin\n"
            "p : process(a)\nbegin\n"
            "if a'event then\n"
            "case b is\nwhen '0' => null;\nend case;\n"
            "wait for 5 ns;\n"
            "c <= a after 2 ns; -- clean-allow: VHDL-007 fixture\n"
            "end if;\nend process p;\n"
            "-- signal x : std_logic;\n-- signal y : std_logic;\n-- signal z : std_logic;\n"
            "end architecture rtl;\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            f = root / "dirty.vhd"
            f.write_text(dirty, encoding="utf-8")
            cfg = default_vhdl_standards_config({"vhdl_max_ports": 2, "vhdl_max_process_lines": 5})
            cfg["max_commented_code_lines"] = 3
            rules = {hit.rule_id for hit in analyse_vhdl_file(f, root, cfg)}
            for expected in ("VHDL-001", "VHDL-002", "VHDL-005", "VHDL-006", "VHDL-008", "VHDL-009", "VHDL-010"):
                self.assertIn(expected, rules)
            self.assertNotIn("VHDL-007", rules)

    def test_evaluate_code_standards_scans_vhdl_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "sample.vhd").write_text(_CLEAN_VHDL, encoding="utf-8")
            cfg = VanguardConfig(
                source_root=root,
                config_path=None,
                raw={"code_standards": {"vhdl_roots": ["src"], "use_clang_ast": False}},
            )
            rep = evaluate_code_standards(cfg)
            self.assertEqual(rep["status"], "PASS")
            self.assertEqual(rep["vhdl_files"], 1)

    def test_ieee_do254_rmm_spartan3e_and_vsg_builtin_rules(self) -> None:
        bad = (
            "entity wrong_name is\n"
            "    port (clk : in std_logic; rst_n : in std_logic; y : buffer std_logic);\n"
            "end entity wrong_name;\n"
            "architecture rtl of wrong_name is\n"
            "    shared variable sv : integer;\n"
            "begin\n"
            "    process (clk)\n"
            "    begin\n"
            "        if clk = '1' then\n"
            "            y <= 'Z';\n"
            "        end if;\n"
            "    end process;\n"
            "    bad_sync : process (clk, rst_n)\n"
            "    begin\n"
            "        if rst_n = '0' then\n"
            "            y <= '0';\n"
            "        elsif rising_edge(clk and rst_n) then\n"
            "            y <= '1';\n"
            "        elsif falling_edge(rst_n) then\n"
            "            y <= '0';\n"
            "        end if;\n"
            "    end process bad_sync;\n"
            "    u0 : entity work.sub port map (clk, y);\n"
            "end;\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            f = root / "expected.vhd"
            f.write_text(bad, encoding="utf-8")
            cfg = default_vhdl_standards_config({"vhdl_target_family": "spartan3e"})
            cfg["max_commented_code_lines"] = 3
            rules = {hit.rule_id for hit in analyse_vhdl_file(f, root, cfg)}
            for expected in ("VHDL-011", "VHDL-012", "VHDL-013", "VHDL-014", "VHDL-015", "VHDL-016", "VHDL-017", "VHDL-018", "VHDL-019", "VHDL-020"):
                self.assertIn(expected, rules)

    def test_init_project_vhdl_profile_is_schema_valid_and_includes_vsg(self) -> None:
        files = build_project_files("Nexys Demo", "vhdl", "tools/vanguard")
        manifest = tomllib.loads(files["vanguard.toml"])
        validate_manifest_schema(manifest)
        self.assertIn(".vsg.yaml", files)
        self.assertTrue(manifest["code_standards"]["vhdl_run_ghdl_lint"])
        self.assertTrue(manifest["code_standards"]["vhdl_run_vsg"])
        self.assertEqual(manifest["code_standards"]["vhdl_vsg_config"], ".vsg.yaml")
        self.assertEqual(manifest["code_standards"]["vhdl_target_family"], "spartan3e")
        self.assertIn("src/nexys_demo_top.vhd", files)
        self.assertIn("tb/nexys_demo_top_tb.vhd", files)
        self.assertIn("constraints/nexys_demo.ucf", files)
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "fpga_proj"
            created = init_project(target, InitOptions(name="Nexys Demo", profile="vhdl"))
            self.assertGreaterEqual(len(created), 11)
            self.assertTrue((target / ".vsg.yaml").is_file())
            with self.assertRaises(RuntimeError):
                init_project(target, InitOptions(name="Nexys Demo", profile="vhdl", force=False))


if __name__ == "__main__":
    unittest.main()
