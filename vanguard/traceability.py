"""SysML v2 traceability, zero-orphan, granularity, and GoogleTest bijection audits."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .sysml import (
    check_docs_and_wired_defs,
    check_strict_hygiene,
    extract_block,
    extract_direct_doc,
    mask_sysml_comments,
    strip_sysml_comments,
)
from .test_matrix import CANONICAL_TEST_CATEGORIES
from .traceability_audit import (
    _SymbolAuditContext,
    _audit_doxygen_symbols,
    _audit_python_symbols,
    audit_zero_orphan_code,
)
from .traceability_granularity import (
    ATTR_ASSIGN_RE,
    NORM_REF_RE,
    REQ_DECL_RE,
    SATISFIES_CLAUSE_RE,
    SUB_REQ_USAGE_RE,
    VALID_TRACE_STATUSES,
    VERIFY_TRACE_RE,
    _audit_leaf_fanout,
    audit_requirement_granularity,
    parse_attrs,
)

def _parse_sysml_requirements(
    rel: str,
    text: str,
    norm_fields: list[str],
    seen_ids: set[str],
    errors: list[str],
) -> list[dict[str, Any]]:
    """Extract requirement declarations and validate their @NormativeRef metadata from one SysML file.

    @satisfies REQ-VG-003-01
    """
    masked = mask_sysml_comments(text)
    found: list[dict[str, Any]] = []
    for match in REQ_DECL_RE.finditer(masked):
        req_name = match.group(3)
        req_id = match.group(1) or match.group(2) or req_name
        parent_ref = match.group(4) or ""
        if req_id in seen_ids:
            errors.append(f"{rel}: duplicate requirement ID '{req_id}'")
        raw_body = extract_block(text, match.end() - 1)
        doc_text = extract_direct_doc(raw_body) or ""
        body = strip_sysml_comments(raw_body)
        norm_match = NORM_REF_RE.search(body)
        if not norm_match:
            errors.append(f"{rel}: requirement '{req_id}' ({req_name}) is missing @NormativeRef")
            continue
        attrs = parse_attrs(extract_block(body, norm_match.end() - 1))
        missing = [k for k in norm_fields if not attrs.get(k)]
        if missing:
            errors.append(f"{rel}: requirement '{req_id}' @NormativeRef missing {missing}")
            continue
        seen_ids.add(req_id)
        found.append(
            {
                "id": req_id,
                "name": req_name,
                "file": rel,
                "parent_ref": parent_ref,
                "sub_req_types": SUB_REQ_USAGE_RE.findall(body),
                "doc_text": doc_text,
                "normative_ref": attrs,
            }
        )
    return found


def _extract_verification_objectives(rel: str, tokens: str, errors: list[str]) -> dict[int, str]:
    """Map @VerificationTrace token offsets to their enclosing verification objective targets.

    @satisfies REQ-VG-003-01
    """
    enclosing: dict[int, str] = {}
    for definition in re.finditer(r"\bverification\s+def\s+\w+\s*\{", tokens):
        block = extract_block(tokens, definition.end() - 1)
        targets = re.findall(r"\bobjective\s*\{\s*verify\s+(\w+)\s*;\s*\}", block)
        links = list(VERIFY_TRACE_RE.finditer(block))
        if len(targets) != 1 or len(links) != 1:
            errors.append(f"{rel}: expected one objective and trace per verification definition")
        else:
            enclosing[definition.end() + links[0].start()] = targets[0]
    return enclosing


def _validate_trace_evidence(
    config: VanguardConfig,
    rel: str,
    req_id: str,
    attrs: dict[str, str],
    errors: list[str],
) -> None:
    """Validate status-specific formal proof, runtime test, and planned phase evidence on a trace.

    @satisfies REQ-VG-003-01
    """
    root, cfg = config.source_root, config.traceability
    status = attrs.get("status", "")
    has_proof = any(attrs.get(k) for k in ("smtProof", "bmcProof", "tlaModel"))
    if status == "verified":
        if not has_proof and not cfg.get("allow_proofless_verified", False):
            errors.append(f"{rel}: verified trace for '{req_id}' lists no formal proof artefact")
        missing = [
            f"{rel}: verified trace for '{req_id}' references missing {k}: {attrs[k]}"
            for k in ("smtProof", "bmcProof", "tlaModel", "runtimeTest")
            if attrs.get(k) and not (root / attrs[k]).exists()
        ]
        errors.extend(missing)
    elif status == "runtime":
        if not (root / attrs.get("runtimeTest", "")).is_file():
            errors.append(f"{rel}: missing runtime test for '{req_id}'")
        if has_proof:
            errors.append(f"{rel}: runtime-only trace '{req_id}' lists formal proofs")
    elif status == "planned":
        phases = set(cfg.get("valid_planned_phases", ["Phase 1", "Phase 2", "Phase 3", "Phase 4", "Phase 5"]))
        if attrs.get("targetPhase", "") not in phases:
            errors.append(f"{rel}: planned trace for '{req_id}' has invalid targetPhase '{attrs.get('targetPhase', '')}'")
        if cfg.get("require_planned_evidence", True) and not any(attrs.get(k) for k in ("smtProof", "bmcProof", "tlaModel", "runtimeTest")):
            errors.append(f"{rel}: planned trace for '{req_id}' lists no proof or runtime test target")


def _parse_sysml_traces(
    config: VanguardConfig,
    rel: str,
    cleaned: str,
    traces: dict[str, dict[str, Any]],
    errors: list[str],
) -> dict[str, str]:
    """Extract and validate @VerificationTrace blocks from one SysML file and return objective targets.

    @satisfies REQ-VG-003-01
    """
    source_root = config.source_root
    scoped = bool(config.proofs.get("per_requirement", False))
    check_objectives = scoped and bool(config.section("gtest"))
    # Preserve offsets so the trace must occur inside its own verification block.
    tokens = re.sub(r'"(?:\\.|[^"\\])*"', lambda m: " " * len(m[0]), cleaned)
    enclosing = _extract_verification_objectives(rel, tokens, errors) if check_objectives else {}
    objectives: dict[str, str] = {}

    for match in VERIFY_TRACE_RE.finditer(tokens):
        attrs = parse_attrs(extract_block(cleaned, match.end() - 1))
        req_id = attrs.get("requirementId", "")
        if not req_id:
            errors.append(f"{rel}: @VerificationTrace is missing requirementId")
            continue
        if req_id in traces:
            errors.append(f"{rel}: duplicate @VerificationTrace for requirementId '{req_id}'")
            continue
        objectives[req_id] = enclosing.get(match.start(), "")
        if attrs.get("proofScope") and not scoped:
            errors.append(f"{rel}: {req_id} proofScope requires proofs.per_requirement")
        if scoped and (not attrs.get("smtProof") or not (source_root / attrs.get("runtimeTest", "")).is_file()):
            errors.append(f"{rel}: {req_id} requires an SMT obligation and runtime test")
        if attrs.get("status", "") not in VALID_TRACE_STATUSES:
            errors.append(f"{rel}: invalid status '{attrs.get('status', '')}' for '{req_id}'")
            continue
        _validate_trace_evidence(config, rel, req_id, attrs, errors)
        traces[req_id] = {"file": rel, **attrs}
    return objectives


def _build_trace_rows(
    requirements: list[dict[str, Any]],
    traces: dict[str, dict[str, Any]],
    configured_gates: dict[str, str],
    hierarchy: tuple[dict[str, set[str]], dict[str, str], dict[str, str]],
    errors: list[str],
) -> list[dict[str, Any]]:
    """Join requirements with traces, validate test categories and targets, and build trace rows.

    @satisfies REQ-VG-003-01
    """
    parent_to_children, child_to_parent, objectives = hierarchy
    trace_rows: list[dict[str, Any]] = []
    for req in requirements:
        req_id = req["id"]
        trace = traces.get(req_id)
        if not trace:
            errors.append(f"Requirement '{req_id}' has no @VerificationTrace entry")
            continue
        if objectives.get(req_id, req["name"]) != req["name"]:
            errors.append(f"{req_id}: trace does not match its verification objective for {req['name']}")
        test_categories = list(filter(None, map(str.strip, trace.get("testCategories", "").split(","))))
        for cat in test_categories:
            if cat not in CANONICAL_TEST_CATEGORIES:
                errors.append(f"{trace['file']}: '{req_id}' lists unknown testCategories entry '{cat}'")
        test_targets = list(filter(None, map(str.strip, trace.get("testTargets", "").split(","))))
        for target in test_targets if configured_gates else ():
            if target not in configured_gates:
                errors.append(f"{trace['file']}: '{req_id}' references unknown testTarget '{target}'")
            elif test_categories and configured_gates[target] not in test_categories:
                errors.append(
                    f"{trace['file']}: '{req_id}' testTarget '{target}' has category "
                    f"'{configured_gates[target]}' outside testCategories"
                )
        nref = req["normative_ref"]
        trace_rows.append(
            {
                "id": req_id, "name": req["name"], "subsystem": trace.get("subsystem", ""),
                "status": trace.get("status", ""), "target_phase": trace.get("targetPhase", ""),
                "standard": nref.get("standard") or nref.get("spec_name", ""),
                "volume": nref.get("volume", ""), "clause": nref.get("clause", ""),
                "component": trace.get("component", ""),
                "proofs": list(filter(None, (trace.get("smtProof"), trace.get("bmcProof"), trace.get("tlaModel")))),
                "proof_scope": trace.get("proofScope", ""), "runtime_test": trace.get("runtimeTest", ""),
                "test_categories": test_categories, "test_targets": test_targets,
                "parent_id": child_to_parent.get(req_id, ""), "is_parent": bool(parent_to_children.get(req_id)),
            }
        )
    return trace_rows


def _check_normative_uri_sentences(
    source_root: pathlib.Path,
    requirements: list[dict[str, Any]],
    errors: list[str],
    enabled: bool = True,
) -> None:
    """Verify local @NormativeRef URIs exist and contain requirement IDs and doc sentences.

    @satisfies REQ-VG-003-01
    """
    if not enabled:
        return
    for req in requirements:
        uri = str(req["normative_ref"].get("uri", "")).strip()
        if not uri or uri.startswith(("http://", "https://")):  # sec-allow scheme-check
            continue
        target = source_root / uri.split("#", 1)[0]
        if not target.is_file():
            errors.append(f"NORMATIVE_URI_SENTENCE_MATCH: {req['file']}: '{req['id']}' missing normative URI '{uri}'")
            continue
        norm_doc = " ".join(str(req.get("doc_text", "")).split())
        norm_body = " ".join(target.read_text(encoding="utf-8", errors="ignore").split())
        if req["id"] not in norm_body or (norm_doc and norm_doc not in norm_body):
            errors.append(f"NORMATIVE_URI_SENTENCE_MATCH: {req['file']}: '{req['id']}' sentence or identifier missing from '{uri}'")


def audit_requirements_and_traceability(
    config: VanguardConfig,
    sysml_files: list[pathlib.Path],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Audit @NormativeRef, @VerificationTrace, doc blocks, wired definitions, and granularity.

    @satisfies REQ-VG-003-01
    """
    source_root = config.source_root
    sysml_cfg = config.sysml
    norm_fields = list(config.traceability.get("normative_ref_fields", ["standard", "volume", "clause", "normType"]))
    requirements: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    traces: dict[str, dict[str, Any]] = {}
    objectives: dict[str, str] = {}
    errors: list[str] = []
    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        text = path.read_text(encoding="utf-8")
        requirements.extend(_parse_sysml_requirements(rel, text, norm_fields, seen_ids, errors))
        objectives.update(_parse_sysml_traces(config, rel, strip_sysml_comments(text), traces, errors))
    if not requirements:
        raise RuntimeError("No SysML v2 requirements found in configured model roots")
    for req_id, trace in traces.items():
        comp_parts = list(filter(None, map(str.strip, trace.get("component", "").split(","))))
        if not comp_parts:
            errors.append(f"{trace['file']}: trace for '{req_id}' is missing component")
        for cp in comp_parts:
            if not (source_root / cp).exists():
                errors.append(f"{trace['file']}: trace for '{req_id}' references missing component: '{cp}'")
    errors.extend(check_docs_and_wired_defs(
        source_root, sysml_files,
        require_direct_doc=bool(sysml_cfg.get("require_direct_doc", True)),
        require_wired_defs=bool(sysml_cfg.get("require_wired_defs", True)),
    ))
    if sysml_cfg.get("strict_hygiene", False):
        errors.extend(check_strict_hygiene(source_root, sysml_files))
    _check_normative_uri_sentences(source_root, requirements, errors, bool(config.traceability.get("verify_normative_uris", False)))
    parent_to_children, child_to_parent = audit_requirement_granularity(config, requirements, traces, errors)
    known_req_ids = {req["id"] for req in requirements}
    for extra_id in sorted(set(traces) - known_req_ids):
        errors.append(f"{traces[extra_id]['file']}: orphan @VerificationTrace for unknown requirementId '{extra_id}'")
    configured_gates = {str(g.get("id", "")): str(g.get("category", "")) for g in config.testing.get("gates", []) if g.get("id")}
    active_objectives = objectives if (config.proofs.get("per_requirement", False) and config.section("gtest")) else {}
    trace_rows = _build_trace_rows(
        requirements, traces, configured_gates, (parent_to_children, child_to_parent, active_objectives), errors
    )
    if errors:
        sys.stderr.write("".join(f"[FAIL] {err}\n" for err in errors))
        raise RuntimeError("SysML v2 @NormativeRef or traceability audit failed")
    print(f"[PASS] @NormativeRef and traceability verified ({len(requirements)} requirements, 100% cited)")
    return requirements, trace_rows


def print_traceability_summary(trace_rows: list[dict[str, Any]]) -> dict[str, int]:
    """Print traceability summary and full matrix to stdout.

    @satisfies REQ-VG-003-01
    """
    counts = {"verified": 0, "audited_tcb": 0, "planned": 0}
    by_phase: dict[str, int] = {}
    for row in trace_rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
        if row["status"] == "planned":
            by_phase[row["target_phase"]] = by_phase.get(row["target_phase"], 0) + 1

    phase_summary = ", ".join(f"{k}: {v}" for k, v in sorted(by_phase.items()))
    print(
        f"\nTraceability Summary: {len(trace_rows)} total | "
        f"verified: {counts['verified']} | audited_tcb: {counts['audited_tcb']} | "
        f"runtime: {counts.get('runtime', 0)} | planned: {counts['planned']} ({phase_summary})"
    )
    print(
        "Traceability Matrix (Requirement -> Standard & Clause -> Component -> Formal Proof -> Runtime Test):"
    )
    for row in trace_rows:
        proofs = (
            ", ".join(row["proofs"])
            if row["proofs"]
            else ("TCB audit" if row["status"] == "audited_tcb" else "none")
        )
        runtime = row["runtime_test"] or "audit"
        print(
            f"  [{row['status']}:{row['target_phase']}] {row['id']} -> "
            f"{row['standard']} ({row['clause']}) -> {row['component']} -> [{proofs}] -> {runtime}"
        )
    return counts


def _format_trace_markdown_row(row: dict[str, Any]) -> str:
    """Format one traceability matrix row as a Markdown table line.

    @satisfies REQ-VG-003-01
    """
    if row["proofs"]:
        proofs = ", ".join(f"`{p}`" for p in row["proofs"])
    elif row["status"] == "audited_tcb":
        proofs = "TCB audit"
    else:
        proofs = "none"
    if row.get("proof_scope"):
        proofs += "<br>" + row["proof_scope"].replace("|", "&#124;")
    runtime = f"`{row['runtime_test']}`" if row["runtime_test"] else "audit"
    cats = ", ".join(f"`{c}`" for c in row.get("test_categories", []))
    tgts = ", ".join(f"`{t}`" for t in row.get("test_targets", []))
    test_col = f"{cats}<br>({tgts})" if cats and tgts else (cats or tgts or "none")
    std_col = f"`{row['standard']}` `{row['clause']}`" if row["standard"] else f"`{row['clause']}`"
    status_label = f"`{row['status']}` ({row['target_phase']})"
    return (
        f"| `{row['id']}` | {row['subsystem']} | {std_col} | "
        f"`{row['component']}` | {proofs} | {test_col} | {runtime} | {status_label} |"
    )


def write_traceability_markdown(
    path: pathlib.Path,
    trace_rows: list[dict[str, Any]],
    counts: dict[str, int],
    matrix_report: dict[str, Any] | None = None,
) -> None:
    """Write a Markdown traceability matrix report.

    @satisfies REQ-VG-003-01
    """
    lines = [
        "# SysML v2 Traceability Matrix",
        "",
        f"Total requirements: **{len(trace_rows)}** "
        f"(verified: **{counts['verified']}**, audited TCB: **{counts['audited_tcb']}**, "
        f"runtime: **{counts.get('runtime', 0)}**, planned: **{counts['planned']}**).",
        "",
        "| Requirement ID | Subsystem | Standard & Clause | Component | Formal Proofs | Test Categories & Targets | Runtime Test | Status / Target |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    if any(row.get("proof_scope") for row in trace_rows):
        lines[-2:-2] = [
            "Verified applies to the stated model property under its assumptions. "
            "The runtime test column identifies the associated suite source. "
            "See the JSON report for replayable solver queries, witnesses and mutant counterexamples.",
            "",
        ]
    lines.extend(_format_trace_markdown_row(row) for row in trace_rows)
    if matrix_report is not None:
        lines.extend(
            [
                "",
                "## Test Matrix Coverage",
                "",
                f"Profile: `{matrix_report.get('profile', 'full')}` | "
                f"Categories passed: **{len(matrix_report.get('categories_passed', []))}** / "
                f"**{len(matrix_report.get('categories_canonical', []))}** | "
                f"Waivers: **{len(matrix_report.get('waivers', []))}**.",
            ]
        )
        waivers = list(matrix_report.get("waivers", []))
        if waivers:
            lines.extend(["", "| Category | Scope | Rationale |", "| :--- | :--- | :--- |"])
            for w in waivers:
                lines.append(f"| `{w['category']}` | {w.get('scope', '')} | {w.get('rationale', '')} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _parse_gtest_model(
    model: str,
    contracts: list[str] | tuple[str, ...],
) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """Extract requirements, host allocations, and verification objectives from a SysML model.

    @satisfies REQ-VG-003-03
    """
    # Keep literal delimiters out of the declaration scan, including quoted names.
    literals = r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*\""""
    cleaned = " ".join(re.sub(literals, " ", strip_sysml_comments(model)).split())
    requirements = re.findall(r"\brequirement <(R\d+)> (\w+) \{", cleaned)
    allocations = re.findall(r"\bassert satisfy (\w+) by (editor|player);", cleaned)
    objectives = re.findall(r"\bverification def (\w+) \{[^{}]*?objective \{ verify (\w+); \}", cleaned)
    for token, links in (
        ("requirement", requirements),
        ("satisfy", allocations),
        ("verification def", objectives),
        ("verify", objectives),
    ):
        if not links or len(re.findall(r"\b" + token + r"\b", cleaned)) != len(links):
            raise ValueError(f"Missing or unsupported {token} declaration")
    # A doc comment leaves its introducer between otherwise adjacent declarations.
    compact = re.sub(r"\bdoc\b", "", cleaned).replace(" ", "")
    for declaration in contracts:
        if "".join(declaration.split()) not in compact:
            raise ValueError(f"Missing model contract: {declaration}")
    return requirements, allocations, objectives


def _validate_gtest_model_bijection(
    requirements: list[tuple[str, str]],
    allocations: list[tuple[str, str]],
    objectives: list[tuple[str, str]],
) -> None:
    """Validate unique requirement IDs, valid host allocations, and 1-to-1 verification definitions.

    @satisfies REQ-VG-003-03
    """
    names = {name for _, name in requirements}
    if len(names) != len(requirements) or len(dict(requirements)) != len(requirements):
        raise ValueError("Duplicate requirement name or ID")
    if any(name not in names for name, _ in allocations) or len(set(allocations)) != len(allocations):
        raise ValueError("Dangling or duplicate allocation")
    if (
        len(objectives) != len(names)
        or {n for _, n in objectives} != names
        or len(dict(objectives)) != len(names)
    ):
        raise ValueError("Require one distinct verification definition per requirement")


def _collect_active_gtest_suites(listing: str) -> set[str]:
    """Return active non-disabled GoogleTest suite names from `--gtest_list_tests` output.

    @satisfies REQ-VG-003-03
    """
    active: set[str] = set()
    suite: str | None = None
    for line in listing.splitlines():
        if line and not line.startswith(" "):
            suite = line[:-1] if line.endswith(".") else None
            continue
        if (
            suite
            and re.fullmatch(r"  \w+", line)
            and not line.strip().startswith("DISABLED_")
            and not suite.startswith("DISABLED_")
        ):
            active.add(suite)
    return active


def _format_gtest_allocations(
    requirements: list[tuple[str, str]],
    allocations: list[tuple[str, str]],
    objectives: list[tuple[str, str]],
    single_host: bool,
) -> list[str]:
    """Format requirement-to-host-to-suite trace lines and enforce host cardinality.

    @satisfies REQ-VG-003-03
    """
    result: list[str] = []
    for ident, name in requirements:
        hosts = [h for n, h in allocations if n == name]
        if not hosts:
            raise ValueError(f"{ident} {name} lacks a host")
        if single_host and len(hosts) != 1:
            raise ValueError(f"{ident} {name} requires exactly one host")
        suite = next(s for s, n in objectives if n == name)
        result.append(f'{ident} {name} -> {", ".join(hosts)} -> {suite}')
    return result


def trace_gtest(
    model: str,
    listing: str,
    *,
    single_host: bool = True,
    isolated: bool = False,
    contracts: list[str] | tuple[str, ...] = (),
) -> list[str]:
    """Return allocated hosts and one active suite per named requirement.

    @satisfies REQ-VG-003-03
    """
    if not isinstance(single_host, bool):
        raise ValueError("single_host must be a boolean")
    if not isinstance(contracts, (list, tuple)) or any(
        not isinstance(item, str) or not item.strip() for item in contracts
    ):
        raise ValueError("contracts must be an array of nonempty declarations")

    requirements, allocations, objectives = _parse_gtest_model(model, contracts)
    _validate_gtest_model_bijection(requirements, allocations, objectives)
    active = _collect_active_gtest_suites(listing)
    expected = set(dict(objectives))
    result = _format_gtest_allocations(requirements, allocations, objectives, single_host)
    if isolated:
        if not active or active & expected:
            raise ValueError(f"Expected independent active suites, conflicts: {sorted(active & expected)}")
        return sorted(active)
    if active != expected:
        raise ValueError(
            f"Missing active suites {sorted(expected - active)}, unassigned suites {sorted(active - expected)}"
        )
    return result

