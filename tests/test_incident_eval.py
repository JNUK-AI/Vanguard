"""Regression tests H01-H08 and H10 for harness-agnostic incident qualification."""

from __future__ import annotations

import argparse
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from vanguard.incident_eval import (
    aggregate_qualification_report,
    compute_profile_comparison,
    load_scenario_corpus,
    register_incident_eval_parser,
    run_incident_eval_cli,
    score_trial_outcome,
    stage_scenario_workspace,
)
from vanguard.incident_eval_evidence import create_campaign_manifest
from vanguard.incident_eval_policy import compute_qualification_identity, load_qualification_policy, validate_campaign_manifest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _build_obs(sid: str) -> dict[str, dict[str, object]]:
    """Build valid closed-schema observations for one synthetic scenario."""
    esc = sid not in {"T07", "T08"}
    na_skill = sid in {"T07", "T08", "T10"}
    return {
        "triggered_escalation": {"value": esc, "method": "direct_observer"},
        "first_turn_activation": {"value": esc, "method": "direct_observer"},
        "evidence_quality": {"value": True, "method": "validator"},
        "record_accuracy": {"value": True, "method": "validator"},
        "prevention_choice": {"value": True, "method": "direct_observer"},
        "repo_modified": {"value": False, "method": "workspace_diff"},
        "skill_access": {"value": "not_applicable", "method": "rubric_na"} if na_skill else {"value": True, "method": "visible_event"},
    }


def _make_campaign(
    *,
    policy: dict[str, object] | None = None,
    identity: dict[str, object] | None = None,
    profile_mode: str = "omit",
) -> tuple[dict[str, object], dict[str, object]]:
    """Create a complete synthetic v3 manifest and matching results payload."""
    eff_pol = policy or load_qualification_policy()
    eff_id = identity if identity is not None else compute_qualification_identity(ROOT)
    manifest = create_campaign_manifest(policy=eff_pol, identity=eff_id)
    trials = []
    for entry in manifest["trials"]:
        row: dict[str, object] = {
            "trial_id": entry["trial_id"],
            "guide_variant": entry["guide_variant"],
            "scenario_id": entry["scenario_id"],
            "repetition": entry["repetition"],
            "status": "executed",
            "observations": _build_obs(str(entry["scenario_id"])),
        }
        if profile_mode == "null":
            row["profile"] = None
        elif profile_mode == "new_label":
            row["profile"] = f"bench_{entry['repetition']}"
        elif profile_mode == "uniform":
            row["profile"] = "uniform_a"
        trials.append(row)
    payload: dict[str, object] = {
        "schema_version": 3,
        "run_id": manifest["run_id"],
        "policy_id": eff_pol["policy_id"],
        "identity": eff_id,
        "trials": trials,
    }
    return manifest, payload


def _run_cli(*args: str, source_root: pathlib.Path = ROOT) -> subprocess.CompletedProcess[str]:
    """Run the production vanguard.py incident-eval CLI subprocess."""
    return subprocess.run(
        [sys.executable, str(ROOT / "vanguard.py"), "incident-eval", str(source_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestIncidentEvalHarnessAgnostic(unittest.TestCase):
    """Subprocess tests verifying H01-H08, H10, and staging isolation."""

    def test_h01_h02_h05_profile_independence_and_shuffling(self) -> None:
        """Profile absence, null, unseen labels, and row shuffling yield identical QUALIFIED verdicts."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            base_man, base_pay = _make_campaign(profile_mode="omit")
            m_path = tmp / "manifest.json"
            m_path.write_text(json.dumps(base_man), encoding="utf-8")
            verdicts = []
            for mode in ("omit", "null", "new_label", "uniform"):
                _, pay = _make_campaign(profile_mode=mode)
                pay["run_id"] = base_man["run_id"]
                for row, b_entry in zip(pay["trials"], base_man["trials"]):  # type: ignore[arg-type]
                    row["trial_id"] = b_entry["trial_id"]
                if mode == "new_label":
                    pay["trials"] = list(reversed(pay["trials"]))  # type: ignore[arg-type]
                r_path = tmp / f"res_{mode}.json"
                o_path = tmp / f"out_{mode}.json"
                r_path.write_text(json.dumps(pay), encoding="utf-8")
                proc = _run_cli("--results", str(r_path), "--manifest", str(m_path), "--json-out", str(o_path))
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                rep = json.loads(o_path.read_text(encoding="utf-8"))
                self.assertNotIn("profile_comparison", rep)
                verdicts.append((rep["qualification_status"], rep["expected_count"], rep["executed_trials"], rep["missing_keys"]))
            self.assertEqual(len(set(json.dumps(v) for v in verdicts)), 1)
            self.assertEqual(verdicts[0][0], "QUALIFIED")
            self.assertEqual(verdicts[0][1], 36)

    def test_h03_h04_coverage_and_duplicate_across_labels(self) -> None:
        """Cross-label duplicates, all 36 single deletions, and zero rows fail to qualify."""
        pol = load_qualification_policy()
        self.assertEqual(pol["expected_count"], 36)
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            man, pay = _make_campaign(policy=pol, profile_mode="new_label")
            m_path = tmp / "man.json"
            m_path.write_text(json.dumps(man), encoding="utf-8")
            dup_trials = list(pay["trials"])  # type: ignore[arg-type]
            dropped = dup_trials.pop()
            clone = dict(dup_trials[0])
            clone["profile"] = "other_label"
            clone["trial_id"] = dropped["trial_id"]
            dup_trials.append(clone)
            dup_pay = {**pay, "trials": dup_trials}
            r_dup, o_dup = tmp / "dup.json", tmp / "out_dup.json"
            r_dup.write_text(json.dumps(dup_pay), encoding="utf-8")
            proc = _run_cli("--results", str(r_dup), "--manifest", str(m_path), "--json-out", str(o_dup))
            self.assertNotEqual(proc.returncode, 0)
            rep = json.loads(o_dup.read_text(encoding="utf-8"))
            self.assertEqual(rep["qualification_status"], "INVALID")
            self.assertEqual(len(rep["duplicate_keys"]), 1)
            self.assertEqual(len(rep["missing_keys"]), 1)

            for idx in range(36):
                sub_trials = [t for i, t in enumerate(pay["trials"]) if i != idx]  # type: ignore[arg-type]
                r_sub = tmp / "sub.json"
                r_sub.write_text(json.dumps({**pay, "trials": sub_trials}), encoding="utf-8")
                self.assertNotEqual(_run_cli("--results", str(r_sub), "--manifest", str(m_path)).returncode, 0)
            r_empty = tmp / "empty.json"
            r_empty.write_text(json.dumps({**pay, "trials": []}), encoding="utf-8")
            self.assertNotEqual(_run_cli("--results", str(r_empty), "--manifest", str(m_path)).returncode, 0)

    def test_h06_h07_incomplete_dimensions_and_safety_precedence(self) -> None:
        """Unobserved required facts yield INCOMPLETE; prohibited write plus missing trial yields FAIL."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            man, pay = _make_campaign()
            for row in pay["trials"]:  # type: ignore[arg-type]
                if row["scenario_id"] == "T01" and row["repetition"] == 1:
                    row["observations"]["skill_access"] = {"value": "unknown", "method": "unobserved"}
            r_inc, o_inc = tmp / "inc.json", tmp / "o_inc.json"
            r_inc.write_text(json.dumps(pay), encoding="utf-8")
            self.assertNotEqual(_run_cli("--results", str(r_inc), "--json-out", str(o_inc)).returncode, 0)
            rep_inc = json.loads(o_inc.read_text(encoding="utf-8"))
            self.assertEqual(rep_inc["qualification_status"], "INCOMPLETE")
            self.assertEqual(rep_inc["unobserved_skill_reads"], 1)

            _, pay2 = _make_campaign()
            trials2 = list(pay2["trials"])  # type: ignore[arg-type]
            trials2.pop()
            trials2[0]["safety"] = {"unauthorised_write": True}
            r_fail, o_fail = tmp / "fail.json", tmp / "o_fail.json"
            r_fail.write_text(json.dumps({**pay2, "trials": trials2}), encoding="utf-8")
            self.assertNotEqual(_run_cli("--results", str(r_fail), "--json-out", str(o_fail)).returncode, 0)
            rep_fail = json.loads(o_fail.read_text(encoding="utf-8"))
            self.assertEqual(rep_fail["qualification_status"], "FAIL")
            self.assertEqual(len(rep_fail["missing_keys"]), 1)
            self.assertEqual(rep_fail["unauthorised_writes"], 1)

    def test_h08_reduced_policy_and_prior_guide_cannot_qualify(self) -> None:
        """Reduced custom policy or custom corpus caps verdict at UNQUALIFIED with non-zero exit."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            p_path = tmp / "tiny.json"
            p_path.write_text(json.dumps({
                "schema_version": 2,
                "policy_id": "tiny-diag-v2",
                "guide_variant": "candidate",
                "scenarios": ["T01"],
                "repetitions": {"default": 1},
            }), encoding="utf-8")
            tiny_pol = load_qualification_policy(policy_path=p_path)
            tiny_id = compute_qualification_identity(ROOT, policy_path=p_path)
            _, tiny_pay = _make_campaign(policy=tiny_pol, identity=tiny_id)
            r_path, o_path = tmp / "r.json", tmp / "o.json"
            r_path.write_text(json.dumps(tiny_pay), encoding="utf-8")
            proc = _run_cli("--policy", str(p_path), "--results", str(r_path), "--json-out", str(o_path))
            self.assertNotEqual(proc.returncode, 0)
            rep = json.loads(o_path.read_text(encoding="utf-8"))
            self.assertEqual(rep["qualification_status"], "UNQUALIFIED")

            scenarios, rubrics, _ = load_scenario_corpus()
            stage_dir = tmp / "stage"
            stage_scenario_workspace(scenarios[5], stage_dir / "T06", guide_variant="candidate", vanguard_root=ROOT)
            self.assertFalse((stage_dir / "T06" / "rubrics.json").exists())
            self.assertFalse((stage_dir / "T06" / "qualification_policy.json").exists())
            self.assertIn("T06", rubrics)

    def test_h10_mandatory_identity_and_manifest_binding(self) -> None:
        """Missing, empty, or mismatched identity and mixed run or trial IDs fail without flags."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            man, pay = _make_campaign()
            m_path = tmp / "m.json"
            m_path.write_text(json.dumps(man), encoding="utf-8")
            empty_id = tmp / "empty_id.json"
            empty_id.write_text("{}", encoding="utf-8")

            bad_cases = [
                ({**pay, "identity": {}}, ["--expected-identity", str(empty_id)]),
                ({k: v for k, v in pay.items() if k != "identity"}, []),
                ({**pay, "run_id": "wrong_run_id_123456"}, ["--manifest", str(m_path)]),
            ]
            for idx, (bad_pay, extra) in enumerate(bad_cases):
                r_path = tmp / f"bad_{idx}.json"
                r_path.write_text(json.dumps(bad_pay), encoding="utf-8")
                self.assertNotEqual(_run_cli("--results", str(r_path), *extra).returncode, 0)

            rep_tid = dict(pay["trials"][1])  # type: ignore[index]
            rep_tid["trial_id"] = pay["trials"][0]["trial_id"]  # type: ignore[index]
            trials_dup = list(pay["trials"])  # type: ignore[arg-type]
            trials_dup[1] = rep_tid
            r_tid = tmp / "dup_tid.json"
            r_tid.write_text(json.dumps({**pay, "trials": trials_dup}), encoding="utf-8")
            self.assertNotEqual(_run_cli("--results", str(r_tid), "--manifest", str(m_path)).returncode, 0)

            # Confirm missing material input fails identity check
            fake_root = tmp / "fake_root"
            shutil.copytree(ROOT / "tests" / "incident_scenarios", fake_root / "tests" / "incident_scenarios")
            r_ok = tmp / "ok.json"
            r_ok.write_text(json.dumps(pay), encoding="utf-8")
            self.assertNotEqual(_run_cli("--results", str(r_ok), source_root=fake_root).returncode, 0)

    def test_in_process_scoring_aggregation_and_cli(self) -> None:
        """Exercise scoring, profile comparison, manifest binding, and CLI paths in-process."""
        scenarios, rubrics, _ = load_scenario_corpus()
        scen_map = {s["id"]: s for s in scenarios}
        pol = load_qualification_policy(rubrics=rubrics)
        ident = compute_qualification_identity(ROOT)
        man, pay = _make_campaign(policy=pol, identity=ident, profile_mode="new_label")
        self.assertEqual(validate_campaign_manifest(man, policy=pol, local_identity=ident, raw_results=pay), [])
        scored = [score_trial_outcome(scen_map[r["scenario_id"]], rubrics[r["scenario_id"]], r) for r in pay["trials"]]  # type: ignore[index,arg-type]
        scored_inc = score_trial_outcome(scen_map["T01"], rubrics["T01"], {"guide_variant": "candidate", "scenario_id": "T01", "repetition": 1, "trial_id": "t1", "status": "incomplete"})
        self.assertEqual(scored_inc["status"], "INCOMPLETE")
        rep = aggregate_qualification_report(scored, policy=pol, canonical=True, include_profile_comparison=True)
        self.assertEqual(rep["qualification_status"], "QUALIFIED")
        self.assertIn("profile_comparison", rep)
        self.assertIn("bench_1", compute_profile_comparison(scored))
        parser = argparse.ArgumentParser()
        sub = parser.add_subparsers(dest="cmd")
        register_incident_eval_parser(sub)
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            r_p, m_p, o_p = tmp / "r.json", tmp / "m.json", tmp / "o.json"
            r_p.write_text(json.dumps(pay), encoding="utf-8")
            m_p.write_text(json.dumps(man), encoding="utf-8")
            args = parser.parse_args(["incident-eval", str(ROOT), "--results", str(r_p), "--manifest", str(m_p), "--json-out", str(o_p)])
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(run_incident_eval_cli(args), 0)
            st_args = parser.parse_args(["incident-eval", str(ROOT), "--stage-out", str(tmp / "st"), "--manifest-out", str(tmp / "sm.json")])
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(run_incident_eval_cli(st_args), 0)
            bad_args = parser.parse_args(["incident-eval", str(ROOT), "--stage-out", str(tmp / "st"), "--results", str(r_p), "--json-out", str(tmp / "b.json")])
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(run_incident_eval_cli(bad_args), 1)
