"""Requirements traceability, zero-orphan-code audit, and report generation."""

from __future__ import annotations

import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any

from .config import VanguardConfig
from .sysml import check_docs_and_wired_defs, check_strict_hygiene, extract_block

REQ_DECL_RE = re.compile(
    r"\brequirement(?:\s+def)?\s+(?:<'([^']+)'>\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\{"
)
NORM_REF_RE = re.compile(r"@NormativeRef\s*\{([^}]*)\}", re.DOTALL)
VERIFY_TRACE_RE = re.compile(r"@VerificationTrace\s*\{([^}]*)\}", re.DOTALL)
ATTR_ASSIGN_RE = re.compile(
    r"(?:'([A-Za-z_][A-Za-z0-9_]*)'|([A-Za-z_][A-Za-z0-9_]*))\s*=\s*\"([^\"]*)\""
)
VALID_TRACE_STATUSES = {"verified", "audited_tcb", "planned"}


def parse_attrs(block: str) -> dict[str, str]:
    """Parse key = \"value\" attribute assignments inside a SysML metadata annotation."""
    attrs: dict[str, str] = {}
    for match in ATTR_ASSIGN_RE.finditer(block):
        key = match.group(1) or match.group(2)
        attrs[key] = match.group(3)
    return attrs


def audit_requirements_and_traceability(
    config: VanguardConfig,
    sysml_files: list[pathlib.Path],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Audit @NormativeRef, @VerificationTrace, doc blocks, and wired definitions."""
    source_root = config.source_root
    trace_cfg = config.traceability
    sysml_cfg = config.sysml

    norm_fields = list(trace_cfg.get("normative_ref_fields", ["standard", "volume", "clause", "normType"]))
    valid_planned_phases = set(
        trace_cfg.get("valid_planned_phases", ["Phase 1", "Phase 2", "Phase 3", "Phase 4", "Phase 5"])
    )
    require_planned_evidence = bool(trace_cfg.get("require_planned_evidence", True))

    requirements: list[dict[str, Any]] = []
    traces: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        text = path.read_text(encoding="utf-8")

        for match in REQ_DECL_RE.finditer(text):
            req_id = match.group(1) or match.group(2)
            req_name = match.group(2)
            body = extract_block(text, match.end() - 1)
            norm_match = NORM_REF_RE.search(body)
            if not norm_match:
                errors.append(f"{rel}: requirement '{req_id}' ({req_name}) is missing @NormativeRef")
                continue
            attrs = parse_attrs(norm_match.group(1))
            missing = [k for k in norm_fields if not attrs.get(k)]
            if missing:
                errors.append(f"{rel}: requirement '{req_id}' @NormativeRef missing {missing}")
                continue
            requirements.append(
                {
                    "id": req_id,
                    "name": req_name,
                    "file": rel,
                    "normative_ref": attrs,
                }
            )

        for match in VERIFY_TRACE_RE.finditer(text):
            attrs = parse_attrs(match.group(1))
            req_id = attrs.get("requirementId", "")
            if not req_id:
                errors.append(f"{rel}: @VerificationTrace is missing requirementId")
                continue
            if req_id in traces:
                errors.append(f"{rel}: duplicate @VerificationTrace for requirementId '{req_id}'")
                continue

            status = attrs.get("status", "")
            if status not in VALID_TRACE_STATUSES:
                errors.append(f"{rel}: invalid status '{status}' for '{req_id}'")
                continue

            component = attrs.get("component", "")
            comp_parts = [c.strip() for c in component.split(",") if c.strip()]
            if not comp_parts:
                errors.append(f"{rel}: trace for '{req_id}' is missing component")
            else:
                for cp in comp_parts:
                    if not (source_root / cp).exists():
                        errors.append(f"{rel}: trace for '{req_id}' references missing component: '{cp}'")

            target_phase = attrs.get("targetPhase", "")
            if status == "verified":
                for key in ("smtProof", "bmcProof", "tlaModel", "runtimeTest"):
                    ref = attrs.get(key, "")
                    if ref and not (source_root / ref).exists():
                        errors.append(f"{rel}: verified trace for '{req_id}' references missing {key}: {ref}")
            elif status == "planned":
                if target_phase not in valid_planned_phases:
                    errors.append(f"{rel}: planned trace for '{req_id}' has invalid targetPhase '{target_phase}'")
                if require_planned_evidence:
                    has_evidence = any(attrs.get(k, "") for k in ("smtProof", "bmcProof", "tlaModel", "runtimeTest"))
                    if not has_evidence:
                        errors.append(f"{rel}: planned trace for '{req_id}' lists no proof or runtime test target")

            traces[req_id] = {"file": rel, **attrs}

    if not requirements:
        raise RuntimeError("No SysML v2 requirements found in configured model roots")

    errors.extend(
        check_docs_and_wired_defs(
            source_root,
            sysml_files,
            require_direct_doc=bool(sysml_cfg.get("require_direct_doc", True)),
            require_wired_defs=bool(sysml_cfg.get("require_wired_defs", True)),
        )
    )
    if sysml_cfg.get("strict_hygiene", False):
        errors.extend(check_strict_hygiene(source_root, sysml_files))

    trace_rows: list[dict[str, Any]] = []
    for req in requirements:
        req_id = req["id"]
        trace = traces.get(req_id)
        if not trace:
            errors.append(f"Requirement '{req_id}' has no @VerificationTrace entry")
            continue
        proofs = [p for p in (trace.get("smtProof"), trace.get("bmcProof"), trace.get("tlaModel")) if p]
        nref = req["normative_ref"]
        trace_rows.append(
            {
                "id": req_id,
                "name": req["name"],
                "subsystem": trace.get("subsystem", ""),
                "status": trace.get("status", ""),
                "target_phase": trace.get("targetPhase", ""),
                "standard": nref.get("standard") or nref.get("spec_name", ""),
                "volume": nref.get("volume", ""),
                "clause": nref.get("clause", ""),
                "component": trace.get("component", ""),
                "proofs": proofs,
                "runtime_test": trace.get("runtimeTest", ""),
            }
        )

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError("SysML v2 @NormativeRef or traceability audit failed")

    print(f"[PASS] @NormativeRef and traceability verified ({len(requirements)} requirements, 100% cited)")
    return requirements, trace_rows


def audit_zero_orphan_code(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
    doxygen_xml_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Audit implementation files and optional Doxygen XML symbols against traceability."""
    source_root = config.source_root
    trace_cfg = config.traceability
    impl_roots = list(trace_cfg.get("impl_roots", []))
    if not impl_roots:
        return {"files_checked": 0, "orphans": 0}

    exts = set(trace_cfg.get("extensions", [".hpp", ".cpp", ".h", ".c", ".S"]))
    exclude_under = trace_cfg.get("exclude_under", {})
    traced_files: set[str] = set()
    traced_dirs: set[pathlib.Path] = set()
    known_req_ids: set[str] = set()
    for row in trace_rows:
        known_req_ids.add(row["id"])
        for part in row.get("component", "").split(","):
            clean = part.strip()
            if not clean:
                continue
            target = source_root / clean
            if target.is_dir():
                traced_dirs.add(target.resolve())
            else:
                traced_files.add(clean)

    tcb_candidates: list[pathlib.Path] = [source_root / p for p in trace_cfg.get("tcb_files", [])]
    for pattern in trace_cfg.get("tcb_globs", []):
        tcb_candidates.extend(sorted(source_root.glob(pattern)))
    tcb_regex_raw = trace_cfg.get("tcb_path_regex", "")
    tcb_files: set[str] = set()
    if tcb_regex_raw:
        tcb_re = re.compile(tcb_regex_raw)
        for tcb_path in tcb_candidates:
            if tcb_path.is_file():
                for match in tcb_re.finditer(tcb_path.read_text(encoding="utf-8")):
                    tcb_files.add(match.group(1))

    total_files = 0
    orphans: list[str] = []
    for root_name in impl_roots:
        base = source_root / root_name
        if not base.exists():
            continue
        excluded_parts = set(exclude_under.get(root_name, []))
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix not in exts:
                continue
            rel_path = f.relative_to(source_root)
            if excluded_parts and any(part in excluded_parts for part in rel_path.parts):
                continue
            total_files += 1
            rel = str(rel_path)
            if rel in traced_files or rel in tcb_files:
                continue
            resolved = f.resolve()
            if any(d == resolved or d in resolved.parents for d in traced_dirs):
                continue
            orphans.append(rel)

    missing_component_models: list[str] = []
    for comp_glob in trace_cfg.get("component_model_globs", []):
        for comp_dir in sorted(source_root.glob(comp_glob)):
            if not comp_dir.is_dir():
                continue
            has_code = any(
                f.is_file()
                and f.suffix in exts
                and "verification" not in f.relative_to(comp_dir).parts
                and "tests" not in f.relative_to(comp_dir).parts
                for f in comp_dir.rglob("*")
            )
            if not has_code:
                continue
            local_sysml = comp_dir / "models" / "sysml"
            local_alt = comp_dir / "model"
            has_sysml = (local_sysml.is_dir() and any(local_sysml.rglob("*.sysml"))) or (
                local_alt.is_dir() and any(local_alt.rglob("*.sysml"))
            )
            if not has_sysml:
                missing_component_models.append(str(comp_dir.relative_to(source_root)))

    symbol_checked = 0
    symbol_orphans: list[str] = []
    dangling_ids: list[str] = []
    ratcheted = set(trace_cfg.get("ratcheted_modules", []))
    satisfies_re = re.compile(trace_cfg.get("satisfies_id_regex", r"\bREQ-[A-Z0-9.\-]+\b"))
    module_re_raw = trace_cfg.get("module_path_regex", "")
    if ratcheted and module_re_raw and doxygen_xml_dir is not None and doxygen_xml_dir.is_dir():
        module_re = re.compile(module_re_raw)
        symbol_checked, symbol_orphans, dangling_ids = _audit_doxygen_symbols(
            doxygen_xml_dir, ratcheted, known_req_ids, satisfies_re, module_re
        )

    inline_req_raw = trace_cfg.get("inline_req_regex", "")
    if inline_req_raw:
        inline_re = re.compile(inline_req_raw)
        for root_name in trace_cfg.get("inline_req_roots", []):
            base = source_root / root_name
            if not base.exists():
                continue
            for f in sorted(base.rglob("*")):
                if not f.is_file() or f.suffix not in exts:
                    continue
                cited = set(inline_re.findall(f.read_text(encoding="utf-8")))
                if not cited:
                    orphans.append(f"{f.relative_to(source_root)} (missing inline REQ citation)")
                else:
                    unknown = sorted(cited - known_req_ids)
                    if unknown:
                        dangling_ids.append(f"{f.relative_to(source_root)}: {unknown}")

    if orphans or missing_component_models or symbol_orphans or dangling_ids:
        for item in orphans:
            print(f"[FAIL] Orphan implementation file (no SysML requirement or TCB entry): {item}", file=sys.stderr)
        for item in missing_component_models:
            print(f"[FAIL] Component missing local models/sysml/*.sysml: {item}", file=sys.stderr)
        for item in symbol_orphans:
            print(f"[FAIL] Orphan symbol missing @satisfies: {item}", file=sys.stderr)
        for item in dangling_ids:
            print(f"[FAIL] Dangling @satisfies ID: {item}", file=sys.stderr)
        raise RuntimeError(
            f"Zero-orphan-code audit failed ({len(orphans)} orphans, "
            f"{len(missing_component_models)} missing component models, "
            f"{len(symbol_orphans)} symbol orphans, {len(dangling_ids)} dangling IDs)"
        )

    result: dict[str, Any] = {"files_checked": total_files, "orphans": 0}
    if ratcheted:
        result["ratcheted_modules"] = sorted(ratcheted)
        result["dangling_ids"] = 0
    if symbol_checked:
        result["symbols_checked"] = symbol_checked
        print(
            f"[PASS] Zero orphan implementation code verified ({total_files} files checked, "
            f"{symbol_checked} symbols traced)"
        )
    else:
        print(f"[PASS] Zero orphan implementation code verified ({total_files} files checked)")
    return result


def _extract_satisfies_ids(elem: ET.Element, satisfies_re: re.Pattern[str]) -> list[str]:
    ids: list[str] = []
    for desc in elem.iter("simplesect"):
        title = desc.find("title")
        if title is not None and title.text and "satisfies" in title.text.lower():
            ids.extend(satisfies_re.findall("".join(desc.itertext())))
    return ids


def _audit_doxygen_symbols(
    doxygen_xml_dir: pathlib.Path,
    ratcheted: set[str],
    known_req_ids: set[str],
    satisfies_re: re.Pattern[str],
    module_re: re.Pattern[str],
) -> tuple[int, list[str], list[str]]:
    checked = 0
    orphans: list[str] = []
    dangling: list[str] = []

    def module_of(path_str: str) -> str | None:
        m = module_re.search(path_str.replace("\\", "/"))
        return m.group(1) if m else None

    for xml_file in sorted(doxygen_xml_dir.glob("*.xml")):
        if xml_file.name == "index.xml":
            continue
        root = ET.parse(xml_file).getroot()
        for comp in root.findall("compounddef"):
            kind = comp.attrib.get("kind", "")
            comp_name = (comp.findtext("compoundname") or "").strip()
            loc_el = comp.find("location")
            comp_file = loc_el.attrib.get("file", "") if loc_el is not None else ""
            comp_mod = module_of(comp_file)
            if kind in {"class", "struct"}:
                comp_desc = comp.find("detaileddescription")
                comp_ids = _extract_satisfies_ids(comp_desc, satisfies_re) if comp_desc is not None else []
                for rid in comp_ids:
                    if rid not in known_req_ids:
                        dangling.append(f"{comp_name} ({comp_file}): {rid}")
                if comp_mod in ratcheted:
                    checked += 1
                    if not comp_ids:
                        orphans.append(f"{kind} {comp_name} ({comp_file})")
            for member in comp.findall(".//memberdef"):
                mkind = member.attrib.get("kind", "")
                if mkind not in {"enum", "function"}:
                    continue
                mname = (member.findtext("name") or "").strip()
                mloc = member.find("location")
                mfile = mloc.attrib.get("file", "") if mloc is not None else ""
                mmod = module_of(mfile)
                member_desc = member.find("detaileddescription")
                mids = _extract_satisfies_ids(member_desc, satisfies_re) if member_desc is not None else []
                for rid in mids:
                    if rid not in known_req_ids:
                        dangling.append(f"{comp_name}::{mname} ({mfile}): {rid}")
                if mmod in ratcheted:
                    checked += 1
                    if not mids:
                        orphans.append(f"{mkind} {comp_name}::{mname} ({mfile})")
    return checked, orphans, dangling


def print_traceability_summary(trace_rows: list[dict[str, Any]]) -> dict[str, int]:
    """Print traceability summary and full matrix to stdout."""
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
        f"planned: {counts['planned']} ({phase_summary})"
    )
    print("Traceability Matrix (Requirement -> Standard & Clause -> Component -> Formal Proof -> Runtime Test):")
    for row in trace_rows:
        proofs = ", ".join(row["proofs"]) if row["proofs"] else "TCB audit"
        runtime = row["runtime_test"] or "audit"
        print(
            f"  [{row['status']}:{row['target_phase']}] {row['id']} -> "
            f"{row['standard']} ({row['clause']}) -> {row['component']} -> [{proofs}] -> {runtime}"
        )
    return counts


def write_traceability_markdown(
    path: pathlib.Path,
    trace_rows: list[dict[str, Any]],
    counts: dict[str, int],
) -> None:
    """Write a Markdown traceability matrix report."""
    lines = [
        "# SysML v2 Traceability Matrix",
        "",
        f"Total requirements: **{len(trace_rows)}** "
        f"(verified: **{counts['verified']}**, audited TCB: **{counts['audited_tcb']}**, "
        f"planned: **{counts['planned']}**).",
        "",
        "| Requirement ID | Subsystem | Standard & Clause | Component | Formal Proofs | Runtime Test | Status / Target |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in trace_rows:
        proofs = ", ".join(f"`{p}`" for p in row["proofs"]) if row["proofs"] else "TCB audit"
        runtime = f"`{row['runtime_test']}`" if row["runtime_test"] else "audit"
        status_label = f"{row['status']} ({row['target_phase']})"
        lines.append(
            f"| `{row['id']}` | {row['subsystem']} | {row['standard']} `{row['clause']}` | "
            f"`{row['component']}` | {proofs} | {runtime} | {status_label} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
