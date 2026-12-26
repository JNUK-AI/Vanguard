"""Portability, Unicode/space path, determinism, and unavailable-RSS tests."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.test_matrix import CANONICAL_TEST_CATEGORIES, run_test_matrix
from vanguard.test_matrix_runtime import _validate_gate_budgets, compute_source_digest


def _waivers_except(*kept: str) -> str:
    kept_set = set(kept)
    return "\n".join(
        f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Portability fixture."\n'
        for cat in CANONICAL_TEST_CATEGORIES
        if cat not in kept_set
    )


def _build_canonical_fixture(base: pathlib.Path, files_order: list[tuple[str, str]], run_id: str, elapsed: float) -> dict[str, object]:
    """Build a complete self-contained v2 release bundle inside base for determinism tests."""
    import json

    from vanguard.evidence_identity import compute_expected_context, create_run_manifest, finalise_run_manifest
    from vanguard.release_assurance import build_release_bundle

    base.mkdir(parents=True, exist_ok=True)
    for name, content in files_order:
        (base / name).write_text(content, encoding="utf-8")
    (base / "vanguard.toml").write_text(
        f'[project]\nname = "demo"\n[testing]\n{_waivers_except("smoke")}\n'
        '[[testing.gates]]\nid = "s"\ncategory = "smoke"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\n',
        encoding="utf-8",
    )
    cfg = load_config(base)
    bdir = base / "build"
    ver = bdir / "verification"
    ver.mkdir(parents=True, exist_ok=True)
    ctx = compute_expected_context(cfg, bdir)
    man = create_run_manifest(bdir, cfg, run_id=run_id)
    m_path = ver / "test_matrix_report.json"
    m_path.write_text(
        json.dumps({
            "status": "PASS", "profile": "full", "run_id": run_id, "build_context": ctx,
            "waivers": [{"category": c, "rationale": "Portability fixture."} for c in CANONICAL_TEST_CATEGORIES if c != "smoke"],
            "gates": [{"id": "s", "category": "smoke", "driver": "command", "status": "PASS", "tests_run": 0, "seconds": elapsed, "max_rss_kb": 1000}],
        }),
        encoding="utf-8",
    )
    c_path = ver / "python_coverage_summary.json"
    c_path.write_text(json.dumps({"lines_covered": 1, "lines_total": 1, "meets_thresholds": True}), encoding="utf-8")
    finalise_run_manifest(bdir, man, {m_path.name: m_path, c_path.name: c_path}, status="COMPLETE", post_source_digest=ctx["source_digest"])
    ev = {
        "traceability": {"status": "PASS", "orphans": 0},
        "formal_verification": {"status": "PASS", "failed": 0, "inconclusive": 0},
        "negative_fixtures": {"status": "PASS", "unexpected_passes": 0},
    }
    return build_release_bundle(cfg, bdir, verification_evidence=ev)


class PortabilityAndReproducibilityTests(unittest.TestCase):
    """Verify path handling, deterministic ordering, and unavailable-RSS behaviour."""

    def test_spaces_and_unicode_paths_across_matrix_and_digest(self) -> None:
        with tempfile.TemporaryDirectory(prefix="vanguard sp\u00e9c ") as tmp:
            root = pathlib.Path(tmp) / "pr\u00f6ject dir"
            pkg = root / "pkg"
            pkg.mkdir(parents=True)
            (pkg / "math_m\u00f6d.py").write_text("def inc(x):\n    if x > 0:\n        return x + 1\n    return 0\n", encoding="utf-8")
            (root / "t_uni.py").write_text(
                "import importlib, unittest\n"
                "m = importlib.import_module('pkg.math_m\u00f6d')\n"
                "class T(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertEqual((m.inc(2), m.inc(0)), (3, 0))\n",
                encoding="utf-8",
            )
            (root / "vanguard.toml").write_text(
                f'[testing]\n{_waivers_except("coverage")}\n'
                '[[testing.gates]]\nid = "cov"\ncategory = "coverage"\ndriver = "python_coverage"\n'
                'scope_dirs = ["pkg"]\ntargets = ["t_uni"]\nmin_line_pct = 100.0\nmin_function_pct = 100.0\nmin_branch_pct = 100.0\n',
                encoding="utf-8",
            )
            rep = run_test_matrix(load_config(root), root / "b dir")
            self.assertEqual(rep["status"], "PASS")
            digest_a = compute_source_digest(root)
            digest_b = compute_source_digest(root)
            self.assertEqual(digest_a, digest_b)

    def test_repeated_runs_yield_equivalent_reports_modulo_volatile_fields(self) -> None:
        def _strip_volatile(report: dict[str, object]) -> dict[str, object]:
            clean = dict(report)
            gates = []
            for gate in report["gates"]:  # type: ignore[index]
                entry = dict(gate)
                entry.pop("seconds", None)
                entry.pop("max_rss_kb", None)
                gates.append(entry)
            clean["gates"] = gates
            return clean

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(
                f'[testing]\n{_waivers_except("smoke", "unit")}\n'
                '[[testing.gates]]\nid = "s"\ncategory = "smoke"\ndriver = "command"\ncmd = ["{python}", "-c", "pass"]\n'
                '[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "command"\n'
                'cmd = ["{python}", "-c", "print(\'RAN=2\')"]\ntests_run_regex = "RAN=(\\\\d+)"\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            first = _strip_volatile(run_test_matrix(cfg))
            second = _strip_volatile(run_test_matrix(cfg))
            self.assertEqual(first, second)

    def test_unavailable_rss_fails_closed_when_budget_configured(self) -> None:
        gate_budget = {"id": "g", "max_rss_kb": 100}
        with self.assertRaisesRegex(RuntimeError, "peak RSS measurement is unavailable"):
            _validate_gate_budgets(gate_budget, 0.1, None)
        _validate_gate_budgets(gate_budget, 0.1, 0)
        _validate_gate_budgets({"id": "g"}, 0.1, None)

    def test_canonical_bundles_match_across_independent_roots_and_interruption_blocks(self) -> None:
        import json

        from vanguard.evidence_identity import create_run_manifest, split_canonical_bundle, write_execution_record
        from vanguard.release_assurance import evaluate_release_readiness

        with tempfile.TemporaryDirectory() as tmp:
            root_a = pathlib.Path(tmp) / "root_a"
            root_b = pathlib.Path(tmp) / "root_b"
            bundle_a = _build_canonical_fixture(root_a, [("a.py", "A=1\n"), ("b.py", "B=2\n")], "run-A", 0.1)
            bundle_b = _build_canonical_fixture(root_b, [("b.py", "B=2\n"), ("a.py", "A=1\n")], "run-B", 2.9)
            canon_a, exec_a = split_canonical_bundle(bundle_a)
            canon_b, exec_b = split_canonical_bundle(bundle_b)
            self.assertEqual(json.dumps(canon_a, sort_keys=True), json.dumps(canon_b, sort_keys=True))
            self.assertNotEqual(exec_a["volatile_fields"], exec_b["volatile_fields"])
            rec_path = write_execution_record(exec_a, root_a / "build" / "verification" / "execution_record.json")
            self.assertTrue(rec_path.is_file())
            cfg_a = load_config(root_a)
            create_run_manifest(root_a / "build", cfg_a, run_id="run-interrupted")
            ok, blockers = evaluate_release_readiness(bundle_a, config=cfg_a, build_dir=root_a / "build")
            self.assertFalse(ok)
            self.assertTrue(any("RUN_MANIFEST_MISMATCH" in b for b in blockers))


if __name__ == "__main__":
    unittest.main()
