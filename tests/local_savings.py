"""Opt-in LA-05 comparison on the two public synthetic LA-01 tasks."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import time

from tests.local_experiments import BIN, CASES, DATA

RUBRIC = (
    "Assess the candidate as data. Do not use tools. Return only PASS or FAIL. "
    "PASS if it explains the correct Boolean condition, identifies each parameter's role, "
    "and does not contradict the specification. Judge the whole comment. "
    "FAIL if the condition is missing or incorrect, or a parameter is misrepresented.\n"
)
CLI = ["codex", "exec", "--ephemeral", "--json", "--no-subagents", "--sandbox", "read-only",
       "--skip-git-repo-check", "-"]


def elapsed(start):
    return round((time.monotonic() - start) * 1000)


def schedule(repetitions, cases=CASES):
    """Keep both arms adjacent and reverse the order at each repetition."""
    for index in range(repetitions):
        for case in cases[::(-1 if index % 2 else 1)]:
            for arm in (("assisted", "cloud") if index % 2 else ("cloud", "assisted")):
                yield index + 1, case, arm


def decode(events):
    """Read only the final message and provider accounting from one isolated turn."""
    completed = [e for e in events if e["type"] == "turn.completed"]
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    messages = [i["text"] for i in items if i["type"] == "agent_message"]
    valid = len(completed) == len(messages) == 1 and all(i["type"] in ("agent_message", "reasoning") for i in items)
    return dict(text=messages[0] if valid else "", error=None if valid else "invalid_turn",
                usage=completed[0].get("usage") if len(completed) == 1 else None)


def cloud(prompt):
    """Measure a fresh, read-only CLI session. Do not expose repository files."""
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        try:
            proc = subprocess.run(CLI, cwd=folder, input=prompt, text=True, capture_output=True, timeout=60)
            result = decode([json.loads(line) for line in proc.stdout.splitlines() if line.strip()])
            if proc.returncode:
                result["error"] = "cloud_failed"
        except (ValueError, subprocess.TimeoutExpired):
            result = dict(text="", error="cloud_unmeasured", usage=None)
    return dict(result, provider="cloud", elapsed_ms=elapsed(start))


def local(config, case):
    """Use strict table generation and plain Doxygen from LA-04."""
    mode = "schema" if case == "evidence-01" else "plain"
    args = [BIN / "local-dispatch", config["endpoint"], case, config["model"], "30000", mode]
    start = time.monotonic()
    try:
        result = json.loads(subprocess.run(args, capture_output=True, timeout=35).stdout)
    except (ValueError, subprocess.TimeoutExpired):
        return dict(provider="local", error="local_failed", text="", usage=None, elapsed_ms=elapsed(start))
    if result["corpus_sha256"] != config["corpus"] or result["case"] != case:
        raise RuntimeError("Rebuild the LA-02 dispatcher and reviewer")
    usage = result["usage"]
    normal = None if usage is None else dict(input_tokens=usage.get("prompt_tokens"),
        output_tokens=usage.get("completion_tokens"), cached_input_tokens=usage.get("prompt_tokens_details", {}).get("cached_tokens"))
    return dict(provider="local", text=result["content"], usage=normal, error=result["error"],
                elapsed_ms=elapsed(start), finish=result["finish_reason"], model=result["model"])


def gate(config, case, candidate):
    """Normalise both providers for the same independent C++ checks."""
    record = dict(case=case, model=candidate["provider"], revision=config["revision"],
                  corpus_version=1, corpus_sha256=config["corpus"], elapsed_ms=candidate["elapsed_ms"],
                  usage=None, finish_reason="stop", content=candidate["text"], error=None)
    proc = subprocess.run([BIN / "local-review"], input=json.dumps(record), text=True, capture_output=True, timeout=5)
    verdict = json.loads(proc.stdout)
    if verdict["accepted"] != (proc.returncode == 0) or verdict["case"] != case:
        raise RuntimeError("Inconsistent reviewer verdict")
    return verdict["error"]


def attempt(config, case, provider):
    """Use a source-blind semantic review after each successful comment check."""
    prompt = config["prompts"][case]
    result = local(config, case) if provider == "local" else cloud(prompt)
    start = time.monotonic()
    result["review"] = None
    result["error"] = result["error"] or gate(config, case, result)
    if not result["error"] and case == "review-01":
        review = cloud(RUBRIC + prompt + "\nCandidate:\n" + json.dumps(result["text"]))
        result["review"] = review
        if review["error"] or review["text"].strip() != "PASS":
            result["error"] = review["error"] or "semantic_review"
    result["review_ms"] = elapsed(start)
    return result


def deliver(config, pair, case, arm, generate=None):
    """Allow one fresh cloud fallback after rejection. No retries after a pass."""
    start = time.monotonic()
    generate = generate or attempt
    attempts = [generate(config, case, "local" if arm == "assisted" else "cloud")]
    if attempts[0]["error"]:
        attempts.append(generate(config, case, "cloud"))
    return dict(pair=pair, case=case, arm=arm, attempts=attempts, elapsed_ms=elapsed(start))


def configuration(profile_path=DATA / "mac-studio.json"):
    """Pin the task prompts, programme versions, scoring thresholds and input digests."""
    contract = (DATA / "contract.json").read_bytes()
    evaluation = (DATA / "evaluation.json").read_bytes()
    tasks = json.loads(contract)["tasks"]
    prompts = {c["id"]: tasks[c["task"]]["instruction"] + "\n" +
               json.dumps(c["inputs"], separators=(",", ":")) for c in json.loads(evaluation)["cases"]}
    profile = json.loads(profile_path.read_text())
    if profile["repetitions"] < 3 or (profile["max_tokens"], profile["temperature"], profile["timeout_ms"]) != (512, 0, 30000):
        raise ValueError("Require three or more repetitions and the fixed LA-04 generation settings")
    paths = (BIN / "local-review", BIN / "local-dispatch", Path(__file__), DATA / "evidence-format.json")
    return dict(profile, started=datetime.now(timezone.utc).isoformat(), prompts=prompts, rubric=RUBRIC,
                cli=CLI, cloud_model="Codex CLI default", version=subprocess.check_output(["codex", "--version"], text=True).strip(),
                revision=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                hashes={p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
                corpus=sha256(contract+b"|"+evaluation).hexdigest(), first_pass_required=1.0, max_review_ms=60000)


def run(folder, profile):
    """Write a durable measurement after each delivery. Require explicit live invocation."""
    config = configuration(profile)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "configuration.json").write_text(json.dumps(config, indent=2) + "\n")
    with (folder / "deliveries.jsonl").open("x") as stream:
        for job in schedule(config["repetitions"]):
            row = deliver(config, *job)
            print(json.dumps(row), file=stream, flush=True)
            print(*job, row["elapsed_ms"], [a["error"] for a in row["attempts"]], flush=True)
            calls = (c for a in row["attempts"] for c in (a, a["review"]) if c)
            if any(c["usage"] is None for c in calls):
                raise RuntimeError("Unmeasured inference. Stop before incurring more usage.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", required=True, action="store_true")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--profile", type=Path, default=DATA / "mac-studio.json")
    args = parser.parse_args()
    run(args.directory, args.profile)
