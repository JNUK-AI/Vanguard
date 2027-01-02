"""Unit and resilience tests for rule corpus execution, paired controls, and adjudications."""

from __future__ import annotations

import json
import pathlib
import shutil
import tempfile
import unittest

from vanguard.adjudication import (
    load_adjudications,
    partition_adjudicated_findings,
    validate_adjudication_record,
)
from vanguard.config import load_config
from vanguard.rule_corpus import (
    audit_corpus_inventory,
    check_paired_controls,
    match_expected_diagnostic,
    run_rule_corpus,
    run_rule_test_cli,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class RuleCorpusAndAdjudicationTests(unittest.TestCase):
    """Verify exact diagnostic matching, inventory audits, paired controls, and adjudication buckets."""

    def test_repo_corpus_passes_cli(self) -> None:
        """Repository rule corpus passes rule-test with exit code 0."""
        self.assertEqual(run_rule_test_cli(REPO_ROOT), 0)
        for rid in (
            "CC-005",
            "SMT_TAUTOLOGICAL_PROVE_CALL",
            "NORMATIVE_URI_SENTENCE_MATCH",
            "STATEFUL_FUZZ_SYMBOL_COVERAGE",
            "HEADER_SELF_CONTAINMENT",
            "CPP_THROW_OBJECT_SLICING",
            "PY_ARCHIVE_PATH_TRAVERSAL",
            "PY_UNBOUNDED_NETWORK_CALL",
            "ESCAPE_FILENAME_ID_MISMATCH",
        ):
            prof = "cpp23" if rid in {"STATEFUL_FUZZ_SYMBOL_COVERAGE", "HEADER_SELF_CONTAINMENT", "CPP_THROW_OBJECT_SLICING"} else "python"
            self.assertEqual(run_rule_test_cli(REPO_ROOT, rule_id=rid, profile=prof), 0)

    def test_exact_diagnostic_matching_rejects_wrong_rule_or_line(self) -> None:
        """Unrelated rule IDs and shifted line numbers do not satisfy negative fixtures."""
        actual = [{"rule_id": "CC-001", "file": "a.fixture", "line": 4}]
        self.assertFalse(match_expected_diagnostic(actual, {"rule_id": "CC-005", "line": 4}))
        actual_wrong_line = [{"rule_id": "CC-005", "file": "a.fixture", "line": 9}]
        self.assertFalse(match_expected_diagnostic(actual_wrong_line, {"rule_id": "CC-005", "line": 4}))
        self.assertTrue(match_expected_diagnostic(actual_wrong_line, {"rule_id": "CC-005", "line": 9}))

    def test_inventory_and_paired_control_rejections(self) -> None:
        """Reject empty sets, duplicates, undiscovered files, and missing legitimate controls."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            corpus = root / "tests" / "rule_corpus"
            corpus.mkdir(parents=True)
            fx = corpus / "bad.fixture"
            fx.write_text("x = 1\n", encoding="utf-8")
            extra = corpus / "orphan.fixture"
            extra.write_text("y = 2\n", encoding="utf-8")
            self.assertTrue(audit_corpus_inventory(root, {"fixtures": []}))
            dup_manifest = {
                "fixtures": [
                    {"fixture_id": "F1", "rule_id": "CC-005", "kind": "negative", "profiles": ["python"], "path": "tests/rule_corpus/bad.fixture"},
                    {"fixture_id": "F1", "rule_id": "CC-005", "kind": "negative", "profiles": ["python"], "path": "tests/rule_corpus/bad.fixture"},
                ]
            }
            errs = audit_corpus_inventory(root, dup_manifest)
            self.assertTrue(any("duplicate" in e.lower() for e in errs))
            self.assertTrue(any("undiscovered" in e.lower() for e in errs))
            self.assertTrue(any("positive" in e.lower() for e in check_paired_controls(dup_manifest["fixtures"])))
            self.assertTrue(any("no applicable" in e.lower() for e in check_paired_controls(dup_manifest["fixtures"], profile="cpp23")))

    def test_detector_disable_resilience_in_disposable_copy(self) -> None:
        """Disabling a detector fails its negative fixtures; restoring it passes all controls."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            shutil.copy2(REPO_ROOT / "vanguard.toml", root / "vanguard.toml")
            shutil.copytree(REPO_ROOT / "verification" / "rules", root / "verification" / "rules")
            shutil.copytree(REPO_ROOT / "tests" / "rule_corpus", root / "tests" / "rule_corpus")
            cfg = load_config(root)
            ok_disabled, errs_disabled, _ = run_rule_corpus(cfg, rule_id="CC-005", detector=lambda _r, _p: [])
            self.assertFalse(ok_disabled)
            self.assertTrue(any("FX-CC005-NEG-001" in e for e in errs_disabled))
            ok_restored, errs_restored, _ = run_rule_corpus(cfg, rule_id="CC-005")
            self.assertTrue(ok_restored, errs_restored)

    def test_adjudication_validation_and_partitioning(self) -> None:
        """Unresolved findings stay separate and false positives require preserved counterexamples."""
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "adj.json"
            payload = {
                "adjudications": [
                    {
                        "finding_id": "F-1",
                        "rule_id": "CC-005",
                        "adjudication": "confirmed_defect",
                        "reviewer": "alice",
                        "evidence": "tests/rule_corpus/cc005_bare_except.fixture",
                        "vanguard_version": "0.1.0",
                        "date": "2026-12-26",
                    },
                    {
                        "finding_id": "F-2",
                        "rule_id": "CC-005",
                        "adjudication": "false_positive",
                        "reviewer": "bob",
                        "evidence": "tests/rule_corpus/cc005_typed_except.fixture",
                        "vanguard_version": "0.1.0",
                        "date": "2026-12-26",
                    },
                    {
                        "finding_id": "F-3",
                        "rule_id": "CC-005",
                        "adjudication": "unresolved",
                        "reviewer": "alice",
                        "evidence": "triage",
                        "vanguard_version": "0.1.0",
                        "date": "bad-date",
                    },
                ]
            }
            path.write_text(json.dumps(payload), encoding="utf-8")
            recs, load_errs = load_adjudications(path)
            self.assertFalse(load_errs)
            self.assertFalse(validate_adjudication_record(recs[0]))
            self.assertTrue(any("counterexample_preserved" in e for e in validate_adjudication_record(recs[1])))
            self.assertTrue(any("ISO format" in e for e in validate_adjudication_record(recs[2])))
            buckets = partition_adjudicated_findings(recs)
            self.assertEqual(len(buckets["confirmed_defect"]), 1)
            self.assertEqual(len(buckets["false_positive"]), 1)
            self.assertEqual(len(buckets["unresolved"]), 1)


if __name__ == "__main__":
    unittest.main()
