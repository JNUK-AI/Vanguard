"""Structural discovery and front-matter validation tests across all 15 Vanguard agent skills."""

from __future__ import annotations

import pathlib
import re
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED_SKILLS: frozenset[str] = frozenset({
    "greenfield-requirements-capture",
    "feature-requirements-capture",
    "verification-environment-provisioning",
    "verification-environment-diagnosis",
    "toolchain-upgrade-assessment",
    "reproducibility-assessment",
    "defect-escape-analysis",
    "verification-rule-development",
    "verification-integrity-review",
    "regression-corpus-maintenance",
    "post-release-assessment",
    "cross-project-validation",
    "change-impact-analysis",
    "assurance-debt-review",
    "release-assurance-review",
})

REQUIRED_NEW_SKILL_SECTIONS: tuple[str, ...] = (
    "## Trigger",
    "## Exclusions",
    "## Input Checklist",
    "## Stages",
    "## Stop Conditions",
    "## Output Schema",
    "## Examples",
)


def _parse_front_matter(text: str) -> dict[str, str]:
    """Parse minimal YAML front matter delimited by leading --- lines."""
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip()
    return fields


class AgentSkillDiscoveryTests(unittest.TestCase):
    """Validate all 15 agent skills carry valid front matter, headings, and offline independence."""

    def test_all_fifteen_skills_present_and_well_formed(self) -> None:
        """Every expected SKILL.md exists, declares matching name/description, and stays runtime-free."""
        skills_dir = REPO_ROOT / ".agents" / "skills"
        found = {p.name for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()}
        self.assertEqual(found, EXPECTED_SKILLS)
        for name in sorted(EXPECTED_SKILLS):
            text = (skills_dir / name / "SKILL.md").read_text(encoding="utf-8")
            fm = _parse_front_matter(text)
            self.assertEqual(fm.get("name"), name, f"{name}: front-matter name mismatch")
            self.assertTrue(fm.get("description"), f"{name}: missing description")
            self.assertIn("# ", text, f"{name}: missing top-level heading")
            self.assertNotIn("import vanguard", text, f"{name}: must not depend on agent runtime imports")
            if name not in {"greenfield-requirements-capture", "feature-requirements-capture"}:
                for heading in REQUIRED_NEW_SKILL_SECTIONS:
                    self.assertIn(heading, text, f"{name}: missing required heading '{heading}'")
                self.assertIn("Positive example:", text, f"{name}: missing Positive example")
                self.assertIn("Failure example:", text, f"{name}: missing Failure example")


if __name__ == "__main__":
    unittest.main()
