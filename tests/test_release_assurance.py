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
    load_verified_test_matrix_report,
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

    def test_load_verified_test_matrix_report_enforces_provenance_and_gates(self) -> None:
        """Cached matrix reuse accepts current complete evidence and rejects stale or tampered reports."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            (root / "app.py").write_text("X = 1\n", encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)

            loaded = load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["unit_ok", "smoke_ok"])
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["run_id"], "run-001")
            self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["missing_gate"]))
            self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "library", ["unit_ok"]))

            matrix_path = bdir / "verification" / "test_matrix_report.json"
            original_text = matrix_path.read_text(encoding="utf-8")
            matrix_path.write_text(original_text + " ", encoding="utf-8")
            self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["unit_ok"]))
            matrix_path.write_text(original_text, encoding="utf-8")

            (root / "app.py").write_text("X = 2\n", encoding="utf-8")
            self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["unit_ok"]))
            (root / "app.py").write_text("X = 1\n", encoding="utf-8")

            create_run_manifest(bdir, cfg, run_id="run-002")
            self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["unit_ok"]))

    def test_load_verified_matrix_rejects_duplicate_and_extra_gates(self) -> None:
        """Cached matrix reuse rejects duplicate gate IDs and unexpected extra gates."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(_manifest_text(), encoding="utf-8")
            cfg = load_config(root)
            bdir = _populate_complete_build(root, cfg)
            matrix_path = bdir / "verification" / "test_matrix_report.json"
            base = json.loads(matrix_path.read_text(encoding="utf-8"))

            for bad_gates in (
                [*base["gates"], {"id": "unit_ok", "category": "unit", "status": "FAIL"}],
                [*base["gates"], {"id": "extra_gate", "category": "smoke", "status": "PASS"}],
            ):
                bad_report = dict(base, gates=bad_gates)
                matrix_path.write_text(json.dumps(bad_report), encoding="utf-8")
                manifest = create_run_manifest(bdir, cfg, run_id="run-bad")
                bad_report["run_id"] = manifest["run_id"]
                matrix_path.write_text(json.dumps(bad_report), encoding="utf-8")
                finalise_run_manifest(
                    bdir, manifest, {matrix_path.name: matrix_path},
                    status="COMPLETE", post_source_digest=base["build_context"]["source_digest"],
                )
                self.assertIsNone(load_verified_test_matrix_report(cfg, bdir, "cli_tool", ["unit_ok", "smoke_ok"]))

    def test_parallel_proofs_avoid_preexec_fn(self) -> None:
        """Worker proof subprocesses avoid preexec_fn and enforce caps via prlimit or sh."""
        import subprocess
        from unittest import mock
        from vanguard import proofs

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            smt_dir = root / "verification" / "smt"
            smt_dir.mkdir(parents=True)
            (smt_dir / "a.py").write_text("pass\n", encoding="utf-8")
            (smt_dir / "b.py").write_text("pass\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[project]\nname = "demo"\n[proofs]\nsmt_dirs = ["verification/smt"]\nworkers = 2\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            tools = {"z3": {"python": sys.executable}}
            seen_preexec: list[object] = []
            seen_cmds: list[list[str]] = []

            def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                seen_preexec.append(kwargs.get("preexec_fn"))
                seen_cmds.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with mock.patch("vanguard.proofs.subprocess.run", side_effect=fake_run):
                res = proofs.run_smt_proofs(cfg, tools)
            self.assertEqual([r["file"] for r in res], ["verification/smt/a.py", "verification/smt/b.py"])
            self.assertTrue(all(p is None for p in seen_preexec))
            self.assertTrue(all(("prlimit" in c[0] or c[0] == "/bin/sh") for c in seen_cmds))

    def test_sanitiser_strips_two_token_flags_from_link(self) -> None:
        """Two-token compile-only flags (-I, -D, -isystem) are stripped from link commands."""
        from unittest import mock
        from vanguard import sanitisers_check

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            (root / "t1.cpp").write_text("int main(){return 0;}\n", encoding="utf-8")
            (root / "t2.cpp").write_text("void f(){}\n", encoding="utf-8")
            san_cfg = load_config(root)
            san_cfg.raw["sanitisers"] = {
                "workers": 2,
                "compiler": "clang++",
                "test_suites": [{
                    "name": "s",
                    "flags": ["-std=c++23", "-I", "extra/inc", "-D", "FOO=1", "-isystem", "/sys", "-fsanitize=address"],
                    "sources": ["t1.cpp", "t2.cpp"],
                    "libs": ["-lpthread"],
                }],
            }
            recorded: list[tuple[str, list[str]]] = []

            def fake_step(label: str, cmd: list[str], *_args: object, **_kwargs: object) -> bool:
                recorded.append((label, list(cmd)))
                return True

            with mock.patch.object(sanitisers_check, "_run_step", side_effect=fake_step):
                self.assertTrue(sanitisers_check._run_test_suites(san_cfg, root / "build", ["-Iinc"], 10.0))
            link_cmd = next(cmd for lbl, cmd in recorded if lbl.startswith("build s "))
            for bad_tok in ("-I", "extra/inc", "-D", "FOO=1", "-isystem", "/sys", "-std=c++23"):
                self.assertNotIn(bad_tok, link_cmd)
            self.assertIn("-fsanitize=address", link_cmd)

    def test_parallel_proofs_and_coverage_preserve_order_and_propagate_failure(self) -> None:
        """Parallel proof and coverage workers return deterministic order and surface failures."""
        import subprocess
        from unittest import mock
        from vanguard import coverage_check, proofs

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            smt_dir = root / "verification" / "smt"
            smt_dir.mkdir(parents=True)
            (smt_dir / "a.py").write_text("pass\n", encoding="utf-8")
            (smt_dir / "b.py").write_text("pass\n", encoding="utf-8")
            (root / "vanguard.toml").write_text(
                '[project]\nname = "demo"\n[proofs]\nsmt_dirs = ["verification/smt"]\nworkers = 2\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            tools = {"z3": {"python": sys.executable}}

            def fake_ok(cmd: list[str], *_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with mock.patch.object(proofs, "_run_proof_cmd", side_effect=fake_ok):
                res = proofs.run_smt_proofs(cfg, tools)
            self.assertEqual([r["file"] for r in res], ["verification/smt/a.py", "verification/smt/b.py"])

            def fake_fail(cmd: list[str], *_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
                rc = 1 if cmd[-1].endswith("b.py") else 0
                return subprocess.CompletedProcess(cmd, rc, "", "boom")

            with mock.patch.object(proofs, "_run_proof_cmd", side_effect=fake_fail):
                with self.assertRaises(RuntimeError):
                    proofs.run_smt_proofs(cfg, tools)

            self.assertEqual(coverage_check._resolve_coverage_workers({"workers": 2}), 2)


if __name__ == "__main__":
    unittest.main()
