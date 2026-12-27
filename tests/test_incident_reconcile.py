"""Unit, integration, and resilience tests for finding reconciliation and closure evidence."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.config import load_config
from vanguard.incident_reconcile import (
    load_investigation_manifest,
    reconcile_investigation_findings,
    validate_escape_closure_evidence,
)


def _finding(fid: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "finding_id": fid,
        "severity": "high",
        "evidence_status": "confirmed",
        "violated_obligation": "REQ-DEMO-001",
        "first_failed_layer": "test",
        "owner": "demo",
        "project_action": "Fix gate check",
        "prevention_action": "Add regression test",
        "next_check": "python3 vanguard.py escape-check .",
        "disposition": "prevented",
    }
    base.update(overrides)
    return base


def _escape(eid: str = "ESC-2026-010", **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema_version": 1,
        "escape_id": eid,
        "project": "demo",
        "observed_revision": "abc123",
        "vanguard_revision": "def456",
        "environment": "native",
        "expected_behaviour": "Reject missing check.",
        "actual_behaviour": "Accepted missing check.",
        "reproduction": "Remove check and execute gate.",
        "severity": "high",
        "violated_obligation": "REQ-DEMO-001",
        "primary_cause": "ESC-TEST",
        "exposure_class": "pre_release",
        "state": "closed",
        "disposition": "prevented",
        "correction_ref": "fix.py",
        "verification_link": "test_fix.py",
        "evidence_refs": ["fix.py"],
    }
    base.update(overrides)
    return base


class IncidentReconcileTests(unittest.TestCase):
    """Verify multi-finding reconciliation, empty-registry rejection, and closure evidence rules."""

    def _setup_repo(self, tmp: str) -> pathlib.Path:
        root = pathlib.Path(tmp)
        (root / "vanguard.toml").write_text('[project]\nname = "demo"\n[sysml]\nroots = ["models/sysml"]\n', encoding="utf-8")
        (root / "models" / "sysml").mkdir(parents=True)
        (root / "models" / "sysml" / "reqs.sysml").write_text(
            "package Demo { requirement def <'REQ-DEMO-001'> R1 { doc /* Demo. */ } }\n",
            encoding="utf-8",
        )
        (root / "fix.py").write_text("# fix\n", encoding="utf-8")
        (root / "test_fix.py").write_text("# regression\n", encoding="utf-8")
        (root / "verification" / "escapes").mkdir(parents=True)
        return root

    def test_three_finding_investigation_reconciles_and_flags_unresolved_origin(self) -> None:
        """Account for one confirmed escape, one duplicate, and one unresolved provisional finding."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._setup_repo(tmp)
            (root / "verification" / "escapes" / "ESC-2026-010.json").write_text(json.dumps(_escape()), encoding="utf-8")
            manifest = {
                "schema_version": 1,
                "investigation_id": "INV-001",
                "source_finding_ids": ["F-1", "F-2", "F-3"],
                "expected_escape_ids": ["ESC-2026-010"],
                "source_findings": [
                    _finding("F-1", record_ref="ESC-2026-010", cross_project_link={"project": "up", "revision": "123", "escape_id": "ESC-1"}),
                    _finding("F-2", disposition="duplicate", duplicate_of="F-1", record_ref="inline:dup-1"),
                    _finding("F-3", evidence_status="reported", violated_obligation="UNRESOLVED", disposition="provisional", record_ref="inline:prov-1", cross_project_link="old-ticket-free-text"),
                ],
            }
            mpath = root / "investigation.json"
            mpath.write_text(json.dumps(manifest), encoding="utf-8")
            loaded, lerrs = load_investigation_manifest(mpath)
            self.assertEqual(lerrs, [])
            ok, errs, summary = reconcile_investigation_findings(load_config(root), loaded)
            self.assertTrue(ok, errs)
            self.assertEqual(summary["finding_count"], 3)
            self.assertEqual(len(summary["unresolved_cross_project_links"]), 1)
            self.assertEqual(vanguard_main(["escape-check", str(root), "--investigation", str(mpath)]), 0)

    def test_rejects_omitted_row_duplicate_and_empty_registry(self) -> None:
        """Reject omitted findings, duplicate dispositions, and empty registries on non-empty investigations."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._setup_repo(tmp)
            cfg = load_config(root)
            manifest = {
                "schema_version": 1,
                "investigation_id": "INV-002",
                "source_finding_ids": ["F-1", "F-2"],
                "expected_escape_ids": ["ESC-2026-010"],
                "dispositions": [{"finding_id": "F-1"}, {"finding_id": "F-1"}],
                "source_findings": [
                    _finding("F-1"),
                    _finding("F-1"),
                ],
            }
            ok, errs, _ = reconcile_investigation_findings(cfg, manifest)
            self.assertFalse(ok)
            self.assertTrue(any("Omitted source finding" in e for e in errs))
            self.assertTrue(any("Duplicate" in e for e in errs))
            self.assertTrue(any("Empty escape registry" in e for e in errs))

    def test_closure_evidence_and_reopening_rules(self) -> None:
        """Enforce reproduction, regression, approval, reopening history, and ESC-UNKNOWN rejection."""
        with tempfile.TemporaryDirectory() as tmp:
            root = self._setup_repo(tmp)
            bad_cases = (
                (_escape(primary_cause="ESC-UNKNOWN"), "ESC-UNKNOWN"),
                (_escape(reproduction=""), "reproduction"),
                (_escape(correction_ref="missing.py"), "correction_ref"),
                (_escape(verification_link="missing_test.py"), "verification_link"),
                (_escape(disposition="accepted-risk", disposition_rationale="deferred"), "approved_by"),
                (_escape(disposition="duplicate", verified_fix=True, disposition_rationale="same"), "verified_fix"),
                (_escape(state="reopened"), "prior_closure_evidence"),
            )
            for rec, token in bad_cases:
                errs = validate_escape_closure_evidence(rec, root)
                self.assertTrue(any(token in e for e in errs), (token, errs))
            self.assertEqual(
                validate_escape_closure_evidence(
                    _escape(disposition="accepted-risk", approved_by="alice", residual_risk="low", disposition_rationale="tracked"),
                    root,
                ),
                [],
            )


if __name__ == "__main__":
    unittest.main()
