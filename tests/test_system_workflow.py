"""End-to-end system workflow tests invoking the Vanguard CLI on staged repositories."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLI = ROOT / "vanguard.py"


class SystemWorkflowTests(unittest.TestCase):
    def _stage_project_files(self, root: pathlib.Path) -> None:
        """Create starter source, test, and documentation files for a demo repository."""
        (root / "models").mkdir()
        (root / "app").mkdir()
        (root / "app" / "core.py").write_text(
            '"""Core module.\n\n@satisfies REQ-DEMO-001\n"""\n\n'
            'def greet(name: str) -> str:\n'
            '    """Return a greeting.\n\n    @satisfies REQ-DEMO-001\n    """\n'
            '    return f"Hello, {name}"\n',
            encoding="utf-8",
        )
        (root / "test_core.py").write_text(
            "import unittest\nfrom app.core import greet\n"
            "class CoreTest(unittest.TestCase):\n"
            "    def test_greet(self):\n        self.assertEqual(greet('UK'), 'Hello, UK')\n",
            encoding="utf-8",
        )
        (root / "README.md").write_text(
            "# Demo\n\nThis package checks colour and behaviour with active documentation.\n",
            encoding="utf-8",
        )

    def _stage_project(self, root: pathlib.Path) -> None:
        self._stage_project_files(root)
        (root / "models" / "demo.sysml").write_text(
            "package DemoModel {\n"
            "  doc /* Demo normative model. */\n"
            "  requirement def <'REQ-DEMO-001'> GreetRule {\n"
            "    doc /* Return a greeting for a caller. */\n"
            '    @NormativeRef { \'standard\' = "ISO"; volume = "1"; clause = "1.1"; normType = "shall"; }\n'
            "  }\n"
            "  verification def VerifyGreet {\n"
            "    doc /* Trace greeting requirement to executed unit evidence. */\n"
            "    @VerificationTrace {\n"
            '      requirementId = "REQ-DEMO-001"; subsystem = "Core"; status = "runtime";\n'
            '      targetPhase = "Phase 1"; component = "app/core.py";\n'
            '      smtProof = ""; bmcProof = ""; tlaModel = ""; runtimeTest = "test_core.py";\n'
            '      testCategories = "unit, coverage"; testTargets = "unit_demo, cov_demo";\n'
            "    }\n"
            "  }\n"
            "}\n",
            encoding="utf-8",
        )
        waivers = "\n".join(
            f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Not applicable to minimal demo."\n'
            for cat in (
                "smoke", "integration", "system", "fuzz", "performance",
                "security", "resilience", "usability", "accessibility",
            )
        )
        (root / "vanguard.toml").write_text(
            '[project]\nname = "demo"\n\n'
            '[ste100]\nmarkdown_files = ["README.md"]\nsysml_doc_roots = ["models"]\n'
            'python_roots = ["app"]\nenforce_british_english = true\n\n'
            f'[testing]\nprofile = "library"\n{waivers}\n\n'
            '[[testing.gates]]\nid = "unit_demo"\ncategory = "unit"\n'
            'driver = "python_unittest"\ntargets = ["test_core"]\nmin_tests = 1\n\n'
            '[[testing.gates]]\nid = "cov_demo"\ncategory = "coverage"\n'
            'driver = "python_coverage"\nscope_dirs = ["app"]\ntargets = ["test_core"]\n'
            'min_line_pct = 90.0\nmin_function_pct = 90.0\nmin_branch_pct = 90.0\n',
            encoding="utf-8",
        )

    def test_cli_ste100_and_test_matrix_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            self._stage_project(root)

            ste_proc = subprocess.run(
                [sys.executable, str(CLI), "ste100", str(root)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(ste_proc.returncode, 0, ste_proc.stderr + ste_proc.stdout)

            mat_proc = subprocess.run(
                [sys.executable, str(CLI), "test-matrix", str(root), str(bdir)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(mat_proc.returncode, 0, mat_proc.stderr + mat_proc.stdout)
            report = json.loads((bdir / "verification" / "test_matrix_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(len(report["gates"]), 2)
            self.assertEqual(len(report["waivers"]), 9)

    def test_cli_ste100_rejects_american_english_in_staged_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._stage_project(root)
            (root / "README.md").write_text("# Demo\n\nThis package checks color.\n", encoding="utf-8")  # uk-compat
            proc = subprocess.run(
                [sys.executable, str(CLI), "ste100", str(root)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("british-english", proc.stderr)

    def test_cli_ste100_rejects_non_si_units_in_staged_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._stage_project(root)
            (root / "README.md").write_text("# Demo\n\nCache limit is 512 KiB and timeout is 10 sec.\n", encoding="utf-8")  # si-compat
            proc = subprocess.run(
                [sys.executable, str(CLI), "ste100", str(root)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("non-si-unit", proc.stderr)
            self.assertIn("si-unit-symbol", proc.stderr)

    def _stage_hook_repo(self, root: pathlib.Path) -> None:
        """Initialise a staged Git repository with installed Vanguard hook templates."""
        self._stage_project(root)
        manifest = root / "vanguard.toml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8")
            + '\n[hooks.pre_commit]\ngates = ["ste100", "code-standards"]\n'
            + '[hooks.commit_msg]\ngates = ["commit-report"]\n'
            + '[hooks.pre_push]\ngates = ["test-matrix"]\n'
            + '[code_standards]\npython_roots = ["app"]\n',
            encoding="utf-8",
        )
        subprocess.run(["git", "init", str(root)], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
        tools_dir = root / "tools"
        tools_dir.mkdir()
        (tools_dir / "vanguard").symlink_to(ROOT)
        install = subprocess.run([sys.executable, str(CLI), "install-hooks", str(root)], capture_output=True, text=True, timeout=30)
        self.assertEqual(install.returncode, 0, install.stderr + install.stdout)

    def test_hook_run_and_installed_hook_templates_follow_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._stage_hook_repo(root)
            pre_commit = subprocess.run([str(root / ".git" / "hooks" / "pre-commit")], cwd=root, capture_output=True, text=True, timeout=30)
            self.assertEqual(pre_commit.returncode, 0, pre_commit.stderr + pre_commit.stdout)
            self.assertIn("Running gate: ste100", pre_commit.stdout)
            self.assertIn("Running gate: code-standards", pre_commit.stdout)

            pre_push = subprocess.run([str(root / ".git" / "hooks" / "pre-push")], cwd=root, capture_output=True, text=True, timeout=30)
            self.assertEqual(pre_push.returncode, 0, pre_push.stderr + pre_push.stdout)
            self.assertIn("Running gate: test-matrix", pre_push.stdout)

            msg_file = root / "COMMIT_MSG"
            msg_file.write_text("chore: initial fixture\n", encoding="utf-8")
            commit_msg = subprocess.run([str(root / ".git" / "hooks" / "commit-msg"), str(msg_file)], cwd=root, capture_output=True, text=True, timeout=30)
            self.assertEqual(commit_msg.returncode, 0, commit_msg.stderr + commit_msg.stdout)
            self.assertIn("Running gate: commit-report", commit_msg.stdout)

            (root / "README.md").write_text("# Demo\n\nThis package checks color.\n", encoding="utf-8")  # uk-compat
            failed = subprocess.run([str(root / ".git" / "hooks" / "pre-commit")], cwd=root, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("Running gate: ste100", failed.stdout)
            self.assertNotIn("Running gate: code-standards", failed.stdout)


if __name__ == "__main__":
    unittest.main()
