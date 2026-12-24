"""Z3 SMT proof: Clean Code and MISRA C++:2023 gate soundness with C++23 exemptions."""

from __future__ import annotations

import sys
import z3


def main() -> int:
    # Clean Code metric inputs.
    fn_lines = z3.Int("fn_lines")
    fn_params = z3.Int("fn_params")
    fn_nesting = z3.Int("fn_nesting")
    fn_complexity = z3.Int("fn_complexity")
    clean_suppressed = z3.Bool("clean_suppressed")
    hygiene_ok = z3.Bool("hygiene_ok")

    bounds = z3.And(fn_lines >= 0, fn_params >= 0, fn_nesting >= 0, fn_complexity >= 1)
    within_clean_caps = z3.And(
        fn_lines <= 50,
        fn_params <= 5,
        fn_nesting <= 4,
        fn_complexity <= 12,
        hygiene_ok,
    )
    clean_pass = z3.Or(within_clean_caps, clean_suppressed)

    # MISRA C++:2023, header coverage, inventory completeness, and C++23 exemption inputs.
    misra_violation = z3.Bool("misra_violation")
    header_violation = z3.Bool("header_violation")
    header_included = z3.Bool("header_included")
    header_standalone_checked = z3.Bool("header_standalone_checked")
    has_exemption = z3.Bool("has_exemption")
    feature_registered = z3.Bool("feature_registered")
    rationale_ok = z3.Bool("rationale_ok")
    external_ok = z3.Bool("external_ok")
    inventory_non_empty = z3.Bool("inventory_non_empty")
    clang_available = z3.Bool("clang_available")
    ast_timeout_free = z3.Bool("ast_timeout_free")
    ast_parse_ok = z3.Bool("ast_parse_ok")

    ast_complete = z3.And(clang_available, ast_timeout_free, ast_parse_ok)
    header_covered = z3.Or(header_included, header_standalone_checked)
    exemption_invalid = z3.And(has_exemption, z3.Not(z3.And(feature_registered, rationale_ok)))
    exemption_valid = z3.And(has_exemption, feature_registered, rationale_ok)
    misra_pass = z3.And(
        z3.Not(exemption_invalid),
        z3.Implies(misra_violation, exemption_valid),
        z3.Implies(header_violation, z3.And(header_covered, exemption_valid)),
        external_ok,
    )

    gate_pass = z3.And(clean_pass, misra_pass, inventory_non_empty, ast_complete)

    # 1. Soundness: unexempted MISRA violation cannot pass.
    s1 = z3.Solver()
    s1.add(bounds, misra_violation, z3.Not(exemption_valid), gate_pass)
    assert s1.check() == z3.unsat, "Soundness failed: unexempted MISRA violation passed"

    # 1b. Soundness: unexempted header AST violation cannot pass (included or standalone).
    s1b = z3.Solver()
    s1b.add(bounds, header_violation, z3.Not(exemption_valid), gate_pass)
    assert s1b.check() == z3.unsat, "Soundness failed: unexempted header violation passed"

    # 2. Soundness: unregistered C++23 feature key cannot exempt a rule.
    s2 = z3.Solver()
    s2.add(bounds, has_exemption, z3.Not(feature_registered), gate_pass)
    assert s2.check() == z3.unsat, "Soundness failed: unregistered C++23 feature exempted MISRA rule"

    # 3. Soundness: under-justified exemption rationale cannot pass.
    s3 = z3.Solver()
    s3.add(bounds, has_exemption, z3.Not(rationale_ok), gate_pass)
    assert s3.check() == z3.unsat, "Soundness failed: unjustified exemption passed"

    # 4. Soundness: Clean Code limit breach without suppression cannot pass.
    s4 = z3.Solver()
    s4.add(bounds, z3.Not(clean_suppressed), fn_complexity > 12, gate_pass)
    assert s4.check() == z3.unsat, "Soundness failed: excessive complexity passed without suppression"

    # 4b. Soundness: empty configured inventory cannot pass.
    s4b = z3.Solver()
    s4b.add(bounds, z3.Not(inventory_non_empty), gate_pass)
    assert s4b.check() == z3.unsat, "Soundness failed: empty configured inventory passed"

    # 4c. Soundness: missing Clang, AST timeout, or AST parse error cannot pass.
    s4c = z3.Solver()
    s4c.add(bounds, z3.Not(clang_available), gate_pass)
    assert s4c.check() == z3.unsat, "Soundness failed: missing Clang binary passed"

    s4d = z3.Solver()
    s4d.add(bounds, z3.Not(ast_timeout_free), gate_pass)
    assert s4d.check() == z3.unsat, "Soundness failed: AST timeout passed"

    s4e = z3.Solver()
    s4e.add(bounds, z3.Not(ast_parse_ok), gate_pass)
    assert s4e.check() == z3.unsat, "Soundness failed: AST parse failure passed"

    # 5. Non-vacuity: clean compliant C++23 function passes.
    sat_clean = z3.Solver()
    sat_clean.add(
        bounds,
        fn_lines == 20,
        fn_params == 2,
        fn_nesting == 2,
        fn_complexity == 4,
        hygiene_ok,
        z3.Not(misra_violation),
        z3.Not(header_violation),
        z3.Not(has_exemption),
        external_ok,
        inventory_non_empty,
        clang_available,
        ast_timeout_free,
        ast_parse_ok,
        gate_pass,
    )
    assert sat_clean.check() == z3.sat, "Vacuity check failed: clean C++23 model unsatisfiable"

    # 6. Non-vacuity: valid registered C++23 feature exemption passes.
    sat_exempt = z3.Solver()
    sat_exempt.add(
        bounds,
        within_clean_caps,
        misra_violation,
        header_violation,
        header_standalone_checked,
        has_exemption,
        feature_registered,
        rationale_ok,
        external_ok,
        inventory_non_empty,
        clang_available,
        ast_timeout_free,
        ast_parse_ok,
        gate_pass,
    )
    assert sat_exempt.check() == z3.sat, "Vacuity check failed: valid C++23 exemption unsatisfiable"

    # 7. Mutant check: dropping feature_registered check admits an unregistered exemption.
    relaxed_misra = z3.And(
        z3.Implies(misra_violation, z3.And(has_exemption, rationale_ok)),
        external_ok,
    )
    mut = z3.Solver()
    mut.add(
        bounds,
        within_clean_caps,
        misra_violation,
        has_exemption,
        rationale_ok,
        z3.Not(feature_registered),
        relaxed_misra,
    )
    assert mut.check() == z3.sat, "Mutation check failed: relaxed exemption guard admitted no defect"

    # 8. Mutant check: omitting standalone headers admits an unexempted header violation.
    relaxed_headers = z3.And(
        z3.Not(exemption_invalid),
        z3.Implies(misra_violation, exemption_valid),
        z3.Implies(z3.And(header_violation, header_included), exemption_valid),
        external_ok,
    )
    mut_hdr = z3.Solver()
    mut_hdr.add(
        bounds,
        within_clean_caps,
        z3.Not(misra_violation),
        header_violation,
        z3.Not(header_included),
        z3.Not(has_exemption),
        external_ok,
        relaxed_headers,
    )
    assert mut_hdr.check() == z3.sat, "Mutation check failed: omitted standalone header admitted no defect"

    # 9. Mutant check: dropping ast_complete and inventory_non_empty admits incomplete/empty runs.
    relaxed_completeness = z3.And(clean_pass, misra_pass)
    mut_comp = z3.Solver()
    mut_comp.add(
        bounds,
        within_clean_caps,
        z3.Not(misra_violation),
        z3.Not(header_violation),
        z3.Not(has_exemption),
        external_ok,
        z3.Not(inventory_non_empty),
        z3.Not(ast_timeout_free),
        relaxed_completeness,
    )
    assert mut_comp.check() == z3.sat, "Mutation check failed: relaxed completeness guard admitted no defect"

    # 10. MISRA-M23-019 static-method exclusion soundness, non-vacuity, and mutant check.
    method_is_member = z3.Bool("method_is_member")
    method_is_static_inline = z3.Bool("method_is_static_inline")
    method_inherits_static_decl = z3.Bool("method_inherits_static_decl")
    method_is_implicit_static_op = z3.Bool("method_is_implicit_static_op")
    method_is_mutating = z3.Bool("method_is_mutating")
    method_is_const = z3.Bool("method_is_const")

    method_is_static = z3.Or(
        method_is_static_inline,
        method_inherits_static_decl,
        method_is_implicit_static_op,
    )
    const_method_violation = z3.And(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(method_is_mutating),
        z3.Not(method_is_const),
    )

    s_static = z3.Solver()
    s_static.add(method_is_static, const_method_violation)
    assert s_static.check() == z3.unsat, "Soundness failed: static method triggered MISRA-M23-019"

    s_non_static = z3.Solver()
    s_non_static.add(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(method_is_mutating),
        z3.Not(method_is_const),
        z3.Not(const_method_violation),
    )
    assert s_non_static.check() == z3.unsat, "Soundness failed: non-static non-mutating method bypassed MISRA-M23-019"

    sat_out_of_line_static = z3.Solver()
    sat_out_of_line_static.add(
        bounds,
        within_clean_caps,
        method_is_member,
        z3.Not(method_is_static_inline),
        method_inherits_static_decl,
        z3.Not(method_is_implicit_static_op),
        z3.Not(method_is_mutating),
        z3.Not(method_is_const),
        z3.Not(const_method_violation),
        z3.Not(misra_violation),
        z3.Not(header_violation),
        z3.Not(has_exemption),
        external_ok,
        inventory_non_empty,
        clang_available,
        ast_timeout_free,
        ast_parse_ok,
        gate_pass,
    )
    assert sat_out_of_line_static.check() == z3.sat, "Vacuity check failed: out-of-line static method unsatisfiable"

    relaxed_const_violation = z3.And(
        method_is_member,
        z3.Not(method_is_static_inline),
        z3.Not(method_is_mutating),
        z3.Not(method_is_const),
    )
    mut_static = z3.Solver()
    mut_static.add(
        method_is_member,
        z3.Not(method_is_static_inline),
        method_inherits_static_decl,
        z3.Not(method_is_implicit_static_op),
        z3.Not(method_is_mutating),
        z3.Not(method_is_const),
        relaxed_const_violation,
    )
    assert mut_static.check() == z3.sat, "Mutation check failed: relaxed static guard did not flag out-of-line static"

    # 11. Source provenance soundness, non-vacuity, and relaxed-mutant checks.
    spell_in_project = z3.Bool("spell_in_project")
    spell_in_system_hdr = z3.Bool("spell_in_system_hdr")
    exp_in_project = z3.Bool("exp_in_project")
    raw_rule_match = z3.Bool("raw_rule_match")
    worker_mem_ok = z3.Bool("worker_mem_ok")

    attributed_to_project = z3.And(spell_in_project, z3.Not(spell_in_system_hdr))
    emitted_finding = z3.And(raw_rule_match, attributed_to_project)
    bounded_gate_pass = z3.And(gate_pass, worker_mem_ok)

    # Soundness: system-header macro cast expanded in project code must not emit finding.
    s_sys_macro = z3.Solver()
    s_sys_macro.add(
        raw_rule_match,
        z3.Not(spell_in_project),
        spell_in_system_hdr,
        exp_in_project,
        emitted_finding,
    )
    assert s_sys_macro.check() == z3.unsat, "Soundness failed: system macro cast attributed to project"

    # Soundness: project-authored cast or project macro argument must emit finding.
    s_proj_cast = z3.Solver()
    s_proj_cast.add(
        raw_rule_match,
        spell_in_project,
        z3.Not(spell_in_system_hdr),
        exp_in_project,
        z3.Not(emitted_finding),
    )
    assert s_proj_cast.check() == z3.unsat, "Soundness failed: project-authored cast suppressed"

    # Soundness: worker memory limit failure must block gate pass.
    s_mem_fail = z3.Solver()
    s_mem_fail.add(bounds, z3.Not(worker_mem_ok), bounded_gate_pass)
    assert s_mem_fail.check() == z3.unsat, "Soundness failed: worker memory failure passed gate"

    # Valid model: system macro expanded in project code passes without false positive.
    sat_sys_macro = z3.Solver()
    sat_sys_macro.add(
        bounds,
        within_clean_caps,
        raw_rule_match,
        z3.Not(spell_in_project),
        spell_in_system_hdr,
        exp_in_project,
        z3.Not(emitted_finding),
        z3.Not(misra_violation),
        z3.Not(header_violation),
        z3.Not(has_exemption),
        external_ok,
        inventory_non_empty,
        clang_available,
        ast_timeout_free,
        ast_parse_ok,
        worker_mem_ok,
        bounded_gate_pass,
    )
    assert sat_sys_macro.check() == z3.sat, "Vacuity check failed: system macro valid model unsatisfiable"

    # Mutant check: attributing solely by expansion location falsely flags system macro cast.
    mut_exp_only = z3.And(raw_rule_match, exp_in_project)
    s_mut_prov = z3.Solver()
    s_mut_prov.add(
        raw_rule_match,
        z3.Not(spell_in_project),
        spell_in_system_hdr,
        exp_in_project,
        mut_exp_only,
    )
    assert s_mut_prov.check() == z3.sat, "Mutation check failed: expansion-only guard did not trigger false positive"

    # 12. MISRA-M23-023 explicit-cast and value-preserving promotion checks, plus M23-019 implicit-this checks.
    in_explicit_cast = z3.Bool("in_explicit_cast")
    src_min = z3.Int("src_min")
    src_max = z3.Int("src_max")
    dst_min = z3.Int("dst_min")
    dst_max = z3.Int("dst_max")
    src_signed = z3.Bool("src_signed")
    dst_signed = z3.Bool("dst_signed")

    range_loss = z3.Or(src_min < dst_min, src_max > dst_max)
    m023_flag = z3.And(z3.Not(in_explicit_cast), range_loss)

    # Soundness: explicit static_cast wrapper must never emit MISRA-M23-023.
    s_exp_cast = z3.Solver()
    s_exp_cast.add(in_explicit_cast, m023_flag)
    assert s_exp_cast.check() == z3.unsat, "Soundness failed: explicit cast emitted MISRA-M23-023"

    # Soundness: value-preserving uint16_t -> int promotion must not emit MISRA-M23-023.
    s_u16_prom = z3.Solver()
    s_u16_prom.add(
        z3.Not(in_explicit_cast),
        src_min == 0,
        src_max == 65535,
        dst_min == -2147483648,
        dst_max == 2147483647,
        m023_flag,
    )
    assert s_u16_prom.check() == z3.unsat, "Soundness failed: uint16_t -> int promotion emitted MISRA-M23-023"

    # Soundness: unsafe uint32_t -> int32_t, int16_t -> uint32_t, and int64_t -> int32_t must emit MISRA-M23-023.
    for label, smin, smax, dmin, dmax in (
        ("uint32_to_int32", 0, 4294967295, -2147483648, 2147483647),
        ("int16_to_uint32", -32768, 32767, 0, 4294967295),
        ("int64_to_int32", -(1 << 63), (1 << 63) - 1, -2147483648, 2147483647),
    ):
        s_bad = z3.Solver()
        s_bad.add(
            z3.Not(in_explicit_cast),
            src_min == smin,
            src_max == smax,
            dst_min == dmin,
            dst_max == dmax,
            z3.Not(m023_flag),
        )
        assert s_bad.check() == z3.unsat, f"Soundness failed: {label} bypassed MISRA-M23-023"

    # Valid model: explicit static_cast<uint8_t>(int) passes without MISRA-M23-023.
    sat_exp = z3.Solver()
    sat_exp.add(in_explicit_cast, src_min == -2147483648, src_max == 2147483647, dst_min == 0, dst_max == 255, z3.Not(m023_flag))
    assert sat_exp.check() == z3.sat, "Vacuity check failed: explicit cast model unsatisfiable"

    # Mutant checks: dropping in_explicit_cast or rejecting sign change falsely flags valid code.
    mut_no_exp = z3.Solver()
    mut_no_exp.add(in_explicit_cast, src_min == -2147483648, src_max == 2147483647, dst_min == 0, dst_max == 255, range_loss)
    assert mut_no_exp.check() == z3.sat, "Mutation check failed: missing explicit-cast guard admitted no defect"

    mut_sign_only = z3.Solver()
    mut_sign_only.add(
        z3.Not(in_explicit_cast),
        z3.Not(src_signed),
        dst_signed,
        src_min == 0,
        src_max == 65535,
        dst_min == -2147483648,
        dst_max == 2147483647,
        z3.And(z3.Not(in_explicit_cast), src_signed != dst_signed),
    )
    assert mut_sign_only.check() == z3.sat, "Mutation check failed: sign-only guard did not flag uint16_t -> int"

    # MISRA-M23-019 implicit member mutation soundness, valid-model, and relaxed-mutant checks.
    has_explicit_this_mut = z3.Bool("has_explicit_this_mut")
    has_implicit_member_mut = z3.Bool("has_implicit_member_mut")
    has_alias_or_arg_mut = z3.Bool("has_alias_or_arg_mut")
    is_method_mutating = z3.Or(has_explicit_this_mut, has_implicit_member_mut, has_alias_or_arg_mut)
    m019_flag = z3.And(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(is_method_mutating),
        z3.Not(method_is_const),
    )

    s_imp_mut = z3.Solver()
    s_imp_mut.add(has_implicit_member_mut, m019_flag)
    assert s_imp_mut.check() == z3.unsat, "Soundness failed: implicit member mutation triggered MISRA-M23-019"

    sat_imp_mut = z3.Solver()
    sat_imp_mut.add(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(has_explicit_this_mut),
        has_implicit_member_mut,
        z3.Not(has_alias_or_arg_mut),
        z3.Not(method_is_const),
        z3.Not(m019_flag),
    )
    assert sat_imp_mut.check() == z3.sat, "Vacuity check failed: implicit member mutation model unsatisfiable"

    mut_explicit_only = z3.And(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(has_explicit_this_mut),
        z3.Not(method_is_const),
    )
    s_mut_m019 = z3.Solver()
    s_mut_m019.add(
        method_is_member,
        z3.Not(method_is_static),
        z3.Not(has_explicit_this_mut),
        has_implicit_member_mut,
        z3.Not(method_is_const),
        mut_explicit_only,
    )
    assert s_mut_m019.check() == z3.sat, "Mutation check failed: explicit-only guard did not flag implicit member mutation"

    print("PASS: code_standards_soundness (unsat soundness, sat models, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
