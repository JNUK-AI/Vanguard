"""Unit tests for project-local defect escape registry validation and CLI dispatch."""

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
from vanguard.escape_registry import audit_escape_registry


def _valid_escape(eid: str = "ESC-001", **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema_version": 1,
        "escape_id": eid,
        "project": "demo",
        "observed_revision": "abc123",
        "vanguard_revision": "def456",
        "environment": "native",
        "expected_behaviour": "Reject missing gate.",
        "actual_behaviour": "Accepted missing gate.",
        "reproduction": "Remove gate and run check.",
        "severity": "high",
        "violated_obligation": "REQ-VG-016-01",
        "primary_cause": "ESC-TEST",
        "exposure_class": "pre_release",
        "state": "closed",
        "disposition": "prevented",
        "verification_link": "tests.py",
    }
    base.update(overrides)
    return base


class EscapeRegistryTests(unittest.TestCase):
    """Verify escape validation rejects duplicates, missing evidence, premature closure, and bad transitions."""

    def test_valid_and_fault_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            (root / "tests.py").write_text("# test\n", encoding="utf-8")
            edir = root / "verification" / "escapes"
            edir.mkdir(parents=True)
            cfg = load_config(root)

            (edir / "a.json").write_text(json.dumps(_valid_escape()), encoding="utf-8")
            ok, errs, _ = audit_escape_registry(cfg, edir, known_obligations={"REQ-VG-016-01"})
            self.assertTrue(ok, errs)
            self.assertEqual(vanguard_main(["escape-check", str(root)]), 0)

            # Duplicate ID rejected.
            (edir / "b.json").write_text(json.dumps(_valid_escape()), encoding="utf-8")
            ok_dup, errs_dup, _ = audit_escape_registry(cfg, edir)
            self.assertFalse(ok_dup)
            self.assertTrue(any("Duplicate" in e for e in errs_dup))
            (edir / "b.json").unlink()

            # ESC-UNKNOWN closure, missing rationale, missing link, recurrence, and unknown obligation.
            bad_cases = (
                (_valid_escape("ESC-002", primary_cause="ESC-UNKNOWN", state="closed"), "ESC-UNKNOWN"),
                (_valid_escape("ESC-003", disposition="duplicate"), "disposition_rationale"),
                (_valid_escape("ESC-004", verification_link="absent.py"), "absent.py"),
                (_valid_escape("ESC-005", recurrence_detected=True, state="closed"), "reopened"),
                (_valid_escape("ESC-006", previous_state="reported", state="validated"), "transition"),
                (_valid_escape("ESC-007", violated_obligation="REQ-UNKNOWN"), "REQ-UNKNOWN"),
                (_valid_escape("ESC-008", exposure_class="post_release"), "release_evidence"),
            )
            for rec, token in bad_cases:
                (edir / "a.json").write_text(json.dumps(rec), encoding="utf-8")
                ok_b, errs_b, _ = audit_escape_registry(cfg, edir, known_obligations={"REQ-VG-016-01"})
                self.assertFalse(ok_b)
                self.assertTrue(any(token in e for e in errs_b), (token, errs_b))

            # Ephemeral build/cache and parent-escaping paths are rejected even when present on disk.
            (root / "build").mkdir()
            (root / "build" / "repro.json").write_text("{}", encoding="utf-8")
            for bad_ref in ("build/repro.json", ".cache/out.json", "../outside.py"):
                rec = _valid_escape("ESC-009", evidence_refs=[bad_ref])
                (edir / "a.json").write_text(json.dumps(rec), encoding="utf-8")
                ok_e, errs_e, _ = audit_escape_registry(cfg, edir, known_obligations={"REQ-VG-016-01"})
                self.assertFalse(ok_e)
                self.assertTrue(any("ephemeral or non-portable" in e for e in errs_e), (bad_ref, errs_e))

    def test_escape_filename_id_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            (root / "tests.py").write_text("# test\n", encoding="utf-8")
            edir = root / "verification" / "escapes"
            edir.mkdir(parents=True)
            cfg = load_config(root)
            (edir / "ESC-2027-007.json").write_text(json.dumps(_valid_escape("ESC-2027-006")), encoding="utf-8")
            ok_m, errs_m, _ = audit_escape_registry(cfg, edir, known_obligations={"REQ-VG-016-01"})
            self.assertFalse(ok_m)
            self.assertTrue(any("ESCAPE_FILENAME_ID_MISMATCH" in e for e in errs_m), errs_m)
            (edir / "ESC-2027-007.json").write_text(json.dumps(_valid_escape("ESC-2027-007")), encoding="utf-8")
            ok_ok, errs_ok, _ = audit_escape_registry(cfg, edir, known_obligations={"REQ-VG-016-01"})
            self.assertTrue(ok_ok, errs_ok)

    def test_repo_escape_record_passes_cli(self) -> None:
        self.assertEqual(vanguard_main(["escape-check", str(ROOT)]), 0)


if __name__ == "__main__":
    unittest.main()
