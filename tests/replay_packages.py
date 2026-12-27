"""Replay the Phase 1 ledgers offline before enabling delegation."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from scripts.local_agent import packages as p
from tests import local_accounting as ledger, local_packages as run, local_qualification as q

FILES = ("configuration.json", "deliveries.jsonl", "isolation.json", "replay.json",
         "offline.json", "qualification.json")


def require(condition, message):
    """Reject incomplete or inconsistent evidence. @satisfies REQ-VG-029-08"""
    if not condition:
        raise ValueError(message)


def verify_attempt(row, attempt, provider):
    """Compare the original candidate with both independent verdicts. @satisfies REQ-VG-029-08"""
    require(attempt["provider"] == provider and ledger.count(attempt["usage"]), "Missing generation")
    require(attempt["accepted"] == (attempt["error"] is None), "Invalid result")
    if provider == "local":
        record = attempt["record"]
        require(record["case"] == p.identify(row) and record["corpus_sha256"] == p.corpus(), "Wrong request")
        require(record["content"] == attempt["text"] and q.confirmed(record, q.read(p.PROFILE)), "Wrong reply")
        require(record["usage"]["prompt_tokens"] == attempt["usage"]["input_tokens"] and
                record["usage"]["completion_tokens"] == attempt["usage"]["output_tokens"], "Usage mismatch")
        if attempt["accepted"]:
            require(record["finish_reason"] == "stop" and not record["error"], "Incomplete inference")
    if attempt["accepted"]:
        require(q.approved_comment(attempt) and ledger.count(attempt["review"]["usage"]), "Missing approval")
        require(0 <= attempt["review_ms"] <= 60000, "Review budget exceeded")
        require(p.validate(row, attempt["text"]) == attempt["trace"], "Replay mismatch")


def verify_ledger(folder, config):
    """Validate the schedule, attempts and first-pass requirements. @satisfies REQ-VG-029-08"""
    metrics = ledger.analyse(folder, tuple(config["requests"]))
    for line in (folder / "deliveries.jsonl").read_text().splitlines():
        row = json.loads(line)
        attempts = row["attempts"]
        require(len(attempts) == 1 + int(bool(attempts[0]["error"])), "Retry error")
        for index, candidate in enumerate(attempts):
            provider = "cloud" if index or row["arm"] == "cloud" else "local"
            verify_attempt(config["requests"][row["case"]], candidate, provider)
    return metrics


def audit(folder):
    """Recompute package decisions and emit the pinned approval record. @satisfies REQ-VG-029-08"""
    config = q.read(folder / "configuration.json")
    require(config["corpus"] == p.corpus() and config["requests"] == run.inputs(run.PAIRED), "Corpus changed")
    require(config["unseen"] == run.inputs(run.UNSEEN), "Changed holdout")
    metrics = verify_ledger(folder, config)
    replay = q.read(folder / "replay.json")
    for stage in (replay, q.read(folder / "isolation.json")):
        require(stage["before"] == stage["after"] and stage["before"], "Isolation failure")
    require(replay["controls"] == run.controls(), "Regression mismatch")
    for package in p.PACKAGES:
        rows = [row for row in config["unseen"].values() if row["package"] == package]
        for row, trial in zip(rows, replay["trials"][package], strict=True):
            require(trial["request"] == row, "Wrong trial")
            verify_attempt(row, trial, "local")
    proof = q.read(folder / "offline.json")
    report = q.read(folder / "qualification.json")
    require(proof == report["offline"] and q.offline_ok(proof), "Offline verification failed")
    decisions = run.decide(metrics, replay["trials"], True)
    require(decisions == report["decisions"] and metrics == report["metrics"], "Decision mismatch")
    digest = sha256()
    for name in FILES:
        digest.update(sha256((folder / name).read_bytes()).digest())
    return dict(digest=digest.hexdigest(), packages=[k for k, v in decisions.items() if v["eligible"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(audit(parser.parse_args().folder), indent=2))
