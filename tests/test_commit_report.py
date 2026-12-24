"""Unit and end-to-end Git tests for Vanguard commit engineering reports."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.commit_report import (
    FileDiffStat,
    classify_commit_changes,
    format_classification_summary,
    parse_exempt_trailer,
    render_diff_profile_svg,
    run_commit_report_check,
    scaffold_commit_report,
    validate_report_text,
)
from vanguard.config import load_config
from vanguard.hooks import install_pre_commit_hook


def _valid_report_markdown(svg_rel: str = "figures/chart.svg") -> str:
    return (
        "# Engineering Report: Scheduler Latency Bound\n\n"
        "## 1. Executive Summary\n\n"
        "This change replaces linear queue polling with an indexed min-heap scheduler to reduce "
        "dispatch latency across high-load worker pools while preserving deterministic ordering "
        "guarantees. Benchmarks confirm a 42% reduction in median tail latency under 100 ms "
        "burst intervals with all verification gates green.\n\n"
        "## 2. Architectural and Behavioural Analysis\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        '    Producer["Task Producer"] --> Heap["Indexed Min-Heap"]\n'
        '    Heap --> Worker["Worker Pool"]\n'
        "```\n\n"
        "```mermaid\n"
        "sequenceDiagram\n"
        "    autonumber\n"
        "    participant P as Producer\n"
        "    participant H as Min-Heap\n"
        "    participant W as Worker\n"
        "    P->>H: Insert task with deadline\n"
        "    H->>W: Pop minimum key\n"
        "```\n\n"
        "## 3. Mathematical and Scientific Formulation\n\n"
        "Insertion and extraction operate in logarithmic time:\n\n"
        "$$\n"
        r"T_{\text{push}}(n) = T_{\text{pop}}(n) = O(\log n), \qquad \Delta L = +42 - 18 = +24" "\n"
        "$$\n\n"
        "Inline bound check: $n \\le 1024$ and total memory remains $S(n) = O(n)$.\n\n"
        "## 4. Quantitative Findings and Visualisations\n\n"
        f"![Latency churn profile]({svg_rel})\n\n"
        "```mermaid\n"
        "xychart-beta\n"
        '    title "Dispatch Latency (ms)"\n'
        '    x-axis ["Before", "After"]\n'
        '    y-axis "Latency ms" 0 --> 100\n'
        "    bar [78, 45]\n"
        "```\n\n"
        "## 5. Verification Evidence\n\n"
        "- Executed unit, integration, and performance suites in 12 s with 128 MB peak `RSS`.\n"
    )


class CommitReportTests(unittest.TestCase):
    def _make_repo(self, root: pathlib.Path, extra_toml: str = "") -> pathlib.Path:
        (root / "vanguard.toml").write_text(
            '[project]\nname = "demo"\n\n[commit_report]\nreport_dir = "docs/reports/commits"\n' + extra_toml,
            encoding="utf-8",
        )
        return root

    def _git(self, cwd: pathlib.Path, *args: str) -> str:
        proc = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout

    def test_classification_hybrid_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(self._make_repo(pathlib.Path(tmp)))

            # Report-only commit is exempt.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("docs/reports/commits/2026-12-23-demo.md", 80, 0)],
                "docs: add engineering report",
            )
            self.assertFalse(res.required)
            self.assertEqual(res.category, "report_only")
            self.assertIn("EXEMPT", format_classification_summary(res))

            # Chore-only paths are exempt even with many lines.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat(".gitignore", 5, 2), FileDiffStat("uv.lock", 120, 40)],
                "chore: update lockfile",
            )
            self.assertFalse(res.required)
            self.assertEqual(res.category, "chore_paths")

            # Small trivial fix without substantive trigger is exempt.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("src/helper.py", 4, 3)],
                "fix: correct off-by-one boundary",
            )
            self.assertFalse(res.required)
            self.assertEqual(res.category, "trivial_fix")

            # Exceeding trivial line threshold requires a report.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("src/helper.py", 12, 8)],
                "fix: rework retry loop",
            )
            self.assertTrue(res.required)
            self.assertEqual(res.category, "substantive")
            self.assertIn("REPORT_REQUIRED", format_classification_summary(res))

            # Exceeding trivial file threshold requires a report.
            res = classify_commit_changes(
                cfg,
                [
                    FileDiffStat("src/a.py", 1, 1),
                    FileDiffStat("src/b.py", 1, 1),
                    FileDiffStat("src/c.py", 1, 1),
                ],
                "refactor: touch three files",
            )
            self.assertTrue(res.required)
            self.assertEqual(res.category, "substantive")

            # Substantive path blocks both trivial and chore prefix exemptions.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("models/sysml/core.sysml", 1, 0)],
                "chore: tweak one model line",
            )
            self.assertTrue(res.required)
            self.assertTrue(res.has_substantive_trigger)

            # Added top-level symbol blocks trivial and chore prefix exemptions.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("src/parser.py", 3, 0, added_symbols=["parse_frame"])],
                "style: add helper function",
            )
            self.assertTrue(res.required)
            self.assertTrue(res.has_substantive_trigger)

            # Conventional chore prefix with <= 40 lines and no triggers is exempt.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("src/parser.py", 20, 15)],
                "style(parser): wrap long expressions",
            )
            self.assertFalse(res.required)
            self.assertEqual(res.category, "chore_prefix")

            # Valid Report-Exempt trailer overrides substantive requirement.
            res = classify_commit_changes(
                cfg,
                [FileDiffStat("models/sysml/core.sysml", 20, 10)],
                "chore: migrate model\n\nReport-Exempt: mechanical identifier rename across modules",
            )
            self.assertFalse(res.required)
            self.assertEqual(res.category, "exempt_trailer")

            # Empty or too-short Report-Exempt trailer fails closed.
            with self.assertRaises(ValueError):
                classify_commit_changes(
                    cfg,
                    [FileDiffStat("models/sysml/core.sysml", 5, 2)],
                    "feat: change model\n\nReport-Exempt: too short",
                )
            self.assertEqual(
                parse_exempt_trailer("Title\nReport-Exempt: valid rationale text", "Report-Exempt"),
                "valid rationale text",
            )
            self.assertIsNone(parse_exempt_trailer("Title without trailer", "Report-Exempt"))

    def test_validation_positive_and_negative_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_repo(pathlib.Path(tmp))
            cfg = load_config(root)
            rep_dir = root / "docs" / "reports" / "commits"
            fig_dir = rep_dir / "figures"
            fig_dir.mkdir(parents=True)
            svg_file = fig_dir / "chart.svg"
            svg_file.write_text(render_diff_profile_svg("Demo", [("src", 2, 10, 4)]), encoding="utf-8")
            rep_path = rep_dir / "2026-12-23-demo.md"

            # Valid complete scientific report passes.
            ok_text = _valid_report_markdown("figures/chart.svg")
            res = validate_report_text(ok_text, rep_path, cfg)
            self.assertTrue(res.passed, res.errors)
            self.assertTrue(res.executive_summary_first)
            self.assertGreaterEqual(res.visual_count, 4)
            self.assertGreaterEqual(res.math_block_count, 2)

            # Inline SVG without external file also validates.
            inline_svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect x="0" y="0" width="10" height="10"/></svg>'
            inline_text = ok_text.replace("![Latency churn profile](figures/chart.svg)", inline_svg)
            self.assertTrue(validate_report_text(inline_text, rep_path, cfg).passed)

            # Empty inline SVG fails closed.
            bad_svg_text = ok_text.replace(
                "![Latency churn profile](figures/chart.svg)",
                '<svg xmlns="http://www.w3.org/2000/svg"></svg>',
            )
            res_svg = validate_report_text(bad_svg_text, rep_path, cfg)
            self.assertFalse(res_svg.passed)
            self.assertTrue(any("no geometric plot primitives" in e for e in res_svg.errors))

            # Executive Summary not first fails.
            reordered = ok_text.replace(
                "## 1. Executive Summary", "## 1. Context"
            )
            res_exec = validate_report_text(reordered, rep_path, cfg)
            self.assertFalse(res_exec.passed)
            self.assertFalse(res_exec.executive_summary_first)

            # Executive Summary too short fails.
            short_exec = ok_text.replace(
                "This change replaces linear queue polling with an indexed min-heap scheduler to reduce "
                "dispatch latency across high-load worker pools while preserving deterministic ordering "
                "guarantees. Benchmarks confirm a 42% reduction in median tail latency under 100 ms "
                "burst intervals with all verification gates green.",
                "Short summary text.",
            )
            res_short = validate_report_text(short_exec, rep_path, cfg)
            self.assertFalse(res_short.passed)
            self.assertTrue(any("Executive Summary has" in e for e in res_short.errors))

            # Missing local figure file and path traversal fail closed.
            res_missing = validate_report_text(
                ok_text.replace("figures/chart.svg", "figures/missing.svg"), rep_path, cfg
            )
            self.assertFalse(res_missing.passed)
            self.assertTrue(any("missing local figure file" in e for e in res_missing.errors))

            res_escape = validate_report_text(
                ok_text.replace("figures/chart.svg", "../../../../../etc/passwd"), rep_path, cfg
            )
            self.assertFalse(res_escape.passed)
            self.assertTrue(any("escapes repository root" in e for e in res_escape.errors))

            # Unrecognised or empty Mermaid diagram fails.
            res_mermaid = validate_report_text(
                ok_text.replace("flowchart LR", "unknownChart"), rep_path, cfg
            )
            self.assertFalse(res_mermaid.passed)
            self.assertTrue(any("unrecognised Mermaid" in e for e in res_mermaid.errors))

            res_empty_mermaid = validate_report_text(
                ok_text + "\n```mermaid\n%% comment only\n```\n", rep_path, cfg
            )
            self.assertFalse(res_empty_mermaid.passed)
            self.assertTrue(any("empty Mermaid" in e for e in res_empty_mermaid.errors))

            # Missing mathematical expression fails.
            no_math = ok_text.replace("$$", "").replace("$", "")
            no_math = no_math.replace(r"\text{push}", "push")
            res_math = validate_report_text(no_math, rep_path, cfg)
            self.assertFalse(res_math.passed)
            self.assertTrue(any("LaTeX mathematical" in e for e in res_math.errors))

            # Placeholder token fails.
            res_ph = validate_report_text(ok_text + "\n<!-- FILL: pending -->\n", rep_path, cfg)
            self.assertFalse(res_ph.passed)
            self.assertTrue(any("unresolved placeholder" in e for e in res_ph.errors))

            # Missing quantitative chart fails when chart figure and xychart are both removed.
            no_chart = (
                ok_text.replace("![Latency churn profile](figures/chart.svg)\n\n", "")
                .replace("xychart-beta", "flowchart TD")
                .replace('    x-axis ["Before", "After"]\n', "    A --> B\n")
                .replace('    y-axis "Latency ms" 0 --> 100\n', "")
                .replace("    bar [78, 45]\n", "")
            )
            res_chart = validate_report_text(no_chart, rep_path, cfg)
            self.assertFalse(res_chart.passed)
            self.assertTrue(any("quantitative chart" in e for e in res_chart.errors))

            # American English and non-SI units in prose fail while code/math are ignored.
            bad_style = ok_text + "\nThe color budget is 10 sec and 512 KiB.\n"  # uk-compat si-compat
            res_style = validate_report_text(bad_style, rep_path, cfg)
            self.assertFalse(res_style.passed)
            self.assertTrue(any("british-english" in e for e in res_style.errors))
            self.assertTrue(any("non-si-unit" in e or "si-unit-symbol" in e for e in res_style.errors))

            # No headings at all fails cleanly.
            self.assertFalse(validate_report_text("plain text only", rep_path, cfg).passed)

            # Missing report file fails cleanly via run_commit_report_check.
            self.assertEqual(run_commit_report_check(cfg, report_file=pathlib.Path("nonexistent.md")), 1)

            # ISO date-only prefix checks reject missing dates, time components, invalid dates, and mismatches.
            for bad_name, expected_fragment in (
                ("demo.md", "ISO 8601 date prefix"),
                ("2026-12-23T16:59:56-demo.md", "ISO 8601 date prefix"),
                ("2026-12-23T165956-demo.md", "ISO 8601 date prefix"),
                ("2026-12-23-16-59-demo.md", "exclude time components"),
                ("2026-12-23-165956-demo.md", "exclude time components"),
                ("2026-02-30-demo.md", "invalid ISO calendar date"),
            ):
                bad_res = validate_report_text(ok_text, rep_dir / bad_name, cfg)
                self.assertFalse(bad_res.passed, bad_name)
                self.assertTrue(
                    any(expected_fragment in e for e in bad_res.errors),
                    f"{bad_name}: {bad_res.errors}",
                )

            mismatch_res = validate_report_text(ok_text, rep_path, cfg, expected_date="2026-12-24")
            self.assertFalse(mismatch_res.passed)
            self.assertTrue(any("does not match expected ISO date" in e for e in mismatch_res.errors))

    def test_scaffold_and_svg_well_formedness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_repo(pathlib.Path(tmp))
            self._git(root, "init")
            self._git(root, "config", "user.email", "test@example.com")
            self._git(root, "config", "user.name", "Test Author")
            (root / "src").mkdir()
            (root / "src" / "engine.py").write_text(
                "\n".join(f"def fn_{i}():\n    return {i}" for i in range(10)) + "\n",
                encoding="utf-8",
            )
            self._git(root, "add", "src/engine.py", "vanguard.toml")

            bdir = root / "build"
            (bdir / "verification").mkdir(parents=True)
            (bdir / "coverage").mkdir(parents=True)
            (bdir / "verification" / "test_matrix_report.json").write_text(
                json.dumps({"status": "PASS", "gates": [{"id": "unit"}]}),
                encoding="utf-8",
            )
            (bdir / "coverage" / "coverage_summary.json").write_text(
                json.dumps({"line_pct": 95.0, "function_pct": 100.0, "branch_pct": 90.0}),
                encoding="utf-8",
            )
            (bdir / "verification" / "sysml_verify_report.json").write_text(
                json.dumps({"status": "PASS", "requirements_count": 12}),
                encoding="utf-8",
            )

            cfg = load_config(root)
            md_path, svg_path = scaffold_commit_report(cfg, build_dir=bdir, staged=True, slug="engine-core")
            self.assertTrue(md_path.is_file())
            self.assertTrue(svg_path.is_file())
            svg_root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
            self.assertTrue(svg_root.tag.endswith("svg"))
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Test matrix status: `PASS`", md_text)
            self.assertIn("Coverage: line `95.0%`", md_text)
            self.assertIn("`sysml-verify`: `PASS`", md_text)
            self.assertIn("<!-- FILL:", md_text)

            # Overwrite guard rejects duplicate scaffold unless force=True.
            with self.assertRaises(RuntimeError):
                scaffold_commit_report(cfg, build_dir=bdir, staged=True, slug="engine-core")
            scaffold_commit_report(cfg, build_dir=bdir, staged=True, slug="engine-core", force=True)

    def test_end_to_end_git_workflow_and_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_repo(pathlib.Path(tmp))
            self._git(root, "init")
            self._git(root, "config", "user.email", "test@example.com")
            self._git(root, "config", "user.name", "Test Author")

            # Install hooks installs pre-commit, commit-msg, and pre-push with +x mode.
            self.assertEqual(install_pre_commit_hook(root), 0)
            for hook_name in ("pre-commit", "commit-msg", "pre-push"):
                hook_path = root / ".git" / "hooks" / hook_name
                self.assertTrue(hook_path.is_file())
                self.assertTrue(hook_path.stat().st_mode & stat.S_IXUSR)

            # Stage a substantive change with no report -> CLI fails.
            (root / "src").mkdir()
            (root / "src" / "sched.py").write_text(
                "\n".join(f"def task_{i}():\n    return {i}" for i in range(12)) + "\n",
                encoding="utf-8",
            )
            self._git(root, "add", "vanguard.toml", "src/sched.py")
            msg_file = root / "COMMIT_MSG"
            msg_file.write_text("feat: add indexed min-heap scheduler\n", encoding="utf-8")
            self.assertEqual(
                vanguard_main(["commit-report", str(root), "--staged", "--commit-msg-file", str(msg_file)]),
                1,
            )
            self.assertEqual(
                vanguard_main(["hook-run", "commit-msg", str(root), "--commit-msg-file", str(msg_file)]),
                1,
            )

            # Valid Report-Exempt trailer passes staged check.
            msg_exempt = root / "COMMIT_MSG_EXEMPT"
            msg_exempt.write_text(
                "feat: bootstrap repo\n\nReport-Exempt: initial repository fixture setup\n",
                encoding="utf-8",
            )
            self.assertEqual(
                vanguard_main(["commit-report", str(root), "--staged", "--commit-msg-file", str(msg_exempt)]),
                0,
            )
            self.assertEqual(
                vanguard_main(["hook-run", "commit-msg", str(root), "--commit-msg-file", str(msg_exempt)]),
                0,
            )

            # Add valid report + SVG figure -> stale date fails staged check; today's ISO date passes.
            rep_dir = root / "docs" / "reports" / "commits"
            fig_dir = rep_dir / "figures"
            fig_dir.mkdir(parents=True)
            (fig_dir / "chart.svg").write_text(
                render_diff_profile_svg("Scheduler", [("src", 1, 24, 0)]),
                encoding="utf-8",
            )
            stale_file = rep_dir / "2020-01-01-scheduler.md"
            stale_file.write_text(_valid_report_markdown("figures/chart.svg"), encoding="utf-8")
            self._git(root, "add", str(rep_dir))
            self.assertEqual(
                vanguard_main([
                    "commit-report",
                    str(root),
                    "--staged",
                    "--commit-msg-file",
                    str(msg_file),
                ]),
                1,
            )
            self._git(root, "rm", "-f", str(stale_file))
            today_iso = dt.date.today().isoformat()
            rep_file = rep_dir / f"{today_iso}-scheduler.md"
            rep_file.write_text(_valid_report_markdown("figures/chart.svg"), encoding="utf-8")
            self._git(root, "add", str(rep_file))
            json_out = root / "verdict.json"
            self.assertEqual(
                vanguard_main([
                    "commit-report",
                    str(root),
                    "--staged",
                    "--commit-msg-file",
                    str(msg_file),
                    "--json-out",
                    str(json_out),
                ]),
                0,
            )
            self.assertEqual(
                vanguard_main(["hook-run", "commit-msg", str(root), "--commit-msg-file", str(msg_file)]),
                0,
            )
            verdict = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(verdict["status"], "PASS")

            # Commit and verify --rev HEAD and --range work cleanly.
            self._git(root, "commit", "--no-verify", "-m", "feat: add indexed min-heap scheduler")
            self.assertEqual(vanguard_main(["commit-report", str(root), "--rev", "HEAD"]), 0)

            # Second commit: trivial fix passes without report.
            (root / "src" / "sched.py").write_text(
                (root / "src" / "sched.py").read_text(encoding="utf-8") + "# tiny comment\n",
                encoding="utf-8",
            )
            self._git(root, "add", "src/sched.py")
            self._git(root, "commit", "--no-verify", "-m", "fix: add comment")
            self.assertEqual(vanguard_main(["commit-report", str(root), "--rev", "HEAD"]), 0)
            self.assertEqual(vanguard_main(["commit-report", str(root), "--range", "HEAD~1..HEAD"]), 0)

            # CLI --init generates report and SVG chart cleanly.
            self.assertEqual(
                vanguard_main(["commit-report", str(root), "--init", "--rev", "HEAD", "--slug", "cli-init"]),
                0,
            )
            matches = list(rep_dir.glob("*-cli-init.md"))
            self.assertEqual(len(matches), 1)
            self.assertEqual(vanguard_main(["commit-report", str(root), "--report-file", str(rep_file)]), 0)


if __name__ == "__main__":
    unittest.main()
