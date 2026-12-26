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


if __name__ == "__main__":
    unittest.main()
