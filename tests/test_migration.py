"""Exercise the cross-project reference, prior compiler and migration batch."""

import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/migration/v1"


class Migration(unittest.TestCase):
    """Preserve a portable offline oracle and repeat the live checks in a full checkout."""

    def test_decision(self):
        """@satisfies REQ-VG-037-01 REQ-VG-037-02"""
        from vanguard.workbench_evidence import classify
        inputs = json.loads((DATA / "inputs.json").read_text())
        expected = json.loads((DATA / "expected.json").read_text())
        self.assertEqual([classify(**row) for row in inputs["decision"]], ["pass", "missing", "stale", "fail"])
        self.assertEqual(expected["decision"], [True, False, False, False])

    def test_reports(self):
        """@satisfies REQ-VG-035-01 REQ-VG-035-02 REQ-VG-035-03 REQ-VG-035-04"""
        if not all((ROOT.parent / name).is_dir() for name in ("Orion", "Warspite", "Centurion", "victorios")):
            self.skipTest("The live references require all five checkouts")
        output = subprocess.check_output(["/usr/bin/python3", "scripts/migration/reference.py"], cwd=ROOT, timeout=30)
        self.assertEqual(json.loads(output), json.loads((DATA / "expected.json").read_text()))
        for script in ("history", "migration"):
            subprocess.run(["sh", f"scripts/{script}/build.sh"], cwd=ROOT, check=True, timeout=150)
        subprocess.run(["node", "scripts/migration/check.mjs"], cwd=ROOT, check=True, timeout=30)
