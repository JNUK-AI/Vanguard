"""Full-spectrum eleven-discipline software testing matrix and executed-test closure."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Callable

from .assurance_drivers import _run_cpp_stack_budget_driver, _run_source_mutation_driver
from .config import VanguardConfig
from .ctest_evidence import current, verified
from .evidence_identity import (
    compute_expected_context,
    create_run_manifest,
    finalise_run_manifest,
    resolve_vanguard_revision,
)
from .svg_accessibility import _run_svg_accessibility_driver
from .test_matrix_audit import (
    _run_cli_ux_a11y_driver,
    _run_static_security_driver,
    _run_structured_report_driver,
    _validate_junit_xml_report,
    _validate_metrics_json_report,
)
from .test_matrix_drivers import (
    _check_python_coverage_thresholds,
    _run_command_driver,
    _run_cpp_coverage_driver,
    _run_cpp_sanitisers_driver,
    _run_ctest_driver,
    _run_python_coverage_driver,
    _run_python_fuzz_driver,
    _run_python_unittest_driver,
)
from .test_matrix_runtime import (
    _collect_excluded_paths,
    _compile_gate_regex,
    _parse_collector_json,
    _rss_to_si_kb,
    _run_bounded,
    _run_gate_in_supervisor,
    _run_subprocess_wait4,
    _validate_gate_budgets,
    compute_config_digest,
    compute_file_sha256,
    compute_source_digest,
    compute_toolchain_identity,
    write_report_provenance,
)

CANONICAL_TEST_CATEGORIES: tuple[str, ...] = (
    "unit",
    "smoke",
    "integration",
    "system",
    "coverage",
    "fuzz",
    "performance",
    "security",
    "resilience",
    "usability",
    "accessibility",
)


PROFILE_REQUIRED_CATEGORIES: dict[str, tuple[str, ...]] = {
    "full": CANONICAL_TEST_CATEGORIES,
    "application": CANONICAL_TEST_CATEGORIES,
    "cli_tool": CANONICAL_TEST_CATEGORIES,
    "service": (
        "unit",
        "smoke",
        "integration",
        "system",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
    "library": (
        "unit",
        "smoke",
        "integration",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
    "embedded": (
        "unit",
        "smoke",
        "integration",
        "coverage",
        "fuzz",
        "performance",
        "security",
        "resilience",
    ),
}


_DRIVER_DISPATCH: dict[
    str,
    Callable[[VanguardConfig, dict[str, Any], pathlib.Path | None, float], dict[str, Any]],
] = {
    "command": _run_command_driver,
    "ctest": _run_ctest_driver,
    "cpp_coverage": _run_cpp_coverage_driver,
    "cpp_sanitisers": _run_cpp_sanitisers_driver,
    "cpp_sanitizers": _run_cpp_sanitisers_driver,  # uk-compat
    "cpp_stack_budget": _run_cpp_stack_budget_driver,
    "source_mutation": _run_source_mutation_driver,
    "svg_accessibility": _run_svg_accessibility_driver,
    "python_unittest": _run_python_unittest_driver,
    "python_coverage": _run_python_coverage_driver,
    "python_fuzz": _run_python_fuzz_driver,
    "static_security": _run_static_security_driver,
    "structured_report": _run_structured_report_driver,
    "cli_ux_a11y": _run_cli_ux_a11y_driver,
}


def _parse_testing_waivers(raw_waivers: list[dict[str, Any]]) -> tuple[list[dict[str, str]], set[str]]:
    """Validate and normalise explicit testing-category waivers.

    @satisfies REQ-VG-011-01
    """
    waivers: list[dict[str, str]] = []
    waived_cats: set[str] = set()
    for waiver in raw_waivers:
        cat = str(waiver.get("category", "")).strip()
        rationale = str(waiver.get("rationale", "")).strip()
        if cat not in CANONICAL_TEST_CATEGORIES:
            raise RuntimeError(f"Waiver uses unknown testing category: '{cat}'")
        if not rationale:
            raise RuntimeError(f"Waiver for '{cat}' is missing required non-empty rationale")
        if cat in waived_cats:
            raise RuntimeError(f"Duplicate waiver for testing category: '{cat}'")
        waived_cats.add(cat)
        waivers.append(
            {
                "category": cat,
                "rationale": rationale,
                "scope": str(waiver.get("scope", "project")),
                "approved_by": str(waiver.get("approved_by", "")),
            }
        )
    return waivers, waived_cats


def _validate_resilience_rollback_policy(cfg: dict[str, Any], gates: list[dict[str, Any]]) -> None:
    """Enforce opted-in fault-injection resilience gates with live executed-test counting.

    @satisfies REQ-VG-011-01
    """
    if not bool(cfg.get("require_resilience_rollback_gates", False)):
        return
    min_gates = max(1, int(cfg.get("min_resilience_fault_gates", 1)))
    fault_gates = [g for g in gates if g.get("category") == "resilience" and bool(g.get("fault_injection", False))]
    if len(fault_gates) < min_gates:
        raise RuntimeError(
            f"Resilience rollback policy requires at least {min_gates} fault_injection gate(s); found {len(fault_gates)}"
        )
    for gate in fault_gates:
        if gate.get("driver") == "command":
            has_count = bool(gate.get("tests_run_regex"))
        else:
            has_count = bool(gate.get("tests_run_regex")) or int(gate.get("min_tests", 0)) >= 1
        if not has_count:
            raise RuntimeError(
                f"Fault-injection resilience gate '{gate['id']}' lacks measured executed-test count enforcement"
            )


def _validate_gate_regexes(gid: str, gate: dict[str, Any]) -> None:
    """Validate syntax and required capture groups on configured command gate regexes.

    @satisfies REQ-VG-011-01
    """
    if gate.get("tests_run_regex"):
        _compile_gate_regex(gid, "tests_run_regex", str(gate["tests_run_regex"]), require_group=True)
    for rx_key in ("stdout_regex", "stderr_regex", "forbid_stdout_regex"):
        if gate.get(rx_key):
            _compile_gate_regex(gid, rx_key, str(gate[rx_key]))


def resolve_test_matrix_plan(config: VanguardConfig) -> tuple[str, list[dict[str, Any]], list[dict[str, str]]]:
    """Validate [testing] profile, gates, and waivers against the 11-discipline taxonomy.

    @satisfies REQ-VG-011-01
    """
    cfg = config.testing
    profile = str(cfg.get("profile", "full"))
    if profile not in PROFILE_REQUIRED_CATEGORIES:
        raise RuntimeError(f"Unknown [testing] profile: '{profile}'")
    require_explicit = bool(cfg.get("require_explicit_waivers", True))
    gates = list(cfg.get("gates", []))
    seen_ids: set[str] = set()
    covered_cats: set[str] = set()
    for gate in gates:
        gid = str(gate.get("id", "")).strip()
        cat = str(gate.get("category", "")).strip()
        driver = str(gate.get("driver", "")).strip()
        if not gid or gid in seen_ids:
            raise RuntimeError(f"Invalid or duplicate test gate id: '{gid}'")
        if cat not in CANONICAL_TEST_CATEGORIES:
            raise RuntimeError(f"Gate '{gid}' uses unknown category '{cat}'")
        if not driver:
            raise RuntimeError(f"Gate '{gid}' is missing driver")
        _validate_gate_regexes(gid, gate)
        seen_ids.add(gid)
        covered_cats.add(cat)
    waivers, waived_cats = _parse_testing_waivers(list(cfg.get("waivers", [])))
    expected = CANONICAL_TEST_CATEGORIES if require_explicit else PROFILE_REQUIRED_CATEGORIES[profile]
    missing = [cat for cat in expected if cat not in covered_cats and cat not in waived_cats]
    if missing:
        raise RuntimeError(
            f"Testing taxonomy incomplete for profile '{profile}'; missing gates or explicit waivers for: {missing}"
        )
    _validate_resilience_rollback_policy(cfg, gates)
    return profile, gates, waivers


def _execute_matrix_gates(
    config: VanguardConfig,
    gates: list[dict[str, Any]],
    build_dir: pathlib.Path | None,
    default_timeout: float,
    evidence: dict,
) -> list[dict[str, Any]]:
    """Execute each configured matrix gate sequentially and emit progress lines.

    @satisfies REQ-VG-011-01
    """
    results: list[dict[str, Any]] = []
    for gate in gates:
        driver = str(gate["driver"])
        timeout_s = float(gate.get("timeout_s", gate.get("timeout_sec", default_timeout)))  # si-compat
        handler = _DRIVER_DISPATCH.get(driver)
        if handler is None:
            raise RuntimeError(f"Gate '{gate['id']}' uses unsupported driver: '{driver}'")
        res = evidence.get(gate["id"])
        if res is None:
            res = handler(config, gate, build_dir, timeout_s)
        else:
            print(f"[REUSE] {gate['id']} verified CTest evidence ({res['details']['original_seconds']} s)")
        rss_txt = "n/a RSS" if res["max_rss_kb"] is None else f"{res['max_rss_kb']} kB RSS"
        print(
            f"[PASS] TEST [{res['category']}] {res['id']} "
            f"({res['tests_run']} checks, {res['seconds']} s, {rss_txt})"
        )
        results.append(res)
    return results


def _finalise_matrix_run(
    build_dir: pathlib.Path | None,
    manifest: dict[str, Any] | None,
    report: dict[str, Any],
    post_source_digest: str,
) -> None:
    """Write test_matrix_report.json and finalise the run manifest with artefact hashes.

    @satisfies REQ-VG-011-01
    """
    if build_dir is None or manifest is None:
        return
    out_dir = build_dir.resolve() / "verification"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "test_matrix_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    artefacts: dict[str, pathlib.Path] = {report_path.name: report_path}
    for res in report["gates"]:
        sp = res.get("details", {}).get("summary_path")
        if isinstance(sp, str) and pathlib.Path(sp).is_file():
            p = pathlib.Path(sp)
            artefacts[p.name] = p
    finalise_run_manifest(build_dir, manifest, artefacts, status="COMPLETE", post_source_digest=post_source_digest)
    print(f"Wrote test matrix report to {report_path}")


def run_test_matrix(config: VanguardConfig, build_dir: pathlib.Path | None = None, *, ctest_receipt: str = "") -> dict[str, Any]:
    """Execute all configured testing-matrix gates and emit a structured summary report.

    @satisfies REQ-VG-011-01
    """
    profile, gates, waivers = resolve_test_matrix_plan(config)
    fallback_timeout = config.testing.get("timeout_s", config.testing.get("timeout_sec", 60.0))  # si-compat
    default_timeout = float(
        config.testing.get("default_timeout_s", config.testing.get("default_timeout_sec", fallback_timeout))  # si-compat
    )
    pre_ctx = compute_expected_context(config, build_dir)
    manifest = create_run_manifest(build_dir, config) if build_dir is not None else None
    try:
        evidence = verified(config, build_dir, ctest_receipt)
        if ctest_receipt and not evidence:
            print("[INFO] No matching CTest evidence. Running all matrix drivers.")
        results = _execute_matrix_gates(config, gates, build_dir, default_timeout, evidence)
        if not current(config, build_dir, results):
            raise RuntimeError("CTest inputs or evidence changed during matrix execution")
    except Exception:
        if build_dir is not None and manifest is not None:
            finalise_run_manifest(build_dir, manifest, {}, status="FAILED")
        raise
    post_ctx = compute_expected_context(config, build_dir)
    if post_ctx["source_digest"] != pre_ctx["source_digest"]:
        if build_dir is not None and manifest is not None:
            finalise_run_manifest(build_dir, manifest, {}, status="SOURCE_DRIFT", post_source_digest=post_ctx["source_digest"])
        raise RuntimeError("Source digest changed during test-matrix execution (SOURCE_DRIFT_DETECTED)")
    categories_passed = sorted({r["category"] for r in results if _gate_satisfies_closure(r)})
    report: dict[str, Any] = {
        "status": "PASS",
        "profile": profile,
        "run_id": manifest["run_id"] if manifest is not None else "",
        "vanguard_revision": resolve_vanguard_revision(),
        "build_context": pre_ctx,
        "categories_canonical": list(CANONICAL_TEST_CATEGORIES),
        "categories_passed": categories_passed,
        "waivers": waivers,
        "gates": results,
    }
    _finalise_matrix_run(build_dir, manifest, report, post_ctx["source_digest"])
    print(
        f"[PASS] Test matrix passed (profile={profile}, gates={len(results)}, "
        f"categories={len(categories_passed)}/{len(CANONICAL_TEST_CATEGORIES)}, waivers={len(waivers)})"
    )
    return report


def _check_requirement_test_closure(
    row: dict[str, Any],
    gates_by_id: dict[str, dict[str, Any]],
    cats_passed: set[str],
    errors: list[str],
) -> None:
    """Validate declared test categories and targets for one traced requirement row.

    @satisfies REQ-VG-011-01
    """
    rid = row["id"]
    req_cats = list(row.get("test_categories", []))
    req_targets = list(row.get("test_targets", []))
    for cat in req_cats:
        if cat not in cats_passed:
            errors.append(f"{rid}: test category '{cat}' has no executed passing gate")
    target_cats: set[str] = set()
    for target in req_targets:
        gate = gates_by_id.get(target)
        if gate is None:
            errors.append(f"{rid}: test target '{target}' did not execute with >0 checks")
            continue
        target_cats.add(str(gate["category"]))
        if req_cats and str(gate["category"]) not in req_cats:
            errors.append(
                f"{rid}: test target '{target}' has category '{gate['category']}' not listed in testCategories"
            )
    if req_cats and req_targets:
        for cat in req_cats:
            if cat not in target_cats:
                errors.append(
                    f"{rid}: test category '{cat}' is not covered by any declared testTarget in {req_targets}"
                )


def _gate_satisfies_closure(gate: dict[str, Any]) -> bool:
    """Return True when a passing gate executed tests or is an exit-only smoke or performance check.

    @satisfies REQ-VG-011-01
    """
    if gate.get("status") != "PASS":
        return False
    tests_run = int(gate.get("tests_run", 0))
    details = gate.get("details", {})
    if tests_run > 0 and int(details.get("passed", tests_run)) > 0:
        return True
    return (
        gate.get("driver") == "command"
        and details.get("check_mode") == "exit_only"
        and gate.get("category") in {"smoke", "performance"}
    )


def _python_test_module_from_path(raw_path: str) -> str | None:
    """Convert a relative tests/*.py path to its dotted Python unittest module name.

    @satisfies REQ-VG-011-15
    """
    norm = raw_path.strip().replace("\\", "/")
    if not norm.endswith(".py") or "/" not in norm:
        return None
    parts = pathlib.PurePosixPath(norm).parts
    if pathlib.PurePosixPath(norm).is_absolute() or ".." in parts or not parts or parts[0] != "tests":
        return None
    return norm[:-3].replace("/", ".")


def _check_python_runtime_test_targets(
    row: dict[str, Any],
    gates_by_id: dict[str, dict[str, Any]],
    errors: list[str],
) -> None:
    """Verify traced Python unittest runtimeTest modules appear in declared passing testTargets.

    @satisfies REQ-VG-011-15
    """
    raw_rt = str(row.get("runtime_test", "")).strip()
    req_targets = list(row.get("test_targets", []))
    py_gates = [
        gates_by_id[t]
        for t in req_targets
        if t in gates_by_id and gates_by_id[t].get("driver") in {"python_unittest", "python_coverage"}
    ]
    if not raw_rt or not py_gates:
        return
    executed = {str(m) for g in py_gates for m in g.get("details", {}).get("targets", [])}
    for part in raw_rt.split(","):
        mod = _python_test_module_from_path(part)
        if mod is None:
            continue
        covered = mod in executed or any(mod.startswith(t + ".") or t.startswith(mod + ".") for t in executed)
        if not covered:
            errors.append(
                f"{row['id']}: Python runtimeTest '{part.strip()}' ({mod}) is absent from declared Python testTargets {req_targets}"
            )


def verify_executed_test_closure(trace_rows: list[dict[str, Any]], matrix_report: dict[str, Any]) -> None:
    """Verify every requirement's declared test categories and targets executed with >0 checks.

    @satisfies REQ-VG-011-01
    """
    gates_by_id = {
        str(g["id"]): g
        for g in matrix_report.get("gates", [])
        if _gate_satisfies_closure(g)
    }
    cats_passed = {str(g["category"]) for g in gates_by_id.values()}
    errors: list[str] = []
    for row in trace_rows:
        _check_requirement_test_closure(row, gates_by_id, cats_passed, errors)
        _check_python_runtime_test_targets(row, gates_by_id, errors)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError("Requirement executed-test closure failed")

