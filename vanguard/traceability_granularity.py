"""Requirement granularity, hierarchy acyclicity, and leaf fan-out audits."""

from __future__ import annotations

import pathlib
import re
from typing import Any

from .config import VanguardConfig
from .ste100_check import _check_sentence, _split_sentences
from .sysml import extract_block, extract_direct_doc, mask_sysml_comments, strip_sysml_comments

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


SATISFIES_CLAUSE_RE = re.compile(r"@satisfies\b([^\n]*)", re.IGNORECASE)


VALID_TRACE_STATUSES = {"verified", "audited_tcb", "planned", "runtime"}


def parse_attrs(block: str) -> dict[str, str]:
    """Parse key = \"value\" attribute assignments inside a SysML metadata annotation.

    @satisfies REQ-VG-003-04
    """
    attrs: dict[str, str] = {}
    for match in ATTR_ASSIGN_RE.finditer(block):
        key = match.group(1) or match.group(2)
        attrs[key] = match.group(3)
    return attrs


def _link_requirement_parent(
    parent_id: str,
    child_id: str,
    origin: str,
    state: tuple[set[str], dict[str, str], dict[str, set[str]], list[str]],
) -> None:
    """Record one parent-to-child requirement edge and report invalid or conflicting parents.

    @satisfies REQ-VG-003-04
    """
    id_set, child_to_parent, parent_to_children, errors = state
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


def _detect_hierarchy_cycles(
    id_set: set[str],
    parent_to_children: dict[str, set[str]],
    errors: list[str],
) -> None:
    """Detect cycles in the requirement decomposition graph using three-colour DFS.

    @satisfies REQ-VG-003-04
    """
    colour: dict[str, int] = {}
    for root in sorted(id_set):
        if colour.get(root, 0) != 0:
            continue
        stack: list[tuple[str, list[str], int]] = [(root, sorted(parent_to_children.get(root, ())), 0)]
        colour[root] = 1
        while stack:
            node, children, idx = stack[-1]
            if idx >= len(children):
                colour[node] = 2
                stack.pop()
                continue
            stack[-1] = (node, children, idx + 1)
            child = children[idx]
            st = colour.get(child, 0)
            if st == 1:
                errors.append(f"Cycle detected in requirement hierarchy involving '{node}' -> '{child}'")
            elif st == 0:
                colour[child] = 1
                stack.append((child, sorted(parent_to_children.get(child, ())), 0))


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
    state = (id_set, child_to_parent, parent_to_children, errors)

    for req in requirements:
        rid = req["id"]
        origin = req["file"]
        parent_ref = req.get("parent_ref", "")
        if parent_ref:
            short = parent_ref.split("::")[-1]
            _link_requirement_parent(name_to_id.get(short, short), rid, origin, state)
        for child_name in req.get("sub_req_types", ()):
            child_id = name_to_id.get(child_name)
            if child_id:
                _link_requirement_parent(rid, child_id, origin, state)
            else:
                errors.append(f"{origin}: requirement '{rid}' nests unknown sub-requirement '{child_name}'")

    for rid, trace in traces.items():
        parent_id = trace.get("parentRequirementId", "").strip() if rid in id_set else ""
        if parent_id:
            _link_requirement_parent(parent_id, rid, trace["file"], state)

    _detect_hierarchy_cycles(id_set, parent_to_children, errors)
    return parent_to_children, child_to_parent


def _audit_requirement_prose(
    req: dict[str, Any],
    gran_cfg: dict[str, Any],
    errors: list[str],
) -> None:
    """Validate sentence count, word count, shall count, conjunctions, and STE100 prose on one requirement.

    @satisfies REQ-VG-003-04
    """
    rid = req["id"]
    rel = req["file"]
    doc_text = req.get("doc_text", "").strip()
    if not doc_text:
        errors.append(f"{rel}: requirement '{rid}' is missing direct doc text for granularity check")
        return

    max_sentences = int(gran_cfg.get("max_sentences", 1))
    max_words = int(gran_cfg.get("max_words", 25))
    max_conjunctions = int(gran_cfg.get("max_conjunctions", 2))
    sents = _split_sentences(doc_text)
    if not (1 <= len(sents) <= max_sentences):
        errors.append(f"{rel}: requirement '{rid}' has {len(sents)} sentences (max {max_sentences}): {doc_text}")
    words = re.findall(r"[A-Za-z0-9_'/+-]+", doc_text)
    if len(words) > max_words:
        errors.append(f"{rel}: requirement '{rid}' has {len(words)} words (max {max_words}): {doc_text}")

    norm_type = req.get("normative_ref", {}).get("normType", "").lower()
    if bool(gran_cfg.get("require_single_shall", True)) and norm_type == "shall":
        shall_hits = len(re.findall(r"\bshall\b", doc_text, re.IGNORECASE))
        if shall_hits != 1:
            errors.append(f"{rel}: requirement '{rid}' has {shall_hits} 'shall' obligations (expected 1): {doc_text}")
    if bool(gran_cfg.get("forbid_and_or", True)) and re.search(r"\band/or\b", doc_text, re.IGNORECASE):
        errors.append(f"{rel}: requirement '{rid}' uses forbidden 'and/or': {doc_text}")
    conj_hits = len(re.findall(r"\b(?:and|or)\b", doc_text, re.IGNORECASE))
    if conj_hits > max_conjunctions:
        errors.append(f"{rel}: requirement '{rid}' has {conj_hits} conjunctions (max {max_conjunctions}): {doc_text}")
    if bool(gran_cfg.get("enforce_ste100_on_requirements", True)):
        for sent in sents:
            _check_sentence(f"{rel} [{rid}]", 0, sent, False, errors)


def _path_covered_by_parent(source_root: pathlib.Path, parent_parts: list[str], child_path: str) -> bool:
    """Return True when child_path matches or lies under one of parent_parts.

    @satisfies REQ-VG-003-04
    """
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


def _trace_components(traces: dict[str, dict[str, Any]], rid: str) -> list[str]:
    """Return stripped component paths listed on the trace for rid.

    @satisfies REQ-VG-003-04
    """
    trace = traces.get(rid)
    if not trace:
        return []
    return list(filter(None, map(str.strip, trace.get("component", "").split(","))))


def _audit_requirement_components(
    config: VanguardConfig,
    req: dict[str, Any],
    traces: dict[str, dict[str, Any]],
    children: set[str],
    errors: list[str],
) -> None:
    """Enforce parent child-count, containment, and leaf component caps for one requirement.

    @satisfies REQ-VG-003-04
    """
    source_root = config.source_root
    gran_cfg = config.granularity
    rid = req["id"]
    rel = req["file"]
    parts = _trace_components(traces, rid)

    if children:
        min_children = int(gran_cfg.get("min_children_per_parent", 2))
        if len(children) < min_children:
            errors.append(f"{rel}: parent requirement '{rid}' has {len(children)} child(ren) (min {min_children})")
        if not parts:
            return
        for child_id in sorted(children):
            for cp in _trace_components(traces, child_id):
                if not _path_covered_by_parent(source_root, parts, cp):
                    errors.append(f"{rel}: child '{child_id}' component '{cp}' is outside parent '{rid}' ({parts})")
        return

    if not parts:
        return
    if bool(gran_cfg.get("forbid_directory_components", True)):
        for cp in parts:
            if (source_root / cp).is_dir():
                errors.append(f"{rel}: leaf requirement '{rid}' cannot own directory component '{cp}'")
    max_components = int(gran_cfg.get("max_components_per_leaf", 1))
    if len(parts) > max_components:
        errors.append(f"{rel}: leaf requirement '{rid}' owns {len(parts)} components (max {max_components}): {parts}")


def audit_requirement_granularity(
    config: VanguardConfig,
    requirements: list[dict[str, Any]],
    traces: dict[str, dict[str, Any]],
    errors: list[str],
) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Enforce linguistic atomicity, acyclic decomposition, and leaf component caps.

    @satisfies REQ-VG-003-04
    """
    parent_to_children, child_to_parent = _resolve_requirement_hierarchy(requirements, traces, errors)
    if not bool(config.granularity.get("enabled", False)):
        return parent_to_children, child_to_parent

    for req in requirements:
        _audit_requirement_prose(req, config.granularity, errors)
    for req in requirements:
        _audit_requirement_components(config, req, traces, parent_to_children.get(req["id"], set()), errors)
    return parent_to_children, child_to_parent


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

