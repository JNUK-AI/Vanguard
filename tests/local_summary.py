"""Rebuild the LA-04 per-case summary from the saved trial records."""

from collections import Counter
import json
from pathlib import Path
import sys

from tests.local_experiments import CASES, schedule


def tokens(attempts, field):
    """Keep unavailable accounting distinct from zero tokens."""
    values = [(a["usage"] or {}).get(field) for a in attempts]
    return "unknown" if None in values else sum(values)


def show_schema(rows):
    """Separate syntax, schema and independent table scores."""
    print("\n| E3 arm | Valid JSON | Matches schema | Correct table |")
    print("| --- | ---: | ---: | ---: |")
    for arm in ("plain", "schema"):
        tasks = [r["results"][0] for r in rows if r["experiment"] == "E3" and r["arm"] == arm]
        n = len(tasks)
        syntax = sum(bool(t["attempts"][0].get("syntax")) for t in tasks)
        shape = sum(bool(t["attempts"][0].get("shape")) for t in tasks)
        print(f"| {arm} | {syntax}/{n} | {shape}/{n} | {sum(t['accepted'] for t in tasks)}/{n} |")


def summarise(folder):
    """Reject incomplete runs and count all measured attempts, including failures."""
    config = json.loads((folder / "configuration.json").read_text())
    rows = [json.loads(line) for line in (folder / "trials.jsonl").read_text().splitlines()]
    plan = list(schedule(config["repetitions"], config["probes"]["thinking_confirmed"],
                         config["probes"]["E3"] == "confirmed", config.get("only_schema", False)))
    if [(r["experiment"], r["repetition"], r["arm"]) for r in rows] != plan:
        raise ValueError("Incomplete or reordered trials")
    if any(sorted(r["case"] for r in row["results"]) != list(CASES[:1] if row["experiment"] == "E3" else CASES) for row in rows):
        raise ValueError("Missing or duplicate case")
    print("| Experiment | Arm | Case | First pass | Final pass | Calls | Input tokens | Output tokens | Mean task ms | Rejections |")
    print("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for key, arm in dict.fromkeys((key, arm) for key, _, arm in plan):
        group = [r for r in rows if (r["experiment"], r["arm"]) == (key, arm)]
        for case in (CASES[:1] if key == "E3" else CASES):
            tasks = [t for row in group for t in row["results"] if t["case"] == case]
            calls = [a for t in tasks for a in t["attempts"]]
            errors = Counter(a["error"] for a in calls if a["error"])
            reasons = ", ".join(f"{code} × {n}" for code, n in errors.items()) or "—"
            first = sum(t["attempts"][0]["error"] is None for t in tasks)
            passed = sum(t["accepted"] for t in tasks)
            latency = sum(a["elapsed_ms"] for a in calls) / len(tasks)
            print(f"| {key} | {arm} | {case} | {first}/{len(tasks)} | {passed}/{len(tasks)} | {len(calls)} | "
                  f"{tokens(calls, 'prompt_tokens')} | {tokens(calls, 'completion_tokens')} | {latency:.0f} | {reasons} |")
    if config["probes"]["E3"] == "confirmed":
        show_schema(rows)
    if config.get("only_schema"):
        return
    print("\n| E4 arm | Pairs | Total wall ms | Accepted tasks per minute |")
    print("| --- | ---: | ---: | ---: |")
    for arm in ("serial", "parallel"):
        group = [r for r in rows if r["arm"] == arm]
        duration = sum(r["wall_ms"] for r in group)
        passed = sum(t["accepted"] for row in group for t in row["results"])
        print(f"| {arm} | {len(group)} | {duration} | {60000 * passed / duration:.2f} |")


if __name__ == "__main__":
    summarise(Path(sys.argv[1]))
