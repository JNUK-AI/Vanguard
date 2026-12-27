"""Privacy boundary, schema closure, output alias safety, and legacy v2 tests (H09, H11-H15)."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from vanguard.incident_eval import score_legacy_v2_diagnostic
from vanguard.incident_eval_evidence import (
    ClosedSchemaError,
    check_output_path_safety,
    parse_closed_json,
    validate_dimension_observation,
    validate_profile_label,
    validate_v3_payload,
    validate_v3_row,
    write_json_atomic,
)
from vanguard.incident_eval_policy import compute_qualification_identity, load_qualification_policy

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _run_cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run the production incident-eval CLI subprocess with optional environment overrides."""
    return subprocess.run(
        [sys.executable, str(ROOT / "vanguard.py"), "incident-eval", str(ROOT), *args],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


class TestIncidentEvalPrivacy(unittest.TestCase):
    """Subprocess and unit tests verifying H09 and H11-H15."""

    def test_h09_closed_schema_rejections(self) -> None:
        """Wrong schema, duplicate JSON keys, non-finite numbers, string bools, and bool reps are INVALID."""
        bad_raws = [
            '{"schema_version": 2, "trials": []}',
            '{"schema_version": 3, "schema_version": 3, "trials": []}',
            '{"schema_version": 3, "x": NaN}',
            '{"schema_version": "bogus", "trials": []}',
        ]
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            for idx, raw_text in enumerate(bad_raws):
                r_path, o_path = tmp / f"bad_{idx}.json", tmp / f"out_{idx}.json"
                r_path.write_text(raw_text, encoding="utf-8")
                proc = _run_cli("--results", str(r_path), "--json-out", str(o_path))
                self.assertNotEqual(proc.returncode, 0)
                rep = json.loads(o_path.read_text(encoding="utf-8"))
                self.assertEqual(rep["qualification_status"], "INVALID")

            row_bad = tmp / "row_bad.json"
            row_bad.write_text(json.dumps({
                "schema_version": 3,
                "run_id": "run_id_12345678",
                "policy_id": "incident-candidate-neutral-v2",
                "identity": compute_qualification_identity(ROOT),
                "trials": [{
                    "trial_id": "trial_id_123456",
                    "guide_variant": "candidate",
                    "scenario_id": "T01",
                    "repetition": True,
                    "status": "executed",
                    "observations": {"evidence_quality": {"value": "false", "method": "validator"}},
                }],
            }), encoding="utf-8")
            proc = _run_cli("--results", str(row_bad))
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("[INVALID]", proc.stdout + proc.stderr)

    def test_h11_output_alias_symlink_hardlink_and_atomic_safety(self) -> None:
        """Outputs aliasing inputs via path, symlink, or hard link never destroy or overwrite inputs."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            inp = tmp / "input.json"
            original = '{"schema_version": 3, "trials": []}\n'
            inp.write_text(original, encoding="utf-8")
            sym = tmp / "sym_out.json"
            sym.symlink_to(inp)
            hard = tmp / "hard_out.json"
            os.link(inp, hard)
            for out_p in (inp, sym, hard):
                proc = _run_cli("--results", str(inp), "--json-out", str(out_p))
                self.assertNotEqual(proc.returncode, 0)
                self.assertTrue(inp.exists())
                self.assertEqual(inp.read_text(encoding="utf-8"), original)

            safe_out = tmp / "safe_out.json"
            with mock.patch("vanguard.incident_eval_evidence.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    write_json_atomic(safe_out, {"ok": True}, input_paths=[inp])
            self.assertFalse(safe_out.exists())
            self.assertEqual([p.name for p in tmp.iterdir() if p.name.startswith(".vg_eval_")], [])

    def test_h12_synthetic_markers_never_reflected(self) -> None:
        """Forbidden fields, unknown keys, values, and syntax error fragments never reflect into outputs."""
        markers = ("SECRET_MARKER_ALPHA", "TRANSCRIPT_CANARY_BETA", "RAW_PROMPT_GAMMA")
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            cases = [
                json.dumps({"schema_version": 3, markers[0]: markers[1], "trials": []}),
                f'{{"schema_version": 3, "broken": "{markers[2]}"',
                json.dumps({
                    "schema_version": 3,
                    "run_id": "run_id_12345678",
                    "policy_id": "incident-candidate-neutral-v2",
                    "identity": compute_qualification_identity(ROOT),
                    "trials": [{
                        "trial_id": "trial_id_123456",
                        "guide_variant": "candidate",
                        "scenario_id": "T01",
                        "repetition": 1,
                        "status": "executed",
                        "profile": markers[0],
                        "observations": {"evidence_quality": {"value": markers[1], "method": markers[2]}},
                    }],
                }),
            ]
            for idx, payload in enumerate(cases):
                r_path, o_path = tmp / f"m_{idx}.json", tmp / f"mo_{idx}.json"
                r_path.write_text(payload, encoding="utf-8")
                proc = _run_cli("--results", str(r_path), "--json-out", str(o_path))
                self.assertNotEqual(proc.returncode, 0)
                combined = proc.stdout + proc.stderr + (o_path.read_text(encoding="utf-8") if o_path.exists() else "")
                for marker in markers:
                    self.assertNotIn(marker, combined)
            with self.assertRaises(ClosedSchemaError):
                parse_closed_json(b'{"a": 1, "a": 2}')

    def test_h13_h14_h15_harness_home_isolation_escape_and_legacy_v2(self) -> None:
        """Tooling ignores simulated harness home, normal escape-check works, and v2 stays UNQUALIFIED."""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            fake_home = tmp / "harness_home"
            fake_home.mkdir()
            sentinel = fake_home / "session_transcript.jsonl"
            sentinel.write_text("DO_NOT_READ\n", encoding="utf-8")
            env = {**os.environ, "HOME": str(fake_home), "NO_PROXY": "*"}
            pol = load_qualification_policy()
            m_out = tmp / "manifest.json"
            proc = _run_cli("--manifest-out", str(m_out), env=env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("[UNQUALIFIED]", proc.stdout)
            self.assertEqual(json.loads(m_out.read_text(encoding="utf-8"))["expected_count"], pol["expected_count"])

            esc_proc = subprocess.run(
                [sys.executable, str(ROOT / "vanguard.py"), "escape-check", str(ROOT)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(esc_proc.returncode, 0, esc_proc.stdout + esc_proc.stderr)

            leg_in, leg_out = tmp / "legacy_v2.json", tmp / "legacy_out.json"
            leg_in.write_text(json.dumps({
                "schema_version": 2,
                "trials": [{"status": "PASS"}, {"status": "FAIL"}],
            }), encoding="utf-8")
            leg_proc = _run_cli("--legacy-v2", str(leg_in), "--json-out", str(leg_out))
            self.assertNotEqual(leg_proc.returncode, 0)
            rep = json.loads(leg_out.read_text(encoding="utf-8"))
            self.assertEqual(rep["qualification_status"], "UNQUALIFIED")
            self.assertEqual(rep["status_counts"]["PASS"], 1)
            self.assertEqual(rep["status_counts"]["FAIL"], 1)

    def test_in_process_evidence_schema_and_path_guards(self) -> None:
        """Exercise closed JSON, dimension, row, legacy-v2, and alias checks in-process."""
        self.assertEqual(validate_profile_label(None), (None, None))
        self.assertEqual(validate_profile_label("bench_a"), ("bench_a", None))
        self.assertIsNotNone(validate_profile_label("BAD LABEL")[1])
        self.assertIsNotNone(validate_dimension_observation("skill_access", {"value": True, "method": "direct_observer"}, {"visible_event"}, False)[1])
        self.assertEqual(validate_dimension_observation("skill_access", {"value": "unknown", "method": "unobserved"}, {"visible_event"}, False)[1], None)
        self.assertIsNotNone(validate_dimension_observation("skill_access", {"value": "not_applicable", "method": "rubric_na"}, {"visible_event"}, False)[1])
        self.assertEqual(validate_v3_payload("nope"), ["invalid_root_type"])
        self.assertEqual(validate_v3_payload({"schema_version": 3}), ["missing_root_key"])
        self.assertEqual(validate_v3_payload({"schema_version": 3, "run_id": "bad", "policy_id": "p", "identity": {}, "trials": [1]}), ["invalid_run_id", "invalid_trial_row_type"])
        row_key, row_errs = validate_v3_row(
            {"guide_variant": "candidate", "scenario_id": "T01", "repetition": 1, "trial_id": "trial_123456", "status": "executed", "profile": "p1", "safety": {"unauthorised_write": False}, "observations": {"evidence_quality": {"value": True, "method": "validator"}}},
            valid_scenarios={"T01"},
            rubrics={"T01": {"allow_not_applicable_skill": False}},
            dimension_methods={"evidence_quality": ["validator"]},
        )
        self.assertEqual((row_key, row_errs), (("candidate", "T01", 1), []))
        leg = score_legacy_v2_diagnostic(b'{"schema_version": 2, "trials": [{"status": "PASS"}, {"status": "BAD"}, 1]}')
        self.assertEqual(leg["qualification_status"], "UNQUALIFIED")
        self.assertEqual(leg["status_counts"]["INVALID"], 2)
        with tempfile.TemporaryDirectory() as td:
            inp = pathlib.Path(td) / "in.json"
            inp.write_text("{}", encoding="utf-8")
            with self.assertRaises(ClosedSchemaError):
                check_output_path_safety(inp, [inp])
            with self.assertRaises(ClosedSchemaError):
                check_output_path_safety(pathlib.Path(td), [inp])
