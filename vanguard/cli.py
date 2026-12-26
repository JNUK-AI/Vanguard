"""Unified CLI entry point for Vanguard."""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
from typing import Any

from .abi import verify_abi_refinement
from .code_standards import run_code_standards_check
from .commit_report import run_commit_report_check, scaffold_commit_report
from .config import VanguardConfig, load_config
from .coverage_check import run_coverage_check
from .dag_check import run_dag_check
from .doxygen_check import run_doxygen_check
from .format_check import run_format_check
from .hooks import HookRunContext, install_pre_commit_hook, load_hook_module, run_hook_gates
from .project_init import InitOptions, format_init_summary, init_project
from .proof_hygiene import audit_proof_hygiene
from .proofs import check_smt_coverage, run_bmc_proofs, run_smt_proofs, run_tla_checks, verify_executed_proofs
from .release_assurance import build_release_bundle, write_release_bundle
from .sanitisers_check import run_sanitisers_check
from .ste100_check import run_ste100_check
from .sysml import validate_sysml_models
from .test_matrix import run_test_matrix, verify_executed_test_closure
from .toolchain import verify_toolchain_lock
from .traceability import (
    audit_requirements_and_traceability,
    audit_zero_orphan_code,
    print_traceability_summary,
    trace_gtest,
    write_traceability_markdown,
)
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


def _run_sysml_proofs_and_gates(
    config: VanguardConfig,
    tools: dict[str, Any],
    trace_rows: list[dict[str, Any]],
    build_dir: pathlib.Path | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """Execute SMT, TLA+, BMC proofs and optional verification gates for sysml-verify.

    @satisfies REQ-VG-006-01
    """
    audit_proof_hygiene(config, trace_rows)
    smt_results = run_smt_proofs(config, tools)
    if config.proofs.get("per_requirement", False):
        check_smt_coverage(trace_rows, smt_results)
    tla_results = run_tla_checks(config, tools)
    bmc_results = run_bmc_proofs(config, tools)

    executed_files = {r["file"] for r in (*smt_results, *tla_results, *bmc_results)}
    verify_executed_proofs(
        trace_rows,
        executed_files,
        allow_proofless=bool(config.traceability.get("allow_proofless_verified", False)),
    )

    test_matrix_report: dict[str, Any] | None = None
    if config.testing or any(r.get("test_categories") or r.get("test_targets") for r in trace_rows):
        test_matrix_report = run_test_matrix(config, build_dir)
        verify_executed_test_closure(trace_rows, test_matrix_report)

    if bool(config.code_standards.get("enforce_in_sysml_verify", False)):
        if run_code_standards_check(config, build_dir) != 0:
            raise RuntimeError("Clean Code and MISRA C++:2023 gate failed")

    if bool(config.commit_report.get("enforce_in_sysml_verify", False)):
        if run_commit_report_check(config, rev="HEAD") != 0:
            raise RuntimeError("Commit engineering report gate failed for HEAD")

    return smt_results, tla_results, bmc_results, test_matrix_report


def _cmd_sysml_verify(args: argparse.Namespace) -> int:
    """Run the full SysML v2 formal verification and traceability pipeline.

    @satisfies REQ-VG-006-01
    """
    config = load_config(args.source_root, args.config)
    build_dir = args.build_dir.resolve() if args.build_dir else None
    doxygen_xml = args.doxygen_xml.resolve() if args.doxygen_xml else None
    if doxygen_xml is None and build_dir is not None:
        candidate = build_dir / "docs" / "doxygen" / "xml"
        if candidate.is_dir():
            doxygen_xml = candidate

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
        smt_results, tla_results, bmc_results, test_matrix_report = _run_sysml_proofs_and_gates(
            config, tools, trace_rows, build_dir
        )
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
            "smt": smt_results,
            "tla": tla_results,
            "bmc": bmc_results,
        }
        if test_matrix_report is not None:
            report["test_matrix"] = test_matrix_report
        if build_dir is not None:
            out_dir = build_dir / "verification"
            out_dir.mkdir(parents=True, exist_ok=True)
            report_path, matrix_path = out_dir / "sysml_verify_report.json", out_dir / "traceability_matrix.md"
            report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            write_traceability_markdown(matrix_path, trace_rows, counts, test_matrix_report)
            print(f"\nWrote verification report to {report_path}\nWrote traceability matrix to {matrix_path}")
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
            argparse.Namespace(
                source_root=config.source_root,
                build_dir=context.build_dir,
                config=config.config_path,
                doxygen_xml=None,
            )
        )
    handlers = {
        "format": lambda: run_format_check(config),
        "ste100": lambda: run_ste100_check(config, context.build_dir),
        "code-standards": lambda: run_code_standards_check(config, context.build_dir),
        "dag": lambda: run_dag_check(config),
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
        config = load_config(args.source_root, args.config)
        context = HookRunContext(
            hook_name=args.hook_name,
            build_dir=args.build_dir,
            commit_msg_file=args.commit_msg_file,
        )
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
    p_run.add_argument(
        "hook_name",
        choices=("pre-commit", "commit-msg", "pre-push", "pre_commit", "commit_msg", "pre_push"),
    )
    p_run.add_argument("source_root", type=pathlib.Path, nargs="?", default=pathlib.Path("."))
    p_run.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_run.add_argument("--config", type=pathlib.Path, default=None)
    p_run.add_argument("--commit-msg-file", type=pathlib.Path, default=None)


def _cmd_workbench(args: argparse.Namespace) -> int:
    """Launch the offline SysML v2 workbench server fail closed.

    @satisfies REQ-VG-006-08
    """
    try:
        config = load_config(args.source_root, args.config)
        build_dir = args.build_dir.resolve() if args.build_dir else None
        return serve_workbench(
            config,
            host=str(args.host),
            port=int(args.port),
            options={
                "build_dir": build_dir,
                "read_only": bool(args.read_only),
                "no_browser": bool(args.no_browser),
            },
        )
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


def _register_report_and_init_parsers(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register commit-report, code-standards, and init-project subcommand parsers.

    @satisfies REQ-VG-006-01
    """
    _register_hook_parsers(sub)
    _register_workbench_subparser(sub)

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

    p_rel = sub.add_parser("release-bundle", help="Build a reproducible release assurance evidence bundle")
    p_rel.add_argument("source_root", type=pathlib.Path)
    p_rel.add_argument("build_dir", type=pathlib.Path)
    p_rel.add_argument("--config", type=pathlib.Path, default=None)
    p_rel.add_argument("--output", type=pathlib.Path, default=None)
    p_rel.add_argument("--evidence-json", type=pathlib.Path, default=None)
    p_rel.add_argument("--check-readiness", action="store_true")


def _cmd_release_bundle(args: argparse.Namespace) -> int:
    """Assemble and optionally validate a reproducible release assurance bundle.

    @satisfies REQ-VG-006-08
    """
    config = load_config(args.source_root, args.config)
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

    p_sysml = sub.add_parser("sysml-verify", help="Run SysML v2 validation, traceability, ABI, and formal proofs")
    p_sysml.add_argument("source_root", type=pathlib.Path)
    p_sysml.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_sysml.add_argument("--config", type=pathlib.Path, default=None)
    p_sysml.add_argument("--doxygen-xml", type=pathlib.Path, default=None)

    p_trace = sub.add_parser("gtest-trace", help="Match SysML objectives to compiled GoogleTest suites")
    add_common(p_trace)
    p_trace.add_argument("executables", type=pathlib.Path, nargs="+")
    p_trace.add_argument("--isolated", action="store_true")

    p_format = sub.add_parser("format", help="Verify WebKit / clang-format style")
    add_common(p_format)
    p_format.add_argument("--formatter", default="clang-format")
    p_format.add_argument("--file-list", type=pathlib.Path)
    add_common(sub.add_parser("doxygen", help="Run Doxygen and verify AST comment coverage"), need_build=True)

    p_ste = sub.add_parser("ste100", help="Check ASD-STE100 style rules")
    p_ste.add_argument("source_root", type=pathlib.Path)
    p_ste.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_ste.add_argument("--config", type=pathlib.Path, default=None)
    p_ste.add_argument("--doxygen-xml", type=pathlib.Path, default=None)

    add_common(sub.add_parser("coverage", help="Run gcov host test coverage check"), need_build=True)
    add_common(
        sub.add_parser(
            "sanitisers",
            aliases=["sanitizers"],  # uk-compat
            help="Run libFuzzer and ASan/UBSan host tests",
        ),
        need_build=True,
    )
    p_matrix = sub.add_parser("test-matrix", help="Run full-spectrum software testing matrix gates")
    p_matrix.add_argument("source_root", type=pathlib.Path)
    p_matrix.add_argument("build_dir", type=pathlib.Path, nargs="?", default=None)
    p_matrix.add_argument("--config", type=pathlib.Path, default=None)
    add_common(sub.add_parser("dag", help="Check module DAG and library isolation rules"))

    _register_report_and_init_parsers(sub)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Dispatch Vanguard CLI subcommands.

    @satisfies REQ-VG-006-01
    """
    args = build_parser().parse_args(argv)
    direct_handlers = {
        "sysml-verify": _cmd_sysml_verify,
        "install-hooks": lambda a: install_pre_commit_hook(a.source_root),
        "hook-run": _cmd_hook_run,
        "commit-report": _cmd_commit_report,
        "code-standards": _cmd_code_standards,
        "init-project": _cmd_init_project,
        "workbench": _cmd_workbench,
        "release-bundle": _cmd_release_bundle,
    }
    direct = direct_handlers.get(args.command)
    if direct is not None:
        return direct(args)

    config = load_config(args.source_root, args.config)
    config_handlers = {
        "gtest-trace": _cmd_gtest_trace,
        "format": lambda c, a: run_format_check(c, a.file_list, a.formatter),
        "doxygen": lambda c, a: run_doxygen_check(c, a.build_dir),
        "ste100": lambda c, a: run_ste100_check(c, a.build_dir, a.doxygen_xml),
        "coverage": lambda c, a: run_coverage_check(c, a.build_dir),
        "sanitisers": lambda c, a: run_sanitisers_check(c, a.build_dir),
        "sanitizers": lambda c, a: run_sanitisers_check(c, a.build_dir),  # uk-compat
        "dag": lambda c, _a: run_dag_check(c),
    }
    handler = config_handlers.get(args.command)
    if handler is not None:
        return handler(config, args)
    if args.command == "test-matrix":
        try:
            bdir = args.build_dir.resolve() if args.build_dir else None
            run_test_matrix(config, bdir)
            return 0
        except RuntimeError as exc:
            print(f"test-matrix FAILED: {exc}", file=sys.stderr)
            return 1
    return 2
