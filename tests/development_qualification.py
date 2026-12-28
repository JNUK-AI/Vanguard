"""Opt-in three-arm measurement and offline replay of named development contracts."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from scripts.local_agent import development as d
from tests import local_accounting as ledger, local_qualification as q, local_savings as savings

ARMS = ("cloud", *d.PROFILES)


def require(condition, message):
    """Withhold decisions on missing or inconsistent evidence. @satisfies REQ-VG-039-06"""
    if not condition:
        raise ValueError(message)


def inputs(group):
    """Derive unique public task identifiers. @satisfies REQ-VG-039-05"""
    return {f"{pkg}-{group}-{i}": row for pkg in d.PACKAGES
            for i, row in enumerate(d.samples(pkg, group), 1)}


def configuration():
    """Freeze inputs, reviewers and project identities. @satisfies REQ-VG-039-05"""
    paired, held = inputs("paired"), inputs("held")
    rows = list(paired.values()) + list(held.values())
    require(len(paired) == 6 and len(held) == 9 and len(set(map(d.prompt, rows))) == 15, "Invalid split")
    profiles = {name: q.read(path) for name, path in d.PROFILES.items()}
    return dict(profiles=profiles, hashes=d.identity(), projects={k: d.project_hash(k) for k in d.PACKAGES},
                paired=paired, held=held, cli=savings.CLI, rubric=d.RUBRIC,
                prompts={k: d.prompt(v) for k, v in paired.items()}, repetitions=3,
                first_pass_required=1, max_review_ms=60000)


def controls():
    """Check all template inputs and reject corrupted expectations. @satisfies REQ-VG-039-05"""
    result = {}
    for key, row in (inputs("paired") | inputs("held")).items():
        values = d.expected(row)
        result[key] = d.validate(row, d.compact(values))
        values[next(iter(values))] = None
        try:
            d.validate(row, d.compact(values))
        except ValueError:
            continue
        raise RuntimeError("Adverse control passed")
    return result


def schedule():
    """Rotate arm submission order and reverse fixture order. @satisfies REQ-VG-039-05"""
    keys = tuple(inputs("paired"))
    for i in range(3):
        for key in keys[::-1] if i % 2 else keys:
            yield i + 1, key, ARMS[i:] + ARMS[:i]


def delivery(row, arm):
    """Charge an independently reviewed fallback on any rejected delivery. @satisfies REQ-VG-039-05"""
    attempts = [d.attempt(row, arm)]
    if not attempts[0]["accepted"]:
        attempts.append(d.attempt(row, "cloud"))
    for attempt in attempts:
        require(ledger.count(attempt["usage"]), "Unmeasured inference")
        if attempt["review"]:
            require(ledger.count(attempt["review"]["usage"]), "Unmeasured review")
    return dict(attempts=attempts, elapsed_ms=sum(a["elapsed_ms"] + a["review_ms"] for a in attempts))


def collect(folder):
    """Run adjacent arms with one shared baseline and separate blind reviews. @satisfies REQ-VG-039-05"""
    folder.mkdir(parents=True, exist_ok=False)
    cfg = configuration()
    q.save(folder / "configuration.json", cfg)
    before = q.snapshot()
    checks = controls()
    held = {}
    with ThreadPoolExecutor(max_workers=3) as pool, (folder / "deliveries.jsonl").open("x") as stream:
        for index, key, arms in schedule():
            jobs = {a: pool.submit(delivery, cfg["paired"][key], a) for a in arms}
            for arm, job in jobs.items():
                result = job.result()
                print(json.dumps(dict(pair=index, case=key, arm=arm, **result)), file=stream, flush=True)
                print(index, key, arm, [c["error"] for c in result["attempts"]], flush=True)
        for key, row in cfg["held"].items():
            jobs = {a: pool.submit(d.attempt, row, a) for a in d.PROFILES}
            held[key] = {a: job.result() for a, job in jobs.items()}
            print(key, [c["error"] for c in held[key].values()], flush=True)
    after = q.snapshot()
    q.save(folder / "replay.json", dict(before=before, after=after, controls=checks, held=held))
    require(before == after, "Checkout changed")


def verify_attempt(row, arm, attempt):
    """Check attribution, budgets, expected values and independent review. @satisfies REQ-VG-039-06"""
    require(ledger.count(attempt["usage"]), "Missing usage")
    require(attempt["provider"] == ("cloud" if arm == "cloud" else "local"), "Wrong provider")
    require(attempt["accepted"] == (attempt["error"] is None), "Incorrect verdict")
    if arm != "cloud":
        require(attempt["model"] == q.read(d.PROFILES[arm])["model"], "Wrong model")
    if attempt["review"]:
        require(ledger.count(attempt["review"]["usage"]), "Missing review usage")
    if not attempt["accepted"]:
        return
    if arm != "cloud":
        require(attempt["finish"] == "stop" and 0 <= attempt["elapsed_ms"] <= 30000, "Incomplete reply")
        require(0 < attempt["usage"]["input_tokens"] <= 2048 and 0 < attempt["usage"]["output_tokens"] <= 512,
                "Invalid token counts")
    require(q.approved_comment(attempt) and 0 <= attempt["review_ms"] <= 60000, "Review failed")
    require(d.validate(row, attempt["text"]) == attempt["test"], "Replay mismatch")


def verify_ledger(folder, cfg):
    """Check the entire paired schedule and every fallback. @satisfies REQ-VG-039-06"""
    records = [json.loads(line) for line in (folder / "deliveries.jsonl").read_text().splitlines()]
    expected = [(i, k, a) for i, k, arms in schedule() for a in arms]
    require([(r["pair"], r["case"], r["arm"]) for r in records] == expected, "Incomplete schedule")
    for record in records:
        attempts = record["attempts"]
        require(len(attempts) == 1 + int(bool(attempts[0]["error"])), "Retry mismatch")
        for i, attempt in enumerate(attempts):
            verify_attempt(cfg["paired"][record["case"]], "cloud" if i else record["arm"], attempt)
    return records


def metrics(records, arm, key):
    """Count the shared cloud control once per comparison. @satisfies REQ-VG-039-06"""
    rows = [dict(r, arm="assisted" if arm == r["arm"] else "cloud")
            for r in records if r["case"] == key and r["arm"] in ("cloud", arm)]
    result = ledger.compare(rows)
    a = result["assisted"]
    result["quality_screen"] = a["first_pass"] == 3 and result["cloud"]["accepted"] == 3
    result["review_budget"] = bool(a["accepted"]) and a["review_ms_per_accept"] <= 60000
    return result


def evaluate(folder):
    """Recompute the per-package decisions and prefer the fastest qualified model. @satisfies REQ-VG-039-06"""
    cfg = q.read(folder / "configuration.json")
    replay = q.read(folder / "replay.json")
    proof = q.read(folder / "offline.json")
    require(q.offline_ok(proof) and proof["blocked"] == list(d.PROFILES), "Offline verification failed")
    require(cfg == configuration() and replay["before"] == replay["after"] and replay["before"], "Identity mismatch")
    require(replay["controls"] == controls(), "Changed controls")
    records = verify_ledger(folder, cfg)
    results = {}
    for arm in d.PROFILES:
        results[arm] = {}
        for pkg in d.PACKAGES:
            trials = []
            for key, row in cfg["held"].items():
                if row["package"] == pkg:
                    trial = replay["held"][key][arm]
                    verify_attempt(row, arm, trial)
                    trials.append(trial)
            paired = {k: metrics(records, arm, k) for k, row in cfg["paired"].items() if row["package"] == pkg}
            cases = [q.assess("schema" if arm == "herald" else "plain", m, trials, True, True) for m in paired.values()]
            results[arm][pkg] = dict(eligible=all(c["eligible"] for c in cases), cases=cases, metrics=paired,
                                     mean_ms=sum(t["elapsed_ms"] for t in trials) / len(trials))
    return dict(decisions=results, offline=proof)


def audit(folder):
    """Withhold approval if recorded decisions differ from independent replay. @satisfies REQ-VG-039-06"""
    result = evaluate(folder)
    saved = q.read(folder / "qualification.json")
    require(result == {k: saved[k] for k in result}, "Changed decision")
    routes = {}
    for pkg in d.PACKAGES:
        provider = d.preferred(result["decisions"], pkg)
        if provider:
            routes[pkg] = provider
    return dict(routes=routes, digest=d.proof(folder))


def offline(folder):
    """Confirm both endpoints are unavailable in the namespace. @satisfies REQ-VG-039-05"""
    import socket
    require([name for _, name in socket.if_nameindex()] == ["lo"], "Network isolation missing")
    for arm in d.PROFILES:
        try:
            d.local(next(iter(inputs("paired").values())), arm)
        except OSError:
            continue
        raise RuntimeError("Local model reachable")
    q.disconnected(q.read(d.PROFILES["mac"]), folder)
    proof = q.read(folder / "offline.json")
    proof["blocked"] = list(d.PROFILES)
    q.save(folder / "verified.json", proof)
    (folder / "verified.json").replace(folder / "offline.json")


def main():
    """Keep the live measurement explicit and offline replay separate. @satisfies REQ-VG-039-05"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("measure", "offline", "decide", "audit"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.stage == "audit":
        print(json.dumps(audit(folder), indent=2))
        return
    require(folder.is_relative_to(d.ROOT / "build"), "Use a fresh build folder")
    if args.stage == "measure" and args.live:
        collect(folder)
    elif args.stage == "offline":
        offline(folder)
    elif args.stage == "decide":
        q.save(folder / "qualification.json", dict(evaluate(folder), completed=datetime.now(timezone.utc).isoformat()))
        print(json.dumps(audit(folder), indent=2))
    else:
        parser.error("Specify --live to measure")


if __name__ == "__main__":
    main()
