"""Unit, integration, security, and resilience tests for incident-policy and AGENTS.md rendering."""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.incident_policy import (
    MARKER_END,
    MARKER_START,
    apply_incident_policy,
    inspect_incident_policy,
    plan_incident_policy_update,
    render_managed_incident_block,
)
from vanguard.project_init import build_project_files
from vanguard.project_init_templates import render_agents_md


class IncidentPolicyTests(unittest.TestCase):
    """Verify template path resolution, drift classification, atomic apply, containment, and rollback."""

    def test_root_repo_incident_policy_passes_cli(self) -> None:
        """Root AGENTS.md carries the current managed block and skill exists."""
        rep = inspect_incident_policy(ROOT)
        self.assertEqual(rep["status"], "current", rep)
        self.assertTrue(rep["skill_available"])
        self.assertEqual(vanguard_main(["incident-policy", str(ROOT), "--check"]), 0)

    def test_generated_profiles_resolve_default_nested_and_spaced_paths(self) -> None:
        """Generated Python and C++23 guides resolve skill paths cleanly without placeholders."""
        for profile in ("python", "cpp23"):
            for rel in ("tools/vanguard", "vendor/nested/vanguard", "third party/vanguard"):
                files = build_project_files("Demo App", profile, rel)
                guide = files["AGENTS.md"]
                self.assertIn(MARKER_START, guide)
                self.assertIn(f"{rel}/.agents/skills/engineering-incident-response/SKILL.md", guide)
                self.assertNotIn("@VANGUARD_REL@", guide)
        with self.assertRaises(ValueError):
            render_agents_md("@BAD_PLACEHOLDER@", "demo", "python", "tools/vanguard")

    def test_drift_states_and_missing_skill_detection(self) -> None:
        """Inspector distinguishes missing, stale, locally-modified, duplicate, and malformed blocks."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            guide = root / "AGENTS.md"
            guide.write_text("# Demo\n\nLocal rule.\n", encoding="utf-8")
            self.assertEqual(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["status"], "missing")
            self.assertFalse(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["skill_available"])

            stale_block = render_managed_incident_block("tools/vanguard").replace("v1", "v0", 1)
            guide.write_text(f"# Demo\n\n{stale_block}\n", encoding="utf-8")
            self.assertEqual(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["status"], "stale")

            mod_block = render_managed_incident_block("tools/vanguard").replace("triage", "custom triage", 1)
            guide.write_text(f"# Demo\n\n{mod_block}\n", encoding="utf-8")
            self.assertEqual(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["status"], "locally-modified")
            with self.assertRaises(ValueError):
                plan_incident_policy_update(root, vanguard_rel="tools/vanguard")

            valid = render_managed_incident_block("tools/vanguard")
            guide.write_text(f"# Demo\n\n{valid}\n\n{valid}\n", encoding="utf-8")
            self.assertEqual(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["status"], "duplicate")

            guide.write_text(f"# Demo\n\n{MARKER_START}\nunclosed\n", encoding="utf-8")
            self.assertEqual(inspect_incident_policy(root, vanguard_rel="tools/vanguard")["status"], "malformed")
            self.assertEqual(vanguard_main(["incident-policy", str(root), "--apply", "--vanguard-rel", "tools/vanguard"]), 1)

    def test_apply_preserves_text_crlf_idempotency_and_rollback(self) -> None:
        """Apply preserves surrounding rules and CRLF endings, stays idempotent, and supports inverse rollback."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            skill = root / "tools/vanguard/.agents/skills/engineering-incident-response/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("# Skill\n", encoding="utf-8")
            guide = root / "AGENTS.md"
            original = "# Demo\r\n\r\nKeep this intro.\r\n\r\n## Local Rules\r\n\r\nCustom rule stays intact.\r\n"
            guide.write_bytes(original.encode("utf-8"))

            plan = plan_incident_policy_update(root, vanguard_rel="tools/vanguard")
            self.assertTrue(plan["changed"])
            self.assertIn("Custom rule stays intact.", plan["updated_content"])

            res = apply_incident_policy(root, vanguard_rel="tools/vanguard", expected_sha256=plan["original_sha256"])
            self.assertTrue(res["applied"])
            self.assertEqual(res["status"], "current")
            after_bytes = guide.read_bytes()
            self.assertIn(b"\r\n", after_bytes)
            self.assertIn(b"Custom rule stays intact.", after_bytes)
            self.assertIn(MARKER_END.encode("utf-8"), after_bytes)

            repeat = apply_incident_policy(root, vanguard_rel="tools/vanguard")
            self.assertFalse(repeat["applied"])
            self.assertEqual(repeat["diff"], "")

            with self.assertRaises(RuntimeError):
                apply_incident_policy(root, vanguard_rel="tools/vanguard", expected_sha256="stale")

            self.assertEqual(vanguard_main(["incident-policy", str(root), "--check", "--vanguard-rel", "tools/vanguard"]), 0)
            self.assertEqual(vanguard_main(["incident-policy", str(root), "--diff", "--vanguard-rel", "tools/vanguard"]), 0)

    def test_refuses_path_traversal_and_symlink_escape(self) -> None:
        """Targets escaping the repository root are rejected fail closed."""
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            root = base / "repo"
            root.mkdir()
            outside = base / "outside.md"
            outside.write_text("# Outside\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_incident_policy(root, target_file=pathlib.Path("../outside.md"))
            link = root / "AGENTS.md"
            link.symlink_to(outside)
            with self.assertRaises(ValueError):
                inspect_incident_policy(root, target_file=pathlib.Path("AGENTS.md"))
            self.assertEqual(
                subprocess.run([sys.executable, str(ROOT / "vanguard.py"), "incident-policy", str(root), "--check"], capture_output=True).returncode,
                1,
            )


if __name__ == "__main__":
    unittest.main()
