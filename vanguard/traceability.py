"""Requirements traceability, zero-orphan-code audit, and report generation."""

from __future__ import annotations

import ast
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any

from .config import VanguardConfig
from .ste100_check import _check_sentence, _split_sentences
from .sysml import (
    check_docs_and_wired_defs,
    check_strict_hygiene,
    extract_block,
    extract_direct_doc,
    mask_sysml_comments,
    strip_sysml_comments,
)
from .test_matrix import CANONICAL_TEST_CATEGORIES

REQ_DECL_RE = re.compile(
    r"\brequirement(?:\s+def)?\s+(?:<(?:'([^']+)'|([A-Za-z_]\w*))>\s+)?([A-Za-z_][A-Za-z0-9_]*)(?:\s*(?::>|\bspecializes\b)\s*([A-Za-z_][A-Za-z0-9_:]*))?\s*\{"  # uk-compat
)
SUB_REQ_USAGE_RE = re.compile(
    r"\brequirement\s+[A-Za-z_][A-Za-z0-9_]*\s*:\s*(?:[A-Za-z_][A-Za-z0-9_]*::)*([A-Za-z_][A-Za-z0-9_]*)\s*;"
)
NORM_REF_RE = re.compile(r"@NormativeRef\s*\{")
VERIFY_TRACE_RE = re.compile(r"@VerificationTrace\s*\{")
ATTR_ASSIGN_RE = re.compile(
    r"(?:'([A-Za-z_][A-Za-z0-9_]*)'|([A-Za-z_][A-Za-z0-9_]*))\s*=\s*\"([^\"]*)\""
)
VALID_TRACE_STATUSES = {"verified", "audited_tcb", "planned", "runtime"}


def parse_attrs(block: str) -> dict[str, str]:
    """Parse key = \"value\" attribute assignments inside a SysML metadata annotation.

    @satisfies REQ-VG-003-01
    """
    attrs: dict[str, str] = {}
    for match in ATTR_ASSIGN_RE.finditer(block):
        key = match.group(1) or match.group(2)
        attrs[key] = match.group(3)
    return attrs


def _resolve_requirement_hierarchy(
    requirements: list[dict[str, Any]],
    traces: dict[str, dict[str, Any]],
    errors: list[str],
) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Build parent-to-child links from specialisation, nested usages, and parentRequirementId.

    @satisfies REQ-VG-003-04
    """
    id_set = {req["id"] for req in requirements}
    name_to_id = {req["name"]: req["id"] for req in requirements}
    parent_to_children: dict[str, set[str]] = {rid: set() for rid in id_set}
    child_to_parent: dict[str, str] = {}

    def link(parent_id: str, child_id: str, origin: str) -> None:
        if parent_id == child_id:
            errors.append(f"{origin}: requirement '{child_id}' references itself as parent")
            return
        if parent_id not in id_set:
            errors.append(f"{origin}: requirement '{child_id}' references unknown parent '{parent_id}'")
            return
        existing = child_to_parent.get(child_id)
        if existing is not None and existing != parent_id:
            errors.append(
                f"{origin}: requirement '{child_id}' has conflicting parents '{existing}' and '{parent_id}'"
            )
            return
        child_to_parent[child_id] = parent_id
        parent_to_children[parent_id].add(child_id)

    for req in requirements:
        rid = req["id"]
        origin = req["file"]
        parent_ref = req.get("parent_ref", "")
        if parent_ref:
            short = parent_ref.split("::")[-1]
            parent_id = name_to_id.get(short, short)
            link(parent_id, rid, origin)
        for child_name in req.get("sub_req_types", ()):
            child_id = name_to_id.get(child_name)
            if child_id:
                link(rid, child_id, origin)
            else:
                errors.append(f"{origin}: requirement '{rid}' nests unknown sub-requirement '{child_name}'")

    for rid, trace in traces.items():
        if rid not in id_set:
            continue
        parent_id = trace.get("parentRequirementId", "").strip()
        if parent_id:
            link(parent_id, rid, trace["file"])

    # Detect cycles using three-colour DFS.
    state: dict[str, int] = {}

    def dfs(node: str) -> None:
        state[node] = 1
        for child in sorted(parent_to_children.get(node, ())):
            st = state.get(child, 0)
            if st == 1:
                errors.append(f"Cycle detected in requirement hierarchy involving '{node}' -> '{child}'")
            elif st == 0:
                dfs(child)
        state[node] = 2

    for rid in sorted(id_set):
        if state.get(rid, 0) == 0:
            dfs(rid)

    return parent_to_children, child_to_parent


def audit_requirement_granularity(
    config: VanguardConfig,
    requirements: list[dict[str, Any]],
    traces: dict[str, dict[str, Any]],
    errors: list[str],
) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Enforce linguistic atomicity, acyclic decomposition, and leaf component caps.

    @satisfies REQ-VG-003-04
    """
    source_root = config.source_root
    gran_cfg = config.granularity
    parent_to_children, child_to_parent = _resolve_requirement_hierarchy(requirements, traces, errors)
    if not bool(gran_cfg.get("enabled", False)):
        return parent_to_children, child_to_parent

    max_sentences = int(gran_cfg.get("max_sentences", 1))
    max_words = int(gran_cfg.get("max_words", 25))
    require_single_shall = bool(gran_cfg.get("require_single_shall", True))
    max_conjunctions = int(gran_cfg.get("max_conjunctions", 2))
    forbid_and_or = bool(gran_cfg.get("forbid_and_or", True))
    enforce_ste100 = bool(gran_cfg.get("enforce_ste100_on_requirements", True))
    min_children = int(gran_cfg.get("min_children_per_parent", 2))
    forbid_dirs = bool(gran_cfg.get("forbid_directory_components", True))
    max_components = int(gran_cfg.get("max_components_per_leaf", 1))

    for req in requirements:
        rid = req["id"]
        rel = req["file"]
        doc_text = req.get("doc_text", "").strip()
        if not doc_text:
            errors.append(f"{rel}: requirement '{rid}' is missing direct doc text for granularity check")
            continue
        sents = _split_sentences(doc_text)
        if not sents or len(sents) > max_sentences:
            errors.append(
                f"{rel}: requirement '{rid}' has {len(sents)} sentences (max {max_sentences}): {doc_text}"
            )
        words = re.findall(r"[A-Za-z0-9_'/+-]+", doc_text)
        if len(words) > max_words:
            errors.append(
                f"{rel}: requirement '{rid}' has {len(words)} words (max {max_words}): {doc_text}"
            )
        norm_type = req.get("normative_ref", {}).get("normType", "").lower()
        if require_single_shall and norm_type == "shall":
            shall_hits = len(re.findall(r"\bshall\b", doc_text, re.IGNORECASE))
            if shall_hits != 1:
                errors.append(
                    f"{rel}: requirement '{rid}' has {shall_hits} 'shall' obligations (expected 1): {doc_text}"
                )
        if forbid_and_or and re.search(r"\band/or\b", doc_text, re.IGNORECASE):
            errors.append(f"{rel}: requirement '{rid}' uses forbidden 'and/or': {doc_text}")
        conj_hits = len(re.findall(r"\b(?:and|or)\b", doc_text, re.IGNORECASE))
        if conj_hits > max_conjunctions:
            errors.append(
                f"{rel}: requirement '{rid}' has {conj_hits} conjunctions (max {max_conjunctions}): {doc_text}"
            )
        if enforce_ste100:
            for sent in sents:
                _check_sentence(f"{rel} [{rid}]", 0, sent, False, errors)

    def _component_paths(rid: str) -> list[str]:
        trace = traces.get(rid)
        if not trace:
            return []
        return [c.strip() for c in trace.get("component", "").split(",") if c.strip()]

    def _covers(parent_parts: list[str], child_path: str) -> bool:
        if child_path in parent_parts:
            return True
        resolved_child = (source_root / child_path).resolve()
        for part in parent_parts:
            parent_p = source_root / part
            if parent_p.is_dir():
                rp = parent_p.resolve()
                if rp == resolved_child or rp in resolved_child.parents:
                    return True
        return False

    for req in requirements:
        rid = req["id"]
        rel = req["file"]
        children = parent_to_children.get(rid, set())
        parts = _component_paths(rid)
        if children:
            if len(children) < min_children:
                errors.append(
                    f"{rel}: parent requirement '{rid}' has {len(children)} child(ren) (min {min_children})"
                )
            for child_id in sorted(children):
                child_parts = _component_paths(child_id)
                if parts and child_parts:
                    for cp in child_parts:
                        if not _covers(parts, cp):
                            errors.append(
                                f"{rel}: child '{child_id}' component '{cp}' is outside parent '{rid}' ({parts})"
                            )
        elif parts:
            if forbid_dirs:
                for cp in parts:
                    if (source_root / cp).is_dir():
                        errors.append(
                            f"{rel}: leaf requirement '{rid}' cannot own directory component '{cp}'"
                        )
            if len(parts) > max_components:
                errors.append(
                    f"{rel}: leaf requirement '{rid}' owns {len(parts)} components (max {max_components}): {parts}"
                )

    return parent_to_children, child_to_parent


def audit_requirements_and_traceability(
    config: VanguardConfig,
    sysml_files: list[pathlib.Path],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Audit @NormativeRef, @VerificationTrace, doc blocks, wired definitions, and granularity.

    @satisfies REQ-VG-003-01
    """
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
    scoped = config.proofs.get("per_requirement", False)
    check_objectives = scoped and bool(config.section("gtest"))
    objectives: dict[str, str] = {}

    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        text = path.read_text(encoding="utf-8")
        masked = mask_sysml_comments(text)
        cleaned = strip_sysml_comments(text)

        for match in REQ_DECL_RE.finditer(masked):
            req_name = match.group(3)
            req_id = match.group(1) or match.group(2) or req_name
            parent_ref = match.group(4) or ""
            if any(req["id"] == req_id for req in requirements):
                errors.append(f"{rel}: duplicate requirement ID '{req_id}'")
            raw_body = extract_block(text, match.end() - 1)
            doc_text = extract_direct_doc(raw_body) or ""
            body = strip_sysml_comments(raw_body)
            sub_req_types = SUB_REQ_USAGE_RE.findall(body)
            norm_match = NORM_REF_RE.search(body)
            if not norm_match:
                errors.append(f"{rel}: requirement '{req_id}' ({req_name}) is missing @NormativeRef")
                continue
            norm_body = extract_block(body, norm_match.end() - 1)
            attrs = parse_attrs(norm_body)
            missing = [k for k in norm_fields if not attrs.get(k)]
            if missing:
                errors.append(f"{rel}: requirement '{req_id}' @NormativeRef missing {missing}")
                continue
            requirements.append(
                {
                    "id": req_id,
                    "name": req_name,
                    "file": rel,
                    "parent_ref": parent_ref,
                    "sub_req_types": sub_req_types,
                    "doc_text": doc_text,
                    "normative_ref": attrs,
                }
            )

        # Preserve offsets so the trace must occur inside its own verification block.
        tokens = re.sub(r'"(?:\\.|[^"\\])*"', lambda m: " " * len(m[0]), cleaned)
        enclosing: dict[int, str] = {}
        if check_objectives:
            for definition in re.finditer(r"\bverification\s+def\s+\w+\s*\{", tokens):
                block = extract_block(tokens, definition.end() - 1)
                targets = re.findall(r"\bobjective\s*\{\s*verify\s+(\w+)\s*;\s*\}", block)
                links = list(VERIFY_TRACE_RE.finditer(block))
                if len(targets) != 1 or len(links) != 1:
                    errors.append(f"{rel}: expected one objective and trace per verification definition")
                else:
                    enclosing[definition.end() + links[0].start()] = targets[0]

        for match in VERIFY_TRACE_RE.finditer(tokens):
            trace_body = extract_block(cleaned, match.end() - 1)
            attrs = parse_attrs(trace_body)
            req_id = attrs.get("requirementId", "")
            if not req_id:
                errors.append(f"{rel}: @VerificationTrace is missing requirementId")
                continue
            if req_id in traces:
                errors.append(f"{rel}: duplicate @VerificationTrace for requirementId '{req_id}'")
                continue

            if check_objectives:
                objectives[req_id] = enclosing.get(match.start(), "")
            if attrs.get("proofScope") and not scoped:
                errors.append(f"{rel}: {req_id} proofScope requires proofs.per_requirement")
            if scoped:
                if not attrs.get("smtProof") or not (source_root / attrs.get("runtimeTest", "")).is_file():
                    errors.append(f"{rel}: {req_id} requires an SMT obligation and runtime test")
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
            elif status == "runtime":
                if not (source_root / attrs.get("runtimeTest", "")).is_file():
                    errors.append(f"{rel}: missing runtime test for '{req_id}'")
                if any(attrs.get(k) for k in ("smtProof", "bmcProof", "tlaModel")):
                    errors.append(f"{rel}: runtime-only trace '{req_id}' lists formal proofs")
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

    parent_to_children, child_to_parent = audit_requirement_granularity(config, requirements, traces, errors)

    trace_rows: list[dict[str, Any]] = []
    known_req_ids = {req["id"] for req in requirements}
    configured_gates = {
        str(g.get("id", "")): str(g.get("category", ""))
        for g in config.testing.get("gates", [])
        if g.get("id")
    }
    for extra_id in sorted(set(traces) - known_req_ids):
        errors.append(
            f"{traces[extra_id]['file']}: orphan @VerificationTrace for unknown requirementId '{extra_id}'"
        )

    for req in requirements:
        req_id = req["id"]
        trace = traces.get(req_id)
        if not trace:
            errors.append(f"Requirement '{req_id}' has no @VerificationTrace entry")
            continue
        if check_objectives and objectives.get(req_id) != req["name"]:
            errors.append(f"{req_id}: trace does not match its verification objective for {req['name']}")
        raw_cats = trace.get("testCategories", "")
        test_categories = [c.strip() for c in raw_cats.split(",") if c.strip()]
        for cat in test_categories:
            if cat not in CANONICAL_TEST_CATEGORIES:
                errors.append(f"{trace['file']}: '{req_id}' lists unknown testCategories entry '{cat}'")
        raw_targets = trace.get("testTargets", "")
        test_targets = [t.strip() for t in raw_targets.split(",") if t.strip()]
        if configured_gates:
            for target in test_targets:
                if target not in configured_gates:
                    errors.append(f"{trace['file']}: '{req_id}' references unknown testTarget '{target}'")
                elif test_categories and configured_gates[target] not in test_categories:
                    errors.append(
                        f"{trace['file']}: '{req_id}' testTarget '{target}' has category "
                        f"'{configured_gates[target]}' outside testCategories"
                    )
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
                "proof_scope": trace.get("proofScope", ""),
                "runtime_test": trace.get("runtimeTest", ""),
                "test_categories": test_categories,
                "test_targets": test_targets,
                "parent_id": child_to_parent.get(req_id, ""),
                "is_parent": bool(parent_to_children.get(req_id)),
            }
        )

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError("SysML v2 @NormativeRef or traceability audit failed")

    print(f"[PASS] @NormativeRef and traceability verified ({len(requirements)} requirements, 100% cited)")
    return requirements, trace_rows


def _iter_scoped_files(
    source_root: pathlib.Path,
    roots: list[str],
    exts: set[str],
    exclude_under: dict[str, Any],
) -> list[pathlib.Path]:
    """Yield files matching exts under configured directory or single-file roots.

    @satisfies REQ-VG-003-02
    """
    seen: set[pathlib.Path] = set()
    files: list[pathlib.Path] = []
    for root_name in roots:
        base = source_root / root_name
        if not base.exists():
            continue
        excluded_parts = set(exclude_under.get(root_name, []))
        if base.is_file():
            if base.suffix in exts and base not in seen:
                seen.add(base)
                files.append(base)
            continue
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix not in exts:
                continue
            rel_path = f.relative_to(source_root)
            if excluded_parts and any(part in excluded_parts for part in rel_path.parts):
                continue
            if f not in seen:
                seen.add(f)
                files.append(f)
    return files


def _file_matches_req(
    source_root: pathlib.Path,
    rel: str,
    req_id: str,
    req_to_files: dict[str, set[str]],
    req_to_dirs: dict[str, set[pathlib.Path]],
) -> bool:
    """Return True if a file path is covered by req_id's component entries.

    @satisfies REQ-VG-003-02
    """
    if rel in req_to_files.get(req_id, set()):
        return True
    dirs = req_to_dirs.get(req_id, set())
    if not dirs:
        return False
    resolved = (source_root / rel).resolve()
    return any(d == resolved or d in resolved.parents for d in dirs)


def _audit_python_symbols(
    source_root: pathlib.Path,
    py_files: list[pathlib.Path],
    known_req_ids: set[str],
    satisfies_re: re.Pattern[str],
    req_to_files: dict[str, set[str]],
    req_to_dirs: dict[str, set[pathlib.Path]],
    strict_component_match: bool,
) -> tuple[int, list[str], list[str], list[str], dict[str, int]]:
    """Audit Python AST classes, methods, and functions for @satisfies annotations.

    @satisfies REQ-VG-003-02
    """
    checked = 0
    orphans: list[str] = []
    dangling: list[str] = []
    mismatches: list[str] = []
    symbol_counts: dict[str, int] = {}
    satisfies_clause_re = re.compile(r"@satisfies\b([^\n]*)", re.IGNORECASE)

    def visit_node(
        node: ast.AST,
        rel: str,
        prefix: str,
    ) -> None:
        nonlocal checked
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "class" if isinstance(node, ast.ClassDef) else "function"
            qualname = f"{prefix}{node.name}" if prefix else node.name
            checked += 1
            doc = ast.get_docstring(node) or ""
            cited: list[str] = []
            for clause in satisfies_clause_re.findall(doc):
                cited.extend(satisfies_re.findall(clause))
            if not cited:
                orphans.append(f"{kind} {qualname} ({rel}:{node.lineno})")
            for rid in cited:
                if rid not in known_req_ids:
                    dangling.append(f"{qualname} ({rel}:{node.lineno}): {rid}")
                else:
                    symbol_counts[rid] = symbol_counts.get(rid, 0) + 1
                    if strict_component_match and not _file_matches_req(
                        source_root, rel, rid, req_to_files, req_to_dirs
                    ):
                        mismatches.append(
                            f"{qualname} ({rel}:{node.lineno}): cites {rid}, whose component does not cover {rel}"
                        )
            for rid in satisfies_re.findall(doc):
                if rid not in known_req_ids and rid not in cited:
                    dangling.append(f"{qualname} ({rel}:{node.lineno}): {rid}")
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    visit_node(child, rel, f"{qualname}.")

    for py_file in py_files:
        rel = py_file.relative_to(source_root).as_posix()
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=rel)
        for item in tree.body:
            visit_node(item, rel, "")

    return checked, orphans, dangling, mismatches, symbol_counts


def _audit_leaf_fanout(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
    symbol_counts: dict[str, int],
    inline_citations: list[tuple[str, str]],
    parent_ids: set[str],
) -> tuple[list[str], list[str], dict[str, int]]:
    """Enforce leaf-only symbol binding and maximum symbols per leaf requirement.

    @satisfies REQ-VG-003-04
    """
    gran_cfg = config.granularity
    non_leaf_hits: list[str] = []
    fanout_hits: list[str] = []
    leaf_ids = [row["id"] for row in trace_rows if row["id"] not in parent_ids]
    max_observed = max((symbol_counts.get(rid, 0) for rid in leaf_ids), default=0)

    if bool(gran_cfg.get("require_leaf_symbol_binding", True)):
        for rid in sorted(parent_ids):
            count = symbol_counts.get(rid, 0)
            if count > 0:
                non_leaf_hits.append(f"{rid}: parent requirement cited by {count} symbol(s) (bind symbols to leaves)")
        for rel, rid in inline_citations:
            if rid in parent_ids:
                non_leaf_hits.append(f"{rel}: inline citation targets parent requirement '{rid}' (bind to leaf)")

    max_symbols = int(gran_cfg.get("max_symbols_per_leaf", 10))
    for rid in sorted(leaf_ids):
        count = symbol_counts.get(rid, 0)
        if count > max_symbols:
            fanout_hits.append(f"{rid}: leaf requirement binds {count} symbols (max {max_symbols})")

    summary = {
        "parents": len(parent_ids),
        "leaves": len(leaf_ids),
        "max_leaf_symbols": max_observed,
    }
    return non_leaf_hits, fanout_hits, summary


def audit_zero_orphan_code(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
    doxygen_xml_dir: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Audit implementation files, Doxygen/Python AST symbols, and leaf fan-out against traceability.

    @satisfies REQ-VG-003-02
    """
    source_root = config.source_root
    trace_cfg = config.traceability
    impl_roots = list(trace_cfg.get("impl_roots", []))
    if not impl_roots:
        return {"files_checked": 0, "orphans": 0}

    exts = set(trace_cfg.get("extensions", [".hpp", ".cpp", ".h", ".c", ".S"]))
    exclude_under = trace_cfg.get("exclude_under", {})
    traced_files: set[str] = set()
    traced_dirs: set[pathlib.Path] = set()
    req_to_files: dict[str, set[str]] = {}
    req_to_dirs: dict[str, set[pathlib.Path]] = {}
    known_req_ids: set[str] = set()
    for row in trace_rows:
        rid = row["id"]
        known_req_ids.add(rid)
        req_to_files.setdefault(rid, set())
        req_to_dirs.setdefault(rid, set())
        for part in row.get("component", "").split(","):
            clean = part.strip()
            if not clean:
                continue
            target = source_root / clean
            if target.is_dir():
                resolved_dir = target.resolve()
                traced_dirs.add(resolved_dir)
                req_to_dirs[rid].add(resolved_dir)
            else:
                traced_files.add(clean)
                req_to_files[rid].add(clean)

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

    missing_tcb_files: list[str] = []
    if trace_cfg.get("strict_tcb_paths", False):
        for tcb_rel in sorted(tcb_files):
            if not (source_root / tcb_rel).exists():
                missing_tcb_files.append(tcb_rel)

    scoped_impl_files = _iter_scoped_files(source_root, impl_roots, exts, exclude_under)
    total_files = 0
    orphans: list[str] = []
    for f in scoped_impl_files:
        rel_path = f.relative_to(source_root)
        total_files += 1
        rel = rel_path.as_posix()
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
    component_mismatches: list[str] = []
    symbol_counts: dict[str, int] = {}
    inline_citations: list[tuple[str, str]] = []
    parent_ids = {row["id"] for row in trace_rows if row.get("is_parent")}
    ratcheted = set(trace_cfg.get("ratcheted_modules", []))
    strict_component_match = bool(trace_cfg.get("strict_symbol_component_match", False))
    satisfies_re = re.compile(trace_cfg.get("satisfies_id_regex", r"\bREQ-[A-Z0-9.\-]+\b"))
    module_re_raw = trace_cfg.get("module_path_regex", "")
    if ratcheted and module_re_raw and doxygen_xml_dir is not None and doxygen_xml_dir.is_dir():
        module_re = re.compile(module_re_raw)
        symbol_checked, symbol_orphans, dangling_ids, dox_counts = _audit_doxygen_symbols(
            doxygen_xml_dir, ratcheted, known_req_ids, satisfies_re, module_re
        )
        for rid, count in dox_counts.items():
            symbol_counts[rid] = symbol_counts.get(rid, 0) + count

    py_symbol_roots = list(trace_cfg.get("python_symbol_roots", []))
    if py_symbol_roots:
        py_files = _iter_scoped_files(source_root, py_symbol_roots, {".py"}, exclude_under)
        py_checked, py_orphans, py_dangling, py_mismatches, py_counts = _audit_python_symbols(
            source_root,
            py_files,
            known_req_ids,
            satisfies_re,
            req_to_files,
            req_to_dirs,
            strict_component_match,
        )
        symbol_checked += py_checked
        symbol_orphans.extend(py_orphans)
        dangling_ids.extend(py_dangling)
        component_mismatches.extend(py_mismatches)
        for rid, count in py_counts.items():
            symbol_counts[rid] = symbol_counts.get(rid, 0) + count

    inline_req_raw = trace_cfg.get("inline_req_regex", "")
    if inline_req_raw:
        inline_re = re.compile(inline_req_raw)
        inline_files = _iter_scoped_files(
            source_root,
            list(trace_cfg.get("inline_req_roots", [])),
            exts,
            exclude_under,
        )
        for f in inline_files:
            rel = f.relative_to(source_root).as_posix()
            cited = set(inline_re.findall(f.read_text(encoding="utf-8")))
            if not cited:
                orphans.append(f"{rel} (missing inline REQ citation)")
            else:
                unknown = sorted(cited - known_req_ids)
                if unknown:
                    dangling_ids.append(f"{rel}: {unknown}")
                else:
                    for rid in sorted(cited):
                        inline_citations.append((rel, rid))
                        if strict_component_match and not _file_matches_req(
                            source_root, rel, rid, req_to_files, req_to_dirs
                        ):
                            component_mismatches.append(
                                f"{rel}: inline citation {rid} does not cover this file"
                            )

    non_leaf_hits: list[str] = []
    fanout_hits: list[str] = []
    gran_summary: dict[str, int] | None = None
    if bool(config.granularity.get("enabled", False)):
        non_leaf_hits, fanout_hits, gran_summary = _audit_leaf_fanout(
            config, trace_rows, symbol_counts, inline_citations, parent_ids
        )

    if (
        orphans
        or missing_component_models
        or symbol_orphans
        or dangling_ids
        or component_mismatches
        or missing_tcb_files
        or non_leaf_hits
        or fanout_hits
    ):
        for item in orphans:
            print(f"[FAIL] Orphan implementation file (no SysML requirement or TCB entry): {item}", file=sys.stderr)
        for item in missing_component_models:
            print(f"[FAIL] Component missing local models/sysml/*.sysml: {item}", file=sys.stderr)
        for item in missing_tcb_files:
            print(f"[FAIL] Missing TCB file referenced in TCB list: {item}", file=sys.stderr)
        for item in symbol_orphans:
            print(f"[FAIL] Orphan symbol missing @satisfies: {item}", file=sys.stderr)
        for item in dangling_ids:
            print(f"[FAIL] Dangling @satisfies ID: {item}", file=sys.stderr)
        for item in component_mismatches:
            print(f"[FAIL] Component mismatch in @satisfies: {item}", file=sys.stderr)
        for item in non_leaf_hits:
            print(f"[FAIL] Non-leaf binding: {item}", file=sys.stderr)
        for item in fanout_hits:
            print(f"[FAIL] Leaf fan-out exceeded: {item}", file=sys.stderr)
        raise RuntimeError(
            f"Zero-orphan-code audit failed ({len(orphans)} orphans, "
            f"{len(missing_component_models)} missing component models, "
            f"{len(missing_tcb_files)} missing TCB files, "
            f"{len(symbol_orphans)} symbol orphans, {len(dangling_ids)} dangling IDs, "
            f"{len(component_mismatches)} component mismatches, "
            f"{len(non_leaf_hits)} non-leaf bindings, {len(fanout_hits)} fan-out violations)"
        )

    result: dict[str, Any] = {"files_checked": total_files, "orphans": 0}
    if ratcheted:
        result["ratcheted_modules"] = sorted(ratcheted)
        result["dangling_ids"] = 0
    if strict_component_match:
        result["dangling_ids"] = 0
        result["component_mismatches"] = 0
    if gran_summary is not None:
        result["granularity"] = gran_summary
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
    """Extract requirement IDs from Doxygen @satisfies sections.

    @satisfies REQ-VG-003-02
    """
    ids: list[str] = []
    for desc in elem.iter("simplesect"):
        title = desc.find("title")
        if title is not None and title.text and "satisfies" in title.text.lower():
            ids.extend(satisfies_re.findall(" ".join(desc.itertext())))
    return ids


def _audit_doxygen_symbols(
    doxygen_xml_dir: pathlib.Path,
    ratcheted: set[str],
    known_req_ids: set[str],
    satisfies_re: re.Pattern[str],
    module_re: re.Pattern[str],
) -> tuple[int, list[str], list[str], dict[str, int]]:
    """Audit Doxygen XML compounds and members for @satisfies annotations.

    @satisfies REQ-VG-003-02
    """
    checked = 0
    orphans: list[str] = []
    dangling: list[str] = []
    symbol_counts: dict[str, int] = {}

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
                    else:
                        symbol_counts[rid] = symbol_counts.get(rid, 0) + 1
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
                    else:
                        symbol_counts[rid] = symbol_counts.get(rid, 0) + 1
                if mmod in ratcheted:
                    checked += 1
                    if not mids:
                        orphans.append(f"{mkind} {comp_name}::{mname} ({mfile})")
    return checked, orphans, dangling, symbol_counts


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
    for row in trace_rows:
        proofs = (
            ", ".join(f"`{p}`" for p in row["proofs"])
            if row["proofs"]
            else ("TCB audit" if row["status"] == "audited_tcb" else "none")
        )
        runtime = f"`{row['runtime_test']}`" if row["runtime_test"] else "audit"
        cats = ", ".join(f"`{c}`" for c in row.get("test_categories", []))
        tgts = ", ".join(f"`{t}`" for t in row.get("test_targets", []))
        if cats and tgts:
            test_col = f"{cats}<br>({tgts})"
        else:
            test_col = cats or tgts or "none"
        if row.get("proof_scope"):
            proofs += "<br>" + row["proof_scope"].replace("|", "&#124;")
        status_label = f"{row['status']} ({row['target_phase']})"
        lines.append(
            f"| `{row['id']}` | {row['subsystem']} | {row['standard']} `{row['clause']}` | "
            f"`{row['component']}` | {proofs} | {test_col} | {runtime} | {status_label} |"
        )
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

    # Keep literal delimiters out of the declaration scan, including quoted names.
    literals = r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*\""""
    model = re.sub(literals, " ", strip_sysml_comments(model))
    model = " ".join(model.split())
    requirements = re.findall(r"\brequirement <(R\d+)> (\w+) \{", model)
    allocations = re.findall(r"\bassert satisfy (\w+) by (editor|player);", model)
    objectives = re.findall(r"\bverification def (\w+) \{[^{}]*?objective \{ verify (\w+); \}", model)
    for token, links in [
        ("requirement", requirements),
        ("satisfy", allocations),
        ("verification def", objectives),
        ("verify", objectives),
    ]:
        if not links or len(re.findall(r"\b" + token + r"\b", model)) != len(links):
            raise ValueError(f"Missing or unsupported {token} declaration")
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
    # A doc comment leaves its introducer between otherwise adjacent declarations.
    compact = re.sub(r"\bdoc\b", "", model).replace(" ", "")
    for declaration in contracts:
        if "".join(declaration.split()) not in compact:
            raise ValueError(f"Missing model contract: {declaration}")
    active = set()
    suite = None
    for line in listing.splitlines():
        if line and not line.startswith(" "):
            suite = line[:-1] if line.endswith(".") else None
        elif (
            suite
            and re.fullmatch(r"  \w+", line)
            and not line.strip().startswith("DISABLED_")
            and not suite.startswith("DISABLED_")
        ):
            active.add(suite)
    expected = set(dict(objectives))
    result = []
    for ident, name in requirements:
        hosts = [h for n, h in allocations if n == name]
        if not hosts:
            raise ValueError(f"{ident} {name} lacks a host")
        if single_host and len(hosts) != 1:
            raise ValueError(f"{ident} {name} requires exactly one host")
        suite = next(s for s, n in objectives if n == name)
        result.append(f'{ident} {name} -> {", ".join(hosts)} -> {suite}')
    if isolated:
        if not active or active & expected:
            raise ValueError(f"Expected independent active suites, conflicts: {sorted(active & expected)}")
        return sorted(active)
    if active != expected:
        raise ValueError(
            f"Missing active suites {sorted(expected-active)}, unassigned suites {sorted(active-expected)}"
        )
    return result
