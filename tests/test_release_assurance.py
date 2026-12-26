"""Tests for reproducible release assurance bundles and fail-closed readiness gating."""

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
from vanguard.release_assurance import build_release_bundle, evaluate_release_readiness, write_release_bundle


def _complete_evidence() -> dict[str, object]:
    return {
        "traceability": {"status": "PASS", "orphans": 0},
        "formal_verification": {"status": "PASS", "failed": 0, "inconclusive": 0},
        "negative_fixtures": {"status": "PASS", "unexpected_passes": 0},
        "compatibility": {"python": "3.11+"},
        "limitations": ["Level 1 self-hosting checks symbolic models."],
    }


def _populate_build_dir(root: pathlib.Path, *, matrix_status: str = "PASS", waivers: list[dict[str, str]] | None = None) -> pathlib.Path:
    bdir = root / "build"
    ver = bdir / "verification"
    ver.mkdir(parents=True, exist_ok=True)
    (ver / "test_matrix_report.json").write_text(
        json.dumps(
            {
                "status": matrix_status,
                "gates": [{"id": "unit", "status": matrix_status}],
                "waivers": waivers or [],
            }
        ),
        encoding="utf-8",
    )
    (ver / "python_coverage_summary.json").write_text(
        json.dumps({"lines_covered": 9, "lines_total": 10, "meets_thresholds": True}),
        encoding="utf-8",
    )
    return bdir


class ReleaseAssuranceTests(unittest.TestCase):
    """Verify release assurance bundles block release readiness on every defect class."""

    def test_complete_bundle_is_eligible_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            bdir = _populate_build_dir(root)
            cfg = load_config(root)
            bundle = build_release_bundle(cfg, bdir, verification_evidence=_complete_evidence())
            self.assertTrue(bundle["readiness"]["eligible"])
            self.assertEqual(bundle["readiness"]["blockers"], [])
            out_a = write_release_bundle(bundle, bdir / "a.json")
            out_b = write_release_bundle(bundle, bdir / "b.json")
            self.assertEqual(out_a.read_text(encoding="utf-8"), out_b.read_text(encoding="utf-8"))

    def test_blocking_conditions_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            cfg = load_config(root)
            empty_bdir = root / "empty"
            missing = build_release_bundle(cfg, empty_bdir)
            self.assertFalse(missing["readiness"]["eligible"])
            self.assertGreaterEqual(len(missing["readiness"]["blockers"]), 4)

            cases = (
                ({"traceability": {"status": "PASS", "orphans": 2}}, "orphans"),
                ({"formal_verification": {"status": "PASS", "failed": 0, "inconclusive": 1}}, "Inconclusive"),
                ({"formal_verification": {"status": "PASS", "failed": 1, "inconclusive": 0}}, "Failed required"),
                ({"negative_fixtures": {"status": "PASS", "unexpected_passes": 1}}, "negative-fixture"),
            )
            bdir = _populate_build_dir(root, waivers=[{"category": "usability", "rationale": ""}])
            base_ev = _complete_evidence()
            for override, expected in cases:
                ev = {**base_ev, **override}
                bundle = build_release_bundle(cfg, bdir, verification_evidence=ev)
                eligible, blockers = evaluate_release_readiness(bundle)
                self.assertFalse(eligible)
                self.assertTrue(any(expected in b for b in blockers), blockers)
                self.assertTrue(any("empty rationale" in b for b in blockers), blockers)

    def test_cli_release_bundle_check_readiness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            bdir = _populate_build_dir(root)
            ev_path = root / "ev.json"
            ev_path.write_text(json.dumps(_complete_evidence()), encoding="utf-8")
            out_path = bdir / "bundle.json"
            rc_ok = vanguard_main([
                "release-bundle", str(root), str(bdir),
                "--evidence-json", str(ev_path), "--output", str(out_path), "--check-readiness",
            ])
            self.assertEqual(rc_ok, 0)
            self.assertTrue(out_path.is_file())
            rc_fail = vanguard_main([
                "release-bundle", str(root), str(bdir),
                "--output", str(out_path), "--check-readiness",
            ])
            self.assertEqual(rc_fail, 1)


if __name__ == "__main__":
    unittest.main()
