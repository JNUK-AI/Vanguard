"""Unified CLI entry point for Vanguard."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
from typing import Any

from .abi import verify_abi_refinement
from .code_standards import run_code_standards_check
from .commit_report import run_commit_report_check, scaffold_commit_report
from .config import VanguardConfig, load_config
from .ctest_evidence import record_cli
from .coverage_check import run_coverage_check
from .dag_check import run_dag_check
from .doxygen_check import run_doxygen_check
from .escape_registry import run_escape_check_cli
from .evidence_identity import load_verified_test_matrix_report
from .format_check import run_format_check
from .hooks import HookRunContext, install_pre_commit_hook, load_hook_module, run_hook_gates
from .project_init import InitOptions, format_init_summary, init_project
from .proof_hygiene import audit_proof_hygiene
from .proofs import check_smt_coverage, run_bmc_proofs, run_smt_proofs, run_tla_checks, verify_executed_proofs
from .release_assurance import build_release_bundle, write_release_bundle
from .rule_corpus import run_rule_test_cli
from .rule_registry import run_rule_audit_cli
from .sanitisers_check import run_sanitisers_check
from .ste100_check import run_ste100_check
from .sysml import validate_sysml_models
from .test_matrix import resolve_test_matrix_plan, run_test_matrix, verify_executed_test_closure
from .toolchain import verify_toolchain_lock
from .traceability import audit_requirements_and_traceability, audit_zero_orphan_code
from .traceability import print_traceability_summary, trace_gtest, write_traceability_markdown
from .workbench_server import serve_workbench


def _run_post_trace_hooks(
    hook_mod: Any,
    source_root: pathlib.Path,
    trace_rows: list[dict[str, Any]],
    orphan_audit: dict[str, Any],
) -> dict[str, Any]:
    """Execute optional downstream post-traceability and extra SysML hook audits.

    @satisfies REQ-VG-006-01
    """
    extra_report: dict[str, Any] = {}
    if hook_mod is None:
        return extra_report
    if hasattr(hook_mod, "post_traceability_audit"):
        hook_mod.post_traceability_audit(source_root, trace_rows, orphan_audit)
    if hasattr(hook_mod, "extra_sysml_audits"):
        extra = hook_mod.extra_sysml_audits(source_root, trace_rows, orphan_audit)
        if isinstance(extra, dict):
            extra_report.update(extra)
    return extra_report


def _run_governance_and_dag_gates(config: VanguardConfig) -> None:
    """Execute DAG, escape registry, rule registry, and rule corpus gates inside sysml-verify.

    @satisfies REQ-VG-006-14
    """
    if bool(config.dag) and bool(config.dag.get("enforce_in_sysml_verify", True)) and run_dag_check(config) != 0:
        raise RuntimeError("Module DAG and isolation gate failed")
    if (config.source_root / "verification" / "escapes").is_dir() and run_escape_check_cli(config.source_root, config.config_path) != 0:
        raise RuntimeError("Escape registry check failed")
    if (config.source_root / "verification" / "rules" / "registry.json").is_file() and run_rule_audit_cli(config.source_root, config.config_path) != 0:
        raise RuntimeError("Verification rule registry audit failed")
    if (config.source_root / "verification" / "rules" / "corpus_manifest.json").is_file() and run_rule_test_cli(config.source_root, config.config_path) != 0:
        raise RuntimeError("Rule corpus verification failed")


def _run_sysml_proofs_and_gates(
    config: VanguardConfig,
    tools: dict[str, Any],
    trace_rows: list[dict[str, Any]],
    build_dir: pathlib.Path | None,
    reuse_verified_matrix: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """Execute SMT, TLA+, BMC proofs and optional verification gates for sysml-verify.

    @satisfies REQ-VG-006-01
    """
    audit_proof_hygiene(config, trace_rows)
    smt_results = run_smt_proofs(config, tools, build_dir)
    if config.proofs.get("per_requirement", False):
        check_smt_coverage(trace_rows, smt_results)
    tla_results = run_tla_checks(config, tools, build_dir)
    bmc_results = run_bmc_proofs(config, tools, build_dir)

    executed_files = {r["file"] for r in (*smt_results, *tla_results, *bmc_results)}
    verify_executed_proofs(
        trace_rows,
        executed_files,
        allow_proofless=bool(config.traceability.get("allow_proofless_verified", False)),
    )

    test_matrix_report: dict[str, Any] | None = None
    if config.testing or any(r.get("test_categories") or r.get("test_targets") for r in trace_rows):
        if reuse_verified_matrix and build_dir is not None:
            profile, plan_gates, _ = resolve_test_matrix_plan(config)
            expected_ids = [str(g["id"]) for g in plan_gates]
            test_matrix_report = load_verified_test_matrix_report(config, build_dir, profile, expected_ids)
        if test_matrix_report is not None:
            print(f"[PASS] Reused provenance-verified test matrix report (run_id={test_matrix_report.get('run_id', '')})")
        else:
            test_matrix_report = run_test_matrix(config, build_dir)
        verify_executed_test_closure(trace_rows, test_matrix_report)

    if bool(config.code_standards.get("enforce_in_sysml_verify", False)):
        if run_code_standards_check(config, build_dir) != 0:
            raise RuntimeError("Clean Code and MISRA C++:2023 gate failed")

    if bool(config.commit_report.get("enforce_in_sysml_verify", False)):
        if run_commit_report_check(config, rev="HEAD") != 0:
            raise RuntimeError("Commit engineering report gate failed for HEAD")

    _run_governance_and_dag_gates(config)

    return smt_results, tla_results, bmc_results, test_matrix_report


def _cmd_sysml_verify(args: argparse.Namespace) -> int:
    """Run the full SysML v2 formal verification and traceability pipeline.

    @satisfies REQ-VG-006-01
    """
    config = load_config(args.source_root, args.config)
    build_dir = args.build_dir.resolve() if args.build_dir else None
    rc_ctr = _maybe_run_in_container(config, "sysml-verify", build_dir, bool(getattr(args, "container", False)))
    if rc_ctr is not None:
        return rc_ctr
    doxy_cand = (build_dir / "docs" / "doxygen" / "xml") if build_dir is not None else None
    doxygen_xml = args.doxygen_xml.resolve() if args.doxygen_xml else (doxy_cand if doxy_cand and doxy_cand.is_dir() else None)
    hook_mod = load_hook_module(config)
    try:
        tools = verify_toolchain_lock(config)
        sysml_files = validate_sysml_models(config, tools)
        abi_counts = verify_abi_refinement(config)
        if hook_mod is not None and hasattr(hook_mod, "extra_abi_checks"):
            hook_mod.extra_abi_checks(config.source_root, abi_counts)
        requirements, trace_rows = audit_requirements_and_traceability(config, sysml_files)
        orphan_audit = audit_zero_orphan_code(config, trace_rows, doxygen_xml)
        extra_report = _run_post_trace_hooks(hook_mod, config.source_root, trace_rows, orphan_audit)
        reuse_matrix = bool(getattr(args, "reuse_verified_matrix", False))
        smt_res, tla_res, bmc_res, tm_rep = _run_sysml_proofs_and_gates(config, tools, trace_rows, build_dir, reuse_matrix)
        counts = print_traceability_summary(trace_rows)
        report: dict[str, Any] = {
            "status": "PASS",
            "sysml_files": [str(p.relative_to(config.source_root)) for p in sysml_files],
            "requirements_count": len(requirements),
            "status_counts": counts,
            "abi_refinement": abi_counts,
            "orphan_code_audit": orphan_audit,
            **extra_report,
            "traceability": trace_rows,
            "smt": smt_res,
            "tla": tla_res,
            "bmc": bmc_res,
        }
        if tm_rep is not None:
            report["test_matrix"] = tm_rep
        if build_dir is not None:
            out_dir = build_dir / "verification"
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "sysml_verify_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            write_traceability_markdown(out_dir / "traceability_matrix.md", trace_rows, counts, tm_rep)
        print("\nsysml_verify passed.")
        return 0
    except RuntimeError as exc:
        print(f"sysml_verify FAILED: {exc}", file=sys.stderr)
        return 1


def _cmd_commit_report(args: argparse.Namespace) -> int:
    """Scaffold or validate per-commit scientific engineering reports.

    @satisfies REQ-VG-006-01
    """
    config = load_config(args.source_root, args.config)
    try:
        bdir = args.build_dir.resolve() if args.build_dir else None
        if args.init:
            md_path, svg_path = scaffold_commit_report(
                config,
                build_dir=bdir,
                staged=args.staged,
                rev=args.rev,
                slug=args.slug,
                force=args.force,
            )
            print(f"Created engineering report scaffold: {md_path}")
            print(f"Created companion vector figure: {svg_path}")
            return 0
        return run_commit_report_check(
            config,
            staged=args.staged,
            rev=args.rev,
            rev_range=args.range,
            commit_msg_file=args.commit_msg_file,
            commit_msg=args.commit_msg,
            report_file=args.report_file,
            json_out=args.json_out,
        )
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"commit-report FAILED: {exc}", file=sys.stderr)
        return 1


def _cmd_code_standards(args: argparse.Namespace) -> int:
    """Run Clean Code and MISRA C++:2023 checks with explicit C++23 exemptions.

    @satisfies REQ-VG-006-01
    """
    config = load_config(args.source_root, args.config)
    bdir = args.build_dir.resolve() if args.build_dir else None
    try:
        return run_code_standards_check(config, bdir, json_out=args.json_out)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"code-standards FAILED: {exc}", file=sys.stderr)
        return 1


def _cmd_init_project(args: argparse.Namespace) -> int:
    """Bootstrap a new repository with uniform Vanguard standards and templates.

    @satisfies REQ-VG-006-01
    """
    try:
        opts = InitOptions(
            name=args.name,
            profile=args.profile,
            vanguard_rel=args.vanguard_rel,
            install_hooks=args.install_hooks,
            force=args.force,
        )
        created = init_project(args.target_dir, opts)
        print(format_init_summary(args.target_dir, args.profile, created))
        return 0
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"init-project FAILED: {exc}", file=sys.stderr)
        return 1


def _cmd_gtest_trace(config: VanguardConfig, args: argparse.Namespace) -> int:
    """Trace SysML verification objectives against compiled GoogleTest binaries.

    @satisfies REQ-VG-006-01
    """
    profile = config.section("gtest")
    try:
        model = (config.source_root / profile["model"]).read_text(encoding="utf-8")
        listing = "\n".join(
            subprocess.check_output([exe.resolve(), "--gtest_list_tests"], text=True)
            for exe in args.executables
        )
        print(
            *trace_gtest(
                model,
                listing,
                single_host=profile.get("single_host", True),
                isolated=args.isolated,
                contracts=profile.get("contracts", ()),
            ),
            sep="\n",
        )
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"gtest-trace failed: {exc}", file=sys.stderr)
        return 1
    return 0


def _resolve_required_build_dir(
    config: VanguardConfig,
    build_dir: pathlib.Path | None,
    gate: str,
) -> pathlib.Path:
    """Return the build directory for a hook gate or fail closed if missing.

    @satisfies REQ-VG-006-05
    """
    if build_dir is not None:
        return build_dir
    default_build = (config.source_root / "build").resolve()
    if default_build.is_dir():
        return default_build
    raise RuntimeError(
        f"Gate '{gate}' requires a build directory (pass build_dir or set build_dir in [hooks])"
    )


def _dispatch_hook_gate(gate: str, config: VanguardConfig, context: HookRunContext) -> int:
    """Dispatch one manifest-declared Git hook gate using the resolved context.

    @satisfies REQ-VG-006-05
    """
    if gate == "commit-report":
        if context.hook_name == "commit-msg":
            if context.commit_msg_file is None:
                raise ValueError("Gate 'commit-report' in 'commit-msg' hook requires --commit-msg-file")
            return run_commit_report_check(config, staged=True, commit_msg_file=context.commit_msg_file)
        if context.hook_name == "pre-commit":
            return run_commit_report_check(config, staged=True, commit_msg_file=context.commit_msg_file)
        return run_commit_report_check(config, rev="HEAD")
    if gate == "test-matrix":
        run_test_matrix(config, context.build_dir)
        return 0
    if gate == "sysml-verify":
        return _cmd_sysml_verify(
            argparse.Namespace(source_root=config.source_root, build_dir=context.build_dir, config=config.config_path, doxygen_xml=None, reuse_verified_matrix=True)
        )
    handlers = {
        "format": lambda: run_format_check(config),
        "ste100": lambda: run_ste100_check(config, context.build_dir),
        "code-standards": lambda: run_code_standards_check(config, context.build_dir),
        "dag": lambda: run_dag_check(config),
        "escape-check": lambda: run_escape_check_cli(config.source_root, config.config_path),
        "rule-audit": lambda: run_rule_audit_cli(config.source_root, config.config_path),
        "rule-test": lambda: run_rule_test_cli(config.source_root, config.config_path),
        "doxygen": lambda: run_doxygen_check(config, _resolve_required_build_dir(config, context.build_dir, gate)),
        "coverage": lambda: run_coverage_check(config, _resolve_required_build_dir(config, context.build_dir, gate)),
        "sanitisers": lambda: run_sanitisers_check(config, _resolve_required_build_dir(config, context.build_dir, gate)),
        "sanitizers": lambda: run_sanitisers_check(config, _resolve_required_build_dir(config, context.build_dir, gate)),  # uk-compat
    }
    handler = handlers.get(gate)
    if handler is None:
        raise ValueError(f"Unsupported hook gate: '{gate}'")
    return handler()


def _cmd_hook_run(args: argparse.Namespace) -> int:
    """Load vanguard.toml and run the declared gates for a Git hook.

    @satisfies REQ-VG-006-05
    """
    try:
        if getattr(args, "no_cache", False):
            os.environ["VANGUARD_NO_CACHE"] = "1"
        config = load_config(args.source_root, args.config)
        context = HookRunContext(hook_name=args.hook_name, build_dir=args.build_dir, commit_msg_file=args.commit_msg_file)
        return run_hook_gates(config, context, _dispatch_hook_gate)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"hook-run FAILED: {exc}", file=sys.stderr)
        return 1


def _register_hook_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register install-hooks and hook-run subcommand parsers.

    @satisfies REQ-VG-006-05
    """
    p_hook = sub.add_parser("install-hooks", help="Install Git pre-commit, commit-msg, and pre-push hook templates")
    p_hook.add_argument("source_root", type=pathlib.Path)
    p_run = sub.add_parser("hook-run", help="Execute manifest-configured gates for a Git hook")
    p_run.add_argument("hook_name", choices=("pre-commit", "commit-msg", "pre-push", "pre_commit", "commit_msg", "pre_push"))
    p_run.add_argument("source_root", type=pathlib.Path, nargs="?", default=pathlib.Path("."))
    p_run.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_run.add_argument("--config", type=pathlib.Path, default=None)
    p_run.add_argument("--commit-msg-file", type=pathlib.Path, default=None)
    p_run.add_argument("--no-cache", action="store_true", help="Bypass proof and incremental object caches")


def _cmd_workbench(args: argparse.Namespace) -> int:
    """Launch the offline SysML v2 workbench server fail closed.

    @satisfies REQ-VG-006-08
    """
    try:
        if getattr(args, "no_cache", False):
            os.environ["VANGUARD_NO_CACHE"] = "1"
        config = load_config(args.source_root, args.config)
        build_dir = args.build_dir.resolve() if args.build_dir else None
        opts = {"build_dir": build_dir, "read_only": bool(args.read_only), "no_browser": bool(args.no_browser)}
        return serve_workbench(config, host=str(args.host), port=int(args.port), options=opts)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"workbench FAILED: {exc}", file=sys.stderr)
        return 1


def _register_workbench_subparser(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the opt-in workbench subcommand parser and its options.

    @satisfies REQ-VG-006-08
    """
    p_wb = sub.add_parser("workbench", help="Launch the offline SysML v2 model, requirements, and traceability web workbench")
    p_wb.add_argument("source_root", type=pathlib.Path)
    p_wb.add_argument("--config", type=pathlib.Path, default=None)
    p_wb.add_argument("--build-dir", type=pathlib.Path, default=None, help="Optional build directory for Doxygen XML source bindings")
    p_wb.add_argument("--host", default="127.0.0.1", help="Loopback interface address to bind")
    p_wb.add_argument("--port", type=int, default=8765, help="TCP port to bind (0 selects an ephemeral port)")
    p_wb.add_argument("--no-browser", action="store_true", help="Start server without opening a browser tab")
    p_wb.add_argument("--read-only", action="store_true", help="Disable all model write routes with HTTP 403")


def _register_evidence_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register release-bundle and evidence-check CLI subcommand parsers.

    @satisfies REQ-VG-006-10
    """
    p_rel = sub.add_parser("release-bundle", help="Build a reproducible release assurance evidence bundle")
    p_rel.add_argument("source_root", type=pathlib.Path)
    p_rel.add_argument("build_dir", type=pathlib.Path)
    p_rel.add_argument("--config", type=pathlib.Path, default=None)
    p_rel.add_argument("--output", type=pathlib.Path, default=None)
    p_rel.add_argument("--evidence-json", type=pathlib.Path, default=None)
    p_rel.add_argument("--check-readiness", action="store_true")
    p_rel.add_argument("--container", action="store_true", help="Execute inside the configured OCI container")

    p_ev = sub.add_parser("evidence-check", help="Validate release evidence integrity, provenance, and run manifest")
    p_ev.add_argument("source_root", type=pathlib.Path)
    p_ev.add_argument("build_dir", type=pathlib.Path)
    p_ev.add_argument("--config", type=pathlib.Path, default=None)
    p_ev.add_argument("--bundle", type=pathlib.Path, default=None)
    p_ev.add_argument("--evidence-json", type=pathlib.Path, default=None)


def _register_environment_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register environment-check CLI subcommand parser.

    @satisfies REQ-VG-006-13
    """
    p_env = sub.add_parser("environment-check", help="Validate configured verification environment and tool inventory")
    p_env.add_argument("source_root", type=pathlib.Path)
    p_env.add_argument("--config", type=pathlib.Path, default=None)
    p_env.add_argument("--json-out", type=pathlib.Path, default=None)


def _register_registry_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register escape-check and rule-audit CLI subcommand parsers.

    @satisfies REQ-VG-006-14
    """
    p_esc = sub.add_parser("escape-check", help="Validate project-local defect escape records offline")
    p_esc.add_argument("source_root", type=pathlib.Path)
    p_esc.add_argument("--config", type=pathlib.Path, default=None)
    p_esc.add_argument("--escapes-dir", type=pathlib.Path, default=None)
    p_esc.add_argument("--investigation", type=pathlib.Path, default=None, help="Optional investigation manifest JSON to reconcile")

    p_rul = sub.add_parser("rule-audit", help="Audit verification rule registry ownership and links")
    p_rul.add_argument("source_root", type=pathlib.Path)
    p_rul.add_argument("--config", type=pathlib.Path, default=None)
    p_rul.add_argument("--registry", type=pathlib.Path, default=None)


def _cmd_escape_check(args: argparse.Namespace) -> int:
    """Dispatch escape-check subcommand fail closed.

    @satisfies REQ-VG-006-14
    """
    if args.investigation is not None:
        from .incident_reconcile import run_investigation_reconcile_cli

        return run_investigation_reconcile_cli(args.source_root, args.config, args.escapes_dir, args.investigation)
    from .escape_registry import run_escape_check_cli

    return run_escape_check_cli(args.source_root, args.config, args.escapes_dir)


def _cmd_rule_audit(args: argparse.Namespace) -> int:
    """Dispatch rule-audit subcommand fail closed.

    @satisfies REQ-VG-006-14
    """
    from .rule_registry import run_rule_audit_cli

    return run_rule_audit_cli(args.source_root, args.config, args.registry)


def _register_effectiveness_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register rule-test and assurance-history parsers.

    @satisfies REQ-VG-006-15
    """
    p_rt = sub.add_parser("rule-test", help="Execute manifest-driven rule corpus fixtures")
    p_rt.add_argument("source_root", type=pathlib.Path)
    p_rt.add_argument("--config", type=pathlib.Path, default=None)
    p_rt.add_argument("--manifest", type=pathlib.Path, default=None)
    p_rt.add_argument("--id", dest="rule_id", default=None, help="Filter fixtures to one rule ID")
    p_rt.add_argument("--profile", default=None, help="Filter fixtures to one language profile")

    p_ah = sub.add_parser("assurance-history", help="Replay immutable history and report operational metrics")
    p_ah.add_argument("source_root", type=pathlib.Path)
    p_ah.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_ah.add_argument("--config", type=pathlib.Path, default=None)
    p_ah.add_argument("--history-dir", type=pathlib.Path, default=None)


def _cmd_assurance_history(args: argparse.Namespace) -> int:
    """Dispatch assurance-history subcommand fail closed.

    @satisfies REQ-VG-006-15
    """
    from .assurance_history import run_assurance_history_cli

    return run_assurance_history_cli(
        args.source_root,
        args.build_dir,
        config_path=args.config,
        history_dir=args.history_dir,
    )


def _cmd_rule_test(args: argparse.Namespace) -> int:
    """Dispatch rule-test subcommand fail closed.

    @satisfies REQ-VG-006-15
    """
    return run_rule_test_cli(args.source_root, args.config, args.manifest, rule_id=args.rule_id, profile=args.profile)


def _register_portfolio_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register consumer-check and assurance-debt parsers.

    @satisfies REQ-VG-006-16
    """
    p_cc = sub.add_parser("consumer-check", help="Run pinned versus candidate consumer overlay checks")
    p_cc.add_argument("source_root", type=pathlib.Path)
    p_cc.add_argument("--manifest", type=pathlib.Path, required=True, help="Path to opt-in consumers.toml")
    p_cc.add_argument("--config", type=pathlib.Path, default=None)

    p_ad = sub.add_parser("assurance-debt", help="Audit assurance debt inventory and exception expiry")
    p_ad.add_argument("source_root", type=pathlib.Path)
    p_ad.add_argument("--config", type=pathlib.Path, default=None)
    p_ad.add_argument("--metadata", type=pathlib.Path, default=None)


def _cmd_assurance_debt(args: argparse.Namespace) -> int:
    """Dispatch assurance-debt subcommand fail closed.

    @satisfies REQ-VG-006-16
    """
    from .assurance_debt import run_assurance_debt_cli

    return run_assurance_debt_cli(args.source_root, args.config, args.metadata)


def _cmd_consumer_check(args: argparse.Namespace) -> int:
    """Dispatch consumer-check subcommand fail closed.

    @satisfies REQ-VG-006-16
    """
    from .consumer_portfolio import run_consumer_check_cli

    return run_consumer_check_cli(args.source_root, args.manifest, args.config)


def _cmd_incident_policy(args: argparse.Namespace) -> int:
    """Dispatch incident-policy subcommand fail closed.

    @satisfies REQ-VG-006-17
    """
    from .incident_policy import run_incident_policy_cli

    return run_incident_policy_cli(args)


def _cmd_incident_eval(args: argparse.Namespace) -> int:
    """Dispatch incident-eval subcommand fail closed.

    @satisfies REQ-VG-006-17
    """
    from .incident_eval import run_incident_eval_cli

    return run_incident_eval_cli(args)


def _register_report_and_init_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register commit-report, code-standards, init-project, evidence, and environment parsers.

    @satisfies REQ-VG-006-01
    """
    from .incident_eval import register_incident_eval_parser
    from .incident_policy import register_incident_policy_parser

    _register_hook_parsers(sub)
    _register_workbench_subparser(sub)
    _register_evidence_parsers(sub)
    _register_environment_parsers(sub)
    _register_registry_parsers(sub)
    _register_effectiveness_parsers(sub)
    _register_portfolio_parsers(sub)
    register_incident_policy_parser(sub)
    register_incident_eval_parser(sub)

    p_report = sub.add_parser("commit-report", help="Classify commits and validate scientific engineering reports")
    p_report.add_argument("source_root", type=pathlib.Path)
    p_report.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_report.add_argument("--config", type=pathlib.Path, default=None)
    p_report.add_argument("--staged", action="store_true", help="Analyse staged Git index changes")
    p_report.add_argument("--rev", default=None, help="Git revision to inspect (default: HEAD)")
    p_report.add_argument("--range", default=None, help="Git revision range (base..head) to verify")
    p_report.add_argument("--commit-msg-file", type=pathlib.Path, default=None, help="Path to commit message file")
    p_report.add_argument("--commit-msg", default=None, help="Inline commit message text")
    p_report.add_argument("--report-file", type=pathlib.Path, default=None, help="Validate one report file directly")
    p_report.add_argument("--init", action="store_true", help="Generate a Markdown report and SVG chart scaffold")
    p_report.add_argument("--slug", default=None, help="Filename slug for --init scaffolds")
    p_report.add_argument("--force", action="store_true", help="Overwrite existing scaffold files")
    p_report.add_argument("--json-out", type=pathlib.Path, default=None, help="Write JSON verdict report to path")

    p_std = sub.add_parser("code-standards", help="Enforce Clean Code metrics and MISRA C++:2023 rules")
    p_std.add_argument("source_root", type=pathlib.Path)
    p_std.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_std.add_argument("--config", type=pathlib.Path, default=None)
    p_std.add_argument("--json-out", type=pathlib.Path, default=None, help="Write JSON findings report to path")

    p_init = sub.add_parser("init-project", help="Bootstrap a new repository with Vanguard standards")
    p_init.add_argument("target_dir", type=pathlib.Path)
    p_init.add_argument("--name", default=None, help="Human-readable project name")
    p_init.add_argument("--profile", choices=("cpp23", "python"), default="cpp23", help="Starter project profile")
    p_init.add_argument("--vanguard-rel", default="tools/vanguard", help="Relative path to Vanguard submodule")
    p_init.add_argument("--install-hooks", action="store_true", help="Install Git pre-commit, commit-msg, and pre-push hooks")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing scaffold files")


def _cmd_release_bundle(args: argparse.Namespace) -> int:
    """Assemble and optionally validate a reproducible release assurance bundle.

    @satisfies REQ-VG-006-10
    """
    config = load_config(args.source_root, args.config)
    rc_ctr = _maybe_run_in_container(config, "release-bundle", args.build_dir, bool(getattr(args, "container", False)))
    if rc_ctr is not None:
        return rc_ctr
    evidence = None
    if args.evidence_json is not None:
        evidence = json.loads(args.evidence_json.read_text(encoding="utf-8"))
    bundle = build_release_bundle(config, args.build_dir, verification_evidence=evidence)
    out_path = args.output or (args.build_dir.resolve() / "verification" / "release_bundle.json")
    written = write_release_bundle(bundle, out_path)
    print(f"Wrote release assurance bundle to {written}")
    if args.check_readiness and not bundle["readiness"]["eligible"]:
        for blocker in bundle["readiness"]["blockers"]:
            print(f"[BLOCKER] {blocker}", file=sys.stderr)
        return 1
    return 0


def _cmd_evidence_check(args: argparse.Namespace) -> int:
    """Validate an existing release bundle or build directory evidence fail closed.

    @satisfies REQ-VG-006-10
    """
    from .release_assurance import evaluate_release_readiness

    config = load_config(args.source_root, args.config)
    if args.bundle is not None:
        bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    else:
        ev = json.loads(args.evidence_json.read_text(encoding="utf-8")) if args.evidence_json else None
        bundle = build_release_bundle(config, args.build_dir, verification_evidence=ev)
    eligible, blockers = evaluate_release_readiness(bundle, config=config, build_dir=args.build_dir)
    if not eligible:
        for blocker in blockers:
            print(f"[BLOCKER] {blocker}", file=sys.stderr)
        return 1
    print("[PASS] Release evidence integrity verified.")
    return 0


def _cmd_environment_check(args: argparse.Namespace) -> int:
    """Validate configured environment identity, runtime, and locked tools fail closed.

    @satisfies REQ-VG-006-13
    """
    from .environment_identity import verify_environment_inventory

    config = load_config(args.source_root, args.config)
    ok, errors, record = verify_environment_inventory(config)
    if args.json_out is not None:
        args.json_out.resolve().parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if not ok:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1
    print(f"[PASS] Environment verified (provider={record['provider']}).")
    return 0


def _maybe_run_in_container(config: VanguardConfig, command: str, build_dir: pathlib.Path | None, use_container: bool) -> int | None:
    """Dispatch command inside a disposable OCI container when requested or required by policy.

    @satisfies REQ-VG-006-13
    """
    if not use_container and not bool(config.environment.get("require_for_release", False)):
        return None
    from .environment_runner import run_in_container

    target_out = build_dir.resolve() if build_dir is not None else (config.source_root / "build").resolve()
    rc, meta = run_in_container(config, ["vanguard.py", command, "/work", "/out"], target_out)
    if rc != 0:
        print(f"[FAIL] Container run blocked or failed ({meta.get('fault')}): {meta.get('detail', meta.get('stderr', ''))}", file=sys.stderr)
    elif meta.get("stdout"):
        print(str(meta["stdout"]).rstrip())
    return rc


def build_parser() -> argparse.ArgumentParser:
    """Construct the Vanguard command-line argument parser.

    @satisfies REQ-VG-006-01
    """
    parser = argparse.ArgumentParser(prog="vanguard", description="Shared SysML v2 formal verification suite")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser, need_build: bool = False) -> None:
        p.add_argument("source_root", type=pathlib.Path)
        if need_build:
            p.add_argument("build_dir", type=pathlib.Path)
        p.add_argument("--config", type=pathlib.Path, default=None)

    for cmd_name, help_txt, has_ctr in (
        ("sysml-verify", "Run SysML v2 validation, traceability, ABI, and formal proofs", True),
        ("ste100", "Check ASD-STE100 style rules", False),
        ("test-matrix", "Run full-spectrum software testing matrix gates", True),
    ):
        p_opt = sub.add_parser(cmd_name, help=help_txt)
        p_opt.add_argument("source_root", type=pathlib.Path)
        p_opt.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
        p_opt.add_argument("--config", type=pathlib.Path, default=None)
        if cmd_name == "test-matrix":
            p_opt.add_argument("--ctest-receipt", default="", help="Check a receipt from the current standard test run")
        if cmd_name in {"sysml-verify", "ste100"}:
            p_opt.add_argument("--doxygen-xml", type=pathlib.Path, default=None)
        if cmd_name == "sysml-verify":
            p_opt.add_argument("--reuse-verified-matrix", action="store_true", help="Reuse verified test matrix report")
        if cmd_name in {"sysml-verify", "test-matrix"}:
            p_opt.add_argument("--no-cache", action="store_true", help="Bypass proof and incremental object caches")
        if has_ctr:
            p_opt.add_argument("--container", action="store_true", help="Execute inside the configured OCI container")

    capture = sub.add_parser("record-ctest", help="Run CTest and bind smoke evidence to this invocation")
    add_common(capture, need_build=True)
    capture.add_argument("--exclude", required=True)
    p_trace = sub.add_parser("gtest-trace", help="Match SysML objectives to compiled GoogleTest suites")
    add_common(p_trace)
    p_trace.add_argument("executables", type=pathlib.Path, nargs="+")
    p_trace.add_argument("--isolated", action="store_true")
    p_format = sub.add_parser("format", help="Verify WebKit / clang-format style")
    add_common(p_format)
    p_format.add_argument("--formatter", default="clang-format")
    p_format.add_argument("--file-list", type=pathlib.Path)
    add_common(sub.add_parser("doxygen", help="Run Doxygen and verify AST comment coverage"), need_build=True)
    for cname, chelp in (("coverage", "Run gcov host test coverage check"), ("sanitisers", "Run libFuzzer and ASan/UBSan host tests")):
        p_c = sub.add_parser(cname, aliases=["sanitizers"] if cname == "sanitisers" else [], help=chelp)  # uk-compat
        add_common(p_c, need_build=True)
        p_c.add_argument("--no-cache", action="store_true", help="Bypass incremental object cache")
    add_common(sub.add_parser("dag", help="Check module DAG and library isolation rules"))
    _register_report_and_init_parsers(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Dispatch Vanguard CLI subcommands.

    @satisfies REQ-VG-006-01
    """
    args = build_parser().parse_args(argv)
    if getattr(args, "no_cache", False):
        os.environ["VANGUARD_NO_CACHE"] = "1"
    direct_handlers = {
        "sysml-verify": _cmd_sysml_verify, "install-hooks": lambda a: install_pre_commit_hook(a.source_root),
        "hook-run": _cmd_hook_run, "commit-report": _cmd_commit_report,
        "code-standards": _cmd_code_standards, "init-project": _cmd_init_project,
        "workbench": _cmd_workbench, "release-bundle": _cmd_release_bundle,
        "evidence-check": _cmd_evidence_check, "environment-check": _cmd_environment_check,
        "escape-check": _cmd_escape_check, "rule-audit": _cmd_rule_audit,
        "rule-test": _cmd_rule_test, "assurance-history": _cmd_assurance_history,
        "consumer-check": _cmd_consumer_check, "assurance-debt": _cmd_assurance_debt,
        "incident-policy": _cmd_incident_policy, "incident-eval": _cmd_incident_eval,
    }
    if (direct := direct_handlers.get(args.command)) is not None:
        return direct(args)
    config = load_config(args.source_root, args.config)
    config_handlers = {
        "record-ctest": record_cli,
        "gtest-trace": _cmd_gtest_trace, "format": lambda c, a: run_format_check(c, a.file_list, a.formatter),
        "doxygen": lambda c, a: run_doxygen_check(c, a.build_dir), "ste100": lambda c, a: run_ste100_check(c, a.build_dir, a.doxygen_xml),
        "coverage": lambda c, a: run_coverage_check(c, a.build_dir), "dag": lambda c, _a: run_dag_check(c),
        "sanitisers": lambda c, a: run_sanitisers_check(c, a.build_dir), "sanitizers": lambda c, a: run_sanitisers_check(c, a.build_dir),  # uk-compat
    }
    if (handler := config_handlers.get(args.command)) is not None:
        return handler(config, args)
    if args.command == "test-matrix":
        bdir = args.build_dir.resolve() if args.build_dir else None
        rc_ctr = _maybe_run_in_container(config, "test-matrix", bdir, bool(getattr(args, "container", False)))
        if rc_ctr is not None:
            return rc_ctr
        try:
            run_test_matrix(config, bdir, ctest_receipt=args.ctest_receipt)
            return 0
        except RuntimeError as exc:
            print(f"test-matrix FAILED: {exc}", file=sys.stderr)
            return 1
    return 2
