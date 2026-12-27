"""Explicit paired measurement and held-out qualification of Phase 1 contracts."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from scripts.local_agent import packages as p
from tests import local_accounting as ledger, local_qualification as q, local_savings as savings

PAIRED = ((0, 0), (7, 3))
UNSEEN = ((1, 1), (9, 0), (6, 5))


def inputs(pairs):
    """Disjoint sets for cost measurement and generalisation. @satisfies REQ-VG-029-05"""
    rows = [dict(version=2, package=package, total=n, prevented=k) for n, k in pairs for package in p.PACKAGES]
    return {p.identify(r): r for r in rows}


def configuration():
    """Pin host tools, prompts and the 27B profile. @satisfies REQ-VG-029-05"""
    profile = q.read(p.PROFILE)
    baseline = q.read(p.ROOT / "docs/reports/la06-mac-studio-27b/la06/qualification.json")
    if profile != baseline["profile"] or profile["model"] != "Qwen3.8-27B GSQ-RCO":
        raise ValueError("Profile mismatch")
    rows = inputs(PAIRED)
    return dict(profile, requests=rows, prompts={k: p.prompt(v) for k, v in rows.items()}, unseen=inputs(UNSEEN),
                hashes=p.identity(), corpus=p.corpus(), rubric=p.RUBRIC, cli=savings.CLI,
                review_policy="Independent Codex review on every valid generation", first_pass_required=1,
                max_review_ms=60000, version=subprocess.check_output(["codex", "--version"], text=True).strip(),
                revisions={k: subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
                           for k, path in (("Vanguard", p.ROOT), ("victorios", p.ROOT.parent / "victorios"))})


def measured(config, case, provider):
    """Account for each generation and independent review. @satisfies REQ-VG-029-05"""
    task = (config["requests"] | config["unseen"])[case]
    result = p.attempt(config, task, provider)
    for call in (result, result["review"]):
        if call is not None and not ledger.count(call["usage"]):
            raise RuntimeError("Missing token counts")
    return result


def measure(folder):
    """Keep paired arms adjacent and alternate their order. @satisfies REQ-VG-029-05"""
    folder.mkdir(parents=True, exist_ok=False)
    config = configuration()
    q.save(folder / "configuration.json", config)
    before = q.snapshot()
    with (folder / "deliveries.jsonl").open("x") as stream:
        for job in savings.schedule(3, tuple(config["requests"])):
            row = savings.deliver(config, *job, generate=measured)
            print(json.dumps(row), file=stream, flush=True)
            print(*job, row["elapsed_ms"], [a["error"] for a in row["attempts"]], flush=True)
    after = q.snapshot()
    q.save(folder / "isolation.json", dict(before=before, after=after))
    if before != after:
        raise RuntimeError("Measurement checkout changed")


def controls():
    """Exercise the actual tools and reject invalid fixture shapes. @satisfies REQ-VG-029-06"""
    checks = {}
    for case, row in inputs(((4, 2),)).items():
        good = "\n".join(p.expected_lines(row))
        checks[case] = p.validate(row, good)
        try:
            p.validate(row, good.replace("OBS-1", "OBS-2"))
        except ValueError:
            checks[case]["wrong_id_rejected"] = True
        else:
            raise RuntimeError("Adverse control passed")
    return checks


def qualify(folder):
    """Verify evidence before fresh trials and offline verification. @satisfies REQ-VG-029-06"""
    config = q.read(folder / "configuration.json")
    isolation = q.read(folder / "isolation.json")
    if config != configuration() or isolation["before"] != isolation["after"]:
        raise ValueError("Repeat measurement")
    metrics = ledger.analyse(folder, tuple(config["requests"]))
    before = q.snapshot()
    checks = controls()
    trials = {case: [] for case in p.PACKAGES}
    for case, row in config["unseen"].items():
        result = measured(config, case, "local")
        trials[row["package"]].append(dict(result, request=row))
        print(case, result["elapsed_ms"], result["error"], flush=True)
    after = q.snapshot()
    q.save(folder / "replay.json", dict(before=before, after=after, controls=checks, trials=trials))
    if before != after:
        raise RuntimeError("Qualification checkout changed")
    subprocess.run(["unshare", "--user", "--map-current-user", "--keep-caps", "--net",
                    "sh", "-ec", 'ip link set lo up; exec "$@"', "offline", sys.executable, "-m",
                    "tests.local_qualification", "--offline", "--profile", p.PROFILE, folder], cwd=p.ROOT, check=True)
    proof = q.read(folder / "offline.json")
    decisions = decide(metrics, trials, q.offline_ok(proof))
    q.save(folder / "qualification.json", dict(metrics=metrics, decisions=decisions, offline=proof,
           completed=datetime.now(timezone.utc).isoformat(), fallback="orchestrator"))
    print(json.dumps(decisions))
    if not q.offline_ok(proof):
        raise RuntimeError("Offline verification failed")


def decide(metrics, trials, offline):
    """Withhold a package if either measured condition fails. @satisfies REQ-VG-029-06"""
    decisions = {}
    for package in p.PACKAGES:
        results = {k: q.assess("plain", metrics[k], trials[package], True, offline)
                   for k, row in inputs(PAIRED).items() if row["package"] == package}
        decisions[package] = dict(eligible=all(r["eligible"] for r in results.values()), cases=results)
    return decisions


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("stage", choices=("measure", "qualify"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    output = args.folder.resolve()
    if not output.is_relative_to(p.ROOT / "build"):
        parser.error("Use an ignored output under build")
    (measure if args.stage == "measure" else qualify)(output)
