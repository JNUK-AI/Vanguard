"""Unit and performance tests for advisory change-impact analysis and unresolved-edge fallback."""

from __future__ import annotations

import pathlib
import time
import unittest

from vanguard.change_impact import map_diff_to_obligations, parse_changed_paths
from vanguard.config import load_config

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class ChangeImpactTests(unittest.TestCase):
    """Verify explained edges, renames, advisory mode, and full fallback on unresolved edges."""

    def test_explained_edges_and_full_fallback(self) -> None:
        """Unresolved or global config diffs force full applicable gate fallback."""
        cfg = load_config(REPO_ROOT)
        t0 = time.monotonic()
        res_model = map_diff_to_obligations(cfg, ["models/sysml/vanguard_requirements.sysml"])
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        self.assertTrue(res_model["advisory_only"])
        self.assertTrue(res_model["edges"])
        self.assertFalse(res_model["unresolved_edge_detected"])
        self.assertLessEqual(elapsed_ms, 1000.0)

        res_unknown = map_diff_to_obligations(cfg, ["mystery/file.bin"])
        self.assertTrue(res_unknown["unresolved_edge_detected"])
        self.assertTrue(res_unknown["full_fallback_applied"])
        self.assertEqual(len(res_unknown["selected_gates"]), len(cfg.testing["gates"]))

        res_cfg = map_diff_to_obligations(cfg, ["vanguard.toml"])
        self.assertTrue(res_cfg["full_fallback_applied"])

        parsed = parse_changed_paths(["old/a.py -> new/b.py", "./tests/x.py"])
        self.assertEqual(parsed, ["old/a.py", "new/b.py", "tests/x.py"])


if __name__ == "__main__":
    unittest.main()
