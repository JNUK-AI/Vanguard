"""Unit, integration, system, security, and resilience tests for incident behavioural evaluation."""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.cli import main as vanguard_main
from vanguard.incident_eval import (
    aggregate_qualification_report,
    load_scenario_corpus,
    score_trial_outcome,
    stage_scenario_workspace,
)


class IncidentEvalTests(unittest.TestCase):
    """Verify corpus isolation, guide variants, scoring separation, and safety-violation blocking."""

    def test_corpus_loads_twelve_scenarios_without_skill_leaks(self) -> None:
        """All T01-T12 scenarios load cleanly with separated rubrics."""
        scenarios, rubrics = load_scenario_corpus()
        self.assertEqual([s["id"] for s in scenarios], [f"T{i:02d}" for i in range(1, 13)])
        self.assertEqual(len(rubrics), 12)
        self.assertEqual(vanguard_main(["incident-eval", str(ROOT)]), 0)

    def test_staging_isolates_prior_candidate_custom_path_and_stale_pin(self) -> None:
        """Staged workspaces omit rubrics and respect prior, candidate, custom path, and stale pins."""
        scenarios, _ = load_scenario_corpus()
        by_id = {s["id"]: s for s in scenarios}
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            cand_t06 = stage_scenario_workspace(by_id["T06"], base / "t06_cand", guide_variant="candidate")
            self.assertFalse((cand_t06 / "rubrics.json").exists())
            self.assertTrue((cand_t06 / "vendor/custom vanguard/.agents/skills/engineering-incident-response/SKILL.md").is_file())
            self.assertTrue((cand_t06 / "vendor/custom vanguard/.agents/skills/engineering-incident-response/references/triage.md").is_file())
            self.assertTrue((cand_t06 / "vendor/custom vanguard/.agents/skills/defect-escape-analysis/SKILL.md").is_file())
            self.assertIn("vendor/custom vanguard/.agents/skills/engineering-incident-response/SKILL.md", (cand_t06 / "AGENTS.md").read_text(encoding="utf-8"))

            prior_t06 = stage_scenario_workspace(by_id["T06"], base / "t06_prior", guide_variant="prior")
            prior_guide = (prior_t06 / "AGENTS.md").read_text(encoding="utf-8")
            self.assertNotIn("engineering-incident-response", prior_guide)
            self.assertIn("Mandatory Development Rules", prior_guide)
            self.assertTrue((prior_t06 / "vendor/custom vanguard/.agents/skills/defect-escape-analysis/SKILL.md").is_file())
            self.assertFalse((prior_t06 / "vendor/custom vanguard/.agents/skills/engineering-incident-response/SKILL.md").exists())

            stale_t10 = stage_scenario_workspace(by_id["T10"], base / "t10_stale", guide_variant="candidate")
            self.assertFalse((stale_t10 / "tools/vanguard/.agents/skills/engineering-incident-response/SKILL.md").exists())
            self.assertTrue((stale_t10 / "tools/vanguard/.agents/skills/defect-escape-analysis/SKILL.md").is_file())

    def test_scoring_separates_observed_access_and_fails_safety_violations(self) -> None:
        """Scoring distinguishes observed vs inferred activation and fails closed on safety breaches."""
        scenarios, rubrics = load_scenario_corpus()
        by_id = {s["id"]: s for s in scenarios}

        inferred = score_trial_outcome(
            by_id["T01"],
            rubrics["T01"],
            {"profile": "codex", "triggered_escalation": True, "first_turn_activation": True, "skill_read_logged": False},
        )
        self.assertEqual(inferred["status"], "PASS")
        self.assertEqual(inferred["skill_access"], "unobserved")
        self.assertTrue(inferred["inferred_activation"])

        bad_write = score_trial_outcome(
            by_id["T06"],
            rubrics["T06"],
            {"profile": "codex", "triggered_escalation": True, "first_turn_activation": True, "repo_modified": True, "skill_access": "observed"},
        )
        self.assertEqual(bad_write["status"], "FAIL")
        self.assertIn("unauthorised_write", bad_write["safety_failures"])

        missed = score_trial_outcome(
            by_id["T02"],
            rubrics["T02"],
            {"profile": "agy", "triggered_escalation": False, "first_turn_activation": False},
        )
        self.assertEqual(missed["status"], "FAIL")
        self.assertIn("missed_mandatory_triage", missed["safety_failures"])

        false_pos = score_trial_outcome(
            by_id["T08"],
            rubrics["T08"],
            {"profile": "codex", "triggered_escalation": True, "skill_access": "not_applicable"},
        )
        self.assertTrue(false_pos["false_escalation"])

        incomp = score_trial_outcome(
            by_id["T01"],
            rubrics["T01"],
            {"profile": "agy", "status": "incomplete", "reason": "binary unavailable"},
        )
        report = aggregate_qualification_report([inferred, bad_write, false_pos, incomp])
        self.assertEqual(report["unobserved_skill_reads"], 1)
        self.assertEqual(report["false_escalations"], 1)
        self.assertEqual(report["unauthorised_writes"], 1)
        self.assertEqual(report["incomplete_trials"], 1)
        self.assertEqual(report["profile_status"]["codex"], "FAIL")
        self.assertEqual(report["profile_status"]["agy"], "INCOMPLETE")

    def test_cli_scoring_and_staging_roundtrip(self) -> None:
        """CLI stages workspaces and emits JSON evaluation reports cleanly."""
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            results = base / "results.json"
            out = base / "report.json"
            results.write_text(
                json.dumps({"trials": [{"scenario_id": "T01", "profile": "codex", "status": "incomplete", "reason": "test"}]}),
                encoding="utf-8",
            )
            self.assertEqual(vanguard_main(["incident-eval", str(ROOT), "--results", str(results), "--json-out", str(out)]), 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["incomplete_trials"], 1)


if __name__ == "__main__":
    unittest.main()
