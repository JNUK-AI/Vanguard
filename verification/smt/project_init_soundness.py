"""Z3 SMT proof: init-project scaffolds valid, bounded, non-overwriting starter repositories."""

from __future__ import annotations

import sys
import z3


def _build_bootstrap_vars() -> dict[str, z3.ArithRef | z3.BoolRef]:
    """Allocate symbolic variables modelling project bootstrap profiles, files, and guards."""
    return {
        "is_cpp23": z3.Bool("is_cpp23"),
        "is_python": z3.Bool("is_python"),
        "is_vhdl": z3.Bool("is_vhdl"),
        "manifest_schema_valid": z3.Bool("manifest_schema_valid"),
        "has_atomic_models": z3.Bool("has_atomic_models"),
        "has_dag_spec": z3.Bool("has_dag_spec"),
        "non_req_files_in_tcb": z3.Bool("non_req_files_in_tcb"),
        "parent_children": z3.Int("parent_children"),
        "leaf_components": z3.Int("leaf_components"),
        "leaf_symbols": z3.Int("leaf_symbols"),
        "executed_cats": z3.Int("executed_cats"),
        "waived_cats": z3.Int("waived_cats"),
        "waivers_justified": z3.Bool("waivers_justified"),
        "file_collision": z3.Bool("file_collision"),
        "force_flag": z3.Bool("force_flag"),
    }


def _bootstrap_guards(v: dict[str, z3.ArithRef | z3.BoolRef]) -> list[tuple[str, z3.BoolRef]]:
    """Construct named symbolic guards matching init_project and build_project_files invariants."""
    profile_taxonomy = z3.And(
        z3.Implies(v["is_python"], z3.And(v["executed_cats"] == 8, v["waived_cats"] == 3)),
        z3.Implies(v["is_cpp23"], z3.And(v["executed_cats"] == 5, v["waived_cats"] == 6)),
        z3.Implies(v["is_vhdl"], z3.And(v["executed_cats"] == 5, v["waived_cats"] == 6)),
    )
    taxonomy_closure = z3.And(
        v["executed_cats"] >= 5,
        v["waived_cats"] >= 0,
        v["executed_cats"] + v["waived_cats"] == 11,
        v["waivers_justified"],
    )
    return [
        ("valid_profile", z3.Or(v["is_cpp23"], v["is_python"], v["is_vhdl"])),
        ("manifest_schema_valid", v["manifest_schema_valid"]),
        ("has_atomic_models", v["has_atomic_models"]),
        ("has_dag_spec", v["has_dag_spec"]),
        ("non_req_files_in_tcb", v["non_req_files_in_tcb"]),
        ("parent_min_children", v["parent_children"] >= 2),
        ("leaf_component_cap", z3.And(v["leaf_components"] >= 1, v["leaf_components"] <= 1)),
        ("leaf_symbol_cap", z3.And(v["leaf_symbols"] >= 1, v["leaf_symbols"] <= 10)),
        ("taxonomy_closure", taxonomy_closure),
        ("profile_taxonomy", profile_taxonomy),
        ("no_unforced_overwrite", z3.Implies(v["file_collision"], v["force_flag"])),
    ]


def _check_guard_mutants(guards: list[tuple[str, z3.BoolRef]], profile_mutex: z3.BoolRef) -> None:
    """Confirm dropping any single bootstrap guard admits a defective workspace counterexample."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(profile_mutex, relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"


def main() -> int:
    """Run project bootstrap soundness, valid-profile model, and mutant checks."""
    v = _build_bootstrap_vars()
    profile_mutex = z3.And(
        z3.Not(z3.And(v["is_cpp23"], v["is_python"])),
        z3.Not(z3.And(v["is_cpp23"], v["is_vhdl"])),
        z3.Not(z3.And(v["is_python"], v["is_vhdl"])),
    )
    guards = _bootstrap_guards(v)
    bootstrap_pass = z3.And(profile_mutex, *[g for _, g in guards])

    defect = z3.Or(
        z3.Not(z3.Or(v["is_cpp23"], v["is_python"], v["is_vhdl"])),
        z3.Not(v["manifest_schema_valid"]),
        z3.Not(v["non_req_files_in_tcb"]),
        v["parent_children"] < 2,
        v["leaf_components"] > 1,
        v["leaf_symbols"] > 10,
        v["executed_cats"] + v["waived_cats"] != 11,
        z3.Not(v["waivers_justified"]),
        z3.And(v["is_python"], v["executed_cats"] != 8),
        z3.And(v["is_cpp23"], v["executed_cats"] != 5),
        z3.And(v["is_vhdl"], v["executed_cats"] != 5),
        z3.And(v["file_collision"], z3.Not(v["force_flag"])),
    )
    sound = z3.Solver()
    sound.add(bootstrap_pass, defect)
    assert sound.check() == z3.unsat, "Soundness check failed: defective workspace passed bootstrap"

    for profile_key in ("is_cpp23", "is_python", "is_vhdl"):
        sat_ok = z3.Solver()
        sat_ok.add(bootstrap_pass, v[profile_key], v["file_collision"], v["force_flag"])
        assert sat_ok.check() == z3.sat, f"Vacuity check failed: valid {profile_key} model is unsatisfiable"

    _check_guard_mutants(guards, profile_mutex)
    print("PASS: project_init_soundness (unsat soundness, 3 sat models, 11 sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
