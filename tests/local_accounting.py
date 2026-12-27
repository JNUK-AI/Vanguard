"""Recompute LA-05 per-acceptance costs from the saved paired delivery ledger."""

from collections import Counter
import json
from pathlib import Path
import sys

from tests.local_savings import CASES, schedule


def count(usage):
    """Cached input and reasoning output are already included in provider totals."""
    if not usage:
        return None
    values = [usage.get(key) for key in ("input_tokens", "output_tokens")]
    return sum(values) if all(type(n) is int and n >= 0 for n in values) else None


def total(values):
    """Missing usage never becomes a zero-cost attempt."""
    values = list(values)
    return None if None in values else sum(values)


def accepted(rows):
    return {(row["pair"], row["case"]) for row in rows if not row["attempts"][-1]["error"]}


def summary(rows):
    """Include every attempted generation, fallback and review, even after rejection."""
    attempts = [a for row in rows for a in row["attempts"]]
    reviews = [a["review"] for a in attempts if a["review"] is not None]
    cloud = [a for a in attempts + reviews if a["provider"] == "cloud"]
    local = [a for a in attempts + reviews if a["provider"] == "local"]
    if len(cloud) + len(local) != len(attempts) + len(reviews):
        raise ValueError("Unknown provider")
    delivered = len(accepted(rows))
    data = dict(tasks=len(rows), accepted=delivered, first_pass=sum(not r["attempts"][0]["error"] for r in rows),
                attempts=len(attempts), cloud_calls=len(cloud), local_calls=len(local), semantic_reviews=len(reviews),
                review_tokens=total(count(a["usage"]) for a in reviews),
                review_ms=sum(a["review_ms"] for a in attempts), elapsed_ms=sum(r["elapsed_ms"] for r in rows),
                cloud_tokens=total(count(a["usage"]) for a in cloud),
                local_tokens=total(count(a["usage"]) for a in local),
                cached_cloud_input=total((a["usage"] or {}).get("cached_input_tokens") for a in cloud),
                cloud_output=total((a["usage"] or {}).get("output_tokens") for a in cloud))
    for key in ("cloud_tokens", "local_tokens", "review_ms", "elapsed_ms", "review_tokens"):
        name = key.removesuffix("_tokens") if key != "review_tokens" else key
        value = data[key]
        data[name + "_per_accept"] = value / delivered if delivered and value is not None else None
    return data


def compare(rows):
    """Withhold the comparison unless the paired arms delivered identical work."""
    keys = Counter((r["arm"], r["pair"], r["case"]) for r in rows)
    if any(n != 1 or key[0] not in ("cloud", "assisted") for key, n in keys.items()):
        raise ValueError("Duplicate delivery or unknown arm")
    arms = {arm: [r for r in rows if r["arm"] == arm] for arm in ("cloud", "assisted")}
    report = {arm: summary(batch) for arm, batch in arms.items()}
    base = report["cloud"]["cloud_per_accept"]
    assisted = report["assisted"]["cloud_per_accept"]
    pairs = [{(r["pair"], r["case"]) for r in batch} for batch in arms.values()]
    known = all(r["local_tokens"] is not None and r["cloud_tokens"] is not None for r in report.values())
    matched = pairs[0] == pairs[1] and accepted(arms["cloud"]) == accepted(arms["assisted"])
    report["cloud_saving_pct"] = 100 * (base - assisted) / base if known and matched and base else None
    return report


def analyse(folder, cases=CASES):
    """Verify the full measurement schedule before publishing results."""
    config = json.loads((folder / "configuration.json").read_text())
    rows = [json.loads(line) for line in (folder / "deliveries.jsonl").read_text().splitlines()]
    if [(r["pair"], r["case"], r["arm"]) for r in rows] != list(schedule(config["repetitions"], cases)):
        raise ValueError("Incomplete or reordered delivery records")
    report = {"overall": compare(rows)}
    for case in config["prompts"]:
        result = compare([r for r in rows if r["case"] == case])
        arm = result["assisted"]
        result["quality_screen"] = arm["first_pass"] >= arm["tasks"] * config["first_pass_required"]
        result["review_budget"] = bool(arm["accepted"]) and arm["review_ms_per_accept"] <= config["max_review_ms"]
        report[case] = result
    return report


if __name__ == "__main__":
    print(json.dumps(analyse(Path(sys.argv[1])), indent=2))
