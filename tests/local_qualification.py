"""Opt-in LA-06 model qualification. Decisions never change repository agent permissions."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

from tests import local_accounting, local_savings
from tests.local_experiments import BIN, CASES, DATA, ROOT

TARGET = {"evidence-01": "Evidence.json", "review-01": "Review.hpp"}
MODES = {"evidence-01": "schema", "review-01": "plain"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        print(json.dumps(data, indent=2), file=stream)


def match(profile, config, corpus):
    """Pin the benchmark to the operator profile and original LA-05 thresholds."""
    if any(config.get(key) != value for key, value in profile.items()):
        raise ValueError("Benchmark profile mismatch")
    if (config["corpus"], config["repetitions"], config["max_review_ms"], config["first_pass_required"]) != (
            corpus, 3, 60000, 1):
        raise ValueError("Rebaseline the changed corpus or decision limits")


def approved_comment(candidate):
    review = candidate.get("review")
    return bool(review and review.get("provider") == "cloud" and review.get("error") is None
                and review.get("text", "").strip() == "PASS")


def baseline(profile, folder):
    """Recompute savings and replay the benchmark against the pinned reviewer."""
    config = read(folder / "configuration.json")
    corpus = hashlib.sha256((DATA / "contract.json").read_bytes()+b"|"+(DATA / "evaluation.json").read_bytes())
    match(profile, config, corpus.hexdigest())
    for path in (BIN / "local-dispatch", BIN / "local-review", DATA / "evidence-format.json"):
        if hashlib.sha256(path.read_bytes()).hexdigest() != config["hashes"][path.name]:
            raise ValueError("Binary or response format changed. Repeat LA-05.")
    if config["rubric"] != local_savings.RUBRIC:
        raise ValueError("Semantic review rubric changed")
    metrics = local_accounting.analyse(folder)
    comments = set()
    for line in (folder / "deliveries.jsonl").read_text().splitlines():
        replay_ledger(config, json.loads(line), comments)
    return config, metrics, comments


def replay_ledger(config, row, comments):
    """Check attribution, proposal text and original semantic verdicts."""
    attempts = row["attempts"]
    if not 1 <= len(attempts) <= 2 or (len(attempts) == 2 and not attempts[0]["error"]):
        raise ValueError("Invalid retry history")
    for index, candidate in enumerate(attempts):
        local = row["arm"] == "assisted" and index == 0
        if candidate["provider"] != ("local" if local else "cloud"):
            raise ValueError("Wrong generation provider")
        if local and candidate["model"] != config["model"]:
            raise ValueError("Mismatched local model")
        error = replay_candidate(config, row["case"], candidate, comments)
        if error != candidate["error"]:
            raise ValueError("Stored verdict failed independent replay")


def replay_candidate(config, case, candidate, comments):
    """Only reuse exact proposals that passed both original review stages."""
    error = local_savings.gate(config, case, candidate)
    if error or case != "review-01":
        return error
    if not approved_comment(candidate):
        return "semantic_review"
    comments.add(candidate["text"])
    return None


def snapshot():
    """Fingerprint the primary index, registered worktrees and non-ignored checkout."""
    digest = hashlib.sha256()
    for args in (["rev-parse", "HEAD"], ["worktree", "list", "--porcelain"]):
        digest.update(subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT))
    names = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT)
    index = subprocess.check_output(["git", "rev-parse", "--git-path", "index"], cwd=ROOT).strip()
    for name in sorted(names.rstrip(b"\0").split(b"\0") + [index]):
        path = ROOT / os.fsdecode(name)
        data = os.readlink(os.fsencode(path)) if path.is_symlink() else path.read_bytes()
        digest.update(name + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def preview(record, target):
    proc = subprocess.run([BIN / "local-review", "--preview", target], cwd=ROOT, text=True,
                          input=json.dumps(record), capture_output=True, timeout=15)
    verdict = json.loads(proc.stdout)
    if proc.returncode != int(not verdict["accepted"]) or verdict["accepted"] != (verdict["error"] is None):
        raise RuntimeError("Inconsistent preview verdict")
    return verdict


def controls(config):
    """Replay known-good and faulty proposals without using live output as an oracle."""
    fixtures = read(DATA / "regressions.json")
    records = []
    for case, target in TARGET.items():
        record = dict(case=case, model="fixture", revision=config["revision"], corpus_version=1,
                      corpus_sha256=config["corpus"], elapsed_ms=0, usage=None, finish_reason="stop",
                      content=fixtures["controls"][case], error=None)
        verdict = preview(record, target)
        if not verdict["accepted"] or "+++ b/" + target not in verdict["diff"]:
            raise RuntimeError("Positive preview failed")
        records.append(dict(case=case, expected="accept", verdict=verdict))
        bad = [(target, row["reply"], row["error"]) for row in fixtures["reject"] if row["id"] == case]
        bad.append(("../" + target, record["content"], "scope"))
        for path, text, expected in bad:
            rejected = preview(dict(record, content=text), path)
            if rejected["error"] != expected or rejected["diff"] is not None:
                raise RuntimeError("Failed rejection control")
            records.append(dict(case=case, expected=expected, verdict=rejected))
    return records


def dispatch(profile, case, timeout=30000):
    args = [BIN / "local-dispatch", profile["endpoint"], case, profile["model"], str(timeout), MODES[case]]
    result = subprocess.run(args, capture_output=True, timeout=35)
    record = json.loads(result.stdout)
    if (result.returncode == 0) != (record["error"] is None) or record["case"] != case:
        raise RuntimeError("Inconsistent transport record")
    return record


def confirmed(record, profile):
    """Require measured input and completion tokens from the selected model."""
    usage = record["usage"] or {}
    counts = [usage.get(k) for k in ("prompt_tokens", "completion_tokens")]
    return record["model"] == profile["model"] and all(type(n) is int and n > 0 for n in counts)


def trial(profile, case, comments):
    """Require a matching, independently reviewed comment. Never send changed prose elsewhere."""
    record = dispatch(profile, case)
    start = time.monotonic()
    result = preview(record, TARGET[case])
    reason = record["error"] or result["error"]
    if not reason and not confirmed(record, profile):
        reason = "unconfirmed_inference"
    if not reason and case == "review-01" and record["content"] not in comments:
        reason = "fresh_review_required"
    if not reason and "+++ b/" + TARGET[case] not in (result["diff"] or ""):
        reason = "missing_diff"
    return dict(accepted=not reason, error=reason, review_ms=local_savings.elapsed(start),
                elapsed_ms=record["elapsed_ms"], record=record, preview=result)


def offline_ok(proof):
    return (proof["interfaces"] == ["lo"] and proof["error"] in ("transport_error", "timeout")
            and proof["exit_code"] == 0 and proof["status"] == "COMPLETE"
            and bool(proof["pre_source_digest"]) and proof["pre_source_digest"] == proof["post_source_digest"])


def disconnected(profile, folder):
    """Run the ordinary suite in a fresh network namespace with loopback only."""
    interfaces = sorted(name for _, name in socket.if_nameindex())
    if interfaces != ["lo"]:
        raise RuntimeError("External network still available")
    record = dispatch(profile, CASES[0], 1500)
    if record["error"] not in ("transport_error", "timeout"):
        raise RuntimeError("Expected an unavailable endpoint")
    build = folder / "offline-build"
    with (folder / "offline.log").open("x") as log:
        proc = subprocess.run([sys.executable, "-u", "vanguard.py", "sysml-verify", ".", build],
                              cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900)
    manifest = read(build / "verification/run_manifest.json")
    proof = dict(interfaces=interfaces, error=record["error"], exit_code=proc.returncode,
                 **{k: manifest.get(k) for k in ("run_id", "pre_source_digest", "post_source_digest", "status")})
    save(folder / "offline.json", proof)


def decision(case, baseline_metrics, trials, isolated, offline):
    return assess(MODES.get(case), baseline_metrics, trials, isolated, offline)


def assess(mode, baseline_metrics, trials, isolated, offline):
    """Default to orchestrator delivery if any evidence is absent or negative."""
    savings = baseline_metrics["cloud_saving_pct"]
    assisted = baseline_metrics["assisted"]
    checks = dict(supported=mode is not None, benchmark=baseline_metrics["quality_screen"]
                  and assisted["accepted"] == assisted["tasks"] == 3, review=baseline_metrics["review_budget"],
                  savings=savings is not None and savings > 0, isolation=isolated, offline=offline,
                  live=len(trials) == 3 and all(t["accepted"] and 0 <= t["review_ms"] <= 60000 for t in trials))
    return dict(eligible=all(checks.values()), failed=[k for k, passed in checks.items() if not passed],
                first_pass=sum(t["accepted"] for t in trials), cloud_saving_pct=savings, mode=mode)


def qualify(args):
    profile = read(args.profile)
    config, metrics, comments = baseline(profile, args.baseline)
    folder = args.output.resolve()
    if folder.is_relative_to(ROOT) and not folder.is_relative_to(ROOT / "build"):
        raise ValueError("Use a new directory under build or outside the checkout")
    folder.mkdir(parents=True, exist_ok=False)
    before = snapshot()
    checks = controls(config)
    trials = {case: [] for case in CASES}
    for index in range(3):
        for case in CASES[::(-1 if index % 2 else 1)]:
            result = trial(profile, case, comments)
            trials[case].append(result)
            print(index + 1, case, result["elapsed_ms"], result["error"], flush=True)
    after = snapshot()
    save(folder / "replay.json", dict(before=before, after=after, controls=checks, trials=trials))
    if before != after:
        raise RuntimeError("Checkout changed during isolation test")
    subprocess.run(["unshare", "--user", "--map-current-user", "--keep-caps", "--net",
                    "sh", "-ec", 'ip link set lo up; exec "$@"', "offline", sys.executable, "-m",
                    "tests.local_qualification", "--offline", "--profile", args.profile.resolve(), folder],
                   cwd=ROOT, check=True)
    proof = read(folder / "offline.json")
    decisions = {c: decision(c, metrics[c], trials[c], before == after, offline_ok(proof)) for c in CASES}
    report = dict(profile=profile, completed=datetime.now(timezone.utc).isoformat(), corpus=config["corpus"],
                  benchmark_hashes=config["hashes"], decisions=decisions, fallback="orchestrator", offline=proof)
    save(folder / "qualification.json", report)
    print(json.dumps(decisions))
    if not offline_ok(proof):
        raise RuntimeError("Offline verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--offline", action="store_true")
    parser.add_argument("--profile", type=Path, default=DATA / "mac-studio-9b.json")
    parser.add_argument("--baseline", type=Path, default=ROOT / "docs/reports/la05-mac-studio-9b")
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    if options.live:
        qualify(options)
    else:
        disconnected(read(options.profile), options.output)
