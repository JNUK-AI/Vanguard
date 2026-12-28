"""Join explicit execution results to a portable graph without trusting declared status."""

from typing import Any


def classify(exists: bool, same_revision: bool, passed: bool) -> str:
    """Apply existence, currency and outcome in that order.

    @satisfies REQ-VG-033-02 REQ-VG-033-03
    """
    if not exists:
        return "missing"
    if not same_revision:
        return "stale"
    return "pass" if passed else "fail"


def _key(row: dict[str, Any]) -> tuple[str, str, str]:
    """Identify a single evidence binding, including its owning leaf.

    @satisfies REQ-VG-033-01
    """
    return row.get("source", ""), row.get("kind", ""), row.get("target", "")


def with_evidence(graph: dict[str, Any], runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Return a fresh graph from an unambiguous set of last-run observations.

    @satisfies REQ-VG-033-01 REQ-VG-033-02 REQ-VG-033-03
    """
    kinds = {"runtimeTest", "smtProof", "bmcProof", "tlaModel"}
    edges = [dict(edge) for edge in graph["edges"]]
    bindings = {_key(edge): edge for edge in edges if edge["kind"] in kinds}
    for edge in bindings.values():
        edge.update(evidence="missing", result_revision=None)
    for run in runs:
        revision = run.get("revision")
        edge = bindings.get(_key(run))
        if edge is None or edge["result_revision"] is not None:
            raise ValueError("Unknown or duplicate evidence binding")
        if not isinstance(revision, str) or not revision.strip() or not isinstance(run.get("passed"), bool):
            raise ValueError("Expected a revision and a boolean outcome")
        edge.update(evidence=classify(True, revision == graph["revision"], run["passed"]), result_revision=revision)
    return {**graph, "edges": edges}
