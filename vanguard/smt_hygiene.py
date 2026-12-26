"""Static AST hygiene audits for Z3 SMT proof scripts."""

from __future__ import annotations

import ast
import pathlib
from typing import Any

from .config import VanguardConfig
from .proofs import _collect_files


def _callee_name(node: ast.AST) -> str:
    """Return the bare function or attribute name of an AST call target.

    @satisfies REQ-VG-005-07
    """
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _top_level_bindings(tree: ast.Module) -> dict[str, ast.expr]:
    """Collect top-level Assign and AnnAssign value nodes keyed by variable name.

    @satisfies REQ-VG-005-07
    """
    bindings: dict[str, ast.expr] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            bindings[stmt.targets[0].id] = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            bindings[stmt.target.id] = stmt.value
    return bindings


def _and_conjunct_dumps(node: ast.expr) -> list[str]:
    """Return normalised AST dumps for direct conjuncts of a Z3 And expression.

    @satisfies REQ-VG-005-07
    """
    if isinstance(node, ast.Call) and _callee_name(node.func) == "And" and node.args:
        return [ast.dump(arg, include_attributes=False) for arg in node.args]
    return [ast.dump(node, include_attributes=False)]


def _has_solver_and_outcomes(tree: ast.Module) -> bool:
    """Return True when a script constructs a Solver and references both sat and unsat.

    @satisfies REQ-VG-005-07
    """
    nodes = list(ast.walk(tree))
    has_solver = any(isinstance(n, ast.Call) and _callee_name(n.func) == "Solver" for n in nodes)
    tokens = {
        n.id if isinstance(n, ast.Name) else n.attr
        for n in nodes
        if isinstance(n, (ast.Name, ast.Attribute))
    }
    return has_solver and "sat" in tokens and "unsat" in tokens


def _is_claim_not_mutant_and(node: ast.Call) -> bool:
    """Return True when node matches And(claim, Not(mutant)).

    @satisfies REQ-VG-005-07
    """
    if _callee_name(node.func) != "And" or len(node.args) != 2:
        return False
    first, second = node.args
    if not (isinstance(first, ast.Name) and first.id == "claim"):
        return False
    if not (isinstance(second, ast.Call) and _callee_name(second.func) == "Not" and len(second.args) == 1):
        return False
    return isinstance(second.args[0], ast.Name) and second.args[0].id == "mutant"


def _is_tautological_bindings(bindings: dict[str, ast.expr]) -> bool:
    """Return True when claim duplicates domain or copies direct domain conjuncts.

    @satisfies REQ-VG-005-07
    """
    if "domain" not in bindings or "claim" not in bindings:
        return False
    dom_node, claim_node = bindings["domain"], bindings["claim"]
    dom_dump = ast.dump(dom_node, include_attributes=False)
    claim_dump = ast.dump(claim_node, include_attributes=False)
    dom_conj = _and_conjunct_dumps(dom_node)
    claim_conj = _and_conjunct_dumps(claim_node)
    return dom_dump == claim_dump or claim_dump in dom_conj or set(claim_conj).issubset(set(dom_conj))


def _has_mutant_feasibility_or_relaxed_domain(tree: ast.Module, bindings: dict[str, ast.expr]) -> bool:
    """Return True when a script checks mutant feasibility or solves a relaxed domain.

    @satisfies REQ-VG-005-07
    """
    if "mutant_domain" in bindings:
        return True
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call):
            continue
        if len(call.args) < 2:
            continue
        name = _callee_name(call.func)
        pair = (
            ast.dump(call.args[0], include_attributes=False),
            ast.dump(call.args[1], include_attributes=False),
        )
        if name in {"And", "add"} and pair == ("Name(id='domain')", "Name(id='mutant')"):
            return True
        is_other_add = name == "add" and pair[0] != "Name(id='domain')"
        if is_other_add and any(tok in pair[0] for tok in ("mutant", "relaxed")):
            return True
    return False


def _has_vacuous_mutant_pattern(tree: ast.Module, bindings: dict[str, ast.expr]) -> bool:
    """Return True when a script runs And(claim, Not(mutant)) under unmutated domain.

    @satisfies REQ-VG-005-07
    """
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    has_bad_and = any(_is_claim_not_mutant_and(call) for call in calls)
    adds_domain = any(
        _callee_name(call.func) == "add"
        and call.args
        and isinstance(call.args[0], ast.Name)
        and call.args[0].id == "domain"
        for call in calls
    )
    if not (has_bad_and and adds_domain):
        return False
    return not _has_mutant_feasibility_or_relaxed_domain(tree, bindings)


def _check_single_smt_script(
    script: pathlib.Path,
    source_root: pathlib.Path,
    referenced: set[str],
    policies: dict[str, Any],
) -> list[str]:
    """Run orphan, solver, tautology, and vacuous-mutant checks on one SMT script.

    @satisfies REQ-VG-005-07
    """
    rel = script.relative_to(source_root).as_posix()
    findings: list[str] = [f"Unreferenced SMT proof script: {rel}"] if (policies["orphans"] and rel not in referenced) else []
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"), filename=rel)
    except SyntaxError as exc:
        return [*findings, f"SMT script syntax error in {rel}: {exc.msg}"]
    bindings = _top_level_bindings(tree)
    has_mutant_binding = ("mutant" in bindings) or ("mutant_domain" in bindings)
    missing_obl = sorted({"domain", "claim", "witness"} - set(bindings)) + ([] if has_mutant_binding else ["mutant/mutant_domain"])
    checks = (
        (policies["require_solver"] and policies["per_requirement"] and bool(missing_obl),
         f"SMT obligation script lacks required bindings {missing_obl}: {rel}"),
        (policies["require_solver"] and not policies["per_requirement"] and not _has_solver_and_outcomes(tree),
         f"SMT script lacks Solver check with sat and unsat outcomes: {rel}"),
        (policies["forbid_tautology"] and _is_tautological_bindings(bindings),
         f"Tautological SMT script repeats domain conjuncts in claim: {rel}"),
        (policies["forbid_vacuous_mutant"] and _has_vacuous_mutant_pattern(tree, bindings),
         f"SMT script uses vacuous mutant query And(claim, Not(mutant)) under unmutated domain: {rel}"),
    )
    findings.extend(msg for failed, msg in checks if failed)
    return findings


def audit_smt_hygiene(config: VanguardConfig, trace_rows: list[dict[str, Any]]) -> tuple[int, list[str]]:
    """Audit configured Z3 SMT proof scripts before solver execution.

    @satisfies REQ-VG-005-07
    """
    proofs_cfg = config.proofs
    scripts = _collect_files(
        config.source_root,
        list(proofs_cfg.get("smt_dirs", [])),
        list(proofs_cfg.get("smt_globs", [])),
        ".py",
    )
    referenced = {p for row in trace_rows for p in row.get("proofs", ()) if p.endswith(".py")}
    policies: dict[str, Any] = {
        "orphans": bool(proofs_cfg.get("forbid_orphan_smt", True)) and bool(trace_rows),
        "require_solver": bool(proofs_cfg.get("require_smt_solver_checks", True)),
        "per_requirement": bool(proofs_cfg.get("per_requirement", False)),
        "forbid_tautology": bool(proofs_cfg.get("forbid_smt_tautology", True)),
        "forbid_vacuous_mutant": bool(proofs_cfg.get("forbid_vacuous_smt_mutant", True)),
    }
    findings: list[str] = []
    for script in scripts:
        findings.extend(_check_single_smt_script(script, config.source_root, referenced, policies))
    return len(scripts), findings
