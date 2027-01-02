"""Measure and replay compiler proposals without modifying a checkout."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import socket
import subprocess
import sys

from scripts.local_agent import compiler_tasks as c
from tests import local_accounting as ledger, local_qualification as q, local_savings as savings
from tests.development_qualification import metrics, require

ARMS = ("cloud", *c.PROFILES)


def inputs(group):
    """Reserve distinct public inputs for each stage. @satisfies REQ-VG-040-06"""
    return {f"{pkg}-{group}-{i}": row for pkg in c.PACKAGES
            for i, row in enumerate(c.samples(pkg, group), 1)}


def configuration():
    """Bind both arms to common fixtures and tools. @satisfies REQ-VG-040-06"""
    paired, held = inputs("paired"), inputs("held")
    prompts = {k: c.prompt(v) for k, v in (paired | held).items()}
    require(len(paired) == 10 and len(held) == 15 and len(set(prompts.values())) == 25, "Invalid split")
    return dict(profiles={k: q.read(p) for k, p in c.PROFILES.items()}, hashes=c.identity(),
                paired=paired, held=held, cli=savings.CLI, rubric=c.RUBRIC, prompts=prompts,
                repetitions=3, first_pass_required=1, max_review_ms=60000)


def controls():
    """Require a genuine and a corrupted answer for each fixture. @satisfies REQ-VG-040-06"""
    result = {}
    for key, row in (inputs("paired") | inputs("held")).items():
        values = c.expected(row)
        result[key] = c.validate(row, c.compact(values))
        values[next(iter(values))] = None
        try:
            c.validate(row, c.compact(values))
        except ValueError:
            continue
        raise ValueError("Adverse control passed")
    return result


def schedule():
    """Rotate three arms and reverse the middle round. @satisfies REQ-VG-040-06"""
    keys = tuple(inputs("paired"))
    for i in range(3):
        for key in keys[::-1] if i % 2 else keys:
            yield i + 1, key, ARMS[i:] + ARMS[:i]


def verify_usage(arm, attempt):
    """Record capacity refusal without inventing usage. @satisfies REQ-VG-040-06"""
    if arm in c.PROFILES and attempt.get("error") == "capacity":
        require(attempt["usage"] is None and not attempt["accepted"] and attempt["review"] is None
                and not attempt["text"], "Invalid refusal")
    else:
        require(ledger.count(attempt["usage"]), f"Missing {arm} generation usage")


def measured(row, arm):
    """Fail closed on missing provider accounting. @satisfies REQ-VG-040-06"""
    attempt = c.attempt(row, arm)
    verify_usage(arm, attempt)
    if attempt["review"]:
        require(ledger.count(attempt["review"]["usage"]), "Missing review usage")
    return attempt


def delivery(row, arm):
    """Include at most one fallback in the same ledger entry. @satisfies REQ-VG-040-06"""
    attempts = [measured(row, arm)]
    if not attempts[0]["accepted"]:
        attempts.append(measured(row, "cloud"))
    return dict(attempts=attempts, elapsed_ms=sum(a["elapsed_ms"] + a["review_ms"] for a in attempts))


def collect(folder):
    """Run the paired schedule and separate blind trials. @satisfies REQ-VG-040-06"""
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
                print(index, key, arm, [a["error"] for a in result["attempts"]], flush=True)
        for key, row in cfg["held"].items():
            jobs = {a: pool.submit(measured, row, a) for a in c.PROFILES}
            held[key] = {a: job.result() for a, job in jobs.items()}
            print(key, [a["error"] for a in held[key].values()], flush=True)
    after = q.snapshot()
    q.save(folder / "replay.json", dict(before=before, after=after, controls=checks, held=held))
    require(before == after, "Checkout changed")


def verify_attempt(row, arm, attempt):
    """Recheck usage, answer, reviewer and provider identity. @satisfies REQ-VG-040-07"""
    verify_usage(arm, attempt)
    require(attempt["provider"] == ("cloud" if arm == "cloud" else "local"), "Provider mismatch")
    require(attempt["accepted"] is (attempt["error"] is None), "Verdict mismatch")
    if arm != "cloud":
        require(attempt["model"] == q.read(c.PROFILES[arm])["model"], "Model mismatch")
    if attempt["review"]:
        require(ledger.count(attempt["review"]["usage"]), "Missing review usage")
    if not attempt["accepted"]:
        return
    if arm != "cloud":
        require(attempt["finish"] == "stop" and 0 <= attempt["elapsed_ms"] <= 30000, "Incomplete reply")
        require(0 < attempt["usage"]["input_tokens"] <= 2048 and 0 < attempt["usage"]["output_tokens"] <= 512,
                "Invalid token counts")
    require(q.approved_comment(attempt) and 0 <= attempt["review_ms"] <= 60000, "Review failed")
    require(c.compact(c.validate(row, attempt["text"])) == c.compact(attempt["test"]), "Replay mismatch")


def verified_records(folder, cfg):
    """Reject missing, reordered and repeated legs. @satisfies REQ-VG-040-07"""
    records = [json.loads(line, object_pairs_hook=c.dev.unique)
               for line in (folder / "deliveries.jsonl").read_text().splitlines()]
    order = [(i, k, arm) for i, k, arms in schedule() for arm in arms]
    require([(r["pair"], r["case"], r["arm"]) for r in records] == order, "Incomplete schedule")
    for record in records:
        attempts = record["attempts"]
        require(len(attempts) == 1 + int(not attempts[0]["accepted"]), "Retry mismatch")
        for i, attempt in enumerate(attempts):
            verify_attempt(cfg["paired"][record["case"]], "cloud" if i else record["arm"], attempt)
        require(record["elapsed_ms"] == sum(a["elapsed_ms"] + a["review_ms"] for a in attempts), "Invalid time")
    return records


def decision(pkg, arm, cfg, held, records):
    """Apply the existing qualification gates to each case. @satisfies REQ-VG-040-07"""
    trials = []
    for key, row in cfg["held"].items():
        if row["package"] == pkg:
            trial = held[key][arm]
            verify_attempt(row, arm, trial)
            trials.append(trial)
    paired = {k: metrics(records, arm, k) for k, row in cfg["paired"].items() if row["package"] == pkg}
    mode = "schema" if arm == "herald" else "plain"
    cases = [q.assess(mode, m, trials, True, True) for m in paired.values()]
    return dict(eligible=all(case["eligible"] for case in cases), cases=cases, metrics=paired,
                mean_ms=sum(t["elapsed_ms"] for t in trials) / len(trials))


def evaluate(folder):
    """Replay measurements and controls before issuing decisions. @satisfies REQ-VG-040-07"""
    cfg = q.read(folder / "configuration.json")
    replay = q.read(folder / "replay.json")
    proof = q.read(folder / "offline.json")
    require(q.offline_ok(proof) and proof["blocked"] == list(c.PROFILES), "Offline verification failed")
    require(cfg == configuration() and replay["before"] == replay["after"] and replay["before"], "Identity mismatch")
    require(replay["controls"] == controls(), "Changed controls")
    require(set(replay["held"]) == set(cfg["held"]), "Held cases changed")
    records = verified_records(folder, cfg)
    results = {a: {k: decision(k, a, cfg, replay["held"], records) for k in c.PACKAGES} for a in c.PROFILES}
    return dict(decisions=results, offline=proof)


def audit(folder):
    """Verify stored results before publishing the evidence digest. @satisfies REQ-VG-040-07"""
    result = evaluate(folder)
    saved = q.read(folder / "qualification.json")
    require(result == {k: saved[k] for k in result}, "Changed decision")
    routes = {k: c.dev.preferred(result["decisions"], k) for k in c.PACKAGES}
    return dict(routes={k: v for k, v in routes.items() if v}, digest=c.dev.proof(folder))


def isolated_suite(folder, fedora):
    """Verify the normal gates with a pinned tool profile. @satisfies REQ-VG-040-07"""
    failure = q.dispatch(q.read(c.PROFILES["mac"]), q.CASES[0], 1500)["error"]
    require(failure in ("transport_error", "timeout"), "Unexpected offline dispatch")
    build = folder / "offline-build"
    cmd = [sys.executable, "-u", "vanguard.py", "sysml-verify", ".", str(build)]
    lock = "verification/toolchain.lock"
    if fedora:
        lock = "verification/toolchain.fedora.lock"
        config = folder / "fedora.toml"
        config.write_text((c.ROOT / "vanguard.toml").read_text().replace("verification/toolchain.lock", lock))
        cmd.extend(["--config", str(config)])
    with (folder / "offline.log").open("x") as log:
        subprocess.run(cmd, cwd=c.ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=True)
    manifest = q.read(build / "verification/run_manifest.json")
    return dict(interfaces=["lo"], error=failure, exit_code=0, lock=lock,
                **{k: manifest[k] for k in ("run_id", "pre_source_digest", "post_source_digest", "status")})


def offline(folder, fedora=False):
    """Block both services before the disconnected verification. @satisfies REQ-VG-040-07"""
    require([name for _, name in socket.if_nameindex()] == ["lo"], "Network isolation missing")
    for arm in c.PROFILES:
        try:
            c.local(next(iter(inputs("paired").values())), arm)
        except OSError:
            continue
        raise RuntimeError("Local endpoint reachable")
    proof = isolated_suite(folder, fedora)
    proof["blocked"] = list(c.PROFILES)
    q.save(folder / "offline.json", proof)


def main():
    """Keep network calls opt-in and evidence replay local. @satisfies REQ-VG-040-07"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("measure", "offline", "decide", "audit"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--fedora", action="store_true", help="Use the pinned Fedora profile offline")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.stage == "audit":
        print(json.dumps(audit(folder), indent=2))
        return
    require(folder.is_relative_to(c.ROOT / "build"), "Use a fresh build folder")
    if args.stage == "measure" and args.live:
        collect(folder)
    elif args.stage == "offline":
        offline(folder, args.fedora)
    elif args.stage == "decide":
        q.save(folder / "qualification.json", dict(evaluate(folder), completed=datetime.now(timezone.utc).isoformat()))
        print(json.dumps(audit(folder), indent=2))
    else:
        parser.error("Specify --live to measure")


if __name__ == "__main__":
    main()
