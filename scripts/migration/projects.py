"""Capture an offline project map. Never serve sibling files through the workbench."""

import hashlib
import json
from pathlib import Path
import re

from vanguard.config import load_config
from vanguard.evidence_identity import verify_run_manifest
from vanguard.sysml import mask_sysml_comments

ROOT = Path(__file__).resolve().parents[2]
MODELS = {
    "Vanguard": "Vanguard/models/sysml/vanguard_architecture.sysml",
    "Warspite": "Warspite/models/sysml/warspite_architecture.sysml",
    "Centurion": "Centurion/models/sysml/verification/atomic_leaf_traceability.sysml",
    "Orion": "Orion/model/Orion.sysml",
    "VictoriOS Libraries": "victorios/userspace/libs/diagram/models/sysml/DiagramModel.sysml",
}


def project(name, path):
    """Resolve a project to its actual package declaration. @satisfies REQ-VG-038-01"""
    source = (ROOT.parent / path).read_bytes()
    package = re.match(r"\s*package\s+(\w+)\s*\{", mask_sysml_comments(source.decode()))
    if not package:
        raise ValueError(path)
    label = f"{package[1]} · {path} · SHA256 {hashlib.sha256(source).hexdigest()}"
    return {"kind": "project", "id": name, "description": label}


def dependencies():
    """Read only the named overview. Reject changes to the endpoint grammar. @satisfies REQ-VG-038-02"""
    text = (ROOT.parent / "ARCHITECTURE.md").read_text()
    block = text.split("```mermaid", 1)[1].split("```", 1)[0]
    names = dict(re.findall(r"(\w+)\[([^\]]+)\]", block))
    if set(names.values()) != set(MODELS):
        raise ValueError("Unknown project")
    for line in block.strip().splitlines()[1:]:
        edge = re.fullmatch(r"(\w+)(?:\[.*?\])? -->\|([^|]+)\| (\w+)(?:\[.*?\])?", line.strip())
        if not edge:
            raise ValueError(line)
        yield names[edge[1]], edge[2].lower(), names[edge[3]]


def observed(report, name):
    """Expose only recorded gate results with both identities. @satisfies REQ-VG-038-04"""
    revision = report.get("vanguard_revision", {})
    context = report.get("build_context", {})
    if revision.get("dirty") is not False or not revision.get("head") or not context.get("source_digest"):
        return []
    detail = (f"{name} source {context['source_digest']} · Vanguard {revision['head']} · "
              f"run {report['run_id']} · matrix {report['status']}")
    return [{"id": row["id"], "kind": "check", "evidence": row["status"].lower(),
             "description": f"{row['category']} · {row['status']} · {detail}"} for row in report["gates"]]


def checks(root):
    """Treat missing, incomplete or mismatched runs as gaps. @satisfies REQ-VG-038-03"""
    build = root / "build"
    folder = build / "verification"
    try:
        raw = (folder / "test_matrix_report.json").read_bytes()
        manifest = json.loads((folder / "run_manifest.json").read_text())
        report = json.loads(raw)
        if manifest["artefacts"]["test_matrix_report.json"] != hashlib.sha256(raw).hexdigest():
            return []
        if verify_run_manifest(build, load_config(root), report):
            return []
        if report["vanguard_revision"] != manifest["vanguard_revision"]:
            return []
        if report["build_context"]["source_digest"] != manifest["post_source_digest"]:
            return []
        return observed(report, root.name)
    except (OSError, ValueError, KeyError, TypeError):
        return []


def snapshot():
    """Turn each relation into an inspectable node. @satisfies REQ-VG-038-02 REQ-VG-038-03"""
    nodes = [project(name, path) for name, path in MODELS.items()]
    edges = []
    for source, verb, target in dependencies():
        key = f"{source} {verb} {target}"
        results = checks(ROOT.parent / target) if key == "Vanguard verifies Warspite" else []
        note = "Captured matrix results. Release approval is separate." if results else "Gap · No bound run in this capture."
        nodes.append({"id": key, "kind": "relationship", "description": note})
        edges.append({"source": source, "target": key, "kind": verb})
        edges.append({"source": key, "target": target, "kind": "target", "evidence": "" if results else "missing"})
        for check in results:
            nodes.append(check)
            edges.append({"source": key, "target": check["id"], "kind": "check", "evidence": check["evidence"]})
    data = {"version": 1, "nodes": nodes, "edges": edges, "unresolved": []}
    data["revision"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]
    return data


if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=2))
