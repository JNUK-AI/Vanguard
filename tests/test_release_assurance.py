"""Tests for reproducible release assurance bundles, evidence validation, and provenance gating."""

from __future__ import annotations

import json
import math
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.config import load_config
from vanguard.evidence_identity import (
    compute_expected_context,
    create_run_manifest,
    finalise_run_manifest,
    resolve_vanguard_revision,
)
from vanguard.evidence_schema import validate_finite_metric, validate_typed_counts
from vanguard.release_assurance import build_release_bundle, evaluate_release_readiness, write_release_bundle
from vanguard.test_matrix import CANONICAL_TEST_CATEGORIES


def _complete_evidence() -> dict[str, object]:
    """Return a clean complete verification evidence payload with zero blockers."""
    return {
        "traceability": {"status": "PASS", "orphans": 0},
        "formal_verification": {"status": "PASS", "failed": 0, "inconclusive": 0},
        "negative_fixtures": {"status": "PASS", "unexpected_passes": 0},
        "compatibility": {"python": "3.11+"},
        "limitations": ["Level 1 self-hosting checks symbolic models."],
    }


def _manifest_text(kept: tuple[str, ...] = ("unit", "smoke")) -> str:
    """Render a valid vanguard.toml with explicit gates for kept categories and valid waivers."""
    kept_set = set(kept)
    gates: list[str] = []
    if "unit" in kept_set:
        gates.append(
            '[[testing.gates]]\nid = "unit_ok"\ncategory = "unit"\n'
            'driver = "command"\ncmd = ["{python}", "-c", "print(\'OK=1\')"]\n'
            'tests_run_regex = "OK=(\\\\d+)"\n'
        )
    if "smoke" in kept_set:
        gates.append(
            '[[testing.gates]]\nid = "smoke_ok"\ncategory = "smoke"\n'
            'driver = "command"\ncmd = ["{python}", "-c", "pass"]\n'
        )
    waivers = [
        f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Explicitly waived in fixture."\n'
        for cat in CANONICAL_TEST_CATEGORIES
        if cat not in kept_set
    ]
    return '[project]\nname = "demo"\n[testing]\nprofile = "cli_tool"\n' + "\n".join(gates + waivers)


def _populate_complete_build(root: pathlib.Path, cfg) -> pathlib.Path:
    """Populate a build directory with matching plan gates, coverage, provenance, and run manifest."""
    bdir = root / "build"
    ver = bdir / "verification"
    ver.mkdir(parents=True, exist_ok=True)
    ctx = compute_expected_context(cfg)
    manifest = create_run_manifest(bdir, cfg, run_id="run-001")
    matrix = {
        "status": "PASS",
        "profile": "cli_tool",
        "run_id": manifest["run_id"],
        "vanguard_revision": resolve_vanguard_revision(),
        "build_context": ctx,
        "waivers": [
            {"category": cat, "rationale": "Explicitly waived in fixture."}
            for cat in CANONICAL_TEST_CATEGORIES
            if cat not in {"unit", "smoke"}
        ],
        "gates": [
            {"id": "unit_ok", "category": "unit", "driver": "command", "status": "PASS", "tests_run": 1, "seconds": 0.1, "max_rss_kb": 12000},
            {"id": "smoke_ok", "category": "smoke", "driver": "command", "status": "PASS", "tests_run": 0, "seconds": 0.05, "max_rss_kb": 10000},
        ],
    }
    matrix_path = ver / "test_matrix_report.json"
    matrix_path.write_text(json.dumps(matrix), encoding="utf-8")
    cov_path = ver / "python_coverage_summary.json"
    cov_path.write_text(
        json.dumps({"lines_covered": 9, "lines_total": 10, "meets_thresholds": True}),
        encoding="utf-8",
    )
    finalise_run_manifest(
        bdir,
        manifest,
        {matrix_path.name: matrix_path, cov_path.name: cov_path},
        status="COMPLETE",
        post_source_digest=ctx["source_digest"],
    )
    return bdir


class ReleaseAssuranceTests(unittest.TestCase):
    """Verify release assurance bundles block readiness on every single-fault defect class."""

    def test_complete_bundle_is_eligible_and_missing_mandatory_gate_blocks(self) -> None:
        """Worked example: complete 2-gate control passes; removing 1 gate with PASS blocks."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            bundle = build_release_bundle(cfg, bdir, verification_evidence=_complete_evidence())
            self.assertTrue(bundle["readiness"]["eligible"], bundle["readiness"]["blockers"])
            self.assertEqual(bundle["readiness"]["blockers"], [])
            out_a = write_release_bundle(bundle, bdir / "a.json")
            out_b = write_release_bundle(bundle, bdir / "b.json")
            self.assertEqual(out_a.read_text(encoding="utf-8"), out_b.read_text(encoding="utf-8"))

            tampered = dict(bundle)
            tampered_matrix = dict(bundle["test_matrix"])
            tampered_matrix["gates"] = [g for g in tampered_matrix["gates"] if g["id"] != "smoke_ok"]
            tampered["test_matrix"] = tampered_matrix
            eligible, blockers = evaluate_release_readiness(tampered, config=cfg, build_dir=bdir)
            self.assertFalse(eligible)
            self.assertTrue(any("MISSING_MANDATORY_GATE" in b and "smoke_ok" in b for b in blockers), blockers)

    def test_single_fault_typed_evidence_and_plan_mismatches(self) -> None:
        """Each single-fault fixture emits only its target blocker code without unrelated waivers."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            base_ev = _complete_evidence()
            cases = (
                ({"traceability": {"status": "PASS", "orphans": 2}}, "INCONSISTENT_TOTALS"),
                ({"traceability": {"status": "PASS"}}, "INVALID_COUNTER_TYPE"),
                ({"traceability": {"status": "PASS", "orphans": False}}, "INVALID_COUNTER_TYPE"),
                ({"traceability": {"status": "PASS", "orphans": -1}}, "INVALID_COUNTER_TYPE"),
                ({"formal_verification": {"status": "PASS", "failed": 0, "inconclusive": 1}}, "INCONSISTENT_TOTALS"),
                ({"formal_verification": {"status": "PASS", "failed": 1, "inconclusive": 0}}, "INCONSISTENT_TOTALS"),
                ({"negative_fixtures": {"status": "PASS", "unexpected_passes": 1}}, "INCONSISTENT_TOTALS"),
                ({"negative_fixtures": {"status": "NOT_APPLICABLE"}}, "NON_APPLICABILITY_UNAUTHORISED"),
            )
            for override, expected_code in cases:
                bundle = build_release_bundle(cfg, bdir, verification_evidence={**base_ev, **override})
                self.assertFalse(bundle["readiness"]["eligible"])
                self.assertEqual(bundle["readiness"]["reason_codes"], [expected_code], bundle["readiness"]["blockers"])

            # Non-applicable with explicit rationale passes cleanly.
            na_ev = {**base_ev, "negative_fixtures": {"status": "NOT_APPLICABLE", "policy_rationale": "Policy waives fixture section."}}
            na_bundle = build_release_bundle(cfg, bdir, verification_evidence=na_ev)
            self.assertTrue(na_bundle["readiness"]["eligible"], na_bundle["readiness"]["blockers"])

    def test_duplicate_unexpected_and_non_finite_metrics(self) -> None:
        """Reject duplicate gate IDs, unexpected gate IDs, and non-finite metrics."""
        self.assertTrue(validate_finite_metric(math.nan, "m"))
        self.assertTrue(validate_finite_metric(math.inf, "m"))
        self.assertTrue(validate_finite_metric(-0.1, "m"))
        self.assertTrue(validate_finite_metric(True, "m"))
        self.assertEqual(validate_finite_metric(1.5, "m"), [])
        self.assertTrue(validate_typed_counts({"n": 1.5}, ("n",), "s"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            bundle = build_release_bundle(cfg, bdir, verification_evidence=_complete_evidence())
            m = dict(bundle["test_matrix"])
            m["gates"] = [*m["gates"], dict(m["gates"][0])]
            eligible, blockers = evaluate_release_readiness({**bundle, "test_matrix": m}, config=cfg, build_dir=bdir)
            self.assertFalse(eligible)
            self.assertTrue(any("DUPLICATE_GATE_RESULT" in b for b in blockers), blockers)
            m["gates"] = [*bundle["test_matrix"]["gates"], {"id": "extra", "category": "unit", "driver": "command", "status": "PASS"}]
            eligible2, blockers2 = evaluate_release_readiness({**bundle, "test_matrix": m}, config=cfg, build_dir=bdir)
            self.assertFalse(eligible2)
            self.assertTrue(any("UNEXPECTED_GATE_RESULT" in b for b in blockers2), blockers2)

    def test_stale_provenance_interrupted_manifest_and_legacy_bundle(self) -> None:
        """Reject stale provenance, interrupted reruns, and legacy v1 bundles."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            (root / "app.py").write_text("X = 1\n", encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            # Legacy v1 bundle remains readable and reports LEGACY_EVIDENCE_INCOMPLETE.
            legacy_ok, legacy_blockers = evaluate_release_readiness({"schema_version": 1, "test_matrix": {"status": "PASS", "gates": [{"id": "u", "status": "PASS"}]}})
            self.assertFalse(legacy_ok)
            self.assertTrue(any("LEGACY_EVIDENCE_INCOMPLETE" in b for b in legacy_blockers), legacy_blockers)

            # Mutate workspace after run -> stale provenance.
            (root / "app.py").write_text("X = 2\n", encoding="utf-8")
            stale = build_release_bundle(cfg, bdir, verification_evidence=_complete_evidence())
            self.assertFalse(stale["readiness"]["eligible"])
            self.assertIn("STALE_PROVENANCE", stale["readiness"]["reason_codes"])

            # Interrupted rerun after prior green run invalidates run manifest.
            (root / "app.py").write_text("X = 1\n", encoding="utf-8")
            create_run_manifest(bdir, cfg, run_id="run-002")
            interrupted = build_release_bundle(cfg, bdir, verification_evidence=_complete_evidence())
            self.assertFalse(interrupted["readiness"]["eligible"])
            self.assertIn("RUN_MANIFEST_MISMATCH", interrupted["readiness"]["reason_codes"])

    def test_cli_release_bundle_and_evidence_check(self) -> None:
        """CLI returns 0 for eligible evidence and 1 for ineligible evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            ev_path = bdir / "ev.json"
            ev_path.write_text(json.dumps(_complete_evidence()), encoding="utf-8")
            out_path = bdir / "bundle.json"
            rc_ok = vanguard_main([
                "release-bundle", str(root), str(bdir),
                "--evidence-json", str(ev_path), "--output", str(out_path), "--check-readiness",
            ])
            self.assertEqual(rc_ok, 0)
            self.assertEqual(vanguard_main(["evidence-check", str(root), str(bdir), "--bundle", str(out_path)]), 0)
            rc_fail = vanguard_main([
                "release-bundle", str(root), str(bdir),
                "--output", str(out_path), "--check-readiness",
            ])
            self.assertEqual(rc_fail, 1)
            self.assertEqual(vanguard_main(["evidence-check", str(root), str(bdir), "--bundle", str(out_path)]), 1)


if __name__ == "__main__":
    unittest.main()
