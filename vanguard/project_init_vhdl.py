"""Starter `VHDL` `FPGA` manifest, `VSG`, `RTL`, testbench, `UCF`, and `SMT` templates for `init-project`."""

from __future__ import annotations

_VHDL_MANIFEST_TMPL = """[project]
name = "{slug}"
[toolchain]
lock_file = "verification/toolchain.lock"
[sysml]
roots = ["models/sysml"]
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true
[traceability]
impl_roots = ["src"]
vhdl_symbol_roots = ["src"]
inline_req_roots = ["src"]
inline_req_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
satisfies_id_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
strict_symbol_component_match = true
strict_tcb_paths = true
extensions = [".vhd", ".vhdl"]
tcb_files = ["verification/TCB.md"]
tcb_path_regex = "TCB_FILE:\\\\s*`([^`]+)`"
[granularity]
enabled = true
max_sentences = 1
max_words = 25
require_single_shall = true
max_conjunctions = 2
forbid_and_or = true
enforce_ste100_on_requirements = true
min_children_per_parent = 2
require_leaf_symbol_binding = true
forbid_directory_components = true
max_components_per_leaf = 1
max_symbols_per_leaf = 10
[code_standards]
vhdl_roots = ["src"]
vhdl_max_file_lines = 800
vhdl_max_process_lines = 60
vhdl_max_ports = 24
vhdl_max_nesting_depth = 4
vhdl_max_cyclomatic_complexity = 12
vhdl_forbid_legacy_arith = true
vhdl_forbid_rtl_wait = true
vhdl_forbid_rtl_after = true
vhdl_require_case_others = true
vhdl_require_rising_edge = true
vhdl_target_family = "spartan3e"
vhdl_require_process_all = true
vhdl_forbid_comb_latches = true
vhdl_forbid_nonsynth_constructs = true
vhdl_require_single_clock_process = true
vhdl_forbid_tristate_and_buffer = true
vhdl_require_one_entity_per_file = true
vhdl_require_named_associations = true
vhdl_require_sync_active_high_reset = true
vhdl_forbid_gated_clocks = true
vhdl_enforce_style_rules = true
vhdl_run_ghdl_lint = true
vhdl_run_vsg = true
vhdl_vsg_config = ".vsg.yaml"
use_clang_ast = false
enforce_in_sysml_verify = true
[proofs]
smt_dirs = ["verification/smt"]
timeout_s = 60.0
[ste100]
markdown_files = ["README.md", "AGENTS.md", "verification/TCB.md"]
project_identifiers = ["{project_name}"]
enforce_british_english = true
enforce_metric_si_units = true
sysml_doc_roots = ["models/sysml"]
[testing]
profile = "fpga"
default_timeout_s = 120.0
require_explicit_waivers = true
[[testing.gates]]
id = "unit_core"
category = "unit"
driver = "vhdl_ghdl"
vhdl_sources = ["src/{slug}_top.vhd"]
vhdl_testbenches = ["tb/{slug}_top_tb.vhd"]
targets = ["{slug}_top_tb"]
min_tests = 1
[[testing.gates]]
id = "smoke_core"
category = "smoke"
driver = "vhdl_ghdl"
vhdl_sources = ["src/{slug}_top.vhd"]
vhdl_testbenches = ["tb/{slug}_top_tb.vhd"]
targets = ["{slug}_top_tb"]
min_tests = 1
[[testing.gates]]
id = "integration_core"
category = "integration"
driver = "vhdl_ghdl"
vhdl_sources = ["src/{slug}_top.vhd"]
vhdl_testbenches = ["tb/{slug}_top_tb.vhd"]
targets = ["{slug}_top_tb"]
min_tests = 1
[[testing.gates]]
id = "performance_core"
category = "performance"
driver = "fpga_benchmark"
vhdl_sources = ["src/{slug}_top.vhd"]
top_entity = "{slug}_top"
part = "xc3s500e-fg320-4"
ucf = "constraints/{slug}.ucf"
bitstream_out = "build/fpga/{slug}_top.bit"
benchmark_out = "build/fpga/fpga_benchmark.json"
min_metrics = {{ fmax_mhz = 50.0, slack_ns = 0.0 }}
max_metrics = {{ period_ns = 20.0, luts = 1000 }}
[[testing.gates]]
id = "resilience_core"
category = "resilience"
driver = "vhdl_ghdl"
vhdl_sources = ["src/{slug}_top.vhd"]
vhdl_testbenches = ["tb/{slug}_top_tb.vhd"]
targets = ["{slug}_top_tb"]
min_tests = 1
[[testing.waivers]]
category = "coverage"
rationale = "GHDL statement coverage integration is deferred for the starter FPGA profile."
approved_by = "maintainer"
[[testing.waivers]]
category = "fuzz"
rationale = "Hardware register-transfer fuzzing requires a separate verification harness."
approved_by = "maintainer"
[[testing.waivers]]
category = "security"
rationale = "Pure FPGA starter logic exposes no host runtime or network surface."
approved_by = "maintainer"
[[testing.waivers]]
category = "usability"
rationale = "Starter FPGA design exposes hardware pins with no interactive CLI."
approved_by = "maintainer"
[[testing.waivers]]
category = "accessibility"
rationale = "Starter FPGA design exposes hardware pins with no visual interface."
approved_by = "maintainer"
[[testing.waivers]]
category = "system"
rationale = "End-to-end physical board verification is executed outside headless host runs."
approved_by = "maintainer"
"""

_VSG_YAML_TMPL = """# VSG configuration for {project_name} (VHDL-2008, IEEE 1076.6, RMM, Spartan-3E).
rule:
  global:
    indent_size: 4
  length_001:
    length: 120
  signal_007:
    # Spartan-3E FPGAs support deterministic power-on FF initialisation values.
    disable: true
  instantiation_034:
    # Prefer direct VHDL-2008 entity instantiation with explicit architecture (rtl).
    disable: true
"""

_VHDL_TOP_TMPL = """library ieee;
    use ieee.std_logic_1164.all;
    use ieee.numeric_std.all;

-- Top-level starter counter for {project_name}.
-- @satisfies {leaf_one}

entity {slug}_top is
    port (
        clk : in    std_logic;
        rst : in    std_logic;
        led : out   std_logic_vector(7 downto 0)
    );
end entity {slug}_top;

-- Synchronous counter architecture driving eight LEDs.
-- @satisfies {leaf_two}

architecture rtl of {slug}_top is

    signal count_reg : unsigned(7 downto 0) := (others => '0');

begin

    count_proc : process (clk) is
    begin

        if (rising_edge(clk)) then
            if (rst = '1') then
                count_reg <= (others => '0');
            else
                count_reg <= count_reg + 1;
            end if;
        end if;

    end process count_proc;

    led <= std_logic_vector(count_reg);

end architecture rtl;
"""

_VHDL_TB_TMPL = """library ieee;
    use ieee.std_logic_1164.all;
    use ieee.numeric_std.all;

entity {slug}_top_tb is
end entity {slug}_top_tb;

architecture sim of {slug}_top_tb is

    signal clk : std_logic := '0';
    signal rst : std_logic := '1';
    signal led : std_logic_vector(7 downto 0);

begin

    dut : entity work.{slug}_top(rtl)
        port map (
            clk => clk,
            rst => rst,
            led => led
        );

    stim_proc : process is
    begin

        clk <= '0';
        wait for 10 ns;
        clk <= '1';
        wait for 10 ns;
        assert led = x"00"
            report "Expected reset output 0x00"
            severity failure;
        rst <= '0';
        clk <= '0';
        wait for 10 ns;
        clk <= '1';
        wait for 10 ns;
        assert led = x"01"
            report "Expected incremented output 0x01"
            severity failure;
        report "VANGUARD_VHDL_TEST_PASS: 2"
            severity note;
        wait;

    end process stim_proc;

end architecture sim;
"""

_VHDL_UCF_TMPL = """NET "clk" LOC = "B8";
NET "clk" PERIOD = 20 ns;
NET "rst" LOC = "B18";
NET "led<0>" LOC = "J14";
NET "led<1>" LOC = "J15";
NET "led<2>" LOC = "K15";
NET "led<3>" LOC = "K14";
NET "led<4>" LOC = "E17";
NET "led<5>" LOC = "P15";
NET "led<6>" LOC = "F4";
NET "led<7>" LOC = "R4";
"""

_VHDL_SMT_TMPL = '''"""Z3 SMT proof for {project_name} starter counter wraparound."""

import sys
import z3


def main() -> int:
    """Verify 8-bit synchronous counter increments modulo 256."""
    count = z3.BitVec("count", 8)
    nxt = count + z3.BitVecVal(1, 8)
    sound = z3.Solver()
    sound.add(z3.ULT(count, z3.BitVecVal(255, 8)), nxt <= count)
    assert sound.check() == z3.unsat
    witness = z3.Solver()
    witness.add(count == z3.BitVecVal(255, 8), nxt == z3.BitVecVal(0, 8))
    assert witness.check() == z3.sat
    print("PASS: {slug}_soundness (unsat soundness, sat wraparound witness)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def render_vhdl_files(project_name: str, slug: str, vanguard_rel: str) -> dict[str, str]:
    """Generate starter `VHDL` `FPGA` manifest, `.vsg.yaml`, `RTL`, testbench, `UCF`, and `Z3` proof.

    @satisfies REQ-VG-040-08
    """
    _ = vanguard_rel
    req_prefix = slug.upper().replace("_", "")
    leaf_one = f"REQ-{req_prefix}-001-01"
    leaf_two = f"REQ-{req_prefix}-001-02"
    return {
        "vanguard.toml": _VHDL_MANIFEST_TMPL.format(slug=slug, project_name=project_name, req_prefix=req_prefix),
        ".vsg.yaml": _VSG_YAML_TMPL.format(project_name=project_name),
        f"src/{slug}_top.vhd": _VHDL_TOP_TMPL.format(project_name=project_name, slug=slug, leaf_one=leaf_one, leaf_two=leaf_two),
        f"tb/{slug}_top_tb.vhd": _VHDL_TB_TMPL.format(slug=slug),
        f"constraints/{slug}.ucf": _VHDL_UCF_TMPL,
        f"verification/smt/{slug}_soundness.py": _VHDL_SMT_TMPL.format(project_name=project_name, slug=slug),
    }
