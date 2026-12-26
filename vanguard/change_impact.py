"""Advisory diff-to-obligation change impact analyser with full-gate fallback."""

from __future__ import annotations

import pathlib
from typing import Any

from .config import VanguardConfig

_FULL_GATE_CATEGORIES: tuple[str, ...] = (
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


def parse_changed_paths(raw_diff_paths: list[str]) -> list[str]:
    """Normalise changed, renamed, or deleted repository paths into POSIX strings.

    @satisfies REQ-VG-020-03
    """
    normalised: list[str] = []
    seen: set[str] = set()
    for raw in raw_diff_paths:
        text = raw.strip()
        if not text:
            continue
        if "->" in text:
            parts = [p.strip() for p in text.split("->") if p.strip()]
        else:
            parts = [text]
        for part in parts:
            posix = pathlib.PurePosixPath(part.replace("\\", "/")).as_posix().lstrip("./")
            if posix and posix not in seen:
                seen.add(posix)
                normalised.append(posix)
    return normalised


def explain_dependency_edges(path: str) -> tuple[list[dict[str, str]], bool]:
    """Return explained dependency edges for path and whether edges resolved completely.

    @satisfies REQ-VG-020-03
    """
    if path.startswith("models/sysml/") or path.startswith("sysml/"):
        return [
            {"from": path, "to": "sysml-verify", "reason": "model_definition_change"},
            {"from": path, "to": "test-matrix", "reason": "requirement_trace_change"},
        ], True
    if path.startswith("verification/smt/") or path.startswith("verification/tla/"):
        return [{"from": path, "to": "sysml-verify", "reason": "formal_proof_change"}], True
    if path.startswith("vanguard/") or path.startswith("scripts/") or path == "vanguard.py":
        return [
            {"from": path, "to": "dag", "reason": "module_dependency_change"},
            {"from": path, "to": "code-standards", "reason": "implementation_change"},
            {"from": path, "to": "test-matrix", "reason": "behaviour_change"},
        ], True
    if path.startswith("tests/"):
        return [{"from": path, "to": "test-matrix", "reason": "test_suite_change"}], True
    if path in {"vanguard.toml", "verification/toolchain.lock"} or path.startswith("containers/"):
        return [{"from": path, "to": "full_pipeline", "reason": "global_config_or_toolchain_change"}], False
    return [{"from": path, "to": "full_pipeline", "reason": "unresolved_dependency_edge"}], False


def map_diff_to_obligations(
    config: VanguardConfig,
    changed_paths: list[str],
) -> dict[str, Any]:
    """Map repository diffs across models, code, proofs, tests, and config with explained edges.

    @satisfies REQ-VG-020-03
    """
    cleaned = parse_changed_paths(changed_paths)
    edges: list[dict[str, str]] = []
    unresolved = False
    for path in cleaned:
        path_edges, resolved = explain_dependency_edges(path)
        edges.extend(path_edges)
        if not resolved:
            unresolved = True
    applicable_gates = [str(g.get("id", "")) for g in config.testing.get("gates", []) if g.get("id")]
    if not applicable_gates:
        applicable_gates = list(_FULL_GATE_CATEGORIES)
    selected = select_advisory_gates(edges, applicable_gates, unresolved=unresolved)
    return {
        "advisory_only": True,
        "changed_paths": cleaned,
        "edges": edges,
        "unresolved_edge_detected": unresolved,
        "selected_gates": selected,
        "full_fallback_applied": unresolved or not cleaned,
    }


def apply_full_fallback(applicable_gates: list[str]) -> list[str]:
    """Return every applicable gate when impact edges are empty or unresolved.

    @satisfies REQ-VG-020-04
    """
    return list(dict.fromkeys(applicable_gates))


def select_advisory_gates(
    edges: list[dict[str, str]],
    applicable_gates: list[str],
    *,
    unresolved: bool,
) -> list[str]:
    """Select advisory verification gates, forcing full fallback on unresolved edges.

    @satisfies REQ-VG-020-04
    """
    if unresolved or not edges:
        return apply_full_fallback(applicable_gates)
    targets = {str(edge.get("to", "")) for edge in edges}
    if "full_pipeline" in targets or "test-matrix" in targets:
        return apply_full_fallback(applicable_gates)
    return sorted(targets)
