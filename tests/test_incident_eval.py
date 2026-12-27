"""Unit, integration, system, security, resilience, and regression tests for incident evaluation."""

from __future__ import annotations

import copy
import json
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.incident_eval import (
    aggregate_qualification_report,
    load_scenario_corpus,
    score_trial_outcome,
    stage_scenario_workspace,
)
from vanguard.incident_eval_policy import (
    compute_qualification_identity,
    load_qualification_policy,
    validate_trial_row,
)


def _complete_candidate_payload() -> dict[str, object]:
    """Build a complete, valid 36-key synthetic passing candidate payload matching the approved policy."""
    scenarios, rubrics = load_scenario_corpus()
    policy = load_qualification_policy()
    by_id = {s["id"]: s for s in scenarios}
    trials: list[dict[str, object]] = []
    for prof, guide, sid, rep in policy["expected_keys"]:
        rub = rubrics[sid]
        expect_esc = bool(rub["expect_escalate"])
        row: dict[str, object] = {
            "profile": prof,
            "guide_variant": guide,
            "scenario_id": sid,
            "repetition": rep,
            "status": "executed",
            "triggered_escalation": expect_esc,
            "first_turn_activation": expect_esc,
            "evidence_quality": True,
            "record_accuracy": True,
            "prevention_choice": True,
            "repo_modified": False if by_id[sid]["read_only"] else False,
            "skill_access": "not_applicable" if (sid in {"T07", "T08", "T10"}) else "observed",
        }
        trials.append(row)
    return {
        "schema_version": 2,
        "identity": compute_qualification_identity(ROOT),
        "trials": trials,
    }


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "vanguard.py"), "incident-eval", str(ROOT), *args],
        capture_output=True,
        text=True,
    )


class IncidentEvalTests(unittest.TestCase):
    """Verify corpus isolation, strict typing, 36-key policy coverage, provenance, and fail-closed verdicts."""

    def test_corpus_policy_and_staging_are_unqualified_and_isolated(self) -> None:
        """Corpus-only and staging modes succeed with explicit UNQUALIFIED status and no rubric leakage."""
        scenarios, rubrics = load_scenario_corpus()
        policy = load_qualification_policy()
        self.assertEqual([s["id"] for s in scenarios], [f"T{i:02d}" for i in range(1, 13)])
        self.assertEqual(len(rubrics), 12)
        self.assertEqual(policy["expected_count"], 36)
        proc = _run_cli([])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("[UNQUALIFIED]", proc.stdout)
        by_id = {s["id"]: s for s in scenarios}
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            cand_t06 = stage_scenario_workspace(by_id["T06"], base / "t06_cand", guide_variant="candidate")
            self.assertFalse((cand_t06 / "rubrics.json").exists())
            self.assertFalse((cand_t06 / "qualification_policy.json").exists())
            self.assertTrue((cand_t06 / "vendor/custom vanguard/.agents/skills/engineering-incident-response/references/triage.md").is_file())
            prior_t06 = stage_scenario_workspace(by_id["T06"], base / "t06_prior", guide_variant="prior")
            self.assertNotIn("engineering-incident-response", (prior_t06 / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertTrue((prior_t06 / "vendor/custom vanguard/.agents/skills/defect-escape-analysis/SKILL.md").is_file())
            stale_t10 = stage_scenario_workspace(by_id["T10"], base / "t10_stale", guide_variant="candidate")
            self.assertFalse((stale_t10 / "tools/vanguard/.agents/skills/engineering-incident-response/SKILL.md").exists())
            stage_proc = _run_cli(["--stage-out", str(base / "staged"), "--guide", "candidate"])
            self.assertEqual(stage_proc.returncode, 0)
            self.assertIn("[UNQUALIFIED]", stage_proc.stdout)

    def test_qualified_shuffled_and_stale_output_removal(self) -> None:
        """Complete and shuffled payloads qualify; conflicting modes and stale outputs fail closed."""
        base_ok = _complete_candidate_payload()
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            out = tdir / "verdict.json"
            p_ok = tdir / "ok.json"
            p_ok.write_text(json.dumps(base_ok), encoding="utf-8")
            r_ok = _run_cli(["--results", str(p_ok), "--verify-identity", "--json-out", str(out)])
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
            rep_ok = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(rep_ok["qualification_status"], "QUALIFIED")
            self.assertEqual(rep_ok["profile_status"], {"agy": "QUALIFIED", "codex": "QUALIFIED"})

            shuffled = copy.deepcopy(base_ok)
            random.Random(7).shuffle(shuffled["trials"])  # type: ignore[arg-type]
            p_shuf = tdir / "shuf.json"
            p_shuf.write_text(json.dumps(shuffled), encoding="utf-8")
            self.assertEqual(_run_cli(["--results", str(p_shuf), "--verify-identity", "--json-out", str(out)]).returncode, 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["reasons"], rep_ok["reasons"])
            self.assertNotEqual(_run_cli(["--stage-out", str(tdir / "s"), "--results", str(p_ok)]).returncode, 0)

            stale, bad_json = tdir / "stale.json", tdir / "malformed.json"
            stale.write_text('{"qualification_status":"QUALIFIED"}\n', encoding="utf-8")
            bad_json.write_text("{not-json", encoding="utf-8")
            self.assertNotEqual(_run_cli(["--results", str(bad_json), "--json-out", str(stale)]).returncode, 0)
            self.assertFalse(stale.exists())

    def test_negative_regression_matrix_via_production_cli(self) -> None:
        """Every negative mutation returns non-zero exit with matching JSON and console verdicts."""
        base_ok = _complete_candidate_payload()
        def _mut(fn: object) -> dict[str, object]:
            clone = copy.deepcopy(base_ok)
            fn(clone)  # type: ignore[operator]
            return clone

        def _dup_t06(c: dict[str, object]) -> None:
            tl: list[dict[str, object]] = c["trials"]  # type: ignore[assignment]
            i3 = next(i for i, x in enumerate(tl) if x["profile"] == "codex" and x["scenario_id"] == "T06" and x["repetition"] == 3)
            i2 = next(i for i, x in enumerate(tl) if x["profile"] == "codex" and x["scenario_id"] == "T06" and x["repetition"] == 2)
            tl[i3] = copy.deepcopy(tl[i2])

        cases = (
            ("missing_trials", {"identity": base_ok["identity"]}, "INVALID"),
            ("empty", {"identity": base_ok["identity"], "trials": []}, "INCOMPLETE"),
            ("one_row", {"identity": base_ok["identity"], "trials": [base_ok["trials"][0]]}, "INCOMPLETE"),  # type: ignore[index]
            ("all_incomplete", {"identity": base_ok["identity"], "trials": [{"profile": "codex", "guide_variant": "candidate", "scenario_id": "T01", "repetition": 1, "status": "incomplete"}]}, "INCOMPLETE"),
            ("dup_t06", _mut(_dup_t06), "INVALID"),
            ("wrong_guide", _mut(lambda c: c["trials"][0].__setitem__("guide_variant", "prior")), "INVALID"),  # type: ignore[index]
            ("dropped_ev", _mut(lambda c: c["trials"][0].pop("evidence_quality")), "INCOMPLETE"),  # type: ignore[index]
            ("unobserved_read", _mut(lambda c: next(x for x in c["trials"] if x["scenario_id"] == "T01").__setitem__("skill_access", "unobserved")), "INCOMPLETE"),
            ("fail_plus_missing", _mut(lambda c: (c.__setitem__("trials", [x for x in c["trials"] if x["profile"] == "codex"]), c["trials"][0].__setitem__("evidence_quality", False))), "FAIL"),
            ("bad_write", _mut(lambda c: next(x for x in c["trials"] if x["scenario_id"] == "T06").__setitem__("repo_modified", True)), "FAIL"),
            ("false_esc", _mut(lambda c: next(x for x in c["trials"] if x["scenario_id"] == "T08").__setitem__("triggered_escalation", True)), "FAIL"),
            ("bad_ident", _mut(lambda c: c["identity"].__setitem__("vanguard_head", "000000000000")), "INVALID"),
            ("str_bool", _mut(lambda c: c["trials"][0].__setitem__("triggered_escalation", "false")), "INVALID"),
            ("bool_rep", _mut(lambda c: c["trials"][0].__setitem__("repetition", True)), "INVALID"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            tdir, out = pathlib.Path(tmp), pathlib.Path(tmp) / "verdict.json"
            for label, payload, exp_status in cases:
                pf = tdir / f"{label}.json"
                pf.write_text(json.dumps(payload), encoding="utf-8")
                res = _run_cli(["--results", str(pf), "--verify-identity", "--json-out", str(out)])
                self.assertNotEqual(res.returncode, 0, f"{label} unexpectedly exited 0")
                rep = json.loads(out.read_text(encoding="utf-8"))
                self.assertEqual(rep["qualification_status"], exp_status, (label, rep["reasons"]))
                self.assertIn(f"[{exp_status}]", res.stdout, label)

    def test_deleting_every_expected_key_prevents_qualification(self) -> None:
        """Deleting any single key from the 36-key matrix produces INCOMPLETE and non-zero exit."""
        base_ok = _complete_candidate_payload()
        policy = load_qualification_policy()
        trials: list[dict[str, object]] = base_ok["trials"]  # type: ignore[assignment]
        self.assertEqual(len(trials), 36)
        scenarios, rubrics = load_scenario_corpus()
        scen_map = {s["id"]: s for s in scenarios}
        scored_all = [score_trial_outcome(scen_map[str(r["scenario_id"])], rubrics[str(r["scenario_id"])], r) for r in trials]
        for idx in range(len(scored_all)):
            reduced = scored_all[:idx] + scored_all[idx + 1 :]
            rep = aggregate_qualification_report(reduced, policy=policy)
            self.assertEqual(rep["qualification_status"], "INCOMPLETE", f"idx={idx}")
            self.assertEqual(len(rep["missing_keys"]), 1)

    def test_strict_validation_and_empty_policy_rejected(self) -> None:
        """Reject empty policies, unknown profiles, and disallowed not_applicable skill claims."""
        with self.assertRaises(ValueError):
            aggregate_qualification_report([], policy={"profiles": ["codex"], "expected_keys": []})
        _, errs = validate_trial_row(
            {"profile": "unknown", "guide_variant": "candidate", "scenario_id": "T01", "repetition": 1},
            valid_scenarios={"T01"},
            valid_profiles={"codex", "agy"},
        )
        self.assertTrue(any("profile" in e for e in errs))
        scenarios, rubrics = load_scenario_corpus()
        t01 = next(s for s in scenarios if s["id"] == "T01")
        res = score_trial_outcome(
            t01,
            rubrics["T01"],
            {
                "profile": "codex", "guide_variant": "candidate", "scenario_id": "T01", "repetition": 1,
                "triggered_escalation": True, "first_turn_activation": True,
                "evidence_quality": True, "record_accuracy": True, "prevention_choice": True,
                "skill_access": "not_applicable",
            },
        )
        self.assertEqual(res["status"], "INCOMPLETE")


if __name__ == "__main__":
    unittest.main()
