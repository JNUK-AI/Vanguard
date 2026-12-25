"""Unit, integration, security, resilience, fuzz, and performance tests for the workbench editor and validator."""

from __future__ import annotations

import hashlib
import os
import pathlib
import random
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_workbench_model import _write_demo_workspace
from vanguard.workbench_editor import (
    apply_structured_edits,
    apply_undo_or_redo,
    commit_sysml_transaction,
    push_undo_frame,
    resolve_writable_sysml_path,
)
from vanguard.workbench_validate import preview_candidate_edits, validate_candidate_edits


class WorkbenchEditorTests(unittest.TestCase):
    """Tests for structured SysML edits, containment, concurrency, rollback, and undo history."""

    def test_structured_requirement_arch_dag_and_trace_edits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            ops = [
                {"op": "create_requirement", "file": "models/sysml/reqs.sysml", "trace_file": "models/sysml/verif.sysml", "id": "REQ-DM-001-03", "name": "ChildGamma", "parent_name": "ParentReq", "parent_id": "REQ-DM-001", "doc_text": "System shall record telemetry checksums.", "trace": {"component": "src/alpha.py", "runtimeTest": "tests/test_demo.py"}},
                {"op": "update_requirement", "file": "models/sysml/reqs.sysml", "id": "REQ-DM-001-02", "name": "ChildBeta", "parent_name": "ParentReq", "doc_text": "System shall drop corrupt telemetry frames."},
                {"op": "create_part", "file": "models/sysml/arch.sysml", "kind": "part", "name": "Logger", "doc_text": "Logs telemetry diagnostics."},
                {"op": "update_part_doc", "file": "models/sysml/arch.sysml", "name": "Sensor", "doc_text": "Updated sensor node."},
                {"op": "update_dag_deps", "file": "models/sysml/arch.sysml", "module": "gamma", "deps": ["alpha", "beta"]},
                {"op": "update_dag_deps", "file": "models/sysml/arch.sysml", "module": "alpha", "deps": ["beta"]},
            ]
            planned = apply_structured_edits(cfg, ops)
            self.assertIn("REQ-DM-001-03", planned["models/sysml/reqs.sysml"]["after"])
            self.assertIn("REQ-DM-001-03", planned["models/sysml/verif.sysml"]["after"])
            self.assertIn("drop corrupt telemetry frames", planned["models/sysml/reqs.sysml"]["after"])
            self.assertIn("Updated sensor node.", planned["models/sysml/arch.sysml"]["after"])
            self.assertIn('attribute gammaDeps : String = "alpha, beta";', planned["models/sysml/arch.sysml"]["after"])
            self.assertIn("brace { inside } string", planned["models/sysml/arch.sysml"]["after"])

    def test_delete_requirement_part_trace_and_raw_replace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            planned = apply_structured_edits(
                cfg,
                [
                    {"op": "delete_requirement", "file": "models/sysml/reqs.sysml", "trace_file": "models/sysml/verif.sysml", "id": "REQ-DM-001-02"},
                    {"op": "delete_part", "file": "models/sysml/arch.sysml", "name": "Sensor"},
                    {"op": "update_trace", "file": "models/sysml/verif.sysml", "id": "REQ-DM-001-01", "trace": {"component": "src/alpha.py", "runtimeTest": "tests/test_demo.py"}},
                ],
            )
            self.assertNotIn("REQ-DM-001-02", planned["models/sysml/reqs.sysml"]["after"])
            self.assertNotIn("REQ-DM-001-02", planned["models/sysml/verif.sysml"]["after"])
            self.assertNotIn("part def Sensor", planned["models/sysml/arch.sysml"]["after"])
            raw = apply_structured_edits(cfg, [{"op": "replace_raw", "file": "models/sysml/extra.sysml", "content": "package E { doc /* E. */ }\n"}])
            self.assertIn("package E", raw["models/sysml/extra.sysml"]["after"])

    def test_edit_rejects_traversal_non_sysml_and_symlink_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            ext_file = pathlib.Path(outside) / "escape.sysml"
            ext_file.write_text("package Out { doc /* Out. */ }\n", encoding="utf-8")
            link = root / "models" / "sysml" / "link.sysml"
            os.symlink(ext_file, link)
            for bad_path in ("../escape.sysml", "/etc/passwd.sysml", "src/alpha.py", "models/sysml/link.sysml", ""):
                with self.subTest(path=bad_path), self.assertRaises(ValueError):
                    resolve_writable_sysml_path(cfg, bad_path)
            with self.assertRaises(ValueError):
                apply_structured_edits(cfg, [{"op": "unknown_op", "file": "models/sysml/reqs.sysml"}])

    def test_transaction_enforces_sha256_draft_gate_rollback_and_undo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            req_path = root / "models" / "sysml" / "reqs.sysml"
            ver_path = root / "models" / "sysml" / "verif.sysml"
            orig_req = req_path.read_text(encoding="utf-8")
            orig_ver = ver_path.read_text(encoding="utf-8")
            op = {"op": "create_requirement", "file": "models/sysml/reqs.sysml", "trace_file": "models/sysml/verif.sysml", "id": "REQ-DM-001-03", "name": "ChildGamma", "parent_name": "ParentReq", "doc_text": "System shall save telemetry logs.", "trace": {"component": "src/alpha.py", "runtimeTest": "tests/test_demo.py"}}
            planned = apply_structured_edits(cfg, [op])
            stale = commit_sysml_transaction(cfg, planned, expected_hashes={"models/sysml/reqs.sysml": "0" * 64}, allow_draft=True)
            self.assertFalse(stale["ok"])
            self.assertTrue(stale["conflicts"])
            blocked = commit_sysml_transaction(cfg, planned, allow_draft=False, validation={"errors": ["soft error"]})
            self.assertFalse(blocked["ok"])
            self.assertEqual(req_path.read_text(encoding="utf-8"), orig_req)
            real_replace, calls = os.replace, {"n": 0}

            def _fail_second(src: str, dst: pathlib.Path) -> None:
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
                real_replace(src, dst)

            with mock.patch("vanguard.workbench_editor.os.replace", side_effect=_fail_second):
                rolled = commit_sysml_transaction(cfg, planned)
            self.assertFalse(rolled["ok"])
            self.assertEqual((req_path.read_text(encoding="utf-8"), ver_path.read_text(encoding="utf-8")), (orig_req, orig_ver))
            ok_res = commit_sysml_transaction(cfg, planned, allow_draft=True, validation={"errors": ["soft warning"]})
            self.assertTrue(ok_res["ok"])
            self.assertEqual(list(root.rglob("*.bak")), [])
            history: dict[str, list[dict[str, object]]] = {"undo": [], "redo": []}
            push_undo_frame(history, ok_res["undo_frame"])
            self.assertTrue(apply_undo_or_redo(cfg, history, "undo")["ok"])
            self.assertEqual(req_path.read_text(encoding="utf-8"), orig_req)
            self.assertTrue(apply_undo_or_redo(cfg, history, "redo")["ok"])
            self.assertIn("REQ-DM-001-03", req_path.read_text(encoding="utf-8"))
            self.assertFalse(apply_undo_or_redo(cfg, {"undo": [], "redo": []}, "undo")["ok"])

    def test_structured_edit_round_trip_fuzz_100(self) -> None:
        rng = random.Random(20261226)
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            for idx in range(100):
                doc = f"System shall check token {rng.randint(1, 9999)}."
                planned = apply_structured_edits(
                    cfg,
                    [
                        {
                            "op": "update_requirement",
                            "file": "models/sysml/reqs.sysml",
                            "id": "REQ-DM-001-01",
                            "name": "ChildAlpha",
                            "parent_name": "ParentReq",
                            "doc_text": doc,
                        }
                    ],
                )
                after = planned["models/sysml/reqs.sysml"]["after"]
                self.assertEqual(after.count("{"), after.count("}"), f"Unbalanced braces at iter {idx}")
                self.assertIn("ChildBeta", after)


class WorkbenchValidationAndPreviewTests(unittest.TestCase):
    """Tests for unified diff previews, downstream impact summaries, and overlay validation gates."""

    def test_preview_returns_diffs_impact_and_leaves_disk_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            req_path = root / "models" / "sysml" / "reqs.sysml"
            before_sha = hashlib.sha256(req_path.read_bytes()).hexdigest()
            report = preview_candidate_edits(
                cfg,
                [
                    {
                        "op": "update_requirement",
                        "file": "models/sysml/reqs.sysml",
                        "id": "REQ-DM-001-01",
                        "name": "ChildAlpha",
                        "parent_name": "ParentReq",
                        "doc_text": "System shall read packets within 5 ms.",
                    }
                ],
            )
            after_sha = hashlib.sha256(req_path.read_bytes()).hexdigest()
            self.assertEqual(before_sha, after_sha)
            diff_entry = next(d for d in report["diffs"] if d["file"].endswith("reqs.sysml"))
            self.assertTrue(diff_entry["changed"])
            self.assertGreater(diff_entry["lines_added"], 0)
            self.assertIn("REQ-DM-001-01", report["impact"]["requirements_modified"])
            self.assertTrue(any(b["requirement_id"] == "REQ-DM-001-01" for b in report["impact"]["affected_source_bindings"]))

    def test_validation_catches_syntax_hygiene_granularity_dag_and_trace_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            bad_overlay = {
                "models/sysml/arch.sysml": (
                    "package DemoArch {\n"
                    "  part def Unwired { }\n"
                    "  part def ModuleDagSpec {\n"
                    "    doc /* Cycle. */\n"
                    '    attribute aDeps : String = "b";\n'
                    '    attribute bDeps : String = "a";\n'
                    "  }\n"
                    "}\n"
                ),
                "models/sysml/reqs.sysml": (
                    "package DemoReqs {\n"
                    "  doc /* Reqs. */\n"
                    "  requirement def <'REQ-DM-001'> R1 {\n"
                    "    doc /* Bad sentence should fail and also break granularity rules for the word cap. */\n"
                    "    @NormativeRef { 'standard' = \"S\"; volume = \"1\"; clause = \"1\"; normType = \"shall\"; }\n"
                    "  }\n"
                    "}\n"
                ),
                "models/sysml/verif.sysml": (
                    "package DemoVerif {\n"
                    "  doc /* V. */\n"
                    "  verification def VG {\n"
                    "    doc /* Ghost. */\n"
                    '    @VerificationTrace { requirementId = "REQ-DM-777"; status = "runtime"; component = "src/a.py"; }\n'
                    "  }\n"
                    "}\n"
                ),
            }
            val = validate_candidate_edits(cfg, bad_overlay)
            self.assertFalse(val["ok"])
            self.assertFalse(val["gates"]["hygiene"])
            self.assertFalse(val["gates"]["granularity"])
            self.assertFalse(val["gates"]["dag"])
            self.assertFalse(val["gates"]["traceability"])

    def test_validation_timing_budget_on_200_requirements(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            reqs = ["package LargeReqs {\n  doc /* Reqs. */"]
            vers = ["package LargeVerif {\n  doc /* Verif. */"]
            for idx in range(200):
                rid = f"REQ-DM-{idx:03d}"
                reqs.append(
                    f"  requirement def <'{rid}'> Req{idx:03d} {{ doc /* System shall check item {idx}. */ "
                    f"@NormativeRef {{ 'standard' = \"S\"; volume = \"1\"; clause = \"{idx}\"; normType = \"shall\"; }} }}"
                )
                vers.append(
                    f"  verification def Ver{idx:03d} {{ doc /* Trace {idx}. */ @VerificationTrace {{ requirementId = \"{rid}\"; "
                    f"status = \"runtime\"; component = \"src/alpha.py\"; runtimeTest = \"tests/test_demo.py\"; }} }}"
                )
            reqs.append("}\n")
            vers.append("}\n")
            val = validate_candidate_edits(
                cfg,
                {
                    "models/sysml/reqs.sysml": "\n".join(reqs),
                    "models/sysml/verif.sysml": "\n".join(vers),
                },
            )
            self.assertIsInstance(val["elapsed_ms"], float)
            if sys.gettrace() is None:
                self.assertLess(val["elapsed_ms"], 1500.0)


if __name__ == "__main__":
    unittest.main()
