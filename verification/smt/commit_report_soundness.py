"""Z3 SMT proof: fail-closed commit engineering report classification and validation."""

from __future__ import annotations

import sys
import z3


def main() -> int:
    # Classification inputs.
    report_only = z3.Bool("report_only")
    has_trailer = z3.Bool("has_trailer")
    trailer_rationale_ok = z3.Bool("trailer_rationale_ok")
    all_chore_paths = z3.Bool("all_chore_paths")
    has_chore_prefix = z3.Bool("has_chore_prefix")
    has_substantive_trigger = z3.Bool("has_substantive_trigger")
    changed_files = z3.Int("changed_files")
    changed_lines = z3.Int("changed_lines")

    max_trivial_files = z3.IntVal(2)
    max_trivial_lines = z3.IntVal(15)
    max_chore_lines = z3.IntVal(40)

    bounds = z3.And(changed_files >= 0, changed_lines >= 0)

    # Exemption specification matching classify_commit_changes().
    exempt_by_trailer = z3.And(has_trailer, trailer_rationale_ok)
    trailer_invalid = z3.And(has_trailer, z3.Not(trailer_rationale_ok))
    exempt_by_prefix = z3.And(
        has_chore_prefix,
        z3.Not(has_substantive_trigger),
        changed_lines <= max_chore_lines,
    )
    exempt_by_trivial = z3.And(
        z3.Not(has_substantive_trigger),
        changed_files <= max_trivial_files,
        changed_lines <= max_trivial_lines,
    )
    is_exempt = z3.And(
        z3.Not(trailer_invalid),
        z3.Or(report_only, exempt_by_trailer, all_chore_paths, exempt_by_prefix, exempt_by_trivial),
    )

    # Report validation inputs.
    report_present = z3.Bool("report_present")
    exec_summary_first = z3.Bool("exec_summary_first")
    exec_summary_words = z3.Int("exec_summary_words")
    required_sections_ok = z3.Bool("required_sections_ok")
    visual_count = z3.Int("visual_count")
    has_arch_or_seq = z3.Bool("has_arch_or_seq")
    has_chart = z3.Bool("has_chart")
    math_count = z3.Int("math_count")
    figures_valid = z3.Bool("figures_valid")
    no_placeholders = z3.Bool("no_placeholders")
    style_ok = z3.Bool("style_ok")
    iso_date_prefix_ok = z3.Bool("iso_date_prefix_ok")

    min_exec_words = z3.IntVal(25)
    min_visuals = z3.IntVal(2)

    report_valid = z3.And(
        report_present,
        exec_summary_first,
        exec_summary_words >= min_exec_words,
        required_sections_ok,
        visual_count >= min_visuals,
        has_arch_or_seq,
        has_chart,
        math_count >= 1,
        figures_valid,
        no_placeholders,
        style_ok,
        iso_date_prefix_ok,
    )

    gate_pass = z3.And(
        z3.Not(trailer_invalid),
        z3.Or(is_exempt, report_valid),
    )

    # 1. Soundness: substantive commit without valid report cannot pass.
    s1 = z3.Solver()
    s1.add(bounds, gate_pass, z3.Not(is_exempt), z3.Not(report_valid))
    assert s1.check() == z3.unsat, "Soundness failed: substantive commit passed without valid report"

    # 2. Soundness: substantive trigger cannot be exempted by chore prefix or trivial size.
    s2 = z3.Solver()
    s2.add(
        bounds,
        has_substantive_trigger,
        z3.Not(report_only),
        z3.Not(all_chore_paths),
        z3.Not(exempt_by_trailer),
        is_exempt,
    )
    assert s2.check() == z3.unsat, "Soundness failed: substantive trigger bypassed report via chore/trivial rule"

    # 3. Soundness: empty or under-justified Report-Exempt trailer cannot pass.
    s3 = z3.Solver()
    s3.add(bounds, trailer_invalid, gate_pass)
    assert s3.check() == z3.unsat, "Soundness failed: invalid Report-Exempt trailer passed"

    # 4. Soundness: incomplete report cannot satisfy a substantive commit.
    incomplete_report = z3.Or(
        z3.Not(exec_summary_first),
        exec_summary_words < min_exec_words,
        z3.Not(required_sections_ok),
        visual_count < min_visuals,
        z3.Not(has_arch_or_seq),
        z3.Not(has_chart),
        math_count < 1,
        z3.Not(figures_valid),
        z3.Not(no_placeholders),
        z3.Not(style_ok),
        z3.Not(iso_date_prefix_ok),
    )
    s4 = z3.Solver()
    s4.add(bounds, gate_pass, z3.Not(is_exempt), incomplete_report)
    assert s4.check() == z3.unsat, "Soundness failed: incomplete engineering report passed"

    # 5. Non-vacuity: substantive commit with valid scientific report passes.
    sat_sub = z3.Solver()
    sat_sub.add(
        bounds,
        has_substantive_trigger,
        z3.Not(report_only),
        z3.Not(has_trailer),
        z3.Not(all_chore_paths),
        report_valid,
        gate_pass,
    )
    assert sat_sub.check() == z3.sat, "Vacuity check failed: valid substantive commit unsatisfiable"

    # 6. Non-vacuity: trivial fix passes without report.
    sat_triv = z3.Solver()
    sat_triv.add(
        bounds,
        z3.Not(has_substantive_trigger),
        z3.Not(has_trailer),
        z3.Not(report_present),
        changed_files == 1,
        changed_lines == 4,
        gate_pass,
    )
    assert sat_triv.check() == z3.sat, "Vacuity check failed: valid trivial fix unsatisfiable"

    # 7. Mutant check: relaxing exec_summary_first and visual_count admits a non-compliant report.
    relaxed_report = z3.And(
        report_present,
        exec_summary_words >= min_exec_words,
        required_sections_ok,
        has_arch_or_seq,
        has_chart,
        math_count >= 1,
        figures_valid,
        no_placeholders,
        style_ok,
        iso_date_prefix_ok,
    )
    mut = z3.Solver()
    mut.add(
        bounds,
        z3.Not(is_exempt),
        relaxed_report,
        z3.Not(exec_summary_first),
        visual_count == 1,
    )
    assert mut.check() == z3.sat, "Mutation check failed: relaxed report guards admitted no defect"

    print("PASS: commit_report_soundness (unsat soundness, sat models, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
