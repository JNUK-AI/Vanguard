"""Bind successful CTest smoke checks to one trusted verification invocation."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any
import uuid
import xml.etree.ElementTree as ET

from .config import VANGUARD_ROOT, VanguardConfig
from .test_matrix_runtime import (
    compute_config_digest, compute_file_sha256, compute_source_digest, compute_toolchain_identity,
)


def eligible(gate: dict[str, Any]) -> bool:
    """Limit reuse to single smoke checks without separate resource budgets.

    @satisfies REQ-VG-011-16
    """
    fields = {"id", "driver", "category", "label", "min_tests", "timeout_s"}
    return (gate.keys() <= fields and gate.get("driver") == "ctest"
            and gate.get("category") == "smoke" and gate.get("min_tests", 1) == 1
            and bool(re.fullmatch(r"\^[a-zA-Z0-9_]+\$", str(gate.get("label", "")))))


def _inventory(build: Path, gate: dict[str, Any]) -> dict[str, Any]:
    """Resolve the exact CTest label and reject additional fixtures or disabled tests.

    @satisfies REQ-VG-011-16
    """
    command = ["ctest", "--test-dir", str(build), "--show-only=json-v1", "-L", gate["label"]]
    tests = json.loads(subprocess.check_output(command))["tests"]
    if len(tests) != 1:
        return {}
    test = tests[0]
    props = {item["name"]: item["value"] for item in test["properties"]}
    if props.get("DISABLED") or gate["label"][1:-1] not in props.get("LABELS", []):
        return {}
    return test


def _inputs(root: Path, policy: dict[str, Any], inventory: dict) -> dict[str, str]:
    """Hash the executable files, declared dependencies and external source trees.

    @satisfies REQ-VG-011-16
    """
    files = {root / os.path.expandvars(item) for item in policy["inputs"]}
    for name in ["ctest", *policy.get("tools", [])]:
        tool = shutil.which(name)
        if not tool:
            raise FileNotFoundError(name)
        files.add(Path(tool))
    for test in inventory.values():
        files.update(Path(arg) for arg in test["command"] if Path(arg).is_absolute() and Path(arg).is_file())
    hashes = {str(p.resolve()): compute_file_sha256(p) for p in files}
    for item in policy.get("repositories", []):
        repo = (root / os.path.expandvars(item)).resolve(strict=True)
        hashes[str(repo)] = compute_source_digest(repo)
    return hashes


def _snapshot(config: VanguardConfig, build: Path) -> tuple[str, dict]:
    """Bind test definitions and inputs while permitting declared report writes.

    @satisfies REQ-VG-011-16
    """
    policy = config.section("custom").get("ctest_reuse", {})
    inventory = {}
    for gate in config.testing["gates"]:
        if eligible(gate) and gate["id"] in policy.get("gates", []):
            test = _inventory(build, gate)
            if test:
                inventory[gate["id"]] = test
    if not inventory:
        return "", {}
    root = config.source_root.resolve()
    outputs = {(root / name).resolve() for name in policy.get("outputs", [])}
    environment = {k: v for k, v in os.environ.items() if k not in {"_", "SHLVL"}}
    manifest = compute_file_sha256(config.config_path) if config.config_path and config.config_path.is_file() else ""
    context = [str(root), str(build), manifest, compute_file_sha256(build / "CTestTestfile.cmake"),
               compute_source_digest(root, exclude_paths=outputs),
               compute_config_digest(config), compute_toolchain_identity(config),
               compute_source_digest(VANGUARD_ROOT), environment, inventory,
               _inputs(root, policy, inventory)]
    return hashlib.sha256(json.dumps(context, sort_keys=True).encode()).hexdigest(), inventory


def snapshot(config: VanguardConfig, build: Path) -> tuple[str, dict]:
    """Keep ordinary execution available if an input cannot supply evidence.

    @satisfies REQ-VG-011-16
    """
    try:
        return _snapshot(config, build.resolve())
    except (OSError, ValueError, LookupError, TypeError, subprocess.CalledProcessError) as error:
        print(f"Cannot establish CTest provenance. Running fresh checks. {error}", file=sys.stderr)
        return "", {}


def record(config: VanguardConfig, build: Path, exclude: str) -> str:
    """Run the standard suite and return a receipt only for stable inputs.

    @satisfies REQ-VG-011-16
    """
    build = build.resolve()
    before, _ = snapshot(config, build)
    report = build / "verification" / f"ctest-{uuid.uuid4().hex}.xml"
    report.parent.mkdir(parents=True, exist_ok=True)
    command = ["ctest", "--test-dir", str(build), "--no-tests=error", "--output-on-failure",
               "--output-junit", str(report), "-E", exclude]
    subprocess.run(command, cwd=config.source_root, stdout=sys.stderr, check=True)
    if not before or not report.is_file() or before != snapshot(config, build)[0]:
        print("No stable CTest receipt. The matrix will execute fresh checks.", file=sys.stderr)
        return ""
    return f"{report.name}:{before}:{compute_file_sha256(report)}"


def record_cli(config: VanguardConfig, args: Any) -> int:
    """Send only the receipt to the invoking process and preserve test failure.

    @satisfies REQ-VG-011-16
    """
    try:
        print(record(config, args.build_dir, args.exclude))
        return 0
    except subprocess.CalledProcessError as exc:
        return exc.returncode


def passing_cases(data: bytes) -> dict[str, float]:
    """Reject duplicate, missing, unsuccessful and invalid JUnit observations.

    @satisfies REQ-VG-011-17
    """
    suite = ET.fromstring(data)
    if suite.get("errors", "0") != "0":
        return {}
    if suite.tag != "testsuite" or any(suite.get(key) != "0" for key in ("failures", "skipped", "disabled")):
        return {}
    result = {}
    for case in suite.findall("testcase"):
        name = case.get("name")
        seconds = float(case.get("time", "nan"))
        if not name or name in result or case.get("status") != "run":
            return {}
        if any(child.tag in {"failure", "error", "skipped"} for child in case):
            return {}
        if not math.isfinite(seconds) or seconds < 0:
            return {}
        result[name] = seconds
    return result if len(result) == int(suite.get("tests", "-1")) else {}


def _rows(config: VanguardConfig, receipt: str, path: Path, inventory: dict) -> dict:
    """Map exact successful observations to their configured gate identifiers.

    @satisfies REQ-VG-011-17
    """
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != receipt.split(":")[2]:
        return {}
    cases = passing_cases(data)
    default = config.testing.get("default_timeout_s", config.testing.get("timeout_s", 60))
    rows = {}
    for gate in config.testing["gates"]:
        gid = gate["id"]
        if gid not in inventory:
            continue
        name = inventory[gid]["name"]
        if name not in cases or cases[name] > float(gate.get("timeout_s", default)):
            continue
        details = {"label": gate["label"], "test": name, "ctest_receipt": receipt,
                   "summary_path": str(path), "reused": True, "original_seconds": cases[name]}
        rows[gid] = {"id": gid, "category": "smoke", "driver": "ctest", "status": "PASS",
                     "tests_run": 1, "seconds": 0.0, "max_rss_kb": None, "details": details}
    return rows


def verified(config: VanguardConfig, build: Path | None, receipt: str) -> dict:
    """Return matching rows or let the normal matrix drivers execute.

    @satisfies REQ-VG-011-17
    """
    if not build or not isinstance(receipt, str) or not re.fullmatch(r"ctest-[0-9a-f]{32}\.xml(:[0-9a-f]{64}){2}", receipt):
        return {}
    stamp, inventory = snapshot(config, build)
    name, expected, _ = receipt.split(":")
    if not stamp or stamp != expected:
        return {}
    try:
        return _rows(config, receipt, build.resolve() / "verification" / name, inventory)
    except (OSError, ValueError, ET.ParseError):
        return {}


def current(config: VanguardConfig, build: Path | None, results: list[dict]) -> bool:
    """Recheck imported evidence before publication and later matrix reuse.

    @satisfies REQ-VG-011-17
    """
    if any(not isinstance(row.get("details", {}), dict) for row in results):
        return False
    rows = [row for row in results if "ctest_receipt" in row.get("details", {})]
    if not rows:
        return True
    valid = verified(config, build, rows[0]["details"]["ctest_receipt"])
    return all(valid.get(row["id"]) == row for row in rows)
