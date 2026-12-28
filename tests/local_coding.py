"""Opt-in paired LA-05 measurements and fresh LA-06 coding qualification."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

from tests import local_accounting as accounting, local_coding_review as review
from tests import local_qualification as qualification, local_savings as savings
from tests.local_experiments import DATA, ROOT

DISPATCH = ROOT / "build/local-coding/local-dispatch"
PROFILE = DATA / "mac-studio-9b.json"
MODES = dict.fromkeys(review.CONTROLS, "plain")
CASES = tuple(MODES)


def operator_profile(path):
    """Keep the original inference limits for both profiles. @satisfies REQ-VG-027-08"""
    profile = qualification.read(path)
    if profile["model"] not in ("Qwen3.5-9B", "Qwen3.8-27B GSQ-RCO", "Qwen4-35B-A3B-UD-Q4_K_M"):
        raise ValueError("Unsupported coding model")
    limits = ("repetitions", "max_tokens", "temperature", "timeout_ms", "proposed_review_limit_seconds_per_task")
    if tuple(profile[key] for key in limits) != (3, 512, 0, 30000, 60):
        raise ValueError("Changed coding qualification limits")
    return profile


def configuration(profile_path=PROFILE):
    contract, evaluation = [(DATA / "coding" / name).read_bytes() for name in ("contract.json", "evaluation.json")]
    tasks = json.loads(contract)["tasks"]
    prompts = {c["id"]: tasks[c["task"]]["instruction"] + "\n" +
               json.dumps(c["inputs"], separators=(",", ":")) for c in json.loads(evaluation)["cases"]}
    profile = operator_profile(profile_path)
    if tuple(prompts) != CASES:
        raise ValueError("Unexpected schedule or model")
    paths = [DISPATCH, Path(__file__), Path(review.__file__), Path(savings.__file__),
             Path(accounting.__file__), Path(qualification.__file__), ROOT / "vanguard/code_standards_misra.py"]
    return dict(profile, prompts=prompts, corpus=sha256(contract + b"|" + evaluation).hexdigest(),
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                hashes={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                compiler=subprocess.check_output([review.COMPILER[0], "--version"], text=True).splitlines()[0],
                cli=savings.CLI, version=subprocess.check_output(["codex", "--version"], text=True).strip(),
                first_pass_required=1, max_review_ms=60000, started=datetime.now(timezone.utc).isoformat())


def local(config, case):
    args = [DISPATCH, config["endpoint"], case, config["model"], "30000", MODES[case]]
    proc = subprocess.run(args, capture_output=True, timeout=35)
    record = json.loads(proc.stdout)
    if any(record[k] != v for k, v in {"case": case, "corpus_sha256": config["corpus"],
                                        "revision": config["revision"], "corpus_version": 1}.items()):
        raise ValueError("Rebuild the coding dispatcher")
    usage = record["usage"] or {}
    error = record["error"]
    if proc.returncode or record["finish_reason"] != "stop" or not qualification.confirmed(record, config):
        error = error or "unconfirmed_inference"
    return dict(provider="local", text=record["content"], error=error, elapsed_ms=record["elapsed_ms"],
                record=record, usage=dict(input_tokens=usage.get("prompt_tokens"),
                                          output_tokens=usage.get("completion_tokens")))


def attempt(config, case, provider):
    result = local(config, case) if provider == "local" else savings.cloud(config["prompts"][case])
    start = time.monotonic()
    result["error"] = result["error"] or review.check(case, result["text"])
    return dict(result, review=None, review_ms=savings.elapsed(start), accepted=result["error"] is None)


def controls():
    bad = {"implementation": "return offset + length < 32;",
           "tests": review.CONTROLS["tests"].splitlines()[0], "correction": review.ORIGINAL}
    results = {}
    for case, good in review.CONTROLS.items():
        error = review.check(case, bad[case])
        if review.check(case, good) or not error:
            raise RuntimeError("Review control failed")
        results[case] = dict(accepted=good, rejected=bad[case], reason=error)
    return results


def measure(config, folder):
    with (folder / "deliveries.jsonl").open("x") as stream:
        for job in savings.schedule(3, CASES):
            row = savings.deliver(config, *job, generate=attempt)
            print(json.dumps(row), file=stream, flush=True)
            print(*job, [a["error"] for a in row["attempts"]], flush=True)
            if any(accounting.count(a["usage"]) is None for a in row["attempts"]):
                raise RuntimeError("Unmeasured inference")
    return accounting.analyse(folder, CASES)


def run(folder, profile_path=PROFILE):
    """Qualify only measured, independently checked deliveries. @satisfies REQ-VG-027-08"""
    if folder.is_relative_to(ROOT) and not folder.is_relative_to(ROOT / "build"):
        raise ValueError("Use a new build directory or an external directory")
    folder.mkdir(parents=True, exist_ok=False)
    before = qualification.snapshot()
    config = configuration(profile_path)
    qualification.save(folder / "configuration.json", config)
    fixtures = controls()
    metrics = measure(config, folder)
    trials = {case: [] for case in CASES}
    for index in range(3):
        for case in CASES[::(-1 if index % 2 else 1)]:
            trial = attempt(config, case, "local")
            trials[case].append(trial)
            print(index + 1, case, trial["elapsed_ms"], trial["error"], flush=True)
    after = qualification.snapshot()
    qualification.save(folder / "replay.json", dict(before=before, after=after, controls=fixtures, trials=trials))
    if before != after:
        raise RuntimeError("Checkout changed")
    subprocess.run(["unshare", "--user", "--map-current-user", "--keep-caps", "--net",
                    "sh", "-ec", 'ip link set lo up; exec "$@"', "offline", sys.executable, "-m",
                    "tests.local_qualification", "--offline", "--profile", profile_path.resolve(), folder], cwd=ROOT, check=True)
    proof = qualification.read(folder / "offline.json")
    offline = qualification.offline_ok(proof)
    decisions = {c: qualification.assess(MODES[c], metrics[c], trials[c], before == after, offline) for c in CASES}
    qualification.save(folder / "qualification.json", dict(decisions=decisions, metrics=metrics, offline=proof,
                       completed=datetime.now(timezone.utc).isoformat(), fallback="orchestrator"))
    print(json.dumps(decisions))
    if not offline:
        raise RuntimeError("Offline verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", required=True, action="store_true")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--profile", type=Path, default=PROFILE)
    args = parser.parse_args()
    run(args.folder.resolve(), args.profile)
