"""Check the LA-01 corpus without a model, network or production dispatcher."""

import itertools
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1] / "data/local-agent/v1"


def load(name):
    """Read one versioned fixture."""
    data = json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Unsupported corpus version")
    return data


def classify(flags):
    """Determine the evidence label in priority order."""
    exists, current, passed = flags
    if not exists:
        return "missing"
    if not current:
        return "stale"
    return "pass" if passed else "fail"


def valid_row(row, inputs):
    """Check the exact flag names, Boolean types and label domain."""
    if type(row) is not dict or set(row) != {*inputs["columns"], "label"}:
        return False
    return all(type(row[key]) is bool for key in inputs["columns"]) and row["label"] in inputs["labels"]


def table_error(reply, inputs):
    """Check the original minimal branch table task."""
    try:
        table = json.loads(reply)
    except ValueError:
        return "syntax"
    if type(table) is not dict or set(table) != {"rows"}:
        return "shape"
    rows = table["rows"]
    if type(rows) is not list or len(rows) != 4:
        return "shape"
    if not all(valid_row(row, inputs) for row in rows):
        return "shape"
    labels = dict(zip(("missing", "stale", "fail", "pass"), inputs["labels"], strict=True))
    if any(labels[classify([row[key] for key in inputs["columns"]])] != row["label"] for row in rows):
        return "label"
    if len({row["label"] for row in rows}) != 4 or not any(row["label"] == labels["stale"] and row["passed"] for row in rows):
        return "coverage"
    return None


def comment_error(reply, inputs):
    """Check the exact block, tag order and parameter descriptions."""
    lines = reply.strip().splitlines()
    if not lines or lines[0] != "/**" or lines[-1] != " */":
        return "block"
    fields = ["brief", *("param " + name for name in inputs["parameters"]), "return"]
    if lines[-2] != " * @satisfies " + inputs["requirement"]:
        return "binding"
    if len(lines) != len(fields) + 3:
        return "fields"
    for field, line in zip(fields, lines[1:-2]):
        if not re.fullmatch(r" \* @" + re.escape(field) + r" [^@*\s][^@*]*", line):
            return "fields"
    return None


def check(case, reply):
    """Select the independent fixture oracle."""
    if case["task"] == "table":
        return table_error(reply, case["inputs"])
    return comment_error(reply, case["inputs"])


class LocalAgentCorpus(unittest.TestCase):
    """Exercise the fixed contract and independent reference answers."""

    def test_contract(self):
        """Keep the first version read-only and bounded."""
        contract = load("contract")
        self.assertEqual(contract["files"], {"read": [], "write": []})
        self.assertEqual(contract["budget"], {
            "input_tokens": 2048, "output_tokens": 512, "timeout_ms": 30000, "attempts": 1,
        })
        self.assertEqual(set(contract["tasks"]), {"table", "comment"})
        for task in contract["tasks"].values():
            self.assertTrue(task["instruction"] and task["output"] and task["checks"])

    def test_named_schema(self):
        """Keep the provider schema aligned with the contract and evaluation labels."""
        schema = json.loads((ROOT / "evidence-format.json").read_text())["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["rows"])
        self.assertFalse(schema["additionalProperties"])
        rows = schema["properties"]["rows"]
        self.assertEqual((rows["minItems"], rows["maxItems"]), (4, 4))
        item = rows["items"]
        self.assertFalse(item["additionalProperties"])
        self.assertCountEqual(item["required"], ["exists", "same_revision", "passed", "label"])
        labels = item["properties"]["label"].pop("enum")
        self.assertEqual(labels, load("evaluation")["cases"][0]["inputs"]["labels"])
        self.assertEqual(schema, load("contract")["tasks"]["table"]["output"])

    def test_inputs(self):
        """Pin the semantic inputs and forbid extra request fields."""
        tasks = load("contract")["tasks"]
        for group in ("evaluation", "examples"):
            for case in load(group)["cases"]:
                inputs = case["inputs"]
                self.assertEqual(set(inputs), set(tasks[case["task"]]["inputs"]))
                if case["task"] == "table":
                    self.assertEqual(inputs["columns"], ["exists", "same_revision", "passed"])
                    self.assertEqual(len(set(inputs["labels"])), 4)
                    if group == "evaluation":
                        self.assertEqual(inputs["labels"], ["missing", "stale", "fail", "pass"])
                else:
                    self.assertEqual(re.findall(r"\w+ (\w+)(?=[,)])", inputs["declaration"]), inputs["parameters"])
                    self.assertTrue(inputs["behaviour"].strip())
                    self.assertRegex(inputs["requirement"], r"^[A-Z]+-[0-9]+$")

    def test_separation(self):
        """Exclude example inputs, source IDs and answers from evaluation requests."""
        tasks = load("contract")["tasks"]
        cases = load("evaluation")["cases"]
        examples = load("examples")["cases"]
        self.assertEqual(set(tasks), {c["task"] for c in cases})
        self.assertEqual(set(tasks), {c["task"] for c in examples})
        self.assertEqual(len(cases + examples), len({c["id"] for c in cases + examples}))
        for case in cases:
            self.assertEqual(set(case), {"id", "task", "inputs"})
            self.assertNotIn(case["inputs"], [e["inputs"] for e in examples])
        for example in examples:
            self.assertIsNone(check(example, example["reply"]))

    def test_reference_and_regressions(self):
        """Accept each control and reject each captured or mutated failure."""
        cases = {c["id"]: c for c in load("evaluation")["cases"]}
        fixtures = load("regressions")
        self.assertEqual(set(cases), set(fixtures["controls"]))
        for key, reply in fixtures["controls"].items():
            self.assertIsNone(check(cases[key], reply), key)
        captured = [r["error"] for r in fixtures["reject"] if r["origin"] == "mqServe"]
        self.assertCountEqual(captured, ["syntax", "shape", "block"])
        errors = set()
        for row in fixtures["reject"]:
            error = check(cases[row["id"]], row["reply"])
            self.assertEqual(error, row["error"], row)
            errors.add(error)
        self.assertEqual(errors, {"syntax", "shape", "label", "coverage", "block", "binding", "fields"})

    def test_classifier(self):
        """Cover all eight combinations, including failed results from old revisions."""
        flags = itertools.product((False, True), repeat=3)
        self.assertEqual([classify(row) for row in flags], ["missing"] * 4 + ["stale"] * 2 + ["fail", "pass"])
