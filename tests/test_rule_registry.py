"""Unit tests for verification rule registry ownership, namespace disjointness, and CLI dispatch."""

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
from vanguard.config import load_config
from vanguard.rule_registry import audit_rule_registry


def _sample_rule(rid: str = "DEMO-001", **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "rule_id": rid,
        "purpose": "Detect sample flaw.",
        "severity": "error",
        "applicability": "python",
        "owner": "team-a",
        "implementation": "impl.py",
        "requirements": ["REQ-DM-001-01"],
        "escapes": [],
        "positive_fixtures": ["test_ok.py"],
        "negative_fixtures": ["test_bad.py"],
        "limitations": "Minimal demo rule.",
        "status": "enforced",
        "origin": "review",
    }
    base.update(overrides)
    return base


class RuleRegistryTests(unittest.TestCase):
    """Verify rule registry rejects duplicate IDs, namespace collisions, bad owners, and weak promotions."""

    def test_repo_rule_registry_passes_cli(self) -> None:
        self.assertEqual(vanguard_main(["rule-audit", str(ROOT)]), 0)

    def test_rule_registry_rejections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
            for name in ("impl.py", "test_ok.py", "test_bad.py"):
                (root / name).write_text("# fixture\n", encoding="utf-8")
            reg_path = root / "verification" / "rules" / "registry.json"
            reg_path.parent.mkdir(parents=True)
            cfg = load_config(root)

            reg_path.write_text(json.dumps({"rules": [_sample_rule()]}), encoding="utf-8")
            ok, errs, _ = audit_rule_registry(cfg, reg_path, allowed_owners={"team-a"})
            self.assertTrue(ok, errs)

            # Duplicate ID, namespace collision, unknown owner, missing negative control, bad transition.
            reg_path.write_text(json.dumps({"rules": [_sample_rule(), _sample_rule()]}), encoding="utf-8")
            self.assertTrue(any("Duplicate" in e for e in audit_rule_registry(cfg, reg_path)[1]))

            reg_path.write_text(json.dumps({"rules": [_sample_rule("REQ-DM-001-01")]}), encoding="utf-8")
            self.assertTrue(any("requirement namespace" in e for e in audit_rule_registry(cfg, reg_path)[1]))

            reg_path.write_text(json.dumps({"rules": [_sample_rule("ESC-2026-009")]}), encoding="utf-8")
            self.assertTrue(any("escape namespace" in e for e in audit_rule_registry(cfg, reg_path)[1]))

            reg_path.write_text(json.dumps({"rules": [_sample_rule(owner="ghost")]}), encoding="utf-8")
            self.assertTrue(any("unknown owner" in e for e in audit_rule_registry(cfg, reg_path, allowed_owners={"team-a"})[1]))

            reg_path.write_text(json.dumps({"rules": [_sample_rule(negative_fixtures=[])]}), encoding="utf-8")
            self.assertTrue(any("negative fixture" in e for e in audit_rule_registry(cfg, reg_path)[1]))

            reg_path.write_text(json.dumps({"rules": [_sample_rule(previous_status="retired", status="enforced")]}), encoding="utf-8")
            self.assertTrue(any("transition" in e for e in audit_rule_registry(cfg, reg_path)[1]))

            # Rejected proposal / non-rule remedy stays visible without enforced controls.
            reg_path.write_text(json.dumps({"rules": [_sample_rule("PROP-001", status="proposed", negative_fixtures=[])]}), encoding="utf-8")
            self.assertTrue(audit_rule_registry(cfg, reg_path)[0])


if __name__ == "__main__":
    unittest.main()
