"""Unit and integration tests for opt-in consumer portfolio comparisons and overlay isolation."""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from vanguard.consumer_portfolio import (
    classify_finding_deltas,
    run_consumer_check_cli,
    run_overlay_comparison,
    verify_gitlink_unchanged,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class ConsumerPortfolioTests(unittest.TestCase):
    """Verify disposable overlay snapshots, gitlink preservation, and finding classification."""

    def test_cpp_consumer_overlay_and_synthetic_segregation(self) -> None:
        """Compare pinned versus candidate findings without mutating consumer worktrees."""
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            cpp_repo = base / "synth_cpp"
            cpp_repo.mkdir()
            (cpp_repo / "main.cpp").write_text("int main() { return 0; }\n", encoding="utf-8")
            before_bytes = (cpp_repo / "main.cpp").read_bytes()
            manifest = base / "consumers.toml"
            manifest.write_text(
                f'[[consumers]]\nid = "self_py"\npath = "{REPO_ROOT}"\nprofile = "python"\nsynthetic = false\n\n'
                f'[[consumers]]\nid = "cpp_synth"\npath = "{cpp_repo}"\nprofile = "cpp23"\nsynthetic = true\n\n'
                f'[[consumers]]\nid = "missing_repo"\npath = "{base / "absent"}"\nprofile = "cpp23"\n',
                encoding="utf-8",
            )

            def _runner(_snap: pathlib.Path, mode: str, consumer: dict[str, object]) -> tuple[str, list[dict[str, object]]]:
                if consumer["id"] == "cpp_synth" and mode == "candidate":
                    return "ok", [{"rule_id": "MISRA-M23-040", "file": "main.cpp", "line": 1}]
                return "ok", []

            ok, errors, summary = run_overlay_comparison(manifest, runner=_runner)
            self.assertTrue(ok, errors)
            self.assertFalse(summary["overlay_is_consumer_release"])
            self.assertEqual(summary["unavailable_count"], 1)
            self.assertEqual(len(summary["synthetic_results"]), 1)
            self.assertEqual(len(summary["operational_results"]), 2)
            self.assertEqual(summary["synthetic_results"][0]["deltas"]["new"][0]["rule_id"], "MISRA-M23-040")
            self.assertEqual((cpp_repo / "main.cpp").read_bytes(), before_bytes)
            self.assertEqual(run_consumer_check_cli(REPO_ROOT, manifest), 0)

    def test_incompatible_overlay_and_delta_classification(self) -> None:
        """Incompatible overlays exit non-zero and duplicate findings classify cleanly."""
        deltas = classify_finding_deltas(
            [{"rule_id": "R1", "file": "a.py", "line": 2}, {"rule_id": "R2", "file": "b.py", "line": 3}],
            [{"rule_id": "R1", "file": "a.py", "line": 2}, {"rule_id": "R3", "file": "c.py", "line": 4}],
        )
        self.assertEqual([d["rule_id"] for d in deltas["new"]], ["R3"])
        self.assertEqual([d["rule_id"] for d in deltas["resolved"]], ["R2"])
        self.assertEqual([d["rule_id"] for d in deltas["unchanged"]], ["R1"])
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            repo = base / "repo"
            repo.mkdir()
            (repo / "x.txt").write_text("ok\n", encoding="utf-8")
            manifest = base / "consumers.toml"
            manifest.write_text(f'[[consumers]]\nid = "c1"\npath = "{repo}"\nprofile = "cpp23"\n', encoding="utf-8")
            ok, errs, _ = run_overlay_comparison(manifest, runner=lambda _s, _m, _c: ("incompatible", []))
            self.assertFalse(ok)
            self.assertTrue(any("incompatible" in e for e in errs))
            self.assertFalse(verify_gitlink_unchanged(repo, "BAD_HASH"))


if __name__ == "__main__":
    unittest.main()
