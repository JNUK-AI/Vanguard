"""Z3 SMT proof: fail-closed TOML manifest schema rejects unknown tables, keys, and bad types."""

from __future__ import annotations

import sys
import z3


def _build_schema_vars() -> dict[str, z3.BoolRef]:
    """Allocate symbolic variables modelling manifest tables, keys, and value typing."""
    return {
        "is_table": z3.Bool("is_table"),
        "is_known_section": z3.Bool("is_known_section"),
        "is_custom_section": z3.Bool("is_custom_section"),
        "has_uk_sanitisers": z3.Bool("has_uk_sanitisers"),
        "has_us_sanitizers": z3.Bool("has_us_sanitizers"),  # uk-compat
        "key_in_schema": z3.Bool("key_in_schema"),
        "is_bool": z3.Bool("is_bool"),
        "is_int": z3.Bool("is_int"),
        "is_float": z3.Bool("is_float"),
        "expects_int": z3.Bool("expects_int"),
        "expects_float": z3.Bool("expects_float"),
        "subtable_valid": z3.Bool("subtable_valid"),
    }


def _schema_guards(v: dict[str, z3.BoolRef]) -> list[tuple[str, z3.BoolRef]]:
    """Construct named symbolic guards matching validate_manifest_schema rules."""
    no_alias_conflict = z3.Not(z3.And(v["has_uk_sanitisers"], v["has_us_sanitizers"]))  # uk-compat
    known_or_custom = z3.Or(v["is_known_section"], v["is_custom_section"])
    key_ok = z3.Implies(z3.Not(v["is_custom_section"]), v["key_in_schema"])
    int_ok = z3.Implies(
        z3.And(z3.Not(v["is_custom_section"]), v["expects_int"]),
        z3.And(v["is_int"], z3.Not(v["is_bool"])),
    )
    float_ok = z3.Implies(
        z3.And(z3.Not(v["is_custom_section"]), v["expects_float"]),
        z3.And(z3.Or(v["is_int"], v["is_float"]), z3.Not(v["is_bool"])),
    )
    subtable_ok = z3.Implies(z3.Not(v["is_custom_section"]), v["subtable_valid"])
    return [
        ("is_table", v["is_table"]),
        ("known_or_custom", known_or_custom),
        ("no_alias_conflict", no_alias_conflict),
        ("key_ok", key_ok),
        ("int_ok", int_ok),
        ("float_ok", float_ok),
        ("subtable_ok", subtable_ok),
    ]


def _check_guard_mutants(
    v: dict[str, z3.BoolRef],
    guards: list[tuple[str, z3.BoolRef]],
    type_axioms: z3.BoolRef,
) -> None:
    """Confirm dropping any single schema guard admits a defective manifest counterexample."""
    for name, guard in guards:
        relaxed = z3.And(*[g for n, g in guards if n != name])
        mut = z3.Solver()
        mut.add(type_axioms, relaxed, z3.Not(guard))
        assert mut.check() == z3.sat, f"Mutation check failed: relaxing {name} gave no counterexample"
    mut_bool = z3.Solver()
    mut_bool.add(
        v["is_known_section"],
        z3.Not(v["is_custom_section"]),
        v["expects_int"],
        v["is_bool"],
        z3.Not(z3.And(v["is_int"], z3.Not(v["is_bool"]))),
    )
    assert mut_bool.check() == z3.sat, "Mutation check failed: bool-as-int flaw gave no counterexample"


def main() -> int:
    """Run manifest schema soundness, non-vacuity, and relaxed-guard mutant checks."""
    v = _build_schema_vars()
    type_axioms = z3.And(
        z3.Implies(v["is_bool"], z3.And(z3.Not(v["is_int"]), z3.Not(v["is_float"]))),
        z3.Not(z3.And(v["is_known_section"], v["is_custom_section"])),
        z3.Not(z3.And(v["expects_int"], v["expects_float"])),
    )
    guards = _schema_guards(v)
    schema_pass = z3.And(*[g for _, g in guards])

    sound = z3.Solver()
    defect = z3.Or(
        z3.Not(v["is_table"]),
        z3.Not(z3.Or(v["is_known_section"], v["is_custom_section"])),
        z3.And(v["has_uk_sanitisers"], v["has_us_sanitizers"]),  # uk-compat
        z3.And(z3.Not(v["is_custom_section"]), z3.Not(v["key_in_schema"])),
        z3.And(z3.Not(v["is_custom_section"]), v["expects_int"], v["is_bool"]),
        z3.And(z3.Not(v["is_custom_section"]), v["expects_float"], v["is_bool"]),
        z3.And(z3.Not(v["is_custom_section"]), z3.Not(v["subtable_valid"])),
    )
    sound.add(type_axioms, schema_pass, defect)
    assert sound.check() == z3.unsat, "Soundness check failed: defective manifest passed schema"

    sat_std = z3.Solver()
    sat_std.add(type_axioms, schema_pass, v["is_known_section"], v["expects_float"], v["is_int"])
    assert sat_std.check() == z3.sat, "Vacuity check failed: valid standard manifest is unsatisfiable"

    sat_custom = z3.Solver()
    sat_custom.add(type_axioms, schema_pass, v["is_custom_section"], z3.Not(v["key_in_schema"]))
    assert sat_custom.check() == z3.sat, "Vacuity check failed: valid [custom] manifest is unsatisfiable"

    _check_guard_mutants(v, guards, type_axioms)
    print("PASS: manifest_schema_soundness (unsat soundness, 2 sat models, 8 sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
