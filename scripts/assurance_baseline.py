"""Capture the VG-01 Python reference behaviour without changing the stored fixtures."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

from vanguard.assurance_history import summarise_history
from vanguard.config import load_config

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "assurance-history" / "v1"


def populate(directory, records):
    """Use null for a missing directory and an empty list for an empty one. @satisfies REQ-VG-030-01"""
    if records is None:
        return {}
    directory.mkdir()
    originals = {}
    for index, text in enumerate(records):
        name = f"{index}.json"
        originals[name] = text.encode("utf-8")
        (directory / name).write_bytes(originals[name])
    return originals


def command(directory):
    """Preserve both UTF-8 streams including final line feeds. @satisfies REQ-VG-030-02"""
    args = [sys.executable, "-B", "vanguard.py", "assurance-history", ".", "--history-dir", directory]
    proc = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=10)
    return {"exit": proc.returncode, "stdout": proc.stdout.decode("utf-8"), "stderr": proc.stderr.decode("utf-8")}


def additions(directory, originals):
    """Reject input changes and record new history files. @satisfies REQ-VG-030-03"""
    for name, content in originals.items():
        if (directory / name).read_bytes() != content:
            raise ValueError(f"History replay changed {name}")
    return {path.name: path.read_bytes().decode("utf-8") for path in sorted(directory.glob("*"))
            if path.name not in originals}


def observe(config, records):
    """Run the command and the metrics API on independent copies. @satisfies REQ-VG-030-04"""
    with tempfile.TemporaryDirectory() as tmp:
        history = Path(tmp) / "history"
        originals = populate(history, records)
        process = command(history)
        created = additions(history, originals)
        reference = Path(tmp) / "reference"
        populate(reference, records)
        ok, errors, report = summarise_history(config, reference)
        if process["exit"] != int(not ok) or bool(errors) == ok:
            raise ValueError("Command and report disagree")
        return dict(process=process, directory_exists=history.is_dir(), created=created, report=report)


def capture():
    """Capture all cases with the repository configuration. @satisfies REQ-VG-030-01"""
    config = load_config(ROOT)
    cases = json.loads((DATA / "inputs.json").read_text(encoding="utf-8"))
    return {name: observe(config, records) for name, records in cases.items()}


if __name__ == "__main__":
    print(json.dumps(capture(), indent=2, sort_keys=True, allow_nan=False))
