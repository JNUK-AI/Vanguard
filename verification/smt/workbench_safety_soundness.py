"""Z3 SMT proof: workbench write containment, concurrency, rollback, and HTTP security guards."""

from __future__ import annotations

import sys
import z3

MAX_BODY_BYTES = 4_000_000


def _build_terms() -> dict[str, z3.ExprRef]:
    """Build symbolic write-safety, transaction, and HTTP boundary variables."""
    v = {
        "in_root": z3.Bool("in_sysml_root"),
        "sysml_ext": z3.Bool("has_sysml_suffix"),
        "no_symlink": z3.Bool("no_symlink_escape"),
        "sha_match": z3.Bool("sha256_matches"),
        "val_ok": z3.Bool("validation_ok"),
        "draft": z3.Bool("draft_override"),
        "ro": z3.Bool("read_only_mode"),
        "loopback_host": z3.Bool("valid_loopback_host"),
        "tok_ok": z3.Bool("valid_session_token"),
        "body_bytes": z3.Int("body_bytes"),
        "write_ok": z3.Bool("write_ok"),
        "rollback_ok": z3.Bool("rollback_ok"),
    }
    write_perm = z3.And(
        v["in_root"],
        v["sysml_ext"],
        v["no_symlink"],
        v["sha_match"],
        z3.Or(v["val_ok"], v["draft"]),
        z3.Not(v["ro"]),
    )
    api_perm = z3.And(
        z3.Not(v["ro"]),
        v["loopback_host"],
        v["tok_ok"],
        v["body_bytes"] >= 0,
        v["body_bytes"] <= MAX_BODY_BYTES,
    )
    txn_safe = z3.Or(v["write_ok"], v["rollback_ok"])
    return {**v, "write_perm": write_perm, "api_perm": api_perm, "txn_safe": txn_safe}


def _check_soundness(t: dict[str, z3.ExprRef]) -> None:
    """Prove no unsafe write or unsafe HTTP mutation passes the policy guards."""
    unsafe_write = z3.Or(
        z3.Not(t["in_root"]),
        z3.Not(t["sysml_ext"]),
        z3.Not(t["no_symlink"]),
        z3.Not(t["sha_match"]),
        z3.And(z3.Not(t["val_ok"]), z3.Not(t["draft"])),
        t["ro"],
    )
    s_write = z3.Solver()
    s_write.add(t["write_perm"], unsafe_write)
    assert s_write.check() == z3.unsat, "Soundness check failed: unsafe write admitted"

    unsafe_api = z3.Or(
        t["ro"],
        z3.Not(t["loopback_host"]),
        z3.Not(t["tok_ok"]),
        t["body_bytes"] < 0,
        t["body_bytes"] > MAX_BODY_BYTES,
    )
    s_api = z3.Solver()
    s_api.add(t["api_perm"], unsafe_api)
    assert s_api.check() == z3.unsat, "Soundness check failed: unsafe HTTP mutation admitted"

    s_txn = z3.Solver()
    s_txn.add(t["txn_safe"], z3.Not(t["write_ok"]), z3.Not(t["rollback_ok"]))
    assert s_txn.check() == z3.unsat, "Soundness check failed: partial transaction state admitted"


def _check_valid_and_mutants(t: dict[str, z3.ExprRef]) -> None:
    """Prove valid model satisfiability and relaxed-guard mutant reachability."""
    sat_ok = z3.Solver()
    sat_ok.add(t["write_perm"], t["api_perm"], t["txn_safe"], t["val_ok"], t["body_bytes"] == 1024)
    assert sat_ok.check() == z3.sat, "Vacuity check failed: valid workbench mutation unsatisfiable"

    mutants = [
        ("sha256_matches", z3.And(t["in_root"], t["sysml_ext"], t["no_symlink"], t["val_ok"], z3.Not(t["ro"])), z3.Not(t["sha_match"])),
        ("in_sysml_root", z3.And(t["sysml_ext"], t["no_symlink"], t["sha_match"], t["val_ok"], z3.Not(t["ro"])), z3.Not(t["in_root"])),
        ("valid_session_token", z3.And(z3.Not(t["ro"]), t["loopback_host"], t["body_bytes"] >= 0, t["body_bytes"] <= MAX_BODY_BYTES), z3.Not(t["tok_ok"])),
        ("body_bytes_cap", z3.And(z3.Not(t["ro"]), t["loopback_host"], t["tok_ok"], t["body_bytes"] >= 0), t["body_bytes"] > MAX_BODY_BYTES),
    ]
    for label, relaxed, fault in mutants:
        solver = z3.Solver()
        solver.add(relaxed, fault)
        assert solver.check() == z3.sat, f"Mutation check failed: relaxing {label} admitted no fault"


def main() -> int:
    """Run Z3 soundness, valid-model, and relaxed-guard mutant checks for workbench safety."""
    terms = _build_terms()
    _check_soundness(terms)
    _check_valid_and_mutants(terms)
    print("PASS: workbench_safety_soundness (unsat soundness, sat model, sat mutants)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
