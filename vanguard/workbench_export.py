"""Export stable, typed workbench relationships without embedding source files."""

import argparse
import json
from pathlib import Path
from typing import Any

from .config import load_config
from .workbench_model import build_model_graph


def _requirement_nodes(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Preserve declaration locations and reject ambiguous identities.

    @satisfies REQ-VG-032-01
    """
    nodes = {}
    for row in rows:
        key = row["id"]
        if not key or key in nodes:
            raise ValueError(f"Invalid or duplicate requirement ID {key!r}")
        nodes[key] = {
            "id": key, "kind": "requirement", "name": row.get("name", key),
            "path": row["file"], "line": row["span"].get("start_line"),
            "description": row.get("doc_text", ""), "subsystem": row.get("subsystem", ""),
            "declared_status": row.get("status", "untraced"),
        }
    return nodes


def _bindings(trace: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Split grouped paths without discarding their roles.

    @satisfies REQ-VG-032-02
    """
    key = trace["requirementId"]
    links = []
    if trace.get("parentRequirementId"):
        links.append((trace["parentRequirementId"], "child", key))
    for kind in ("component", "runtimeTest", "smtProof", "bmcProof", "tlaModel"):
        for path in filter(None, map(str.strip, trace.get(kind, "").split(","))):
            links.append((key, kind, path))
    return links


def _relationships(traces: list[dict[str, Any]], nodes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach declaration locations to links and register shared file nodes.

    @satisfies REQ-VG-032-02
    """
    edges = {}
    for row in traces:
        for source, kind, target in _bindings(row):
            if kind != "child":
                if target in nodes and nodes[target]["kind"] != "file":
                    raise ValueError(f"Conflicting file and requirement {target}")
                nodes[target] = {"id": target, "kind": "file", "path": target}
            link = (source, kind, target)
            edge = {"source": source, "kind": kind, "target": target,
                    "path": row.get("file", ""), "line": row["span"].get("start_line")}
            if edges.setdefault(link, edge) != edge:
                raise ValueError(f"Ambiguous trace for {link}")
    return [edges[key] for key in sorted(edges)]


def portable_graph(model: dict[str, Any], revision: str) -> dict[str, Any]:
    """Build a versioned graph, retaining unbound references without inventing nodes.

    @satisfies REQ-VG-032-03 REQ-VG-032-04
    """
    if not revision.strip():
        raise ValueError("Missing source revision")
    nodes = _requirement_nodes(model["requirements"])
    edges = _relationships(model["traces"], nodes)
    endpoints = {edge[key] for edge in edges for key in ("source", "target")}
    return {"version": 1, "revision": revision, "nodes": [nodes[key] for key in sorted(nodes)],
            "edges": edges, "unresolved": sorted(endpoints.difference(nodes))}


def main() -> None:
    """Print the graph for the supplied source tree and revision label.

    @satisfies REQ-VG-032-03
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    model = build_model_graph(load_config(args.root.resolve()))
    graph = portable_graph(model, args.revision)
    print(json.dumps(graph, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
