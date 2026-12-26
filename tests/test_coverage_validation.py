"""Function coverage, branch control-flow, independent reference, and threshold tests."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.coverage_check import meets_coverage_threshold
from vanguard.test_matrix import CANONICAL_TEST_CATEGORIES, run_test_matrix


def _measure(source_files: dict[str, str], test_body: str, scope_dir: str = "pkg") -> dict[str, object]:
    """Run python_coverage against temporary modules and return the raw JSON summary."""
    waivers = "\n".join(
        f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Coverage fixture."\n'
        for cat in CANONICAL_TEST_CATEGORIES
        if cat != "coverage"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for rel, text in source_files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        (root / "t_fixture.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_case(self):\n"
            + "\n".join(f"        {line}" for line in test_body.splitlines())
            + "\n",
            encoding="utf-8",
        )
        (root / "vanguard.toml").write_text(
            f'[testing]\n{waivers}\n[[testing.gates]]\nid = "cov"\ncategory = "coverage"\n'
            f'driver = "python_coverage"\nscope_dirs = ["{scope_dir}"]\ntargets = ["t_fixture"]\n'
            "min_line_pct = 0.0\nmin_function_pct = 0.0\nmin_branch_pct = 0.0\n",
            encoding="utf-8",
        )
        bdir = root / "build"
        run_test_matrix(load_config(root), bdir)
        return json.loads((bdir / "verification" / "python_coverage_summary.json").read_text(encoding="utf-8"))


class FunctionCoverageTests(unittest.TestCase):
    """Verify callable identity tracking without import-time false positives."""

    def test_import_only_first_line_and_repeated_and_partial_calls(self) -> None:
        s_imp = _measure({"pkg/a.py": "def never():\n    return 42\n"}, "import pkg.a")
        self.assertEqual((s_imp["functions_covered"], s_imp["functions_total"]), (0, 1))

        s_rep = _measure({"pkg/a.py": "def f():\n    return 1\n"}, "from pkg.a import f\nassert f() + f() == 2")
        self.assertEqual((s_rep["functions_covered"], s_rep["functions_total"]), (1, 1))

        s_two = _measure(
            {"pkg/a.py": "def one():\n    return 1\ndef two():\n    return 2\n"},
            "from pkg.a import one\nassert one() == 1",
        )
        self.assertEqual((s_two["functions_covered"], s_two["functions_total"]), (1, 2))

    def test_decorated_class_nested_generator_and_coroutine(self) -> None:
        deco = _measure(
            {"helper.py": "def wrap(fn):\n    def inner(*a):\n        return fn(*a)\n    return inner\n",
             "pkg/d.py": "from helper import wrap\n@wrap\ndef target(x):\n    return x + 1\n"},
            "from pkg.d import target\nassert target(2) == 3",
        )
        self.assertEqual((deco["functions_covered"], deco["functions_total"]), (1, 1))

        cls_only = _measure(
            {"pkg/c.py": "class Box:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n"},
            "import pkg.c\nassert pkg.c.Box is not None",
        )
        self.assertEqual((cls_only["functions_covered"], cls_only["functions_total"]), (0, 2))

        nested = _measure(
            {"pkg/n.py": "def outer():\n    def inner():\n        return 7\n    return inner\n"},
            "from pkg.n import outer\nfn = outer()\nassert callable(fn)",
        )
        self.assertEqual((nested["functions_covered"], nested["functions_total"]), (1, 2))

        lazy = _measure(
            {"pkg/g.py": "def gen():\n    yield 1\nasync def coro():\n    return 2\n"},
            "from pkg.g import gen, coro\ng = gen()\nc = coro()\nc.close()\nassert g is not None",
        )
        self.assertEqual((lazy["functions_covered"], lazy["functions_total"]), (0, 2))


class BranchCoverageTests(unittest.TestCase):
    """Verify instruction-level branch tracking across Python control-flow constructs."""

    def test_single_line_if_all_four_outcomes(self) -> None:
        src = {"pkg/b.py": "def check(x):\n    if x: return 1\n    return 0\n"}
        cases = (
            ("import pkg.b", (0, 2)),
            ("from pkg.b import check\nassert check(True) == 1", (1, 2)),
            ("from pkg.b import check\nassert check(False) == 0", (1, 2)),
            ("from pkg.b import check\nassert (check(True), check(False)) == (1, 0)", (2, 2)),
        )
        for body, expected in cases:
            with self.subTest(body=body):
                s = _measure(src, body)
                self.assertEqual((s["branches_covered"], s["branches_total"]), expected)

    def test_if_elif_else_short_circuit_ternary_and_match(self) -> None:
        src = {
            "pkg/ctrl.py": (
                "def ladder(x):\n"
                "    if x == 1:\n        return 'a'\n"
                "    elif x == 2:\n        return 'b'\n"
                "    else:\n        return 'c'\n"
                "def sc(a, b):\n"
                "    return 1 if (a and b) else 0\n"
                "def pat(v):\n"
                "    match v:\n        case 1: return 10\n        case _: return 20\n"
            )
        }
        full = _measure(
            src,
            "from pkg.ctrl import ladder, sc, pat\n"
            "assert [ladder(i) for i in (1, 2, 3)] == ['a', 'b', 'c']\n"
            "assert [sc(False, True), sc(True, False), sc(True, True)] == [0, 0, 1]\n"
            "assert [pat(1), pat(9)] == [10, 20]",
        )
        self.assertEqual(full["branches_covered"], full["branches_total"])
        self.assertGreaterEqual(full["branches_total"], 10)

    def test_loops_break_continue_and_try_except(self) -> None:
        src = {
            "pkg/loops.py": (
                "def sum_pos(xs):\n"
                "    total = 0\n"
                "    for x in xs:\n"
                "        if x < 0:\n            continue\n"
                "        if x == 0:\n            break\n"
                "        total += x\n"
                "    return total\n"
                "def count_down(n):\n"
                "    while n > 0:\n        n -= 1\n    return n\n"
                "def guard_exc(flag):\n"
                "    try:\n"
                "        if flag == 1:\n            raise ValueError('boom')\n"
                "        if flag == 2:\n            raise TypeError('other')\n"
                "        return 'ok'\n"
                "    except ValueError:\n"
                "        return 'err'\n"
            )
        }
        partial = _measure(src, "from pkg.loops import guard_exc\nassert guard_exc(1) == 'err'")
        self.assertLess(partial["branches_covered"], partial["branches_total"])

        full = _measure(
            src,
            "from pkg.loops import sum_pos, count_down, guard_exc\n"
            "assert sum_pos([]) == 0\n"
            "assert sum_pos([-1, 2, 3, 0, 9]) == 5\n"
            "assert sum_pos([1]) == 1\n"
            "assert count_down(0) == 0 and count_down(2) == 0\n"
            "assert guard_exc(1) == 'err' and guard_exc(0) == 'ok'\n"
            "try:\n    guard_exc(2)\nexcept TypeError:\n    pass",
        )
        self.assertEqual(full["branches_covered"], full["branches_total"])


class IndependentCoverageValidationTests(unittest.TestCase):
    """Compare collector raw counts against manually calculated expectations and boundaries."""

    def test_reference_program_matches_manual_counts(self) -> None:
        files = {
            "ref/mod_a.py": "def abs_val(x):\n    if x < 0:\n        return -x\n    return x\n",
            "ref/mod_b.py": "def unused():\n    return 0\n",
        }
        expected = {
            "ref/mod_a.py": {"functions_covered": 1, "functions_total": 1, "branches_covered": 2, "branches_total": 2},
            "ref/mod_b.py": {"functions_covered": 0, "functions_total": 1, "branches_covered": 0, "branches_total": 0},
        }
        summary = _measure(files, "from ref.mod_a import abs_val\nassert (abs_val(-3), abs_val(4)) == (3, 4)", scope_dir="ref")
        per_file = summary["per_file"]
        for rel, exp in expected.items():
            for key, val in exp.items():
                self.assertEqual(per_file[rel][key], val, f"{rel}.{key}")
        self.assertEqual((summary["functions_covered"], summary["functions_total"]), (1, 2))
        self.assertEqual((summary["branches_covered"], summary["branches_total"]), (2, 2))

    def test_exact_decimal_threshold_boundaries(self) -> None:
        rows = (
            (79, 100, 80.0, False, False),
            (80, 100, 80.0, False, True),
            (81, 100, 80.0, False, True),
            (2, 3, 66.67, False, False),
            (2, 3, 66.66, False, True),
            (0, 0, 80.0, False, False),
            (0, 0, 0.0, False, True),
            (0, 0, 65.0, True, True),
        )
        for covered, total, threshold, zero_ok, expected in rows:
            with self.subTest(covered=covered, total=total, threshold=threshold, zero_ok=zero_ok):
                self.assertEqual(
                    meets_coverage_threshold(covered, total, threshold, zero_total_passes=zero_ok),
                    expected,
                )

    def test_python_coverage_internal_helpers_and_settrace_fallback(self) -> None:
        from vanguard import python_coverage as pc

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pkg = root / "mini"
            pkg.mkdir()
            mod = pkg / "m.py"
            mod.write_text("def check(x):\n    if x:\n        return 1\n    return 0\n", encoding="utf-8")
            scoped = pc._index_scoped_files(root, ["mini"])
            fname = str(mod.resolve())
            info = scoped[fname]
            self.assertEqual(len(info["funcs"]), 1)
            self.assertEqual(len(info["branches"]), 1)
            self.assertEqual(pc._build_branch_lookup(info["branches"]), info["branch_lookup"])
            resolve = pc._make_path_resolver(scoped)
            self.assertEqual(resolve(fname), fname)
            self.assertEqual(resolve("/nonexistent/unscoped.py"), "")
            state = {
                "hit_lines": {fname: set()},
                "hit_funcs": {fname: set()},
                "branch_edges": {fname: set()},
                "last_op": {},
            }
            ns: dict[str, object] = {}
            exec(compile(mod.read_text(encoding="utf-8"), fname, "exec"), ns)
            fn = ns["check"]
            tracer = pc._make_tracer(scoped, state)
            sys.settrace(tracer)
            try:
                fn(True)
                fn(False)
            finally:
                sys.settrace(None)
            self.assertIn(("check", 1), state["hit_funcs"][fname])
            self.assertTrue(state["hit_lines"][fname])
            covered, total = pc._count_file_branches(info["branches"], state["branch_edges"][fname])
            self.assertEqual(total, 2)
            self.assertGreaterEqual(covered, 1)
            res = pc._CollectorResult()
            res.addSuccess(unittest.FunctionTestCase(lambda: None))
            summary = pc._build_summary(scoped, state, res)
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["functions_covered"], 1)
            cbs = pc._build_monitoring_callbacks(scoped, state)
            self.assertTrue({"start", "line", "lr", "branch"}.issubset(cbs.keys()))

    def test_coverage_adapter_and_non_clobbering_outputs(self) -> None:
        from vanguard.evidence_schema import check_coverage_providers, normalise_coverage_summary
        from vanguard.test_matrix_drivers import _write_raw_coverage_summary

        norm_ok, issues_ok = normalise_coverage_summary(
            "python",
            {"lines_covered": 2, "lines_total": 3, "functions_covered": 1, "functions_total": 1, "branches_covered": 1, "branches_total": 2},
            {"min_line_pct": 66.66, "min_function_pct": 100.0, "min_branch_pct": 50.0},
        )
        self.assertEqual(issues_ok, [])
        self.assertEqual(norm_ok["result"], "PASS")
        _, issues_bad = normalise_coverage_summary(
            "cpp",
            {"lines_covered": 2, "lines_total": 3},
            {"min_line_pct": 66.67},
        )
        self.assertTrue(any(i.code == "COVERAGE_THRESHOLD_FAILED" for i in issues_bad))
        self.assertTrue(any(i.code == "MISSING_COVERAGE_PROVIDER" for i in check_coverage_providers(["python", "cpp"], {"python": norm_ok})))
        with tempfile.TemporaryDirectory() as tmp:
            bdir = pathlib.Path(tmp)
            p_a = _write_raw_coverage_summary(bdir, {"id": "cov_a"}, {"lines_covered": 5, "lines_total": 5}, "verification/python_coverage_summary.json")
            p_b = _write_raw_coverage_summary(bdir, {"id": "cov_b"}, {"lines_covered": 3, "lines_total": 4}, "verification/python_coverage_summary.json")
            self.assertNotEqual(p_a, p_b)
            self.assertTrue(p_a.is_file() and p_b.is_file())


if __name__ == "__main__":
    unittest.main()
