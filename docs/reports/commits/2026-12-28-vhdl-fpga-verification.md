# First-Class `VHDL` and `FPGA` Verification Support

## Executive Summary

This change adds opt-in, fail-closed `VHDL` and `FPGA` verification across Vanguard (`REQ-VG-040` and `REQ-VG-040-01` through `REQ-VG-040-08`). It updates `REQ-VG-013-03` and `REQ-VG-014` with authoritative `IEEE`, `DO-254`, `RMM`, Xilinx, `GHDL`, and `VSG` citations. It repairs the upstream `ModuleDagSpec` omission for `workbench_evidence` and `workbench_export`. Six cohesive modules implement schema keys, symbol traceability, `23` `VHDL-*` rules, isolated `GHDL` simulation, `silinx-fpga` timing closure, and `--profile vhdl` scaffolding. All `20` `Z3` `SMT` proofs, `45` rule-registry entries, `DAG` checks, `ASD-STE100` checks, and `VSG` scaffold checks pass.

## Architecture and Verification Flow

```mermaid
flowchart LR
    Schema["config_schema_tables.py (REQ-VG-040-01)"] --> Parser["vhdl_parser.py (REQ-VG-040-02)"]
    Parser --> Std["vhdl_standards.py (REQ-VG-040-03)"]
    Std --> Extra["vhdl_standards_extra.py (REQ-VG-040-04)"]
    Std --> Ext["vhdl_external.py (REQ-VG-040-05)"]
    Schema --> Drv["vhdl_drivers.py (REQ-VG-040-06, 07)"]
    Drv --> Init["project_init_vhdl.py (REQ-VG-040-08)"]
```

Each leaf requirement owns one module and at most ten symbols. `traceability_audit.py` shares one loop across `python_symbol_roots` and `vhdl_symbol_roots`. `code_standards.py` delegates all `VHDL` checks to `analyse_vhdl_inventory`. `test_matrix.py` registers the `fpga` profile with `vhdl_ghdl` and `fpga_benchmark`. `vhdl_drivers.py` runs `ghdl -e` and `ghdl -r` inside an isolated `work_dir` to keep `source_root` clean. `parse_silinx_metrics` rejects every unmet setup or hold constraint even without explicit budget tables.

## Formal Fail-Closed Model

The `Z3` proof in `verification/smt/vhdl_verification_soundness.py` checks twelve guards across schema validity, symbol coverage, standards, simulation, and timing closure:

$$
P_{\text{pass}} = G_{\text{schema}} \land (N_{\text{orphan}} = 0) \land (N_{\text{mismatch}} = 0) \land (N_{\text{rtl}} = 0) \land (N_{\text{ext}} = 0) \land (T_{\text{run}} \ge \max(1, T_{\text{min}})) \land (B > 0) \land S_{\text{setup}} \land S_{\text{hold}} \land (L \le L_{\text{max}}) \land (F \ge F_{\text{min}})
$$

Here $B$ is the bitstream size in `B`, $L$ counts `LUT` cells, and $F$ is clock frequency in `MHz`. Solver queries prove soundness (`unsat`), reachable valid execution (`sat`), and twelve relaxed-guard counterexamples (`sat`).

## Quantitative Rule and Verification Coverage

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 200" width="640" height="200" role="img" aria-label="VHDL rule distribution chart">
  <rect x="0" y="0" width="640" height="200" fill="#f8fafc"/>
  <text x="20" y="28" font-family="sans-serif" font-size="14" font-weight="bold" fill="#0f172a">Enforced VHDL Verification Controls by Category</text>
  <text x="20" y="64" font-family="sans-serif" font-size="12" fill="#1e293b">Core RTL (VHDL-001..010)</text>
  <rect x="230" y="50" width="200" height="20" fill="#2563eb"/>
  <text x="440" y="64" font-family="sans-serif" font-size="12" fill="#0f172a">10 rules</text>
  <text x="20" y="98" font-family="sans-serif" font-size="12" fill="#1e293b">Safety/Target/VSG (011..020)</text>
  <rect x="230" y="84" width="200" height="20" fill="#0284c7"/>
  <text x="440" y="98" font-family="sans-serif" font-size="12" fill="#0f172a">10 rules</text>
  <text x="20" y="132" font-family="sans-serif" font-size="12" fill="#1e293b">External Linters and Tooling</text>
  <rect x="230" y="118" width="60" height="20" fill="#0d9488"/>
  <text x="300" y="132" font-family="sans-serif" font-size="12" fill="#0f172a">3 rules</text>
  <text x="20" y="166" font-family="sans-serif" font-size="12" fill="#1e293b">Z3 Guards (vhdl_soundness)</text>
  <rect x="230" y="152" width="240" height="20" fill="#4f46e5"/>
  <text x="480" y="166" font-family="sans-serif" font-size="12" fill="#0f172a">12 guards</text>
</svg>

## Verification Results

- `python3 vanguard.py dag .` passed with `workbench_evidence`, `workbench_export`, and all six `VHDL` modules declared.
- `python3 vanguard.py ste100 .` passed across `271` files and `2185` sentences.
- `python3 vanguard.py code-standards .` passed with zero findings across `179` Python files.
- `python3 vanguard.py rule-audit .` verified `45` rules including `23` `VHDL-*` rules and updated `CC-009`.
- `vhdl_verification_soundness.py` passed (`unsat` soundness, `sat` witness, `12` `sat` mutants).
- `project_init_soundness.py` passed (`unsat` soundness, `3` `sat` models, `11` `sat` mutants).
- `VSG` `3.36.0` passed on freshly generated `init-project --profile vhdl` starter `RTL` and testbench files.
- Unrelated baseline items (`tests/test_cpp_performance.py` and `verification/escapes/ESC-2026-003.json`) remain untouched.
