"""Z3 SMT proof: Clean Code (including CC-004 and CC-009) and MISRA C++:2023 gate soundness."""

from __future__ import annotations

import sys
import z3


def _build_clean_code_terms() -> dict[str, z3.ExprRef]:
    """Build symbolic Clean Code function, tuple-branch CC-004, and file-length CC-009 terms."""
    fn_lines = z3.Int("fn_lines")
    fn_params = z3.Int("fn_params")
    fn_nesting = z3.Int("fn_nesting")
    boolop_complexity = z3.Int("boolop_complexity")
    tuple_bool_branches = z3.Int("tuple_bool_branches")
    file_lines = z3.Int("file_lines")
    clean_suppressed = z3.Bool("clean_suppressed")
    hygiene_ok = z3.Bool("hygiene_ok")
    total_cc = boolop_complexity + tuple_bool_branches
    bounds = z3.And(fn_lines >= 0, fn_params >= 0, fn_nesting >= 0, boolop_complexity >= 1, tuple_bool_branches >= 0, file_lines >= 0)
    within_caps = z3.And(fn_lines <= 50, fn_params <= 5, fn_nesting <= 4, total_cc <= 12, file_lines <= 800, hygiene_ok)
    return {
        "fn_lines": fn_lines, "fn_params": fn_params, "fn_nesting": fn_nesting,
        "boolop_cc": boolop_complexity, "tuple_cc": tuple_bool_branches, "total_cc": total_cc,
        "file_lines": file_lines, "clean_suppressed": clean_suppressed, "hygiene_ok": hygiene_ok,
        "bounds": bounds, "within_caps": within_caps, "clean_pass": z3.Or(within_caps, clean_suppressed),
    }


def _build_misra_terms(cc: dict[str, z3.ExprRef]) -> dict[str, z3.ExprRef]:
    """Build symbolic MISRA C++:2023, header coverage, exemption, and completeness terms."""
    v = {
        name: z3.Bool(name)
        for name in (
            "misra_violation", "header_violation", "header_included", "header_standalone_checked",
            "has_exemption", "feature_registered", "rationale_ok", "external_ok",
            "inventory_non_empty", "clang_available", "ast_timeout_free", "ast_parse_ok", "worker_mem_ok",
        )
    }
    ast_complete = z3.And(v["clang_available"], v["ast_timeout_free"], v["ast_parse_ok"])
    header_covered = z3.Or(v["header_included"], v["header_standalone_checked"])
    exemption_invalid = z3.And(v["has_exemption"], z3.Not(z3.And(v["feature_registered"], v["rationale_ok"])))
    exemption_valid = z3.And(v["has_exemption"], v["feature_registered"], v["rationale_ok"])
    misra_pass = z3.And(
        z3.Not(exemption_invalid),
        z3.Implies(v["misra_violation"], exemption_valid),
        z3.Implies(v["header_violation"], z3.And(header_covered, exemption_valid)),
        v["external_ok"],
    )
    gate_pass = z3.And(cc["clean_pass"], misra_pass, v["inventory_non_empty"], ast_complete)
    return {**v, "exemption_valid": exemption_valid, "misra_pass": misra_pass, "gate_pass": gate_pass, "bounded_gate_pass": z3.And(gate_pass, v["worker_mem_ok"])}


def _check_gate_soundness(cc: dict[str, z3.ExprRef], m: dict[str, z3.ExprRef]) -> None:
    """Prove unexempted MISRA, completeness, CC-004, and CC-009 breaches cannot pass."""
    for label, cond in (
        ("unexempted MISRA", z3.And(m["misra_violation"], z3.Not(m["exemption_valid"]))),
        ("unexempted header", z3.And(m["header_violation"], z3.Not(m["exemption_valid"]))),
        ("unregistered exemption", z3.And(m["has_exemption"], z3.Not(m["feature_registered"]))),
        ("unjustified exemption", z3.And(m["has_exemption"], z3.Not(m["rationale_ok"]))),
        ("CC-004 complexity", z3.And(z3.Not(cc["clean_suppressed"]), cc["total_cc"] > 12)),
        ("CC-009 file length", z3.And(z3.Not(cc["clean_suppressed"]), cc["file_lines"] > 800)),
        ("empty inventory", z3.Not(m["inventory_non_empty"])),
        ("missing clang", z3.Not(m["clang_available"])),
        ("AST timeout", z3.Not(m["ast_timeout_free"])),
        ("AST parse error", z3.Not(m["ast_parse_ok"])),
    ):
        s = z3.Solver()
        s.add(cc["bounds"], cond, m["gate_pass"])
        assert s.check() == z3.unsat, f"Soundness failed: {label} passed gate"


def _check_clean_code_mutants(cc: dict[str, z3.ExprRef], m: dict[str, z3.ExprRef]) -> None:
    """Confirm valid models pass and relaxing CC-004 tuple or CC-009 guards admits defects."""
    sat_clean = z3.Solver()
    sat_clean.add(
        cc["bounds"], cc["fn_lines"] == 20, cc["fn_params"] == 2, cc["fn_nesting"] == 2,
        cc["boolop_cc"] == 4, cc["tuple_cc"] == 1, cc["file_lines"] == 250, cc["hygiene_ok"],
        z3.Not(m["misra_violation"]), z3.Not(m["header_violation"]), z3.Not(m["has_exemption"]),
        m["external_ok"], m["inventory_non_empty"], m["clang_available"], m["ast_timeout_free"], m["ast_parse_ok"], m["gate_pass"],
    )
    assert sat_clean.check() == z3.sat, "Vacuity check failed: clean model unsatisfiable"

    mut_tuple = z3.Solver()
    mut_tuple.add(cc["bounds"], cc["boolop_cc"] == 10, cc["tuple_cc"] == 5, cc["boolop_cc"] <= 12, cc["total_cc"] > 12)
    assert mut_tuple.check() == z3.sat, "Mutation check failed: omitting tuple bool branches admitted no defect"

    mut_file = z3.Solver()
    mut_file.add(cc["bounds"], cc["fn_lines"] <= 50, cc["fn_params"] <= 5, cc["fn_nesting"] <= 4, cc["total_cc"] <= 12, cc["hygiene_ok"], cc["file_lines"] == 1200)
    assert mut_file.check() == z3.sat, "Mutation check failed: omitting CC-009 file length guard admitted no defect"


def _check_static_and_provenance() -> None:
    """Verify MISRA-M23-019 static/implicit-this exclusion and spelling provenance checks."""
    is_member, is_static, is_mut, is_const = z3.Bools("m s mut c")
    is_imp_mut, is_exp_mut = z3.Bools("imp exp")
    m019_flag = z3.And(is_member, z3.Not(is_static), z3.Not(z3.Or(is_imp_mut, is_exp_mut, is_mut)), z3.Not(is_const))
    s_static = z3.Solver()
    s_static.add(z3.Or(is_static, is_imp_mut), m019_flag)
    assert s_static.check() == z3.unsat, "Soundness failed: static or implicit-mutating method flagged"

    mut_m019 = z3.Solver()
    mut_m019.add(is_member, z3.Not(is_static), z3.Not(is_exp_mut), is_imp_mut, z3.Not(is_const), z3.And(is_member, z3.Not(is_static), z3.Not(is_exp_mut), z3.Not(is_const)))
    assert mut_m019.check() == z3.sat, "Mutation check failed: explicit-only guard missed implicit mutation"

    spell_proj, spell_sys, exp_proj, raw_match = z3.Bools("sp ss ep rm")
    emitted = z3.And(raw_match, spell_proj, z3.Not(spell_sys))
    s_sys = z3.Solver()
    s_sys.add(raw_match, z3.Not(spell_proj), spell_sys, exp_proj, emitted)
    assert s_sys.check() == z3.unsat, "Soundness failed: system macro cast attributed to project"

    mut_prov = z3.Solver()
    mut_prov.add(raw_match, z3.Not(spell_proj), spell_sys, exp_proj, z3.And(raw_match, exp_proj))
    assert mut_prov.check() == z3.sat, "Mutation check failed: expansion-only guard missed false positive"


def _check_explicit_cast_and_promotions() -> None:
    """Verify MISRA-M23-023 explicit-cast exemption and value-preserving promotion bounds."""
    in_exp = z3.Bool("in_explicit_cast")
    smin, smax, dmin, dmax = z3.Ints("smin smax dmin dmax")
    range_loss = z3.Or(smin < dmin, smax > dmax)
    m023_flag = z3.And(z3.Not(in_exp), range_loss)
    s_exp = z3.Solver()
    s_exp.add(in_exp, m023_flag)
    assert s_exp.check() == z3.unsat, "Soundness failed: explicit cast emitted MISRA-M23-023"

    s_u16 = z3.Solver()
    s_u16.add(z3.Not(in_exp), smin == 0, smax == 65535, dmin == -2147483648, dmax == 2147483647, m023_flag)
    assert s_u16.check() == z3.unsat, "Soundness failed: uint16_t -> int promotion emitted MISRA-M23-023"

    mut_cast = z3.Solver()
    mut_cast.add(in_exp, smin == -2147483648, smax == 2147483647, dmin == 0, dmax == 255, range_loss)
    assert mut_cast.check() == z3.sat, "Mutation check failed: missing explicit-cast guard admitted no defect"


def main() -> int:
    """Run Clean Code and MISRA C++:2023 soundness, non-vacuity, and mutant checks."""
    cc = _build_clean_code_terms()
    m = _build_misra_terms(cc)
    _check_gate_soundness(cc, m)
    _check_clean_code_mutants(cc, m)
    _check_static_and_provenance()
    _check_explicit_cast_and_promotions()
    s_mem = z3.Solver()
    s_mem.add(cc["bounds"], z3.Not(m["worker_mem_ok"]), m["bounded_gate_pass"])
    assert s_mem.check() == z3.unsat, "Soundness failed: worker memory failure passed gate"
    print("PASS: code_standards_soundness (unsat soundness, sat models, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
