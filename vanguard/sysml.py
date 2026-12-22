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


def extract_block(text: str, open_brace_index: int) -> str:
    """Return the content inside balanced braces starting at open_brace_index.

    @satisfies REQ-VG-002-01
    """
    length = len(text)
    if open_brace_index < 0 or open_brace_index >= length or text[open_brace_index] != "{":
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
            quote = ch
            idx += 1
            while idx < length:
                c = text[idx]
                if c == "\\":
                    idx += 2
                    continue
                if c == quote:
                    idx += 1
                    break
                idx += 1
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
            quote = ch
            idx += 1
            while idx < length:
                c = body[idx]
                if c == "\\":
                    idx += 2
                    continue
                if c == quote:
                    idx += 1
                    break
                idx += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0 and body.startswith("doc", idx):
            prev_ok = idx == 0 or not (body[idx - 1].isalnum() or body[idx - 1] == "_")
            after = idx + 3
            next_ok = after < length and not (body[after].isalnum() or body[after] == "_")
            if prev_ok and next_ok:
                rest = body[after:]
                stripped = rest.lstrip()
                if stripped.startswith("/*"):
                    end = stripped.find("*/", 2)
                    if end == -1:
                        return None
                    return " ".join(stripped[2:end].split())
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
            quote = ch
            start = idx
            idx += 1
            while idx < length:
                c = text[idx]
                if c == "\\":
                    idx += 2
                    continue
                if c == quote:
                    idx += 1
                    break
                idx += 1
            out.append(text[start:idx])
            continue
        if text.startswith("/*", idx):
            end = text.find("*/", idx + 2)
            if end == -1:
                segment = text[idx:]
                idx = length
            else:
                segment = text[idx : end + 2]
                idx = end + 2
            if preserve_offsets:
                out.append("".join("\n" if c == "\n" else " " for c in segment))
            else:
                out.append(" ")
            continue
        if text.startswith("//", idx):
            end = text.find("\n", idx + 2)
            if end == -1:
                segment = text[idx:]
                idx = length
            else:
                segment = text[idx:end]
                idx = end
            if preserve_offsets:
                out.append(" " * len(segment))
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


def validate_sysml_models(config: VanguardConfig, tools: dict[str, Any]) -> list[pathlib.Path]:
    """Validate all core and component-local SysML v2 models via syside or syster.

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
    sysml_files = sorted(set(sysml_files))

    stdlib_mode = str(sysml_cfg.get("stdlib_mode", "none"))
    has_syside_licence = bool(os.environ.get("SYSIDE_LICENSE_KEY") or os.environ.get("SYSIDE_LICENSE_FILE"))  # uk-compat
    syside_bin = shutil.which("syside")
    if has_syside_licence and syside_bin:
        base_cmd = [syside_bin, "check"]
        validator_name = "syside"
    else:
        syster_bin = resolve_tool_path(source_root, tools["sysml_validator"]["executable"])
        if stdlib_mode == "path":
            stdlib_env = os.environ.get("SYSTER_STDLIB_PATH")
            raw_stdlib = stdlib_env or str(sysml_cfg.get("stdlib_path", ".tools/sysml.library"))
            stdlib_dir = resolve_tool_path(source_root, raw_stdlib)
            if not stdlib_dir.is_dir():
                raise RuntimeError(f"syster sysml.library not found at {stdlib_dir}")
            base_cmd = [str(syster_bin), "--stdlib-path", str(stdlib_dir), "--json"]
        else:
            base_cmd = [str(syster_bin), "-v", "--no-stdlib"]
        validator_name = "syster"

    if component_dirs or len(core_dirs) > 1:
        with tempfile.TemporaryDirectory(prefix="vanguard-sysml-") as staging:
            staging_path = pathlib.Path(staging)
            # Syster reports the temporary aliases even after the staging tree is removed.
            roots.append(staging_path.as_posix())
            for idx, cdir in enumerate(core_dirs):
                name = "core" if len(core_dirs) == 1 else f"core_{idx}"
                (staging_path / name).symlink_to(cdir, target_is_directory=True)
            for idx, comp_dir in enumerate(component_dirs):
                (staging_path / f"component_{idx}").symlink_to(comp_dir, target_is_directory=True)
            proc = subprocess.run([*base_cmd, str(staging_path)], capture_output=True, text=True)
    else:
        proc = subprocess.run([*base_cmd, str(core_dirs[0])], capture_output=True, text=True)

    combined = proc.stdout + "\n" + proc.stderr
    if stdlib_mode == "path" and validator_name == "syster":
        _check_syster_json_output(proc.stdout, proc.returncode, combined, roots, component_dirs, source_root)
    else:
        if proc.returncode != 0 or "parse error:" in combined.lower() or "error:" in combined.lower():
            sys.stderr.write(combined)
            raise RuntimeError(f"SysML v2 validation failed ({validator_name})")

    if sysml_cfg.get("enable_lsp", False):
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


def _check_syster_json_output(
    stdout: str,
    returncode: int,
    combined: str,
    roots: list[str],
    component_dirs: list[pathlib.Path],
    source_root: pathlib.Path,
) -> None:
    """Parse syster --json output and fail only on project diagnostics.

    @satisfies REQ-VG-002-02
    """
    errors: list[str] = []
    for line in combined.splitlines():
        stripped = line.strip()
        if stripped.startswith("parse error:") or stripped.startswith("error:"):
            errors.append(f"syster: {stripped}")

    json_start = stdout.find("{")
    if json_start == -1:
        errors.append("syster: missing JSON summary output")
    else:
        try:
            payload = json.loads(stdout[json_start:])
        except json.JSONDecodeError as exc:
            errors.append(f"syster: invalid JSON output: {exc}")
        else:
            project_prefixes = [r.rstrip("/") + "/" for r in roots]
            project_prefixes.extend((source_root / r).resolve().as_posix() + "/" for r in roots)
            project_prefixes.extend(cdir.resolve().as_posix() + "/" for cdir in component_dirs)
            diagnostics = payload.get("diagnostics", [])
            proj_diags = []
            for diag in diagnostics:
                dfile = str(diag.get("file", "")).replace("\\", "/")
                if any(dfile.startswith(p) for p in project_prefixes) or "/model/" in dfile or "/models/" in dfile:
                    proj_diags.append(diag)
            for diag in proj_diags:
                errors.append(
                    f"syster: {diag.get('file')}:{diag.get('line')}:{diag.get('col')} "
                    f"[{diag.get('severity')}] {diag.get('code', '')} {diag.get('message')}"
                )
            if not proj_diags and returncode != 0 and not diagnostics:
                errors.append(f"syster: exited with status {returncode}")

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
    pkg_decl_re = re.compile(r"\bpackage\s+(?:<'[^']+'>\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\{")
    def_decl_re = re.compile(
        r"\b(part|port|enum|metadata|action|verification|requirement|constraint|connection|interface|item|attribute|state)\s+def\s+(?:<'[^']+'>\s+)?([A-Za-z_][A-Za-z0-9_]*)(?:\s*(?::>|\bspecializes\b)\s*[A-Za-z_][A-Za-z0-9_:]*)?\s*([;{])"  # uk-compat
    )
    usage_corpus_parts: list[str] = []
    usage_check_defs: list[tuple[str, str, str]] = []
    for path in sysml_files:
        rel = str(path.relative_to(source_root))
        text = path.read_text(encoding="utf-8")
        masked = mask_sysml_comments(text)
        usage_corpus_parts.append(strip_sysml_comments(text))
        if require_direct_doc:
            for pm in pkg_decl_re.finditer(masked):
                pkg_name = pm.group(1)
                body = extract_block(text, pm.end() - 1)
                if not has_direct_doc(body):
                    errors.append(f"{rel}: package '{pkg_name}' is missing direct doc /* ... */ block")
        for dm in def_decl_re.finditer(masked):
            def_kind = dm.group(1)
            def_name = dm.group(2)
            if require_wired_defs and def_kind in ("part", "port", "action"):
                usage_check_defs.append((rel, def_kind, def_name))
            if require_direct_doc:
                if dm.group(3) == ";":
                    errors.append(f"{rel}: definition '{def_name}' is missing direct doc /* ... */ block")
                    continue
                body = extract_block(text, dm.end() - 1)
                if not has_direct_doc(body):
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

    reserved_pattern = re.compile(
        r"\b(?:in\s+|out\s+)?(?:attribute|item|subject)\s+("
        + "|".join(RESERVED_FEATURE_NAMES)
        + r")\s*:"
    )
    attr_usage_pattern = re.compile(
        r"\b(?:in\s+|out\s+)?attribute\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*~?([A-Za-z_][A-Za-z0-9_]*)"
    )
    item_usage_pattern = re.compile(
        r"\b(?:in\s+|out\s+)?item\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*~?([A-Za-z_][A-Za-z0-9_]*)"
    )
    scalar_type_pattern = re.compile(r"\b(?:" + "|".join(SCALAR_VALUE_TYPES) + r")\b")
    satisfy_pattern = re.compile(r"\bsatisfy\s+requirement\s+([A-Za-z_][A-Za-z0-9_]*)")
    pkg_re = re.compile(r"\bpackage\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
    seen_packages: dict[str, str] = {}

    for rel, cleaned in cleaned_files:
        for match in reserved_pattern.finditer(cleaned):
            errors.append(f"{rel}: reserved SysML v2 keyword '{match.group(1)}' used as feature/subject identifier")
        for match in satisfy_pattern.finditer(cleaned):
            prefix = cleaned[: match.start()].rstrip()
            if not re.search(r"\bassert$", prefix):
                errors.append(f"{rel}: satisfy requirement '{match.group(1)}' must be preceded by 'assert'")
        for match in attr_usage_pattern.finditer(cleaned):
            if match.group(2) in item_defs:
                errors.append(f"{rel}: attribute '{match.group(1)}' typed by item def '{match.group(2)}'")
        for match in item_usage_pattern.finditer(cleaned):
            if match.group(2) in attr_defs:
                errors.append(f"{rel}: item '{match.group(1)}' typed by attribute def '{match.group(2)}'")
        for pm in pkg_re.finditer(cleaned):
            pkg_name = pm.group(1)
            pkg_body = extract_block(cleaned, pm.end() - 1)
            if pkg_name in seen_packages:
                errors.append(f"{rel}: duplicate package '{pkg_name}' (already in {seen_packages[pkg_name]})")
            else:
                seen_packages[pkg_name] = rel
            if re.search(r"\bprivate\s+import\s+ScalarValues::\*\s*;", pkg_body):
                if not scalar_type_pattern.search(pkg_body):
                    errors.append(f"{rel}: package '{pkg_name}' has unused 'private import ScalarValues::*'")
    return errors


def _find_sysml_lsp_server() -> pathlib.Path | None:
    """Locate an installed sysml-v2-lsp server.js when available.

    @satisfies REQ-VG-002-02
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


def check_with_sysml_lsp(source_root: pathlib.Path, files: list[pathlib.Path]) -> tuple[list[str], int | None]:
    """Run headless sysml-v2-lsp and report Error/Warning/Info diagnostics.

    @satisfies REQ-VG-002-02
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
    assert proc.stdin is not None and proc.stdout is not None

    def send(payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        proc.stdin.write(f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw)
        proc.stdin.flush()

    def drain(expected_uris: set[str] | None, max_wait: float, settle: float = 0.6) -> dict[str, list[dict[str, Any]]]:
        diags: dict[str, list[dict[str, Any]]] = {}
        buf = b""
        deadline = time.monotonic() + max_wait
        settled_at: float | None = None
        while time.monotonic() < deadline:
            if settled_at is not None and time.monotonic() >= settled_at:
                break
            ready, _, _ = select.select([proc.stdout], [], [], 0.15)
            if not ready:
                continue
            chunk = proc.stdout.read1(65536)
            if not chunk:
                break
            buf += chunk
            while b"\r\n\r\n" in buf:
                hdr, rest = buf.split(b"\r\n\r\n", 1)
                clen: int | None = None
                for line in hdr.decode("ascii", errors="replace").split("\r\n"):
                    if line.lower().startswith("content-length:"):
                        try:
                            clen = int(line.split(":", 1)[1].strip())
                        except ValueError:
                            clen = None
                if clen is None or len(rest) < clen:
                    break
                body = rest[:clen]
                buf = rest[clen:]
                try:
                    msg = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if msg.get("method") == "textDocument/publishDiagnostics":
                    params = msg.get("params", {})
                    uri = params.get("uri")
                    if uri:
                        diags[uri] = params.get("diagnostics", [])
                        if expected_uris and expected_uris.issubset(diags.keys()):
                            settled_at = time.monotonic() + settle
        return diags

    try:
        send(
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
            }
        )
        drain(None, 2.0, settle=0.2)
        send({"jsonrpc": "2.0", "method": "initialized", "params": {}})  # uk-compat
        drain(None, 1.5, settle=0.2)
        opened_uris: set[str] = set()
        for path in files:
            uri = path.resolve().as_uri()
            opened_uris.add(uri)
            send(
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
                }
            )
        diags_by_uri = drain(opened_uris, 8.0, settle=0.8)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)

    errors: list[str] = []
    for uri, ds in sorted(diags_by_uri.items()):
        for d in ds:
            sev = int(d.get("severity", 4))
            if sev <= 3:
                ln = int(d.get("range", {}).get("start", {}).get("line", 0)) + 1
                errors.append(f"sysml-v2-lsp: {uri}:{ln} [sev={sev}] {d.get('code', '')} {d.get('message', '')}")
    return errors, len(opened_uris)
