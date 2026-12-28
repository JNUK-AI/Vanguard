"""LA-04 live benchmark. Run explicitly. Unit test discovery never contacts a model."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import http.client
import json
from pathlib import Path
import subprocess
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "build/local-agent"
DATA = ROOT / "data/local-agent/v1"
CASES = ("evidence-01", "review-01")
FEEDBACK = {"syntax", "shape", "label", "coverage", "block", "binding", "fields"}


def schedule(repeats, thinking, schema=False, only_schema=False):
    """Alternate the first arm of every comparison. E3 requires server support."""
    if repeats < 3:
        raise ValueError("At least three repetitions required")
    for key, arms in (("E1", ("plain", "think")), ("E2", ("plain", "example")),
                      ("E3", ("plain", "schema")), ("E4", ("serial", "parallel")), ("E5", ("single", "retry"))):
        if (key == "E3" and not schema) or (only_schema and key != "E3"):
            continue
        if key == "E1" and not thinking:
            continue
        for index in range(repeats):
            for arm in arms[::-1] if index % 2 else arms:
                yield key, index + 1, arm


def probe(config, options, conflict=False):
    """Record only capability signals, never reasoning text."""
    url = urlsplit(config["endpoint"])
    connection = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    client = connection(url.hostname, url.port, timeout=30)
    request = dict(model=config["model"], temperature=0, stream=False, max_tokens=60,
                   messages=[dict(role="user", content="Compute 23 times 17. Reply with the decimal number only.")])
    if conflict:
        request["max_tokens"] = 512
        request["messages"][0]["content"] = 'Return exactly [["true","true","true","wrong"]] as compact JSON without spaces.'
    try:
        client.request("POST", url.path.rstrip("/") + "/chat/completions",
                       json.dumps({**request, **options}), {"Content-Type": "application/json"})
        response = client.getresponse()
        data = json.loads(response.read(1048576))
        message = data.get("choices", [{}])[0].get("message", {})
        finish = data.get("choices", [{}])[0].get("finish_reason")
        return dict(status=response.status, finish=finish, shape=score_table(message.get("content"))[1], reasoning=bool(message.get("reasoning_content")),
                    error=data.get("error"), usage=data.get("usage"))
    finally:
        client.close()


def score_table(content):
    """Score JSON syntax and strict table shape independently of label correctness."""
    try:
        table = json.loads(content, parse_constant=lambda token: int(token))
    except (ValueError, TypeError, RecursionError):
        return False, False
    if not isinstance(table, dict) or set(table) != {"rows"}:
        return True, False
    rows = table["rows"]
    flags = ("exists", "same_revision", "passed")
    valid = isinstance(rows, list) and len(rows) == 4 and all(
        isinstance(row, dict) and set(row) == {*flags, "label"} and all(type(row[key]) is bool for key in flags)
        and row["label"] in ("missing", "stale", "fail", "pass") for row in rows)
    return True, valid


def schema_support(config):
    """Require a conflicting control and a complete schema-conforming result."""
    plain = probe(config, {}, conflict=True)
    fmt = json.loads((DATA / "evidence-format.json").read_text())
    strict = probe(config, {"response_format": fmt}, conflict=True)
    if strict["status"] == 400 and "unsupported" in str(strict["error"]).lower():
        status = "unsupported"
    elif (plain["status"] == strict["status"] == 200 and plain["finish"] == strict["finish"] == "stop"
          and not plain["shape"] and strict["shape"]):
        status = "confirmed"
    else:
        raise RuntimeError("Schema probe inconclusive")
    return {"E3": status, "plain_probe": plain, "schema_probe": strict}


def capabilities(config):
    """Record independent capability checks for each experimental control."""
    attempts = [probe(config, {"chat_template_kwargs": {"enable_thinking": flag}}) for flag in (False, True)]
    switch = all(p["status"] == 200 for p in attempts) and not attempts[0]["reasoning"] and attempts[1]["reasoning"]
    return dict(thinking_confirmed=switch, thinking_off=attempts[0], thinking_on=attempts[1], **schema_support(config))


def attempt(config, case, mode):
    """Run the same C++ dispatcher and independent reviewer for every condition."""
    args = [BIN / "local-dispatch", config["endpoint"], case, config["model"], "30000"]
    if mode != "default":
        args.append(mode)
    start = time.monotonic()
    try:
        proc = subprocess.run(args, capture_output=True, timeout=35)
        record = json.loads(proc.stdout)
        check = subprocess.run([BIN / "local-review"], input=proc.stdout, capture_output=True, timeout=5)
        verdict = json.loads(check.stdout)
        error = record["error"] or verdict["error"]
        if record["case"] != case or (not error and (proc.returncode or check.returncode or not verdict["accepted"])):
            raise RuntimeError("Inconsistent dispatcher or reviewer result")
        syntax, shape = score_table(record["content"]) if case == "evidence-01" else (None, None)
        return dict(condition=mode, syntax=syntax, shape=shape, error=error, elapsed_ms=record["elapsed_ms"], usage=record["usage"],
                    finish=record["finish_reason"], corpus=record["corpus_sha256"], revision=record["revision"])
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return dict(condition=mode, error="timeout" if isinstance(exc, subprocess.TimeoutExpired) else "invalid_record",
                    elapsed_ms=round(1000 * (time.monotonic() - start)), usage=None, finish=None)


def trial(config, case, arm):
    """Permit at most one diagnostic-only retry for an eligible rejection."""
    first = attempt(config, case, arm if arm in ("think", "example", "schema", "default") else "plain")
    attempts = [first]
    if arm == "retry" and first["error"] in FEEDBACK:
        attempts.append(attempt(config, case, "fix-" + first["error"]))
    return dict(case=case, attempts=attempts, accepted=attempts[-1]["error"] is None)


def pair(config, experiment, repetition, arm):
    """Measure dispatch and review together for a fixed pair of distinct cases."""
    start = time.monotonic()
    cases = CASES if repetition % 2 else CASES[::-1]
    if experiment == "E3":
        cases = CASES[:1]
    if arm == "parallel":
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(trial, config, case, arm) for case in cases]
            results = [job.result() for job in jobs]
    else:
        # Match the schema request without provider-specific thinking controls.
        mode = "default" if experiment == "E3" and arm == "plain" else arm
        results = [trial(config, case, mode) for case in cases]
    return dict(experiment=experiment, repetition=repetition, arm=arm,
                wall_ms=round(1000 * (time.monotonic() - start)), results=results)


def run(config, directory, only_schema=False):
    """Keep the protocol, warm-ups and per-attempt measurements in separate files."""
    if (config["temperature"], config["max_tokens"], config["timeout_ms"], config["prompt_version"]) != (0, 512, 30000, 1):
        raise ValueError("Configuration differs from the fixed LA-04 protocol")
    if config["repetitions"] < 3:
        raise ValueError("At least three repetitions required")
    directory.mkdir(parents=True, exist_ok=False)
    probes = dict(thinking_confirmed=False, **schema_support(config)) if only_schema else capabilities(config)
    enabled = probes["E3"] == "confirmed"
    info = dict(config, started=datetime.now(timezone.utc).isoformat(), probes=probes, only_schema=only_schema,
                hashes={p.name: sha256(p.read_bytes()).hexdigest() for p in
                        (BIN / "local-dispatch", BIN / "local-review", DATA / "examples.json", DATA / "evidence-format.json", Path(__file__))})
    (directory / "configuration.json").write_text(json.dumps(info, indent=2) + "\n")
    if only_schema and not enabled:
        raise RuntimeError("Server does not support E3")
    warm = pair(config, "E3" if only_schema else "warmup", 1, "plain")
    if enabled:
        extra = pair(config, "E3", 1, "schema")
        warm["results"].extend(extra["results"])
        warm["wall_ms"] += extra["wall_ms"]
    (directory / "warmup.json").write_text(json.dumps(warm, indent=2) + "\n")
    if any(r["attempts"][0]["finish"] != "stop" for r in warm["results"]):
        raise RuntimeError("Warm-up failed. Check the endpoint and model.")
    with (directory / "trials.jsonl").open("x") as output:
        for row in schedule(config["repetitions"], probes["thinking_confirmed"], enabled, only_schema):
            stats = pair(config, *row)
            print(json.dumps(stats), file=output, flush=True)
            print(*row, stats["wall_ms"], [r["attempts"][-1]["error"] for r in stats["results"]], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("configuration", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only-schema", action="store_true")
    args = parser.parse_args()
    run(json.loads(args.configuration.read_text()), args.output, args.only_schema)
