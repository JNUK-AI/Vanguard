"""Standard-library Python line, callable, and instruction-level branch coverage collector.

Supported semantics (Python 3.11+):
- Line coverage from compiled ``co_lines()`` tables (excluding ``__annotate__``).
- Function coverage from compiled ``CodeType`` objects matched to AST
  ``FunctionDef`` and ``AsyncFunctionDef`` qualified names, excluding module
  top-level frames, class-definition bodies, lambdas, and comprehensions.
- Branch coverage from bytecode conditional jumps (``POP_JUMP_IF_*``,
  ``POP_JUMP_FORWARD_IF_*``, ``POP_JUMP_BACKWARD_IF_*``,
  ``JUMP_IF_TRUE_OR_POP``, ``JUMP_IF_FALSE_OR_POP``) and ``FOR_ITER`` observed
  via ``sys.monitoring`` on Python 3.12+ (with ``sys.settrace`` fallback on
  Python 3.11).

Unsupported or excluded constructs:
- Anonymous lambdas and comprehension frames are excluded from function counts.
- ``END_ASYNC_FOR`` exception-table handlers are not counted as two-way branches.
- Dynamic code generated via ``eval``/``exec`` or outside ``scope_dirs`` is ignored.
"""

from __future__ import annotations

import ast
import dis
import json
import os
import pathlib
import sys
import types
from typing import Any
import unittest

_COLLECTOR_SENTINEL = "VANGUARD_TEST_COLLECTOR_JSON:"

_BRANCH_OPNAMES: frozenset[str] = frozenset({
    "POP_JUMP_IF_FALSE",
    "POP_JUMP_IF_TRUE",
    "POP_JUMP_IF_NONE",
    "POP_JUMP_IF_NOT_NONE",
    "POP_JUMP_FORWARD_IF_FALSE",
    "POP_JUMP_FORWARD_IF_TRUE",
    "POP_JUMP_FORWARD_IF_NONE",
    "POP_JUMP_FORWARD_IF_NOT_NONE",
    "POP_JUMP_BACKWARD_IF_FALSE",
    "POP_JUMP_BACKWARD_IF_TRUE",
    "POP_JUMP_BACKWARD_IF_NONE",
    "POP_JUMP_BACKWARD_IF_NOT_NONE",
    "JUMP_IF_TRUE_OR_POP",
    "JUMP_IF_FALSE_OR_POP",
    "FOR_ITER",
})

_EXCLUDED_CODE_NAMES: frozenset[str] = frozenset({
    "<module>",
    "__annotate__",
    "<lambda>",
    "<listcomp>",
    "<dictcomp>",
    "<setcomp>",
    "<genexpr>",
})


def _is_branch_instruction(ins: dis.Instruction) -> bool:
    """Return True when a bytecode instruction represents a tracked two-way branch.

    @satisfies REQ-VG-011-12
    """
    return ins.opname in _BRANCH_OPNAMES


def _collect_function_qualnames(tree: ast.AST) -> set[str]:
    """Collect qualified names of all AST FunctionDef and AsyncFunctionDef nodes.

    @satisfies REQ-VG-011-11
    """
    qualnames: set[str] = set()
    stack: list[str] = []

    def _visit(node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualnames.add(".".join([*stack, node.name]))
            stack.extend([node.name, "<locals>"])
            for child in ast.iter_child_nodes(node):
                _visit(child)
            stack.pop()
            stack.pop()
            return
        if isinstance(node, ast.ClassDef):
            stack.append(node.name)
            for child in ast.iter_child_nodes(node):
                _visit(child)
            stack.pop()
            return
        for child in ast.iter_child_nodes(node):
            _visit(child)

    _visit(tree)
    return qualnames


def _collect_code_lines_and_funcs(
    code_obj: types.CodeType,
    func_qualnames: set[str],
    exec_lines: set[int],
    funcs: set[tuple[str, int]],
) -> None:
    """Recursively collect executable line numbers and user-defined callable keys.

    @satisfies REQ-VG-011-11
    """
    if code_obj.co_name == "__annotate__":
        return
    for _, _, lineno in code_obj.co_lines():
        if lineno is not None and lineno > 0:
            exec_lines.add(lineno)
    qualname = str(getattr(code_obj, "co_qualname", code_obj.co_name))
    if code_obj.co_name not in _EXCLUDED_CODE_NAMES and qualname in func_qualnames:
        funcs.add((qualname, code_obj.co_firstlineno))
    for const in code_obj.co_consts:
        if isinstance(const, types.CodeType):
            _collect_code_lines_and_funcs(const, func_qualnames, exec_lines, funcs)


def _extract_code_branches(
    code_obj: types.CodeType,
    branches: list[tuple[tuple[str, int], int, int, int]],
) -> None:
    """Extract conditional bytecode branch tuples recursively from a compiled code object.

    @satisfies REQ-VG-011-12
    """
    if code_obj.co_name == "__annotate__":
        return
    code_key = (str(getattr(code_obj, "co_qualname", code_obj.co_name)), code_obj.co_firstlineno)
    instructions = list(dis.get_instructions(code_obj))
    for idx, ins in enumerate(instructions):
        if not _is_branch_instruction(ins) or idx + 1 >= len(instructions):
            continue
        target = ins.argval
        nxt = idx + 1
        while nxt < len(instructions) and instructions[nxt].opname == "NOT_TAKEN":
            nxt += 1
        if nxt >= len(instructions):
            continue
        fallthrough = instructions[nxt].offset
        if isinstance(target, int) and target != fallthrough:
            branches.append((code_key, ins.offset, fallthrough, target))
    for const in code_obj.co_consts:
        if isinstance(const, types.CodeType):
            _extract_code_branches(const, branches)


def _build_branch_lookup(
    branches: list[tuple[tuple[str, int], int, int, int]],
) -> dict[tuple[tuple[str, int], int], tuple[int, int]]:
    """Build a lookup mapping (code_key, src_offset) to (fallthrough, target) offsets.

    @satisfies REQ-VG-011-12
    """
    return {(code_key, src): (fallthrough, target) for code_key, src, fallthrough, target in branches}


def _index_scoped_files(root: pathlib.Path, scope_dirs: list[str]) -> dict[str, dict[str, Any]]:
    """Discover scoped Python files and collect line, callable, and branch metadata.

    @satisfies REQ-VG-011-11
    """
    scoped: dict[str, dict[str, Any]] = {}
    for rel_dir in scope_dirs:
        base = (root / rel_dir).resolve()
        candidates = [base] if base.is_file() else sorted(base.rglob("*.py"))
        for path in candidates:
            if path.suffix != ".py" or "__pycache__" in path.parts:
                continue
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))
            code_obj = compile(source, str(path), "exec")
            exec_lines: set[int] = set()
            funcs: set[tuple[str, int]] = set()
            branches: list[tuple[tuple[str, int], int, int, int]] = []
            _collect_code_lines_and_funcs(code_obj, _collect_function_qualnames(tree), exec_lines, funcs)
            _extract_code_branches(code_obj, branches)
            scoped[str(path.resolve())] = {
                "rel": path.relative_to(root).as_posix(),
                "exec_lines": exec_lines,
                "funcs": funcs,
                "branches": branches,
                "branch_lookup": _build_branch_lookup(branches),
            }
    return scoped


def _make_path_resolver(scoped_files: dict[str, dict[str, Any]]) -> Any:
    """Return a cached resolver mapping code filenames to scoped absolute paths.

    @satisfies REQ-VG-011-12
    """
    path_cache: dict[str, str] = {}
    realpath = os.path.realpath

    def _resolve(raw_name: str) -> str:
        cached = path_cache.get(raw_name)
        if cached is not None:
            return cached
        resolved = realpath(raw_name)
        fname = resolved if resolved in scoped_files else ""
        path_cache[raw_name] = fname
        return fname

    return _resolve


def _make_tracer(scoped_files: dict[str, dict[str, Any]], state: dict[str, Any]) -> Any:
    """Create a sys.settrace callback tracking lines, user callables, and opcode edges.

    @satisfies REQ-VG-011-12
    """
    hit_lines, hit_funcs = state["hit_lines"], state["hit_funcs"]
    branch_edges, last_op = state["branch_edges"], state["last_op"]
    resolve = _make_path_resolver(scoped_files)

    def _tracer(frame: types.FrameType, event: str, _arg: Any) -> Any:
        code = frame.f_code
        fname = resolve(code.co_filename)
        if not fname:
            return None
        info, fid = scoped_files[fname], id(frame)
        key = (str(getattr(code, "co_qualname", code.co_name)), code.co_firstlineno)
        if event == "call":
            frame.f_trace_opcodes = True
            if key in info["funcs"]:
                hit_funcs[fname].add(key)
            last_op[fid] = None
            return _tracer
        if event == "line":
            hit_lines[fname].add(frame.f_lineno)
            return _tracer
        if event == "opcode":
            cur, prev = frame.f_lasti, last_op.get(fid)
            pair = info["branch_lookup"].get((key, prev))
            if pair is not None and cur in pair:
                branch_edges[fname].add((key, prev, 0 if cur == pair[0] else 1))
            last_op[fid] = cur
            return _tracer
        if event == "return":
            last_op.pop(fid, None)
            return None
        if event == "exception":
            last_op[fid] = None
        return _tracer

    return _tracer


def _build_monitoring_callbacks(
    scoped_files: dict[str, dict[str, Any]],
    state: dict[str, Any],
) -> dict[str, Any]:
    """Build sys.monitoring callbacks scoped to measured repository files.

    @satisfies REQ-VG-011-12
    """
    mon = sys.monitoring
    resolve = _make_path_resolver(scoped_files)
    hit_lines, hit_funcs, branch_edges = state["hit_lines"], state["hit_funcs"], state["branch_edges"]

    def _key(code: types.CodeType) -> tuple[str, int]:
        return (str(getattr(code, "co_qualname", code.co_name)), code.co_firstlineno)

    def _on_start(code: types.CodeType, _offset: int) -> Any:
        fname = resolve(code.co_filename)
        if not fname:
            return mon.DISABLE
        key = _key(code)
        if key in scoped_files[fname]["funcs"]:
            hit_funcs[fname].add(key)
        return mon.DISABLE

    def _on_line(code: types.CodeType, lineno: int) -> Any:
        fname = resolve(code.co_filename)
        if not fname:
            return mon.DISABLE
        hit_lines[fname].add(lineno)
        return mon.DISABLE

    def _record_branch(code: types.CodeType, offset: int, side: int) -> Any:
        fname = resolve(code.co_filename)
        if not fname:
            return mon.DISABLE
        key = _key(code)
        if (key, offset) in scoped_files[fname]["branch_lookup"]:
            branch_edges[fname].add((key, offset, side))
        return mon.DISABLE

    def _on_branch(code: types.CodeType, offset: int, dest: int) -> Any:
        fname = resolve(code.co_filename)
        if not fname:
            return mon.DISABLE
        key = _key(code)
        pair = scoped_files[fname]["branch_lookup"].get((key, offset))
        if pair is None:
            return mon.DISABLE
        edges = branch_edges[fname]
        edges.add((key, offset, 0 if dest == pair[0] else 1))
        if (key, offset, 0) in edges and (key, offset, 1) in edges:
            return mon.DISABLE
        return None

    return {"start": _on_start, "line": _on_line, "lr": _record_branch, "branch": _on_branch}


def _run_with_monitoring(
    scoped_files: dict[str, dict[str, Any]],
    state: dict[str, Any],
    run_suite: Any,
) -> Any:
    """Execute unittest suite under sys.monitoring for accurate Python 3.12+ coverage.

    @satisfies REQ-VG-011-12
    """
    mon = sys.monitoring
    tool_id = mon.COVERAGE_ID
    events = mon.events
    cbs = _build_monitoring_callbacks(scoped_files, state)
    mon.use_tool_id(tool_id, "vanguard_coverage")
    mask = events.PY_START | events.LINE
    mon.register_callback(tool_id, events.PY_START, cbs["start"])
    mon.register_callback(tool_id, events.LINE, cbs["line"])
    has_lr = hasattr(events, "BRANCH_LEFT")
    if has_lr:
        mon.register_callback(tool_id, events.BRANCH_LEFT, lambda c, o, _d: cbs["lr"](c, o, 0))
        mon.register_callback(tool_id, events.BRANCH_RIGHT, lambda c, o, _d: cbs["lr"](c, o, 1))
        mask |= events.BRANCH_LEFT | events.BRANCH_RIGHT
    else:
        mon.register_callback(tool_id, events.BRANCH, cbs["branch"])
        mask |= events.BRANCH
    mon.set_events(tool_id, mask)
    try:
        return run_suite()
    finally:
        mon.set_events(tool_id, 0)
        branch_evs = (events.BRANCH_LEFT, events.BRANCH_RIGHT) if has_lr else (events.BRANCH,)
        for ev in (events.PY_START, events.LINE, *branch_evs):
            mon.register_callback(tool_id, ev, None)
        mon.free_tool_id(tool_id)


def _count_file_branches(
    branches: list[tuple[tuple[str, int], int, int, int]],
    edges: set[tuple[tuple[str, int], int, int]],
) -> tuple[int, int]:
    """Return (covered, total) branch outcomes observed across a file's branch table.

    @satisfies REQ-VG-011-12
    """
    covered = 0
    for code_key, src, _fallthrough, _target in branches:
        if (code_key, src, 0) in edges:
            covered += 1
        if (code_key, src, 1) in edges:
            covered += 1
    return covered, len(branches) * 2


class _CollectorResult(unittest.TestResult):
    """Unittest result tracking strictly passing test invocations.

    @satisfies REQ-VG-011-11
    """

    def __init__(self) -> None:
        """Initialise the passing test counter.

        @satisfies REQ-VG-011-11
        """
        super().__init__()
        self.passed = 0

    def addSuccess(self, test: unittest.TestCase) -> None:
        """Record one passing test case.

        @satisfies REQ-VG-011-11
        """
        super().addSuccess(test)
        self.passed += 1


def _build_summary(
    scoped_files: dict[str, dict[str, Any]],
    state: dict[str, Any],
    result: _CollectorResult,
) -> dict[str, Any]:
    """Aggregate raw line, callable, and branch coverage counts into a JSON summary.

    @satisfies REQ-VG-011-11
    """
    lines_hit = lines_total = funcs_hit = funcs_total = branches_hit = branches_total = 0
    per_file: dict[str, dict[str, Any]] = {}
    for fname, info in sorted(scoped_files.items(), key=lambda kv: kv[1]["rel"]):
        fl_hit, fl_total = len(info["exec_lines"] & state["hit_lines"][fname]), len(info["exec_lines"])
        ff_hit, ff_total = len(info["funcs"] & state["hit_funcs"][fname]), len(info["funcs"])
        fb_hit, fb_total = _count_file_branches(info["branches"], state["branch_edges"][fname])
        lines_hit, lines_total = lines_hit + fl_hit, lines_total + fl_total
        funcs_hit, funcs_total = funcs_hit + ff_hit, funcs_total + ff_total
        branches_hit, branches_total = branches_hit + fb_hit, branches_total + fb_total
        per_file[info["rel"]] = {
            "lines_covered": fl_hit,
            "lines_total": fl_total,
            "line_pct": None if fl_total == 0 else round(fl_hit * 100.0 / fl_total, 1),
            "functions_covered": ff_hit,
            "functions_total": ff_total,
            "function_pct": None if ff_total == 0 else round(ff_hit * 100.0 / ff_total, 1),
            "branches_covered": fb_hit,
            "branches_total": fb_total,
            "branch_pct": None if fb_total == 0 else round(fb_hit * 100.0 / fb_total, 1),
        }
    return {
        "ok": True,
        "passed": result.passed,
        "skipped": len(result.skipped),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "expected_failures": len(result.expectedFailures),
        "unexpected_successes": len(result.unexpectedSuccesses),
        "total_run": result.testsRun,
        "tests_run": result.passed,
        "lines_covered": lines_hit,
        "lines_total": lines_total,
        "line_pct": None if lines_total == 0 else round(lines_hit * 100.0 / lines_total, 1),
        "functions_covered": funcs_hit,
        "functions_total": funcs_total,
        "function_pct": None if funcs_total == 0 else round(funcs_hit * 100.0 / funcs_total, 1),
        "branches_covered": branches_hit,
        "branches_total": branches_total,
        "branch_pct": None if branches_total == 0 else round(branches_hit * 100.0 / branches_total, 1),
        "per_file": per_file,
    }


def collect_python_coverage(
    root: pathlib.Path,
    scope_dirs: list[str],
    targets: list[str],
) -> tuple[int, dict[str, Any]]:
    """Run unittest targets under line, callable, and opcode-branch tracing.

    @satisfies REQ-VG-011-11
    """
    resolved_root = root.resolve()
    if str(resolved_root) not in sys.path:
        sys.path.insert(0, str(resolved_root))
    scoped_files = _index_scoped_files(resolved_root, scope_dirs)
    state: dict[str, Any] = {
        "hit_lines": {k: set() for k in scoped_files},
        "hit_funcs": {k: set() for k in scoped_files},
        "branch_edges": {k: set() for k in scoped_files},
        "last_op": {},
    }
    def _run_suite() -> _CollectorResult:
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        for target in targets:
            suite.addTests(loader.loadTestsFromName(target))
        res = _CollectorResult()
        suite.run(res)
        return res

    if hasattr(sys, "monitoring"):
        result = _run_with_monitoring(scoped_files, state, _run_suite)
    else:
        sys.settrace(_make_tracer(scoped_files, state))
        try:
            result = _run_suite()
        finally:
            sys.settrace(None)
    for label, entries in (("ERROR", result.errors), ("FAIL", result.failures)):
        for case, tb in entries:
            sys.stderr.write(f"{label}: {case}\n{tb}\n")
    if not result.wasSuccessful():
        return 1, {
            "ok": False,
            "passed": result.passed,
            "skipped": len(result.skipped),
            "failures": len(result.failures),
            "errors": len(result.errors),
            "expected_failures": len(result.expectedFailures),
            "unexpected_successes": len(result.unexpectedSuccesses),
            "total_run": result.testsRun,
            "tests_run": result.passed,
        }
    return 0, _build_summary(scoped_files, state, result)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint running coverage collection and emitting JSON after sentinel.

    @satisfies REQ-VG-011-11
    """
    args = sys.argv[1:] if argv is None else argv
    root = pathlib.Path(args[0]).resolve()
    scope_dirs = [str(s) for s in json.loads(args[1])]
    targets = [str(t) for t in json.loads(args[2])]
    rc, payload = collect_python_coverage(root, scope_dirs, targets)
    print(_COLLECTOR_SENTINEL + json.dumps(payload))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
