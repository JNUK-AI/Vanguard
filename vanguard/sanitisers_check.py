"""ASan/UBSan host test and bounded libFuzzer runner."""

from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
from typing import Any

from .config import VanguardConfig

_FUZZ_ASSERT_RE = re.compile(r"\b(?:assert\s*\(|__builtin_trap\s*\(|abort\s*\(|throw\b)")
_FUZZ_DONE_RE = re.compile(r"Done\s+(\d+)\s+runs")
_FUZZ_COV_RE = re.compile(r"\bcov:\s*(\d+)")
_FUZZ_LOOP_RE = re.compile(r"\b(?:for|while)\s*\(")
_FUZZ_DISPATCH_RE = re.compile(r"\b(?:switch|if)\s*\(")
_FUZZ_RUNS_ARG_RE = re.compile(r"^-runs=(\d+)$")
_FUZZ_EQ_ASSERT_RE = re.compile(r"\bassert\s*\([^;\n]*==[^;\n]*\)")
_FUZZ_READBACK_CALL_RE = re.compile(r"\b(?:pread\w*|read\w*|verifyReadback)\s*\(")
_FUZZ_BUF_EQ_RE = re.compile(r"\bassert\s*\([^;\n]*\[[^;\n]*\]\s*==[^;\n]*\)")
_FUZZ_STATUS_NE_OK_RE = re.compile(r"\bif\s*\([^;\n]*\.status\s*!=\s*[A-Za-z0-9_:]*Ok\b")
_FUZZ_ORACLE_PRED_RE = re.compile(
    r"\bassert\s*\([^;\n]*(?:!\s*expects\w*|overLimit|expected|predict\w*|canSucceed|invalid|reject\w*)",
    re.IGNORECASE,
)
_NDEBUG_FLAG_RE = re.compile(r"^-DNDEBUG(?:=.*)?$")


def _check_stateful_observer_and_errors(
    name: str, text: str, ft: dict[str, Any], san_cfg: dict[str, Any]
) -> bool:
    """Enforce readback observation and oracle-backed error handling in stateful fuzz targets.

    @satisfies REQ-VG-009-06
    """
    if bool(san_cfg.get("require_stateful_observer_readback", False)):
        observers = [str(s).strip() for s in ft.get("observer_symbols", ()) if str(s).strip()]
        has_obs = any(re.search(rf"\b{re.escape(sym)}\s*\(", text) for sym in observers) if observers else bool(_FUZZ_READBACK_CALL_RE.search(text))
        if not has_obs or not _FUZZ_BUF_EQ_RE.search(text):
            print(f"[FAIL] Stateful fuzz target {name} lacks observer readback call or buffer equality assertion", file=sys.stderr)
            return False
    if bool(san_cfg.get("forbid_unconditional_fuzz_error_accept", False)):
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if _FUZZ_STATUS_NE_OK_RE.search(line) is None:
                continue
            block = "\n".join(lines[idx : min(len(lines), idx + 12)])
            if "return" in block and _FUZZ_ORACLE_PRED_RE.search(block) is None:
                print(f"[FAIL] Stateful fuzz target {name} accepts error status without oracle precondition assertion (line {idx + 1})", file=sys.stderr)
                return False
    return True


def _write_unsigned_ignorelist(build_dir: pathlib.Path, san_cfg: dict[str, Any]) -> str | None:
    """Materialise a Clang UBSan unsigned-integer-overflow ignorelist file when configured.

    @satisfies REQ-VG-009-06
    """
    entries = [str(item).strip() for item in san_cfg.get("unsigned_overflow_ignorelist", ()) if str(item).strip()]
    if not bool(san_cfg.get("require_unsigned_overflow_sanitiser", False)) or not entries:
        return None
    build_dir.mkdir(parents=True, exist_ok=True)
    out = build_dir / "vanguard_ubsan_unsigned_ignorelist.txt"
    body = ["[unsigned-integer-overflow]", *(f"src:{pat}" for pat in entries), ""]
    out.write_text("\n".join(body), encoding="utf-8")
    return f"-fsanitize-ignorelist={out}"


def _prepare_corpus_arg(config: VanguardConfig, build_dir: pathlib.Path, ft: dict[str, Any]) -> list[str]:
    """Ensure a configured fuzz corpus directory exists and return it for libFuzzer.

    @satisfies REQ-VG-009-06
    """
    raw = str(ft.get("corpus_dir", "")).strip()
    if not raw:
        return []
    path = pathlib.Path(raw)
    corpus = path if path.is_absolute() else (build_dir / raw if raw.startswith("build/") else config.source_root / raw)
    corpus.mkdir(parents=True, exist_ok=True)
    return [str(corpus)]


def _check_no_ndebug_flags(
    san_cfg: dict[str, Any],
    fuzz_targets: list[dict[str, Any]],
    test_suites: list[dict[str, Any]],
) -> bool:
    """Reject `-DNDEBUG` compiler flags across fuzz targets and sanitiser suites when opted in.

    @satisfies REQ-VG-009-04
    """
    if not bool(san_cfg.get("forbid_ndebug_in_sanitisers", False)):
        return True
    for entry in [*fuzz_targets, *test_suites]:
        name = str(entry.get("name", "target"))
        for flag in entry.get("flags", []):
            if _NDEBUG_FLAG_RE.match(str(flag).strip()):
                print(f"[FAIL] Target {name} disables assertions with {flag}", file=sys.stderr)
                return False
    return True


def _check_unsigned_overflow_sanitiser(
    san_cfg: dict[str, Any],
    fuzz_targets: list[dict[str, Any]],
    test_suites: list[dict[str, Any]],
) -> bool:
    """Require `-fsanitize=...unsigned-integer-overflow` on all sanitiser and fuzz targets when opted in.

    @satisfies REQ-VG-009-04
    """
    if not bool(san_cfg.get("require_unsigned_overflow_sanitiser", False)):
        return True
    for entry in [*fuzz_targets, *test_suites]:
        name = str(entry.get("name", "target"))
        flags = [str(f).strip() for f in entry.get("flags", [])]
        if not any(f.startswith("-fsanitize=") and "unsigned-integer-overflow" in f for f in flags):
            print(f"[FAIL] Target {name} lacks unsigned-integer-overflow sanitiser flag", file=sys.stderr)
            return False
    return True


def _parse_fuzz_runs(run_args: list[str]) -> int:
    """Extract the configured `-runs=N` count from libFuzzer run arguments.

    @satisfies REQ-VG-009-04
    """
    for arg in run_args:
        match = _FUZZ_RUNS_ARG_RE.match(str(arg).strip())
        if match is not None:
            return int(match.group(1))
    return 0


_FUZZ_INCLUDE_RE = re.compile(r'^\s*#\s*include\s*"([^"]+)"', re.MULTILINE)
_FUZZ_C_COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_HDR_SYM_RE = re.compile(
    r"\b(?:struct|class|enum(?:\s+class)?|constexpr\s+[A-Za-z0-9_:<>]+\s+)\s*([A-Za-z_][A-Za-z0-9_]*)"
    r"|\b([A-Za-z_][A-Za-z0-9_]*)\s*\("
)
_CPP_SKIP_WORDS = frozenset({
    "if", "for", "while", "switch", "return", "static_assert", "sizeof", "alignof",
    "decltype", "noexcept", "override", "final", "namespace", "operator", "true",
    "false", "nullptr", "explicit", "virtual", "delete", "default", "catch", "throw",
    "const_cast", "static_cast", "reinterpret_cast", "dynamic_cast", "requires", "constexpr",
})


def _strip_fuzz_comments(text: str) -> str:
    """Strip C and C++ line and block comments from fuzz or header source text.

    @satisfies REQ-VG-009-06
    """
    return _FUZZ_C_COMMENT_RE.sub("", text)


def _extract_header_symbols(hdr_path: pathlib.Path) -> tuple[set[str], set[str]]:
    """Extract declared function names and type/constant identifiers from a header file.

    @satisfies REQ-VG-009-06
    """
    clean = _strip_fuzz_comments(hdr_path.read_text(encoding="utf-8", errors="ignore"))
    funcs: set[str] = set()
    all_syms: set[str] = set()
    for match in _HDR_SYM_RE.finditer(clean):
        type_or_const, fn_name = match.group(1), match.group(2)
        if fn_name and fn_name not in _CPP_SKIP_WORDS and len(fn_name) >= 3:
            funcs.add(fn_name)
            all_syms.add(fn_name)
        if type_or_const and type_or_const not in _CPP_SKIP_WORDS and len(type_or_const) >= 3:
            all_syms.add(type_or_const)
    return funcs, all_syms


def _resolve_include_file(root: pathlib.Path, san_cfg: dict[str, Any], inc: str) -> pathlib.Path | None:
    """Resolve a quoted include path against configured include_dirs when present on disk.

    @satisfies REQ-VG-009-06
    """
    for inc_dir in san_cfg.get("include_dirs", ["include"]):
        cand = root / str(inc_dir) / inc
        if cand.is_file():
            return cand
    direct = root / inc
    return direct if direct.is_file() else None


def _check_target_module_calls(
    root: pathlib.Path, san_cfg: dict[str, Any], target_src: pathlib.Path
) -> tuple[set[str], list[str]]:
    """Return active modules invoked by a fuzz target and flag unused project includes.

    @satisfies REQ-VG-009-06
    """
    raw = target_src.read_text(encoding="utf-8", errors="ignore")
    clean = _strip_fuzz_comments(raw)
    body = _FUZZ_INCLUDE_RE.sub("", clean)
    active_mods: set[str] = set()
    unused: list[str] = []
    for inc in _FUZZ_INCLUDE_RE.findall(raw):
        mod_match = re.search(r"(?:^|/)([a-z0-9_]+)/[^/]+$", inc)
        mod = mod_match.group(1) if mod_match else ""
        hdr = _resolve_include_file(root, san_cfg, inc)
        if hdr is None:
            if mod:
                active_mods.add(mod)
            continue
        funcs, all_syms = _extract_header_symbols(hdr)
        if funcs and any(re.search(rf"\b{re.escape(fn)}\s*\(", body) for fn in funcs):
            if mod:
                active_mods.add(mod)
        elif not any(re.search(rf"\b{re.escape(sym)}\b", body) for sym in all_syms):
            unused.append(f"{target_src.name}: unused project include '{inc}'")
    return active_mods, unused


def _check_required_stateful_modules(
    root: pathlib.Path,
    san_cfg: dict[str, Any],
    stateful: list[dict[str, Any]],
) -> bool:
    """Verify every required stateful module has a stateful differential target invoking its API.

    @satisfies REQ-VG-009-06
    """
    required = [str(m).strip() for m in san_cfg.get("required_stateful_fuzz_modules", ()) if str(m).strip()]
    ok = True
    for ft in stateful:
        src = root / str(ft.get("source", ""))
        text = src.read_text(encoding="utf-8", errors="ignore") if src.is_file() else ""
        if not _check_required_fuzz_symbols(str(ft.get("name", "fuzz_target")), text, ft):
            ok = False
    if not required:
        return ok
    active_mods: set[str] = set()
    unused_incs: list[str] = []
    for ft in stateful:
        src = root / str(ft.get("source", ""))
        if src.is_file():
            mods, unused = _check_target_module_calls(root, san_cfg, src)
            active_mods.update(mods)
            unused_incs.extend(unused)
    for msg in unused_incs:
        print(f"[FAIL] STATEFUL_MUTATOR_DIFF_COVERAGE: {msg}", file=sys.stderr)
        ok = False
    for mod in required:
        if mod not in active_mods:
            print(
                f"[FAIL] STATEFUL_MUTATOR_DIFF_COVERAGE: module '{mod}' lacks a kind='stateful_differential' fuzz target invoking its API",
                file=sys.stderr,
            )
            ok = False
    return ok


def _check_required_fuzz_symbols(name: str, text: str, ft: dict[str, Any]) -> bool:
    """Verify a stateful fuzz target references every configured required symbol in code.

    @satisfies REQ-VG-009-06
    """
    symbols = [str(s).strip() for s in ft.get("required_symbols", ()) if str(s).strip()]
    if not symbols:
        return True
    cleaned = re.sub(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"', " ", text)
    ok = True
    for sym in symbols:
        if not re.search(rf"\b{re.escape(sym)}\b", cleaned):
            print(f"[FAIL] STATEFUL_FUZZ_SYMBOL_COVERAGE: target '{name}' lacks reference to required symbol '{sym}'", file=sys.stderr)
            ok = False
    return ok


def _check_stateful_differential_policy(
    root: pathlib.Path, san_cfg: dict[str, Any], fuzz_targets: list[dict[str, Any]]
) -> bool:
    """Enforce stateful differential fuzz target structure and run-count floors when opted in.

    @satisfies REQ-VG-009-04
    """
    if not bool(san_cfg.get("require_stateful_differential_fuzz", False)):
        return True
    min_runs = int(san_cfg.get("min_stateful_fuzz_runs", 5000))
    stateful = [ft for ft in fuzz_targets if str(ft.get("kind", "")).strip() == "stateful_differential"]
    if not stateful:
        print("[FAIL] Stateful differential fuzzing required but no target sets kind = 'stateful_differential'", file=sys.stderr)
        return False
    for ft in stateful:
        name = str(ft.get("name", "fuzz_target"))
        src = root / str(ft.get("source", ""))
        text = src.read_text(encoding="utf-8", errors="ignore") if src.is_file() else ""
        if not (_FUZZ_LOOP_RE.search(text) and _FUZZ_DISPATCH_RE.search(text)):
            print(f"[FAIL] Stateful fuzz target {name} lacks operation loop or branch dispatch", file=sys.stderr)
            return False
        if not _FUZZ_ASSERT_RE.search(text) or not _FUZZ_EQ_ASSERT_RE.search(text):
            print(f"[FAIL] Stateful fuzz target {name} lacks exact equality invariant assertion", file=sys.stderr)
            return False
        runs = _parse_fuzz_runs(list(ft.get("run_args", [])))
        if runs < min_runs:
            print(f"[FAIL] Stateful fuzz target {name} configures -runs={runs} below required {min_runs}", file=sys.stderr)
            return False
        if not _check_stateful_observer_and_errors(name, text, ft, san_cfg):
            return False
    if not _check_required_stateful_modules(root, san_cfg, stateful):
        return False
    print(f"[PASS] Stateful differential fuzz policy verified ({len(stateful)} target(s), min_runs={min_runs})")
    return True


def _check_fuzz_target_hygiene(src: pathlib.Path, require_assertions: bool) -> bool:
    """Reject fuzz target source files that lack assertion checks when required.

    @satisfies REQ-VG-009-04
    """
    if not require_assertions:
        return True
    text = src.read_text(encoding="utf-8", errors="ignore")
    if _FUZZ_ASSERT_RE.search(text):
        return True
    print(f"[FAIL] Fuzz target lacks assertion or trap check: {src.name}", file=sys.stderr)
    return False


def _run_step(
    label: str,
    cmd: list[str],
    timeout_s: float,
    opts: dict[str, Any] | None = None,
) -> bool:
    """Execute one sanitiser or fuzzing command with a mandatory timeout.

    @satisfies REQ-VG-009-04
    """
    cfg = opts or {}
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, env=cfg.get("env"), cwd=cfg.get("cwd"), timeout=timeout_s
        )
    except subprocess.TimeoutExpired:
        print(f"[FAIL] {label}: timed out after {timeout_s} s", file=sys.stderr)
        return False
    if proc.returncode != 0:
        print(f"[FAIL] {label}", file=sys.stderr)
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        return False
    combined = proc.stdout + "\n" + proc.stderr
    done_match = _FUZZ_DONE_RE.search(combined)
    if done_match is not None and int(done_match.group(1)) < 1:
        print(f"[FAIL] {label}: libFuzzer executed zero runs", file=sys.stderr)
        return False
    cov_values = [int(v) for v in _FUZZ_COV_RE.findall(combined)]
    min_cov_edges = int(cfg.get("min_cov_edges", 0))
    if cov_values and max(cov_values) <= 0:
        print(f"[FAIL] {label}: libFuzzer reported zero edge coverage", file=sys.stderr)
        return False
    if cov_values and min_cov_edges > 0 and max(cov_values) < min_cov_edges:
        print(f"[FAIL] {label}: libFuzzer edge coverage {max(cov_values)} below required {min_cov_edges}", file=sys.stderr)
        return False
    print(f"[PASS] {label}")
    return True


def _check_suite_completeness(
    root: pathlib.Path,
    raw_globs: Any,
    entries: list[dict[str, Any]],
    source_key: str = "sources",
    label: str = "Sanitiser test suites",
) -> bool:
    """Verify configured sanitiser or fuzz entries cover all files matched by globs.

    @satisfies REQ-VG-009-04
    """
    globs = [raw_globs] if isinstance(raw_globs, str) else [str(g) for g in raw_globs]
    matched = sorted(
        {
            p.relative_to(root).as_posix()
            for g in globs
            for p in root.glob(g)
            if p.is_file()
        }
    )
    configured: set[str] = set()
    for entry in entries:
        raw_val = entry.get(source_key, [])
        items = [raw_val] if isinstance(raw_val, str) else list(raw_val)
        configured.update(pathlib.PurePosixPath(str(s)).as_posix() for s in items)
    missing = [rel for rel in matched if rel not in configured]
    if missing:
        print(
            f"[FAIL] {label} omit {len(missing)} file(s) matched by completeness glob:",
            file=sys.stderr,
        )
        for rel in missing:
            print(f"  - {rel}", file=sys.stderr)
        return False
    print(f"[PASS] {label} completeness verified ({len(matched)}/{len(matched)} files)")
    return True


def _run_fuzz_targets(
    config: VanguardConfig, build_dir: pathlib.Path, default_incs: list[str], timeout_s: float
) -> bool:
    """Build and execute all configured libFuzzer targets under ASan and UBSan.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    san_cfg = config.sanitisers
    compiler = str(san_cfg.get("compiler", "/usr/bin/clang++"))
    require_assertions = bool(san_cfg.get("require_fuzz_assertions", False))
    min_cov = int(san_cfg.get("min_fuzz_cov_edges", 0))
    ignore_flag = _write_unsigned_ignorelist(build_dir, san_cfg)
    extra_flags = [ignore_flag] if ignore_flag is not None else []
    for ft in san_cfg.get("fuzz_targets", []):
        name = str(ft.get("name", "fuzz_target"))
        out_bin = build_dir / name
        flags = [*list(ft.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=fuzzer,address,undefined"])), *extra_flags]
        src = root / ft["source"]
        if not _check_fuzz_target_hygiene(src, require_assertions):
            return False
        if not _run_step(
            f"build {name} (libFuzzer+ASan+UBSan)",
            [compiler, *flags, *default_incs, str(src), "-o", str(out_bin)],
            timeout_s,
        ):
            return False
        run_args = [*_prepare_corpus_arg(config, build_dir, ft), *list(ft.get("run_args", ["-runs=5000", "-max_len=512", "-close_fd_mask=3"]))]
        if not _run_step(
            f"run {name} ({' '.join(run_args)})",
            [str(out_bin), *run_args],
            timeout_s,
            {"cwd": build_dir, "min_cov_edges": min_cov},
        ):
            return False
    return True


def _run_test_suites(
    config: VanguardConfig, build_dir: pathlib.Path, default_incs: list[str], timeout_s: float
) -> bool:
    """Build and execute all configured ASan/UBSan host test suites.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    san_cfg = config.sanitisers
    compiler = str(san_cfg.get("compiler", "/usr/bin/clang++"))
    ignore_flag = _write_unsigned_ignorelist(build_dir, san_cfg)
    extra_flags = [ignore_flag] if ignore_flag is not None else []
    for suite in san_cfg.get("test_suites", []):
        name = str(suite.get("name", "sanitiser_host_tests"))
        out_bin = build_dir / name
        flags = [*list(suite.get("flags", ["-std=c++23", "-O1", "-g", "-fsanitize=address,undefined"])), *extra_flags]
        sources = [str(root / s) for s in suite.get("sources", [])]
        libs = list(suite.get("libs", ["-lgtest", "-lgtest_main", "-lpthread"]))
        if not _run_step(
            f"build {name} (ASan+UBSan)",
            [compiler, *flags, *default_incs, *sources, *libs, "-o", str(out_bin)],
            timeout_s,
        ):
            return False
        env = os.environ.copy()
        for k, v in suite.get("env", {}).items():
            env[str(k)] = str(v)
        if not _run_step(f"run {name} (ASan+UBSan)", [str(out_bin)], timeout_s, {"env": env}):
            return False
    return True


def run_sanitisers_check(config: VanguardConfig, build_dir: pathlib.Path) -> int:
    """Build and run configured libFuzzer targets and ASan/UBSan host test suites.

    @satisfies REQ-VG-009-04
    """
    root = config.source_root
    build_dir = build_dir.resolve()
    san_cfg = config.sanitisers
    fuzz_targets = list(san_cfg.get("fuzz_targets", []))
    test_suites = list(san_cfg.get("test_suites", []))
    allow_empty = bool(san_cfg.get("allow_empty", False))
    timeout_s = float(san_cfg.get("timeout_s", san_cfg.get("timeout_sec", 120.0)))  # si-compat

    if not fuzz_targets and not test_suites and not allow_empty:
        print(
            "[FAIL] No fuzz_targets or test_suites configured for sanitisers gate (vacuous pass rejected).",
            file=sys.stderr,
        )
        return 1

    raw_globs = san_cfg.get("require_all_globs", san_cfg.get("require_all_glob"))
    if raw_globs and not _check_suite_completeness(root, raw_globs, test_suites):
        return 1

    fuzz_globs = san_cfg.get("require_all_fuzz_globs", san_cfg.get("require_all_fuzz_glob"))
    if fuzz_globs and not _check_suite_completeness(root, fuzz_globs, fuzz_targets, "source", "Fuzz targets"):
        return 1

    policy_results = (
        _check_stateful_differential_policy(root, san_cfg, fuzz_targets),
        _check_no_ndebug_flags(san_cfg, fuzz_targets, test_suites),
        _check_unsigned_overflow_sanitiser(san_cfg, fuzz_targets, test_suites),
    )
    if False in policy_results:
        return 1

    default_incs = [f"-I{root / inc}" for inc in san_cfg.get("include_dirs", ["include"])]
    if not _run_fuzz_targets(config, build_dir, default_incs, timeout_s):
        return 1
    if not _run_test_suites(config, build_dir, default_incs, timeout_s):
        return 1
    return 0
