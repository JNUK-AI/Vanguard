"""SysML v2 discovery, validation, hygiene checks, and optional LSP diagnostics."""

from __future__ import annotations

import json
import os
import pathlib
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

from .config import VANGUARD_ROOT, VanguardConfig
from .toolchain import resolve_tool_path

FORBIDDEN_PATTERNS = [
    (re.compile(r"\bblock\s+\w+"), "sketch/SysML v1 keyword 'block' (use 'part def')"),
    (re.compile(r"\bstate\s+machine\s+\w+"), "sketch keyword 'state machine' (use 'state def')"),
    (re.compile(r"\bstruct\s+\w+"), "sketch keyword 'struct' (use 'item def' or 'attribute def')"),
    (re.compile(r"\b(?:USCustomaryUnits|ImperialUnits)\b"), "non-SI unit package (use 'SI' or 'ISQ')"),  # si-compat
]
SCALAR_VALUE_TYPES = (
    "Boolean",
    "String",
    "Integer",
    "Natural",
    "Positive",
    "Real",
    "Complex",
    "Rational",
)
RESERVED_FEATURE_NAMES = ("state", "frame", "standard", "message", "done")
DOC_BLOCK_RE = re.compile(r"(?<![A-Za-z0-9_])doc\b\s*/\*(.*?)\*/", re.DOTALL)
PKG_DECL_RE = re.compile(r"\bpackage\s+(?:<'[^']+'>\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\{")
DEF_DECL_RE = re.compile(
    r"\b(part|port|enum|metadata|action|verification|requirement|constraint|connection|interface|item|attribute|state)\s+def\s+(?:<'[^']+'>\s+)?([A-Za-z_][A-Za-z0-9_]*)(?:\s*(?::>|\bspecializes\b)\s*[A-Za-z_][A-Za-z0-9_:]*)?\s*([;{])"  # uk-compat
)
RESERVED_FEATURE_RE = re.compile(
    r"\b(?:in\s+|out\s+)?(?:attribute|item|subject)\s+(" + "|".join(RESERVED_FEATURE_NAMES) + r")\s*:"
)
ATTR_USAGE_RE = re.compile(
    r"\b(?:in\s+|out\s+)?attribute\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*~?([A-Za-z_][A-Za-z0-9_]*)"
)
ITEM_USAGE_RE = re.compile(
    r"\b(?:in\s+|out\s+)?item\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*~?([A-Za-z_][A-Za-z0-9_]*)"
)
SCALAR_TYPE_RE = re.compile(r"\b(?:" + "|".join(SCALAR_VALUE_TYPES) + r")\b")
SATISFY_REQ_RE = re.compile(r"\bsatisfy\s+requirement\s+([A-Za-z_][A-Za-z0-9_]*)")
HYGIENE_PKG_RE = re.compile(r"\bpackage\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")


def _advance_quoted_literal(text: str, start_idx: int) -> int:
    """Return the index immediately after a quoted string literal starting at start_idx.

    @satisfies REQ-VG-002-01
    """
    quote = text[start_idx]
    idx = start_idx + 1
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == quote:
            return idx + 1
        idx += 1
    return length


def extract_block(text: str, open_brace_index: int) -> str:
    """Return the content inside balanced braces starting at open_brace_index.

    @satisfies REQ-VG-002-01
    """
    length = len(text)
    if not (0 <= open_brace_index < length) or text[open_brace_index] != "{":
        return ""
    depth = 0
    idx = open_brace_index
    while idx < length:
        if text.startswith("/*", idx):
            end = text.find("*/", idx + 2)
            if end == -1:
                return ""
            idx = end + 2
            continue
        if text.startswith("//", idx):
            end = text.find("\n", idx + 2)
            if end == -1:
                return ""
            idx = end + 1
            continue
        ch = text[idx]
        if ch in ('"', "'"):
            idx = _advance_quoted_literal(text, idx)
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_index + 1 : idx]
        idx += 1
    return ""


def extract_direct_doc(body: str) -> str | None:
    """Return the normalised text of the first top-level `doc /* ... */` block, or None.

    @satisfies REQ-VG-002-01
    """
    depth = 0
    idx = 0
    length = len(body)
    while idx < length:
        if body.startswith("/*", idx):
            end = body.find("*/", idx + 2)
            if end == -1:
                return None
            idx = end + 2
            continue
        if body.startswith("//", idx):
            end = body.find("\n", idx + 2)
            if end == -1:
                return None
            idx = end + 1
            continue
        ch = body[idx]
        if ch in ('"', "'"):
            idx = _advance_quoted_literal(body, idx)
            continue
        if ch == "{":
            depth += 1
            idx += 1
            continue
        if ch == "}":
            depth -= 1
            idx += 1
            continue
        if depth == 0:
            match = DOC_BLOCK_RE.match(body, idx)
            if match:
                return " ".join(match.group(1).split())
        idx += 1
    return None


def has_direct_doc(body: str) -> bool:
    """Return True if body contains a top-level `doc /* ... */` block.

    @satisfies REQ-VG-002-01
    """
    return extract_direct_doc(body) is not None


def _scan_sysml_comments(text: str, preserve_offsets: bool) -> str:
    """Scan SysML v2 source text, removing or masking comments while preserving quoted literals.

    @satisfies REQ-VG-002-01
    """
    out: list[str] = []
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch in ('"', "'"):
            end = _advance_quoted_literal(text, idx)
            out.append(text[idx:end])
            idx = end
            continue
        if text.startswith("/*", idx):
            end = text.find("*/", idx + 2)
            next_idx = length if end == -1 else end + 2
            segment = text[idx:next_idx]
            out.append("".join("\n" if c == "\n" else " " for c in segment) if preserve_offsets else " ")
            idx = next_idx
            continue
        if text.startswith("//", idx):
            end = text.find("\n", idx + 2)
            next_idx = length if end == -1 else end
            if preserve_offsets:
                out.append(" " * (next_idx - idx))
            idx = next_idx
            continue
        out.append(ch)
        idx += 1
    return "".join(out)


def mask_sysml_comments(text: str) -> str:
    """Replace non-newline comment characters with spaces while preserving offsets and quoted strings.

    @satisfies REQ-VG-002-01
    """
    return _scan_sysml_comments(text, preserve_offsets=True)


def strip_sysml_comments(text: str) -> str:
    """Remove block and line comments from SysML v2 source text while preserving quoted strings.

    @satisfies REQ-VG-002-01
    """
    return _scan_sysml_comments(text, preserve_offsets=False)


def discover_component_sysml_dirs(config: VanguardConfig) -> list[pathlib.Path]:
    """Discover component-local SysML model directories via configured globs.

    @satisfies REQ-VG-002-02
    """
    source_root = config.source_root
    globs = config.sysml.get("subcomponent_globs", [])
    seen: set[pathlib.Path] = set()
    found: list[pathlib.Path] = []
    for pattern in globs:
        for candidate in sorted(source_root.glob(pattern)):
            if candidate.is_dir() and candidate not in seen and any(candidate.rglob("*.sysml")):
                seen.add(candidate)
                found.append(candidate)
    return found


def _collect_sysml_model_files(
    config: VanguardConfig,
) -> tuple[list[str], list[pathlib.Path], list[pathlib.Path], list[pathlib.Path]]:
    """Resolve core and component SysML directories and return all sorted model file paths.

    @satisfies REQ-VG-002-02
    """
    source_root = config.source_root
    sysml_cfg = config.sysml
    roots = list(sysml_cfg.get("roots", ["models/sysml"]))
    if sysml_cfg.get("include_vanguard_normative", False):
        roots.append(os.path.relpath(VANGUARD_ROOT / "sysml", source_root))
    core_dirs: list[pathlib.Path] = []
    core_files: list[pathlib.Path] = []
    for root_rel in roots:
        mdir = source_root / root_rel
        if not mdir.is_dir():
            raise RuntimeError(f"SysML model root not found: {mdir}")
        core_dirs.append(mdir)
        core_files.extend(sorted(mdir.rglob("*.sysml")))
    if not core_files:
        raise RuntimeError(f"No .sysml files found under {roots}")
    component_dirs = discover_component_sysml_dirs(config)
    sysml_files = list(core_files)
    for comp_dir in component_dirs:
        sysml_files.extend(sorted(comp_dir.rglob("*.sysml")))
    return roots, core_dirs, component_dirs, sorted(set(sysml_files))


def _build_sysml_validator_cmd(
    config: VanguardConfig,
    tools: dict[str, Any],
) -> tuple[list[str], str, str]:
    """Select syside or syster and construct the base validation command line.

    @satisfies REQ-VG-002-02
    """
    source_root = config.source_root
    sysml_cfg = config.sysml
    stdlib_mode = str(sysml_cfg.get("stdlib_mode", "none"))
    has_syside_licence = bool(os.environ.get("SYSIDE_LICENSE_KEY") or os.environ.get("SYSIDE_LICENSE_FILE"))  # uk-compat
    syside_bin = shutil.which("syside")
    if has_syside_licence and syside_bin:
        return [syside_bin, "check"], "syside", stdlib_mode

    syster_bin = resolve_tool_path(source_root, tools["sysml_validator"]["executable"])
    if stdlib_mode == "path":
        stdlib_env = os.environ.get("SYSTER_STDLIB_PATH")
        raw_stdlib = stdlib_env or str(sysml_cfg.get("stdlib_path", ".tools/sysml.library"))
        stdlib_dir = resolve_tool_path(source_root, raw_stdlib)
        if not stdlib_dir.is_dir():
            raise RuntimeError(f"syster sysml.library not found at {stdlib_dir}")
        return [str(syster_bin), "--stdlib-path", str(stdlib_dir), "--json"], "syster", stdlib_mode
    return [str(syster_bin), "-v", "--no-stdlib"], "syster", stdlib_mode


def _run_sysml_validator(
    base_cmd: list[str],
    core_dirs: list[pathlib.Path],
    component_dirs: list[pathlib.Path],
    roots: list[str],
) -> subprocess.CompletedProcess[str]:
    """Execute the SysML validator directly or across an isolated staged directory tree.

    @satisfies REQ-VG-002-03
    """
    if not component_dirs and len(core_dirs) == 1:
        return subprocess.run([*base_cmd, str(core_dirs[0])], capture_output=True, text=True)
    with tempfile.TemporaryDirectory(prefix="vanguard-sysml-") as staging:
        staging_path = pathlib.Path(staging)
        # Syster reports the temporary aliases even after the staging tree is removed.
        roots.append(staging_path.as_posix())
        for idx, cdir in enumerate(core_dirs):
            name = "core" if len(core_dirs) == 1 else f"core_{idx}"
            (staging_path / name).symlink_to(cdir, target_is_directory=True)
        for idx, comp_dir in enumerate(component_dirs):
            (staging_path / f"component_{idx}").symlink_to(comp_dir, target_is_directory=True)
        return subprocess.run([*base_cmd, str(staging_path)], capture_output=True, text=True)


def validate_sysml_models(config: VanguardConfig, tools: dict[str, Any]) -> list[pathlib.Path]:
    """Validate all core and component-local SysML v2 models via syside or syster.

    @satisfies REQ-VG-002-02
    """
    source_root = config.source_root
    roots, core_dirs, component_dirs, sysml_files = _collect_sysml_model_files(config)
    base_cmd, validator_name, stdlib_mode = _build_sysml_validator_cmd(config, tools)
    proc = _run_sysml_validator(base_cmd, core_dirs, component_dirs, roots)

    combined = proc.stdout + "\n" + proc.stderr
    if stdlib_mode == "path" and validator_name == "syster":
        _check_syster_json_output(proc.stdout, proc.returncode, combined, roots, component_dirs, source_root)
    elif proc.returncode != 0 or "parse error:" in combined.lower() or "error:" in combined.lower():
        sys.stderr.write(combined)
        raise RuntimeError(f"SysML v2 validation failed ({validator_name})")

    if config.sysml.get("enable_lsp", False):
        lsp_errors, lsp_count = check_with_sysml_lsp(source_root, sysml_files)
        if lsp_errors:
            for err in lsp_errors:
                print(f"[FAIL] {err}", file=sys.stderr)
            raise RuntimeError(f"sysml-v2-lsp validation failed ({len(lsp_errors)} issues)")
        if lsp_count is not None:
            print(f"[PASS] sysml-v2-lsp verified ({lsp_count} files)")

    print(
        f"[PASS] SysML v2 validation passed via {validator_name} "
        f"({len(sysml_files)} files, {len(component_dirs)} component model dir(s))"
    )
    return sysml_files


def _collect_syster_json_diagnostics(
    stdout: str,
    returncode: int,
    project_prefixes: list[str],
) -> list[str]:
    """Parse JSON diagnostics emitted by syster and filter to project-owned files.

    @satisfies REQ-VG-002-02
    """
    json_start = stdout.find("{")
    if json_start == -1:
        return ["syster: missing JSON summary output"]
    try:
        payload = json.loads(stdout[json_start:])
    except json.JSONDecodeError as exc:
        return [f"syster: invalid JSON output: {exc}"]

    diagnostics = payload.get("diagnostics", [])
    proj_diags = []
    for diag in diagnostics:
        dfile = str(diag.get("file", "")).replace("\\", "/")
        if any(dfile.startswith(p) for p in project_prefixes) or "/model/" in dfile or "/models/" in dfile:
            proj_diags.append(diag)

    errors = [
        f"syster: {diag.get('file')}:{diag.get('line')}:{diag.get('col')} "
        f"[{diag.get('severity')}] {diag.get('code', '')} {diag.get('message')}"
        for diag in proj_diags
    ]
    if not proj_diags and returncode != 0 and not diagnostics:
        errors.append(f"syster: exited with status {returncode}")
    return errors


def _check_syster_json_output(
    stdout: str,
    returncode: int,
    combined: str,
    roots: list[str],
    *scope: Any,
) -> None:
    """Parse syster --json output and fail only on project diagnostics.

    @satisfies REQ-VG-002-02
    """
    component_dirs: list[pathlib.Path]
    source_root: pathlib.Path
    component_dirs, source_root = scope

    errors: list[str] = []
    for line in combined.splitlines():
        stripped = line.strip()
        if stripped.startswith("parse error:") or stripped.startswith("error:"):
            errors.append(f"syster: {stripped}")

    project_prefixes = [r.rstrip("/") + "/" for r in roots]
    project_prefixes.extend((source_root / r).resolve().as_posix() + "/" for r in roots)
    project_prefixes.extend(cdir.resolve().as_posix() + "/" for cdir in component_dirs)
    errors.extend(_collect_syster_json_diagnostics(stdout, returncode, project_prefixes))

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        raise RuntimeError(f"SysML v2 validation failed ({len(errors)} issues)")


def check_docs_and_wired_defs(
    source_root: pathlib.Path,
    sysml_files: list[pathlib.Path],
    require_direct_doc: bool = True,
    require_wired_defs: bool = True,
) -> list[str]:
    """Check direct doc blocks on packages/defs and usage wiring for part/port/action defs.

    @satisfies REQ-VG-002-01
    """
    errors: list[str] = []
    usage_corpus_parts: list[str] = []
    usage_check_defs: list[tuple[str, str, str]] = []
    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        text = path.read_text(encoding="utf-8")
        masked = mask_sysml_comments(text)
        usage_corpus_parts.append(strip_sysml_comments(text))
        if require_direct_doc:
            for pm in PKG_DECL_RE.finditer(masked):
                if not has_direct_doc(extract_block(text, pm.end() - 1)):
                    errors.append(f"{rel}: package '{pm.group(1)}' is missing direct doc /* ... */ block")
        for dm in DEF_DECL_RE.finditer(masked):
            def_kind, def_name = dm.group(1), dm.group(2)
            if def_kind in ("part", "port", "action"):
                usage_check_defs.append((rel, def_kind, def_name))
            if require_direct_doc and not has_direct_doc(extract_block(text, dm.end() - 1)):
                errors.append(f"{rel}: definition '{def_name}' is missing direct doc /* ... */ block")

    if require_wired_defs:
        usage_corpus = "\n".join(usage_corpus_parts)
        for rel, def_kind, def_name in usage_check_defs:
            usage_re = re.compile(
                rf"(?::>?|\bspecializes\b)\s*(?:[A-Za-z_][A-Za-z0-9_]*::)*{re.escape(def_name)}\b"  # uk-compat
            )
            if not usage_re.search(usage_corpus):
                errors.append(f"{rel}: {def_kind} def '{def_name}' is not referenced by any usage")
    return errors


def _check_file_strict_hygiene(
    rel: str,
    cleaned: str,
    item_defs: set[str],
    attr_defs: set[str],
    seen_packages: dict[str, str],
) -> list[str]:
    """Check reserved names, satisfy assertions, metaclass typing, and package hygiene for one file.

    @satisfies REQ-VG-002-01
    """
    errors: list[str] = []
    for match in RESERVED_FEATURE_RE.finditer(cleaned):
        errors.append(f"{rel}: reserved SysML v2 keyword '{match.group(1)}' used as feature/subject identifier")
    for match in SATISFY_REQ_RE.finditer(cleaned):
        if not re.search(r"\bassert$", cleaned[: match.start()].rstrip()):
            errors.append(f"{rel}: satisfy requirement '{match.group(1)}' must be preceded by 'assert'")
    for match in ATTR_USAGE_RE.finditer(cleaned):
        if match.group(2) in item_defs:
            errors.append(f"{rel}: attribute '{match.group(1)}' typed by item def '{match.group(2)}'")
    for match in ITEM_USAGE_RE.finditer(cleaned):
        if match.group(2) in attr_defs:
            errors.append(f"{rel}: item '{match.group(1)}' typed by attribute def '{match.group(2)}'")
    for pm in HYGIENE_PKG_RE.finditer(cleaned):
        pkg_name = pm.group(1)
        pkg_body = extract_block(cleaned, pm.end() - 1)
        if pkg_name in seen_packages:
            errors.append(f"{rel}: duplicate package '{pkg_name}' (already in {seen_packages[pkg_name]})")
        else:
            seen_packages[pkg_name] = rel
        if re.search(r"\bprivate\s+import\s+ScalarValues::\*\s*;", pkg_body) and not SCALAR_TYPE_RE.search(pkg_body):
            errors.append(f"{rel}: package '{pkg_name}' has unused 'private import ScalarValues::*'")
    return errors


def check_strict_hygiene(source_root: pathlib.Path, sysml_files: list[pathlib.Path]) -> list[str]:
    """Run opt-in strict SysML v2 hygiene rules (keywords, metaclasses, assert satisfy, duplicates).

    @satisfies REQ-VG-002-01
    """
    errors: list[str] = []
    cleaned_files: list[tuple[str, str]] = []
    item_defs: set[str] = set()
    attr_defs: set[str] = set()

    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        cleaned = strip_sysml_comments(path.read_text(encoding="utf-8"))
        cleaned_files.append((rel, cleaned))
        for regex, desc in FORBIDDEN_PATTERNS:
            if regex.search(cleaned):
                errors.append(f"{rel}: forbidden {desc}")
        item_defs.update(re.findall(r"\bitem\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\b", cleaned))
        attr_defs.update(re.findall(r"\battribute\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\b", cleaned))

    seen_packages: dict[str, str] = {}
    for rel, cleaned in cleaned_files:
        errors.extend(_check_file_strict_hygiene(rel, cleaned, item_defs, attr_defs, seen_packages))
    return errors


def _find_sysml_lsp_server() -> pathlib.Path | None:
    """Locate an installed sysml-v2-lsp server.js when available.

    @satisfies REQ-VG-002-03
    """
    env_path = os.environ.get("SYSML_LSP_SERVER")
    if env_path:
        candidate = pathlib.Path(env_path)
        return candidate if candidate.is_file() else None
    home = pathlib.Path.home()
    candidates: list[pathlib.Path] = []
    for ext_root in (
        home / ".vscode" / "extensions",
        home / ".vscode-insiders" / "extensions",
        home / ".antigravity" / "extensions",
    ):
        try:
            if not ext_root.is_dir():
                continue
            candidates.extend(
                ext_root.glob("jamied.sysml-v2-support-*/node_modules/sysml-v2-lsp/dist/server/server.js")
            )
        except OSError:
            continue
    readable = [p for p in candidates if p.is_file() and os.access(p, os.R_OK)]
    return sorted(readable)[-1] if readable else None


def _lsp_send_message(stream: Any, payload: dict[str, Any]) -> None:
    """Encode and write one JSON-RPC LSP message framed with Content-Length.

    @satisfies REQ-VG-002-03
    """
    raw = json.dumps(payload).encode("utf-8")
    stream.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw)
    stream.flush()


def _lsp_parse_content_length(header_bytes: bytes) -> int | None:
    """Extract the integer Content-Length value from an LSP header block.

    @satisfies REQ-VG-002-03
    """
    for line in header_bytes.decode("ascii", errors="replace").split("\r\n"):
        if line.lower().startswith("content-length:"):
            try:
                return int(line.split(":", 1)[1].strip())
            except ValueError:
                return None
    return None


def _lsp_extract_messages(buf: bytes) -> tuple[list[dict[str, Any]], bytes]:
    """Decode all complete JSON-RPC messages from buf and return remaining bytes.

    @satisfies REQ-VG-002-03
    """
    messages: list[dict[str, Any]] = []
    while b"\r\n\r\n" in buf:
        hdr, rest = buf.split(b"\r\n\r\n", 1)
        clen = _lsp_parse_content_length(hdr)
        if clen is None or len(rest) < clen:
            break
        body = rest[:clen]
        buf = rest[clen:]
        try:
            messages.append(json.loads(body.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    return messages, buf


def _lsp_drain_diagnostics(
    stream: Any,
    expected_uris: set[str] | None,
    max_wait: float,
    settle: float = 0.6,
) -> dict[str, list[dict[str, Any]]]:
    """Drain publishDiagnostics notifications from an LSP stdout stream until settled.

    @satisfies REQ-VG-002-03
    """
    diags: dict[str, list[dict[str, Any]]] = {}
    buf = b""
    deadline = time.monotonic() + max_wait
    settled_at: float | None = None
    while time.monotonic() < deadline:
        if settled_at is not None and time.monotonic() >= settled_at:
            break
        ready, _, _ = select.select([stream], [], [], 0.15)
        if not ready:
            continue
        chunk = stream.read1(65536)
        if not chunk:
            break
        messages, buf = _lsp_extract_messages(buf + chunk)
        for msg in messages:
            if msg.get("method") != "textDocument/publishDiagnostics":
                continue
            params = msg.get("params", {})
            uri = params.get("uri")
            if uri:
                diags[uri] = params.get("diagnostics", [])
                if expected_uris and expected_uris.issubset(diags.keys()):
                    settled_at = time.monotonic() + settle
    return diags


def _format_lsp_diagnostics(diags_by_uri: dict[str, list[dict[str, Any]]]) -> list[str]:
    """Format Error, Warning, and Info LSP diagnostics into diagnostic error strings.

    @satisfies REQ-VG-002-03
    """
    errors: list[str] = []
    for uri, ds in sorted(diags_by_uri.items()):
        for diag in ds:
            sev = int(diag.get("severity", 4))
            if sev <= 3:
                ln = int(diag.get("range", {}).get("start", {}).get("line", 0)) + 1
                errors.append(
                    f"sysml-v2-lsp: {uri}:{ln} [sev={sev}] {diag.get('code', '')} {diag.get('message', '')}"
                )
    return errors


def _lsp_run_session(
    proc: subprocess.Popen[bytes],
    source_root: pathlib.Path,
    files: list[pathlib.Path],
) -> tuple[dict[str, list[dict[str, Any]]], int]:
    """Run the LSP handshake, open SysML files, and drain published diagnostics.

    @satisfies REQ-VG-002-03
    """
    assert proc.stdin is not None and proc.stdout is not None
    _lsp_send_message(
        proc.stdin,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",  # uk-compat
            "params": {
                "processId": None,
                "rootUri": source_root.as_uri(),
                "workspaceFolders": [{"uri": source_root.as_uri(), "name": source_root.name}],
                "capabilities": {},
            },
        },
    )
    _lsp_drain_diagnostics(proc.stdout, None, 2.0, settle=0.2)
    _lsp_send_message(proc.stdin, {"jsonrpc": "2.0", "method": "initialized", "params": {}})  # uk-compat
    _lsp_drain_diagnostics(proc.stdout, None, 1.5, settle=0.2)
    opened_uris: set[str] = set()
    for path in files:
        uri = path.resolve().as_uri()
        opened_uris.add(uri)
        _lsp_send_message(
            proc.stdin,
            {
                "jsonrpc": "2.0",
                "method": "textDocument/didOpen",
                "params": {
                    "textDocument": {
                        "uri": uri,
                        "languageId": "sysml",
                        "version": 1,
                        "text": path.read_text(encoding="utf-8"),
                    }
                },
            },
        )
    return _lsp_drain_diagnostics(proc.stdout, opened_uris, 8.0, settle=0.8), len(opened_uris)


def check_with_sysml_lsp(source_root: pathlib.Path, files: list[pathlib.Path]) -> tuple[list[str], int | None]:
    """Run headless sysml-v2-lsp and report Error/Warning/Info diagnostics.

    @satisfies REQ-VG-002-03
    """
    node = shutil.which("node")
    server = _find_sysml_lsp_server()
    if not node or not server or not files:
        return [], None

    proc = subprocess.Popen(
        [node, str(server), "--stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        diags_by_uri, opened_count = _lsp_run_session(proc, source_root, files)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)

    return _format_lsp_diagnostics(diags_by_uri), opened_count
