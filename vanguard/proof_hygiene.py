"""Static hygiene and semantic linkage audits for `BMC` harnesses and `TLA+` specifications."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .proofs import _collect_files, _extract_active_formal_text, _parse_bmc_directives
from .smt_hygiene import audit_smt_hygiene

_C_COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_NONDET_CALL_RE = re.compile(r"\b(?:__VERIFIER_|__ESBMC_|__CPROVER_)?nondet_[A-Za-z0-9_]*\s*\(|\b__ESBMC_nondet\b")
_ASSUME_MACRO_RE = re.compile(r"#define\s+[A-Za-z_][A-Za-z0-9_]*ASSUME[A-Za-z0-9_]*\b[^\n]*(?:\\\n[^\n]*)*", re.IGNORECASE)
_INCLUDE_RE = re.compile(r'#include\s+"([^"]+)"')
_HEADER_EXTS = (".hpp", ".h", ".hh", ".hxx")
_IMPL_SOURCE_EXTS = (".cpp", ".cc", ".cxx", ".c")
_LIVENESS_NAME_RE = re.compile(r"(?:liveness|progress|starvation)", re.IGNORECASE)
_TLA_DEF_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*==\s*(.+?)(?=\n[A-Za-z_][A-Za-z0-9_]*\s*==|\n====|\Z)", re.MULTILINE | re.DOTALL)
_TLA_TAUTOLOGY_RE = re.compile(r"^(?:\(\s*)?(?:TRUE|1\s*=\s*1)(?:\s*\))?\.?$", re.DOTALL)
_TLA_LIT_PAT = r'(?:"[^"]*"|-?\d+|TRUE|FALSE)'
_TLA_SET_ATOM_RE = re.compile(rf"^(.+?)\s*(\\in|\\notin)\s*\{{\s*({_TLA_LIT_PAT}(?:\s*,\s*{_TLA_LIT_PAT})*)\s*\}}$")
_TLA_EQ_ATOM_RE = re.compile(rf"^(.+?)\s*(=|#|/=)\s*({_TLA_LIT_PAT})$")
_CPP_SYMBOL_RE = re.compile(r"\b(?:class|struct|enum(?:\s+class)?|using)\s+([A-Za-z_][A-Za-z0-9_]*)|\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_CPP_KEYWORDS = frozenset({
    "if", "for", "while", "switch", "return", "static_assert", "sizeof", "alignof",
    "decltype", "noexcept", "override", "final", "namespace", "operator", "true",
    "false", "nullptr", "explicit", "virtual", "delete", "default", "catch", "throw",
    "const_cast", "static_cast", "reinterpret_cast", "dynamic_cast", "requires",
})


def _strip_c_comments(text: str) -> str:
    """Strip C and C++ line and block comments while keeping line structure.

    @satisfies REQ-VG-005-05
    """
    return _C_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _has_symbolic_bmc_call(text: str) -> bool:
    """Return True when a harness invokes a symbolic generator outside prototypes.

    @satisfies REQ-VG-005-05
    """
    cleaned = _strip_c_comments(text)
    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(("extern ", "#")):
            continue
        if _NONDET_CALL_RE.search(stripped):
            return True
    return False


def _has_silent_assume_return(text: str) -> bool:
    """Return True when an assume macro expansion contains an early return statement.

    @satisfies REQ-VG-005-05
    """
    cleaned = _strip_c_comments(text)
    for match in _ASSUME_MACRO_RE.finditer(cleaned):
        if re.search(r"\breturn\b", match.group(0)):
            return True
    return False


def _has_unwinding_override(harness: pathlib.Path, source_root: pathlib.Path) -> bool:
    """Return True when a harness passes `--no-unwinding-assertions` in its header flags.

    @satisfies REQ-VG-005-05
    """
    _, extra_flags, _ = _parse_bmc_directives(harness, source_root)
    return "--no-unwinding-assertions" in extra_flags


def _has_bmc_overflow_flag(harness: pathlib.Path, source_root: pathlib.Path) -> bool:
    """Return True when a harness sets `--overflow-check` in its header flags.

    @satisfies REQ-VG-005-11
    """
    return "--overflow-check" in _parse_bmc_directives(harness, source_root)[1]


def _collect_transitive_includes(
    source_root: pathlib.Path,
    entry: pathlib.Path,
    include_dirs: list[pathlib.Path],
) -> set[str]:
    """Collect project-relative headers transitively included by a `BMC` harness.

    @satisfies REQ-VG-005-05
    """
    root_resolved = source_root.resolve()
    seen: set[str] = set()
    stack = [entry.resolve()]
    while stack:
        cur = stack.pop()
        if not cur.is_file():
            continue
        content = cur.read_text(encoding="utf-8", errors="ignore")
        for match in _INCLUDE_RE.finditer(content):
            raw_hdr = match.group(1)
            candidates = [(cur.parent / raw_hdr).resolve(), *((d / raw_hdr).resolve() for d in include_dirs)]
            cand = next((c for c in candidates if c.is_file()), None)
            if cand is None:
                continue
            try:
                rel_hdr = cand.relative_to(root_resolved).as_posix()
            except ValueError:
                continue
            if rel_hdr in seen:
                continue
            seen.add(rel_hdr)
            stack.append(cand)
    return seen


def _resolve_linkage_prefixes(source_root: pathlib.Path, proofs_cfg: dict[str, Any], harness: pathlib.Path) -> list[pathlib.Path]:
    """Return include search directories for one harness including component-local roots.

    @satisfies REQ-VG-005-05
    """
    raw_dirs = list(proofs_cfg.get("bmc_include_dirs", ["include"]))
    dirs = [(source_root / inc).resolve() for inc in raw_dirs]
    if len(harness.parts) >= 4 and harness.parent.name == "bmc" and harness.parent.parent.name == "verification":
        comp_root = harness.parent.parent.parent.resolve()
        if comp_root != source_root.resolve():
            comp_inc = comp_root / "include"
            if comp_inc.is_dir():
                dirs.append(comp_inc)
            dirs.append(comp_root)
    return dirs


def _check_single_bmc_harness(
    harness: pathlib.Path,
    source_root: pathlib.Path,
    referenced: set[str],
    policies: dict[str, Any],
) -> list[str]:
    """Run orphan, symbolic, assume-safety, and unwinding checks on one `BMC` harness.

    @satisfies REQ-VG-005-05
    """
    rel = harness.relative_to(source_root).as_posix()
    text = harness.read_text(encoding="utf-8")
    checks = (
        (policies["orphans"] and rel not in referenced, f"Unreferenced BMC harness: {rel}"),
        (policies["sym"] and rel not in policies["static"] and not _has_symbolic_bmc_call(text),
         f"BMC harness lacks symbolic nondet call: {rel}"),
        (policies["assume"] and _has_silent_assume_return(text),
         f"BMC harness defines returning assume macro: {rel}"),
        (policies["unwind"] and rel not in policies["waivers"] and _has_unwinding_override(harness, source_root),
         f"Unwaived --no-unwinding-assertions in BMC harness: {rel}"),
        (policies["overflow"] and rel not in policies["overflow_waivers"] and not _has_bmc_overflow_flag(harness, source_root),
         f"Unwaived missing --overflow-check in BMC harness: {rel}"),
    )
    return [msg for failed, msg in checks if failed]


def _audit_bmc_harnesses(
    config: VanguardConfig,
    harnesses: list[pathlib.Path],
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Check `BMC` harnesses for orphan files, symbolic calls, assume safety, and unwinding waivers.

    @satisfies REQ-VG-005-05
    """
    proofs_cfg = config.proofs
    referenced = {p for row in trace_rows for p in row.get("proofs", ()) if p.endswith(".cpp")}
    policies: dict[str, Any] = {
        "orphans": bool(proofs_cfg.get("forbid_orphan_bmc", True)) and bool(trace_rows),
        "sym": bool(proofs_cfg.get("require_bmc_symbolic_inputs", True)),
        "assume": bool(proofs_cfg.get("forbid_bmc_silent_assume_return", True)),
        "unwind": bool(proofs_cfg.get("forbid_no_unwinding_assertions", False)) or ("unwinding_waivers" in proofs_cfg),
        "overflow": bool(proofs_cfg.get("require_bmc_overflow_checks", False)) and not bool(proofs_cfg.get("bmc_overflow_check", False)),
        "static": set(proofs_cfg.get("bmc_static_harnesses", [])),
        "waivers": set(proofs_cfg.get("unwinding_waivers", [])),
        "overflow_waivers": set(proofs_cfg.get("bmc_overflow_waivers", [])),
    }
    findings: list[str] = []
    for harness in harnesses:
        findings.extend(_check_single_bmc_harness(harness, config.source_root, referenced, policies))
    return findings


def _check_row_bmc_linkage(
    row: dict[str, Any],
    prefixes: tuple[str, ...],
    link_ctx: tuple[pathlib.Path, dict[str, set[str]], dict[str, str]],
    findings: list[str],
) -> None:
    """Verify traced headers are transitively included and referenced by `BMC` harnesses.

    @satisfies REQ-VG-005-05
    """
    bmc_refs = [p for p in row.get("proofs", ()) if p.endswith(".cpp")]
    comps = [
        c.strip()
        for c in row.get("component", "").split(",")
        if c.strip().endswith(_HEADER_EXTS) and c.strip().startswith(prefixes)
    ]
    if not bmc_refs or not comps:
        return
    source_root, inc_cache, harness_texts = link_ctx
    covered = set().union(*(inc_cache.get(ref, set()) for ref in bmc_refs))
    if row.get("is_parent"):
        if not (set(comps) & covered):
            findings.append(f"BMC linkage mismatch: {row['id']}: parent has no header included by {bmc_refs}")
        return
    combined = "\n".join(harness_texts.get(ref, "") for ref in bmc_refs)
    for hdr in comps:
        if hdr not in covered:
            findings.append(f"BMC linkage mismatch: {row['id']}: {hdr} not included by {bmc_refs}")
            continue
        hdr_path = source_root / hdr
        hdr_clean = _strip_c_comments(hdr_path.read_text(encoding="utf-8", errors="ignore")) if hdr_path.is_file() else ""
        declared = {m.group(1) or m.group(2) for m in _CPP_SYMBOL_RE.finditer(hdr_clean)} - _CPP_KEYWORDS
        if declared and not any(re.search(rf"\b{re.escape(sym)}\b", combined) for sym in declared):
            findings.append(f"BMC linkage mismatch: {row['id']}: {hdr} included but no declared symbol referenced by {bmc_refs}")


def _audit_bmc_component_linkage(
    config: VanguardConfig,
    harnesses: list[pathlib.Path],
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Verify every verified trace's `BMC` proof transitively includes its header components.

    @satisfies REQ-VG-005-05
    """
    proofs_cfg = config.proofs
    if not trace_rows or not bool(proofs_cfg.get("require_bmc_component_linkage", True)):
        return []
    source_root = config.source_root
    raw_prefixes = list(proofs_cfg.get("bmc_linkage_prefixes", proofs_cfg.get("bmc_include_dirs", ["include"])))
    prefix_list = [p.rstrip("/") + "/" for p in raw_prefixes if p]
    root_resolved = source_root.resolve()
    inc_cache: dict[str, set[str]] = {}
    harness_texts: dict[str, str] = {}
    for harness in harnesses:
        rel = harness.relative_to(source_root).as_posix()
        inc_dirs = _resolve_linkage_prefixes(source_root, proofs_cfg, harness)
        if len(harness.parts) >= 4 and harness.parent.name == "bmc" and harness.parent.parent.name == "verification":
            comp_root = harness.parent.parent.parent.resolve()
            comp_inc = comp_root / "include"
            if comp_root != root_resolved and comp_inc.is_dir():
                comp_prefix = comp_inc.relative_to(root_resolved).as_posix().rstrip("/") + "/"
                if comp_prefix not in prefix_list:
                    prefix_list.append(comp_prefix)
        inc_cache[rel] = _collect_transitive_includes(source_root, harness, inc_dirs)
        harness_texts[rel] = _strip_c_comments(harness.read_text(encoding="utf-8", errors="ignore"))
    prefixes = tuple(prefix_list)
    link_ctx = (source_root, inc_cache, harness_texts)
    findings: list[str] = []
    for row in trace_rows:
        if row.get("status") == "verified":
            _check_row_bmc_linkage(row, prefixes, link_ctx, findings)
    return findings


def _resolve_bmc_linked_sources(
    source_root: pathlib.Path,
    harness: pathlib.Path,
    inc_dirs: list[pathlib.Path],
) -> tuple[set[str], str | None]:
    """Collect linked implementation sources and component `src/` prefix for one `BMC` harness.

    @satisfies REQ-VG-005-09
    """
    root_resolved = source_root.resolve()
    _, _, extra_sources = _parse_bmc_directives(harness, source_root)
    linked = _collect_transitive_includes(source_root, harness, inc_dirs)
    for src_path in extra_sources:
        resolved = pathlib.Path(src_path).resolve()
        try:
            linked.add(resolved.relative_to(root_resolved).as_posix())
        except ValueError:
            continue
    comp_src_prefix: str | None = None
    if len(harness.parts) >= 4 and harness.parent.name == "bmc" and harness.parent.parent.name == "verification":
        comp_root = harness.parent.parent.parent.resolve()
        if comp_root != root_resolved and (comp_root / "src").is_dir():
            comp_src_prefix = f"{comp_root.relative_to(root_resolved).as_posix()}/src/"
    return linked, comp_src_prefix


def _check_row_bmc_source_linkage(
    row: dict[str, Any],
    waivers: set[str],
    linked_map: dict[str, set[str]],
    prefix_map: dict[str, tuple[str, ...]],
) -> list[str]:
    """Verify traced implementation source files are linked by the row's `BMC` harnesses.

    @satisfies REQ-VG-005-09
    """
    rid = str(row.get("id", ""))
    if row.get("status") != "verified" or row.get("is_parent") or rid in waivers:
        return []
    bmc_refs = [str(p) for p in row.get("proofs", ()) if str(p).endswith(".cpp")]
    if not bmc_refs:
        return []
    active = tuple(sorted({pref for ref in bmc_refs for pref in prefix_map.get(ref, ())}))
    if not active:
        return []
    sources = [
        c.strip()
        for c in row.get("component", "").split(",")
        if c.strip().endswith(_IMPL_SOURCE_EXTS) and c.strip().startswith(active) and c.strip() not in waivers
    ]
    covered = set().union(*(linked_map.get(ref, set()) for ref in bmc_refs))
    return [
        f"BMC source linkage mismatch: {rid}: {src} not linked via @esbmc-sources or #include in {bmc_refs}"
        for src in sources
        if src not in covered
    ]


def _audit_bmc_source_linkage(
    config: VanguardConfig,
    harnesses: list[pathlib.Path],
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Audit verified component traces for linked `BMC` implementation source files.

    @satisfies REQ-VG-005-09
    """
    proofs_cfg = config.proofs
    enabled = bool(trace_rows) and bool(proofs_cfg.get("require_bmc_source_linkage", True))
    if not enabled or not bool(proofs_cfg.get("require_bmc_component_linkage", True)):
        return []
    global_prefixes = [str(p).rstrip("/") + "/" for p in proofs_cfg.get("bmc_source_linkage_prefixes", []) if p]
    waivers = {str(w) for w in proofs_cfg.get("bmc_source_linkage_waivers", [])}
    linked_map: dict[str, set[str]] = {}
    prefix_map: dict[str, tuple[str, ...]] = {}
    for harness in harnesses:
        rel = harness.relative_to(config.source_root).as_posix()
        inc_dirs = _resolve_linkage_prefixes(config.source_root, proofs_cfg, harness)
        linked, comp_prefix = _resolve_bmc_linked_sources(config.source_root, harness, inc_dirs)
        linked_map[rel] = linked
        prefixes = list(global_prefixes)
        if comp_prefix is not None and comp_prefix not in prefixes:
            prefixes.append(comp_prefix)
        prefix_map[rel] = tuple(prefixes)
    findings: list[str] = []
    for row in trace_rows:
        findings.extend(_check_row_bmc_source_linkage(row, waivers, linked_map, prefix_map))
    return findings


_CPP_FUNC_SIG_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)\s*(?:const\b|noexcept\b|override\b|final\b|->\s*[^;{]+|\s)*(?:[;{])")


def _extract_mutating_cpp_functions(hdr_clean: str) -> set[str]:
    """Return `C++` function names that take at least one non-const pointer or reference parameter.

    @satisfies REQ-VG-005-08
    """
    excluded = _CPP_KEYWORDS | {"main", "assert"}
    mutators: set[str] = set()
    for match in _CPP_FUNC_SIG_RE.finditer(hdr_clean):
        name, params = match.group(1), match.group(2).strip()
        if not params or name in excluded:
            continue
        for raw_param in params.split(","):
            param = " ".join(raw_param.split()).strip()
            if ("&" not in param and "*" not in param) or param.startswith("const "):
                continue
            head = re.split(r"[&*]", param, maxsplit=1)[0]
            if not re.search(r"\bconst\b", head):
                mutators.add(name)
                break
    return mutators


def _header_mutator_gap(hdr: str, combined: str, source_root: pathlib.Path, policy: dict[str, Any]) -> str | None:
    """Return a coverage gap message when a header's mutators lack BMC harness calls.

    @satisfies REQ-VG-005-08
    """
    hdr_path = source_root / hdr
    if not hdr_path.is_file():
        return None
    mutators = _extract_mutating_cpp_functions(_strip_c_comments(hdr_path.read_text(encoding="utf-8", errors="ignore")))
    sym_waivers: set[str] = policy["sym_waivers"]
    active = sorted(fn for fn in mutators if fn not in sym_waivers and f"{hdr}:{fn}" not in sym_waivers)
    missing = [fn for fn in active if not re.search(rf"\b{re.escape(fn)}\s*\(", combined)]
    if not active or not missing:
        return None
    if policy["mode"] == "all":
        return f"{hdr} missing calls to {missing}"
    return f"{hdr} mutators not called" if len(missing) == len(active) else None


def _check_row_mutator_coverage(
    row: dict[str, Any],
    source_root: pathlib.Path,
    texts: dict[str, str],
    policy: dict[str, Any],
) -> list[str]:
    """Check one verified trace row for mutating-function calls in its `BMC` harnesses.

    @satisfies REQ-VG-005-08
    """
    bmc_refs = [p for p in row.get("proofs", ()) if p.endswith(".cpp")]
    waivers: set[str] = policy["waivers"]
    if not bmc_refs or str(row.get("id", "")) in waivers:
        return []
    combined = "\n".join(texts.get(ref, "") for ref in bmc_refs)
    prefixes: tuple[str, ...] = policy["prefixes"]
    headers = [c.strip() for c in row.get("component", "").split(",") if c.strip().endswith(_HEADER_EXTS) and c.strip().startswith(prefixes) and c.strip() not in waivers]
    gaps = (_header_mutator_gap(hdr, combined, source_root, policy) for hdr in headers)
    return [f"BMC mutator coverage gap: {row['id']}: {msg} in {bmc_refs}" for msg in gaps if msg is not None]


def _audit_bmc_mutator_coverage(
    config: VanguardConfig,
    harnesses: list[pathlib.Path],
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Verify opted-in `BMC` harnesses invoke mutators from each traced header.

    @satisfies REQ-VG-005-08
    """
    proofs_cfg = config.proofs
    if not trace_rows or not bool(proofs_cfg.get("require_bmc_mutator_coverage", False)):
        return []
    waivers = {str(w) for w in proofs_cfg.get("bmc_mutator_waivers", [])}
    findings: list[str] = []
    if "max_bmc_mutator_waivers" in proofs_cfg and len(waivers) > int(proofs_cfg["max_bmc_mutator_waivers"]):
        limit = int(proofs_cfg["max_bmc_mutator_waivers"])
        findings.append(f"BMC mutator waiver count {len(waivers)} exceeds cap {limit}")
    raw_prefixes = list(proofs_cfg.get("bmc_linkage_prefixes", proofs_cfg.get("bmc_include_dirs", ["include"])))
    policy: dict[str, Any] = {
        "waivers": waivers,
        "sym_waivers": {str(w) for w in proofs_cfg.get("bmc_mutator_symbol_waivers", [])},
        "mode": str(proofs_cfg.get("bmc_mutator_coverage_mode", "any")).strip().lower() or "any",
        "prefixes": tuple(p.rstrip("/") + "/" for p in raw_prefixes if p),
    }
    texts = {
        h.relative_to(config.source_root).as_posix(): _strip_c_comments(h.read_text(encoding="utf-8", errors="ignore"))
        for h in harnesses
    }
    eligible = [r for r in trace_rows if r.get("status") == "verified" and not r.get("is_parent")]
    for row in eligible:
        findings.extend(_check_row_mutator_coverage(row, config.source_root, texts, policy))
    return findings


def _strip_tla_comments(text: str) -> str:
    """Strip `TLA+` line comments and nested block comments.

    @satisfies REQ-VG-005-06
    """
    out: list[str] = []
    idx = 0
    depth = 0
    length = len(text)
    while idx < length:
        if text[idx : idx + 2] == "(*":
            depth += 1
            idx += 2
            continue
        if depth > 0 and text[idx : idx + 2] == "*)":
            depth -= 1
            idx += 2
            continue
        if depth == 0 and text[idx : idx + 2] == "\\*":
            nl = text.find("\n", idx)
            idx = length if nl == -1 else nl
            continue
        if depth == 0:
            out.append(text[idx])
        idx += 1
    return "".join(out)


def _parse_tla_cfg_lists(cfg_text: str) -> tuple[list[str], list[str]]:
    """Extract configured invariant and temporal property names from a `TLC` `.cfg` file.

    @satisfies REQ-VG-005-06
    """
    cleaned = _strip_tla_comments(cfg_text)
    stop_words = {
        "SPECIFICATION", "INIT", "NEXT", "CONSTANTS", "CONSTANT",
        "INVARIANT", "INVARIANTS", "PROPERTY", "PROPERTIES",
        "CONSTRAINT", "CONSTRAINTS", "ACTION_CONSTRAINT", "SYMMETRY",
        "VIEW", "CHECK_DEADLOCK", "ALIAS", "POSTCONDITION",
    }
    invariants: list[str] = []
    properties: list[str] = []
    section = ""
    for line in cleaned.splitlines():
        tokens = line.split()
        if not tokens:
            continue
        head = tokens[0]
        if head in stop_words:
            section = "inv" if head in ("INVARIANT", "INVARIANTS") else "prop" if head in ("PROPERTY", "PROPERTIES") else ""
            tokens = tokens[1:]
        if section == "inv":
            invariants.extend(tokens)
        elif section == "prop":
            properties.extend(tokens)
    return invariants, properties


def _extract_typeok_conjuncts(defs: dict[str, str]) -> set[str]:
    """Return normalised conjunct expressions extracted from a `TLA+` `TypeOK` definition.

    @satisfies REQ-VG-005-06
    """
    body = defs.get("TypeOK", "")
    if not body:
        return set()
    conjuncts: set[str] = set()
    for part in re.split(r"(?m)^\s*/\\\s*", body):
        norm = " ".join(part.split()).strip()
        if not norm:
            continue
        conjuncts.add(norm)
        if norm.startswith("(") and norm.endswith(")"):
            conjuncts.add(norm[1:-1].strip())
    return conjuncts


def _parse_tla_var_domain(expr: str) -> tuple[str, str, frozenset[str]] | None:
    """Parse a `TLA+` variable membership or equality atom into `(var, op, literals)`.

    @satisfies REQ-VG-005-06
    """
    norm = " ".join(expr.split()).strip()
    while norm.startswith("(") and norm.endswith(")"):
        norm = norm[1:-1].strip()
    match = _TLA_SET_ATOM_RE.fullmatch(norm)
    if match:
        var = " ".join(match.group(1).split())
        op = "in" if match.group(2) == "\\in" else "notin"
        items = frozenset(tok.strip() for tok in re.findall(_TLA_LIT_PAT, match.group(3)))
        return var, op, items
    match = _TLA_EQ_ATOM_RE.fullmatch(norm)
    if match:
        var = " ".join(match.group(1).split())
        op = "in" if match.group(2) == "=" else "notin"
        return var, op, frozenset({match.group(3).strip()})
    return None


def _domains_imply(
    left_dom: tuple[str, str, frozenset[str]],
    right_dom: tuple[str, str, frozenset[str]],
) -> bool:
    """Return True when one parsed variable domain constraint implies another.

    @satisfies REQ-VG-005-06
    """
    if left_dom[0] != right_dom[0]:
        return False
    _, l_op, l_set = left_dom
    _, r_op, r_set = right_dom
    if l_op == "in" and r_op == "in":
        return l_set <= r_set
    if l_op == "in" and r_op == "notin":
        return l_set.isdisjoint(r_set)
    return l_op == "notin" and r_op == "notin" and r_set <= l_set


def _is_implication_tautology(body: str) -> bool:
    """Return True when a `TLA+` implication holds unconditionally from syntax alone.

    @satisfies REQ-VG-005-06
    """
    norm = " ".join(body.split()).strip().strip("()") if body.strip().startswith("(") else " ".join(body.split()).strip()
    if "=>" not in norm:
        return False
    lhs, rhs = (part.strip() for part in norm.split("=>", 1))
    if lhs == rhs or _TLA_TAUTOLOGY_RE.fullmatch(rhs) or lhs in ("FALSE", "(FALSE)"):
        return True
    left_dom = _parse_tla_var_domain(lhs)
    right_dom = _parse_tla_var_domain(rhs)
    return left_dom is not None and right_dom is not None and _domains_imply(left_dom, right_dom)


def _find_tautology_invariants(rel: str, spec_text: str, invariants: list[str]) -> list[str]:
    """Reject configured `TLA+` invariants that are trivially true or duplicate `TypeOK`.

    @satisfies REQ-VG-005-06
    """
    cleaned = _strip_tla_comments(spec_text)
    defs = {m.group(1): m.group(2).strip() for m in _TLA_DEF_RE.finditer(cleaned)}
    typeok_conjuncts = _extract_typeok_conjuncts(defs)
    findings: list[str] = []
    for inv in invariants:
        body = defs.get(inv, "")
        if not body:
            continue
        if _TLA_TAUTOLOGY_RE.fullmatch(body) or _is_implication_tautology(body):
            findings.append(f"Tautological TLA+ invariant '{inv}' in {rel}: {body}")
            continue
        if inv == "TypeOK" or not typeok_conjuncts:
            continue
        norm = " ".join(body.split()).strip()
        inner = norm[1:-1].strip() if (norm.startswith("(") and norm.endswith(")")) else norm
        if norm in typeok_conjuncts or inner in typeok_conjuncts:
            findings.append(f"TLA+ invariant '{inv}' duplicates a TypeOK conjunct in {rel}")
    return findings


def _audit_tla_hygiene(config: VanguardConfig, specs: list[pathlib.Path]) -> list[str]:
    """Check `TLA+` specs and sibling `.cfg` files for tautologies and missing liveness properties.

    @satisfies REQ-VG-005-06
    """
    proofs_cfg = config.proofs
    check_taut = bool(proofs_cfg.get("forbid_tla_tautology_invariants", True))
    req_all = bool(proofs_cfg.get("require_all_tla_liveness", False))
    req_named = bool(proofs_cfg.get("require_liveness_for_named_tla", True))
    findings: list[str] = []
    for spec in specs:
        cfg_path = spec.with_suffix(".cfg")
        if not cfg_path.exists():
            continue
        rel = spec.relative_to(config.source_root).as_posix()
        invariants, properties = _parse_tla_cfg_lists(cfg_path.read_text(encoding="utf-8"))
        if check_taut:
            findings.extend(_find_tautology_invariants(rel, spec.read_text(encoding="utf-8"), invariants))
        needs_liveness = req_all or (req_named and bool(_LIVENESS_NAME_RE.search(spec.stem)))
        if needs_liveness and not properties:
            findings.append(f"TLA+ specification lacks configured temporal PROPERTY: {rel}")
    return findings


def _fail_if_findings(findings: list[str]) -> None:
    """Print every hygiene finding to stderr and raise `RuntimeError` when non-empty.

    @satisfies REQ-VG-005-06
    """
    if not findings:
        return
    for item in findings:
        print(f"[FAIL] {item}", file=sys.stderr)
    raise RuntimeError(f"Proof hygiene audit failed ({len(findings)} findings)")


_ENUM_CLASS_RE = re.compile(r"\benum\s+class\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[A-Za-z0-9_:]+\s*\{(.*?)\}\s*;", re.DOTALL)
_ENUMERATOR_VAL_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(0x[0-9A-Fa-f]+|\d+)(?:ULL|UL|LL|U|L)?\s*,?", re.MULTILINE)


def _audit_shared_leaf_smt_proofs(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Reject leaf requirements that share one SMT script without naming every citing leaf.

    @satisfies REQ-VG-005-08
    """
    if not bool(config.proofs.get("forbid_shared_leaf_smt_proof", False)):
        return []
    waivers = {str(w) for w in config.proofs.get("shared_smt_waivers", [])}
    by_smt: dict[str, set[str]] = {}
    for row in trace_rows:
        if row.get("is_parent"):
            continue
        rid = str(row.get("id", "")).strip()
        for ref in row.get("proofs", ()):
            if str(ref).endswith(".py") and str(ref) not in waivers:
                by_smt.setdefault(str(ref), set()).add(rid)
    findings: list[str] = []
    for smt_rel, req_ids in sorted(by_smt.items()):
        if len(req_ids) < 2:
            continue
        smt_path = config.source_root / smt_rel
        text = smt_path.read_text(encoding="utf-8", errors="ignore") if smt_path.is_file() else ""
        missing = sorted(rid for rid in req_ids if rid not in text)
        if missing:
            findings.append(f"Shared leaf SMT proof gap: {smt_rel} is reused by {sorted(req_ids)} without citing {missing}")
    return findings


def _check_header_enum_coverage(
    rid: str,
    hdr_path: pathlib.Path,
    combined: str,
    formal_refs: list[str],
) -> list[str]:
    """Return missing enumerator findings for enums modelled in formal proof text.

    @satisfies REQ-VG-005-08
    """
    if not hdr_path.is_file():
        return []
    hdr_clean = _strip_c_comments(hdr_path.read_text(encoding="utf-8", errors="ignore"))
    findings: list[str] = []
    for enum_match in _ENUM_CLASS_RE.finditer(hdr_clean):
        enum_name = enum_match.group(1)
        items = [(m.group(1), int(m.group(2), 0)) for m in _ENUMERATOR_VAL_RE.finditer(enum_match.group(2)) if int(m.group(2), 0) != 0]
        if len(items) < 2:
            continue
        covered = [
            en
            for en, val in items
            if re.search(rf"\b{re.escape(en)}\b", combined) or re.search(rf"(?:==|(?<![<>!=])=(?!=))\s*{val}\b", combined)
        ]
        modelled = bool(re.search(rf"\b{re.escape(enum_name)}\b", combined)) or len(covered) >= 2
        missing = [en for en, _val in items if en not in covered]
        if modelled and missing:
            findings.append(f"Formal enum coverage gap: {rid}: enum '{enum_name}' missing enumerators {missing} in {formal_refs}")
    return findings


def _audit_formal_enum_coverage(
    config: VanguardConfig,
    trace_rows: list[dict[str, Any]],
) -> list[str]:
    """Verify formal SMT and TLA+ proofs cover every non-zero enumerator of modelled enums.

    @satisfies REQ-VG-005-08
    """
    if not bool(config.proofs.get("require_formal_enum_coverage", False)):
        return []
    waivers = {str(w) for w in config.proofs.get("formal_enum_coverage_waivers", [])}
    findings: list[str] = []
    for row in trace_rows:
        rid = str(row.get("id", "")).strip()
        if row.get("status") != "verified" or row.get("is_parent") or rid in waivers:
            continue
        formal_refs = [str(p) for p in row.get("proofs", ()) if str(p).endswith((".py", ".tla"))]
        headers = [c.strip() for c in row.get("component", "").split(",") if c.strip().endswith((".hpp", ".h"))]
        if not formal_refs or not headers:
            continue
        combined = "\n".join(
            _extract_active_formal_text(config.source_root / ref)
            for ref in formal_refs
            if (config.source_root / ref).is_file()
        )
        for hdr in headers:
            findings.extend(_check_header_enum_coverage(rid, config.source_root / hdr, combined, formal_refs))
    return findings


def audit_proof_hygiene(config: VanguardConfig, trace_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit configured `BMC` harnesses and `TLA+` specifications before solver execution.

    @satisfies REQ-VG-005-06
    """
    proofs_cfg = config.proofs
    harnesses = _collect_files(
        config.source_root,
        list(proofs_cfg.get("bmc_dirs", [])),
        list(proofs_cfg.get("bmc_globs", [])),
        ".cpp",
    )
    specs = _collect_files(
        config.source_root,
        list(proofs_cfg.get("tla_dirs", [])),
        list(proofs_cfg.get("tla_globs", [])),
        ".tla",
    )
    smt_count, smt_findings = audit_smt_hygiene(config, trace_rows)
    findings = [
        *smt_findings,
        *_audit_bmc_harnesses(config, harnesses, trace_rows),
        *_audit_bmc_component_linkage(config, harnesses, trace_rows),
        *_audit_bmc_source_linkage(config, harnesses, trace_rows),
        *_audit_bmc_mutator_coverage(config, harnesses, trace_rows),
        *_audit_shared_leaf_smt_proofs(config, trace_rows),
        *_audit_formal_enum_coverage(config, trace_rows),
        *_audit_tla_hygiene(config, specs),
    ]
    _fail_if_findings(findings)
    print(f"[PASS] Proof hygiene verified ({smt_count} SMT scripts, {len(harnesses)} BMC harnesses, {len(specs)} TLA+ specs)")
    return {"smt_scripts_audited": smt_count, "bmc_harnesses_audited": len(harnesses), "tla_specs_audited": len(specs)}
