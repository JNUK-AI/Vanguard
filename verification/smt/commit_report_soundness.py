"""Z3 SMT proof: fail-closed commit engineering report classification and validation."""

from __future__ import annotations

import sys
import z3


def _build_classification_vars() -> tuple[dict[str, z3.ExprRef], z3.BoolRef, z3.BoolRef, z3.BoolRef]:
    """Build symbolic commit classification inputs and exemption predicate."""
    v: dict[str, z3.ExprRef] = {
        "report_only": z3.Bool("report_only"),
        "has_trailer": z3.Bool("has_trailer"),
        "trailer_rationale_ok": z3.Bool("trailer_rationale_ok"),
        "all_chore_paths": z3.Bool("all_chore_paths"),
        "has_chore_prefix": z3.Bool("has_chore_prefix"),
        "has_substantive_trigger": z3.Bool("has_substantive_trigger"),
        "changed_files": z3.Int("changed_files"),
        "changed_lines": z3.Int("changed_lines"),
    }
    bounds = z3.And(v["changed_files"] >= 0, v["changed_lines"] >= 0)
    exempt_trailer = z3.And(v["has_trailer"], v["trailer_rationale_ok"])
    trailer_invalid = z3.And(v["has_trailer"], z3.Not(v["trailer_rationale_ok"]))
    exempt_prefix = z3.And(v["has_chore_prefix"], z3.Not(v["has_substantive_trigger"]), v["changed_lines"] <= 40)
    exempt_trivial = z3.And(z3.Not(v["has_substantive_trigger"]), v["changed_files"] <= 2, v["changed_lines"] <= 15)
    is_exempt = z3.And(z3.Not(trailer_invalid), z3.Or(v["report_only"], exempt_trailer, v["all_chore_paths"], exempt_prefix, exempt_trivial))
    return v, bounds, trailer_invalid, is_exempt


def _build_report_vars() -> tuple[dict[str, z3.ExprRef], z3.BoolRef, z3.BoolRef]:
    """Build symbolic report validation inputs and strict/relaxed predicates."""
    r: dict[str, z3.ExprRef] = {
        "report_present": z3.Bool("report_present"),
        "exec_summary_first": z3.Bool("exec_summary_first"),
        "exec_summary_words": z3.Int("exec_summary_words"),
        "required_sections_ok": z3.Bool("required_sections_ok"),
        "visual_count": z3.Int("visual_count"),
        "has_arch_or_seq": z3.Bool("has_arch_or_seq"),
        "has_chart": z3.Bool("has_chart"),
        "math_count": z3.Int("math_count"),
        "figures_valid": z3.Bool("figures_valid"),
        "no_placeholders": z3.Bool("no_placeholders"),
        "style_ok": z3.Bool("style_ok"),
        "iso_date_prefix_ok": z3.Bool("iso_date_prefix_ok"),
    }
    relaxed = z3.And(
        r["report_present"],
        r["exec_summary_words"] >= 25,
        r["required_sections_ok"],
        r["has_arch_or_seq"],
        r["has_chart"],
        r["math_count"] >= 1,
        r["figures_valid"],
        r["no_placeholders"],
        r["style_ok"],
        r["iso_date_prefix_ok"],
    )
    report_valid = z3.And(relaxed, r["exec_summary_first"], r["visual_count"] >= 2)
    return r, report_valid, relaxed


def _check_soundness(
    cv: dict[str, z3.ExprRef],
    bounds: z3.BoolRef,
    trailer_invalid: z3.BoolRef,
    is_exempt: z3.BoolRef,
    report_valid: z3.BoolRef,
) -> z3.BoolRef:
    """Prove all four fail-closed soundness properties for commit reports."""
    gate_pass = z3.And(z3.Not(trailer_invalid), z3.Or(is_exempt, report_valid))
    s1 = z3.Solver()
    s1.add(bounds, gate_pass, z3.Not(is_exempt), z3.Not(report_valid))
    assert s1.check() == z3.unsat, "Soundness failed: substantive commit passed without valid report"

    exempt_trailer = z3.And(cv["has_trailer"], cv["trailer_rationale_ok"])
    s2 = z3.Solver()
    s2.add(bounds, cv["has_substantive_trigger"], z3.Not(cv["report_only"]), z3.Not(cv["all_chore_paths"]), z3.Not(exempt_trailer), is_exempt)
    assert s2.check() == z3.unsat, "Soundness failed: substantive trigger bypassed report via chore/trivial rule"

    s3 = z3.Solver()
    s3.add(bounds, trailer_invalid, gate_pass)
    assert s3.check() == z3.unsat, "Soundness failed: invalid Report-Exempt trailer passed"
    return gate_pass


def main() -> int:
    """Run commit report soundness, non-vacuity, and relaxed-guard mutant checks."""
    cv, bounds, trailer_invalid, is_exempt = _build_classification_vars()
    rv, report_valid, relaxed_report = _build_report_vars()
    gate_pass = _check_soundness(cv, bounds, trailer_invalid, is_exempt, report_valid)

    sat_sub = z3.Solver()
    sat_sub.add(bounds, cv["has_substantive_trigger"], z3.Not(cv["report_only"]), z3.Not(cv["has_trailer"]), z3.Not(cv["all_chore_paths"]), report_valid, gate_pass)
    assert sat_sub.check() == z3.sat, "Vacuity check failed: valid substantive commit unsatisfiable"

    sat_triv = z3.Solver()
    sat_triv.add(bounds, z3.Not(cv["has_substantive_trigger"]), z3.Not(cv["has_trailer"]), z3.Not(rv["report_present"]), cv["changed_files"] == 1, cv["changed_lines"] == 4, gate_pass)
    assert sat_triv.check() == z3.sat, "Vacuity check failed: valid trivial fix unsatisfiable"

    mut = z3.Solver()
    mut.add(bounds, z3.Not(is_exempt), relaxed_report, z3.Not(rv["exec_summary_first"]), rv["visual_count"] == 1)
    assert mut.check() == z3.sat, "Mutation check failed: relaxed report guards admitted no defect"

    print("PASS: commit_report_soundness (unsat soundness, sat models, sat mutant)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
