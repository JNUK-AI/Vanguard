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


if __name__ == "__main__":
    unittest.main()
