"""Unit and resilience tests for assurance debt inventory and expired-exception blocking."""

from __future__ import annotations

import datetime
import json
import pathlib
import tempfile
import unittest

from vanguard.assurance_debt import (
    audit_assurance_debt,
    check_exception_expiry,
    run_assurance_debt_cli,
)
from vanguard.config import load_config

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class AssuranceDebtTests(unittest.TestCase):
    """Verify TCB/waiver preservation, metadata loading, and expired mandatory exception blocking."""

    def test_repo_assurance_debt_passes_and_preserves_tcb(self) -> None:
        """Repository assurance-debt passes cleanly and inventories existing TCB_FILE entries."""
        cfg = load_config(REPO_ROOT)
        ok, errors, summary = audit_assurance_debt(cfg)
        self.assertTrue(ok, errors)
        self.assertFalse(summary["auto_renewal_allowed"])
        tcb_items = [i for i in summary["items"] if i["kind"] == "tcb_file"]
        self.assertGreaterEqual(len(tcb_items), 3)
        self.assertEqual(run_assurance_debt_cli(REPO_ROOT), 0)

    def test_expired_mandatory_exception_blocks_without_auto_renewal(self) -> None:
        """Mandatory exceptions missing owners or past review_date block readiness."""
        today = datetime.date(2026, 12, 26)
        items = [
            {"id": "EX-1", "mandatory": True, "owner": "alice", "review_date": "2026-12-01"},
            {"id": "EX-2", "mandatory": True, "owner": "", "review_date": "2027-01-15"},
            {"id": "EX-3", "mandatory": True, "owner": "bob", "review_date": "2027-01-15"},
        ]
        blockers = check_exception_expiry(items, as_of=today)
        self.assertEqual(len(blockers), 2)
        self.assertTrue(any("EX-1" in b and "expired" in b for b in blockers))
        self.assertTrue(any("EX-2" in b and "owner" in b for b in blockers))

        with tempfile.TemporaryDirectory() as tmp:
            meta = pathlib.Path(tmp) / "debt.json"
            meta.write_text(json.dumps({"exceptions": [items[0]]}), encoding="utf-8")
            self.assertEqual(run_assurance_debt_cli(REPO_ROOT, meta_path=meta), 1)

    def test_inventories_proof_suppression_and_ignorelist_waivers(self) -> None:
        """Inventory proof waivers, clean-allow caps, and non-STL ignorelist entries with owner merge."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                '[project]\nname = "demo"\n'
                '[proofs]\nbmc_mutator_symbol_waivers = ["A.hpp:foo"]\n'
                'bmc_mutator_waivers = ["B.hpp"]\nunwinding_waivers = ["bmc/h.cpp"]\n'
                'bmc_overflow_waivers = ["bmc/ov.cpp"]\n'
                "require_owned_proof_waivers = true\n"
                '[code_standards]\nmax_clean_allow_per_rule = { "MISRA-M23-039" = 4 }\n'
                '[sanitisers]\nunsigned_overflow_ignorelist = ["*/include/c++/*", "*Hash.hpp"]\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            ok, errors, summary = audit_assurance_debt(cfg, as_of=datetime.date(2026, 12, 27))
            self.assertFalse(ok)
            ids = {item["id"] for item in summary["items"]}
            self.assertIn("BMC_SYM_WAIVER:A.hpp:foo", ids)
            self.assertIn("BMC_WAIVER:B.hpp", ids)
            self.assertIn("UNWIND_WAIVER:bmc/h.cpp", ids)
            self.assertIn("BMC_OVERFLOW_WAIVER:bmc/ov.cpp", ids)
            self.assertIn("CLEAN_ALLOW_CAP:MISRA-M23-039=4", ids)
            self.assertIn("OVERFLOW_IGNORE:*Hash.hpp", ids)
            self.assertFalse(any("/include/c++/" in iid for iid in ids))
            self.assertGreaterEqual(len(errors), 5)

            meta = root / "debt.json"
            owned = [
                {"id": iid, "owner": "alice", "review_date": "2027-06-01", "disposition": "time_boxed", "mandatory": True}
                for iid in sorted(ids)
            ]
            meta.write_text(json.dumps({"exceptions": owned}), encoding="utf-8")
            ok_owned, errs_owned, _ = audit_assurance_debt(cfg, meta_path=meta, as_of=datetime.date(2026, 12, 27))
            self.assertTrue(ok_owned, errs_owned)


if __name__ == "__main__":
    unittest.main()
