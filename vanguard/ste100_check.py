"""ASD-STE100 style checker for Markdown, C++ /// comments, and optional Doxygen XML."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

from .config import VANGUARD_ROOT, VanguardConfig

FORBIDDEN_MODALS = re.compile(r"\b(should|might|could|may)\b", re.IGNORECASE)
FORBIDDEN_LATIN = re.compile(r"\b(e\.g\.|i\.e\.|etc\.)", re.IGNORECASE)
FORBIDDEN_PASSIVE = re.compile(
    r"\b((?:has|have|had)\s+been|(?:is|are|was|were)\s+being|(?:be|been)\s+[a-z]+ed)\b",
    re.IGNORECASE,
)
FORBIDDEN_WORDS = re.compile(
    r"\b(utilize|utilizes|utilized|commence|commences|terminate|terminates|"
    r"ensure|ensures|facilitate|facilitates|leverage|leverages|subsequently|"
    r"additionally|furthermore|nevertheless|however|in\s+order\s+to|prior\s+to)\b",
    re.IGNORECASE,
)
PARENTHETICAL_DEF = re.compile(r"\((?:`?#?)([A-Z][A-Z0-9-]{1,11}s?)(?:`?)(?:,\s*[^)]*)?\)")
ACRONYM_TOKEN = re.compile(r"\b([A-Z][A-Z0-9]{1,7})\b")
CODE_TAGS = {"computeroutput", "programlisting", "verbatim"}

CONTRACTIONS = {
    "aren't", "can't", "couldn't", "didn't", "doesn't", "don't", "hadn't",
    "hasn't", "haven't", "he's", "isn't", "it's", "let's", "mightn't",
    "mustn't", "shan't", "she's", "shouldn't", "that's", "there's", "they're",
    "wasn't", "we're", "weren't", "what's", "who's", "won't", "wouldn't",
    "you're",
}

ISSUE9_BANNED_WORDS = {
    "utilize", "utilizes", "utilized", "utilizing",
    "perform", "performs", "performed", "performing",
    "currently", "various", "simply", "just", "easily", "please",
    "should", "might", "could", "etc", "via", "whether",
    "ensure", "ensures", "ensured", "ensuring",
    "leverage", "leverages", "leveraged", "leveraging",
    "facilitate", "facilitates", "facilitated", "facilitating",
    "handle", "handles", "handled", "handling",
    "actually", "basically", "properly", "appropriate",
    "attempt", "attempts", "attempted", "attempting",
    "obtain", "obtains", "obtained", "obtaining",
    "we", "our", "ours",
}

ISSUE9_BANNED_PHRASES = [
    r"\be\.g\.",
    r"\bi\.e\.",
    r"\betc\.",
    r"\bis\s+done\s+by\b",
    r"\bare\s+performed\s+by\b",
    r"\bwas\s+created\s+by\b",
    r"\bwill\s+be\b",
]

IMPERATIVE_VERBS = {
    "add", "allocate", "analyze", "append", "assert", "build", "check",
    "classify", "clear", "compile", "compute", "construct", "convert",
    "create", "decode", "define", "emit", "encode", "enforce", "enter",
    "evaluate", "execute", "exit", "find", "format", "generate", "get",
    "increment", "initialize", "insert", "inspect", "link", "load", "lower",
    "mangle", "map", "match", "move", "open", "parse", "pop", "print",
    "push", "read", "record", "register", "reject", "remove", "report",
    "require", "resolve", "return", "run", "scan", "select", "set", "skip",
    "solve", "sort", "start", "stop", "store", "test", "tokenize", "track",
    "translate", "update", "use", "validate", "verify", "write",
}


def _load_allowlist_file(path: pathlib.Path) -> set[str]:
    """Implement _load_allowlist_file.

    @satisfies REQ-VG-008
    """
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    tokens: set[str] = set()
    for group in data.values():
        if isinstance(group, list):
            for item in group:
                tokens.add(str(item))
    return tokens


def load_allowlist(config: VanguardConfig) -> set[str]:
    """Merge Vanguard's base acronym allowlist with the project-local override file.

    @satisfies REQ-VG-008
    """
    tokens = _load_allowlist_file(VANGUARD_ROOT / "data" / "acronym-allowlist.json")
    local_rel = config.ste100.get("acronym_allowlist")
    if local_rel:
        tokens.update(_load_allowlist_file(config.source_root / str(local_rel)))
    return tokens


def _strip_markdown_markup(text: str) -> str:
    """Implement _strip_markdown_markup.

    @satisfies REQ-VG-008
    """
    text = re.sub(r"`[^`]*`", "CODE", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return text


def _split_sentences(text: str) -> list[str]:
    """Implement _split_sentences.

    @satisfies REQ-VG-008
    """
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", text)
    parts = re.split(r"(?<=[.!?])\s+", protected.strip())
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def _register_line_definitions(line: str, defined: set[str]) -> None:
    """Implement _register_line_definitions.

    @satisfies REQ-VG-008
    """
    for match in PARENTHETICAL_DEF.finditer(line):
        raw = match.group(1)
        defined.add(raw)
        if raw.endswith("s") and len(raw) > 2:
            defined.add(raw[:-1])
        for part in raw.split("-"):
            if len(part) >= 2:
                defined.add(part)
    for m in re.finditer(r"\bMilestone\s+([1-9])\b", line):
        defined.add(f"M{m.group(1)}")


def _strip_code_and_symbols_for_acronyms(line: str) -> str:
    """Implement _strip_code_and_symbols_for_acronyms.

    @satisfies REQ-VG-008
    """
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", line)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r'"[^"]*"', " ", text)
    text = re.sub(r"\b[A-Za-z0-9_.-]+\.(?:md|hpp|cpp|S|ld|py|json|svg|efi|elf|img|toml)\b", " ", text)
    text = re.sub(r"\b[A-Z0-9]+_[A-Z0-9_]+\b", " ", text)
    text = re.sub(r"\b0x[0-9A-Fa-f]+\b", " ", text)
    return text


def _check_line_acronyms(
    file_rel: str,
    line_no: int,
    raw_line: str,
    allowlist: set[str],
    defined: set[str],
    project_ids: set[str],
    violations: list[str],
) -> None:
    """Implement _check_line_acronyms.

    @satisfies REQ-VG-008
    """
    _register_line_definitions(raw_line, defined)
    prose = _strip_code_and_symbols_for_acronyms(raw_line)
    for match in ACRONYM_TOKEN.finditer(prose):
        token = match.group(1)
        if re.fullmatch(r"[0-9]+[A-Z]+", token):
            continue
        if token in project_ids or token in allowlist or token in defined:
            continue
        violations.append(f"{file_rel}:{line_no}: unexpanded-acronym ({token}): {raw_line.strip()}")


def _check_sentence(
    file_rel: str,
    line_no: int,
    raw_sentence: str,
    is_procedural: bool,
    violations: list[str],
) -> None:
    """Implement _check_sentence.

    @satisfies REQ-VG-008
    """
    if FORBIDDEN_LATIN.search(raw_sentence):
        violations.append(f"{file_rel}:{line_no}: latin-abbrev: {raw_sentence}")
    cleaned = _strip_markdown_markup(raw_sentence)
    cleaned = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", cleaned).strip()
    if not cleaned:
        return
    words = re.findall(r"[A-Za-z0-9_'/+-]+", cleaned)
    if not words:
        return
    max_words = 20 if is_procedural else 25
    if len(words) > max_words:
        violations.append(f"{file_rel}:{line_no}: sentence-length ({len(words)}>{max_words}): {raw_sentence}")
    if FORBIDDEN_MODALS.search(cleaned):
        violations.append(f"{file_rel}:{line_no}: ambiguous-modal: {raw_sentence}")
    if FORBIDDEN_PASSIVE.search(cleaned):
        violations.append(f"{file_rel}:{line_no}: passive-auxiliary: {raw_sentence}")
    if FORBIDDEN_WORDS.search(cleaned):
        violations.append(f"{file_rel}:{line_no}: non-ste-word: {raw_sentence}")
    lowered = [w.lower() for w in words]
    if "if" in lowered and lowered.index("if") > 2:
        violations.append(f"{file_rel}:{line_no}: trailing-if-condition: {raw_sentence}")


def _check_markdown_file(
    path: pathlib.Path,
    root: pathlib.Path,
    allowlist: set[str],
    project_ids: set[str],
    violations: list[str],
) -> int:
    """Implement _check_markdown_file.

    @satisfies REQ-VG-008
    """
    rel = str(path.relative_to(root))
    lines = path.read_text(encoding="utf-8").splitlines()
    in_fence = False
    paragraph_lines: list[tuple[int, str, bool]] = []
    defined: set[str] = set()
    sentences_checked = 0

    def flush() -> None:
        nonlocal sentences_checked
        if not paragraph_lines:
            return
        start_line = paragraph_lines[0][0]
        is_proc = paragraph_lines[0][2]
        sents = _split_sentences(" ".join(item[1] for item in paragraph_lines))
        if len(sents) > 6:
            violations.append(f"{rel}:{start_line}: paragraph-length ({len(sents)}>6 sentences)")
        for s in sents:
            sentences_checked += 1
            _check_sentence(rel, start_line, s, is_proc, violations)
        paragraph_lines.clear()

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not stripped.startswith("!["):
            _check_line_acronyms(rel, idx, stripped, allowlist, defined, project_ids, violations)
        if (
            not stripped
            or stripped.startswith("#")
            or stripped.startswith("|")
            or stripped.startswith("![")
            or stripped.startswith("**Date:**")
            or stripped.startswith("**Status:**")
            or stripped.startswith("**Target:**")
        ):
            flush()
            continue
        is_bullet = bool(re.match(r"^[-*]\s+", stripped))
        is_numbered = bool(re.match(r"^\d+\.\s+", stripped))
        if is_bullet or is_numbered:
            flush()
            paragraph_lines.append((idx, stripped, is_numbered))
            flush()
            continue
        paragraph_lines.append((idx, stripped, False))
    flush()
    return sentences_checked


def _check_cpp_file(
    path: pathlib.Path,
    root: pathlib.Path,
    allowlist: set[str],
    project_ids: set[str],
    violations: list[str],
) -> int:
    """Implement _check_cpp_file.

    @satisfies REQ-VG-008
    """
    rel = str(path.relative_to(root))
    lines = path.read_text(encoding="utf-8").splitlines()
    defined: set[str] = set()
    sentences_checked = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped.startswith("///"):
            continue
        text = stripped[3:].strip()
        text = re.sub(r"^@(?:brief|return)\s*", "", text)
        text = re.sub(r"^@(?:param|tparam)\s+\S+\s*", "", text)
        if not text:
            continue
        _check_line_acronyms(rel, idx, text, allowlist, defined, project_ids, violations)
        for s in _split_sentences(text):
            sentences_checked += 1
            _check_sentence(rel, idx, s, False, violations)
    return sentences_checked


def _extract_xml_prose(elem: ET.Element) -> str:
    """Implement _extract_xml_prose.

    @satisfies REQ-VG-008
    """
    parts: list[str] = []
    if elem.tag in CODE_TAGS:
        return " code "
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        parts.append(" code " if child.tag in CODE_TAGS else _extract_xml_prose(child))
        if child.tail:
            parts.append(child.tail)
    return " ".join(parts)


def _split_issue9_sentences(text: str) -> list[str]:
    """Implement _split_issue9_sentences.

    @satisfies REQ-VG-008
    """
    cleaned = re.sub(r"\[[^\]]+\]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]


def _check_issue9_sentence(origin: str, sentence: str, violations: list[str]) -> None:
    """Implement _check_issue9_sentence.

    @satisfies REQ-VG-008
    """
    lower = sentence.lower()
    for pattern in ISSUE9_BANNED_PHRASES:
        if re.search(pattern, lower):
            violations.append(f"{origin}: banned phrase matching '{pattern}' in '{sentence}'")
    raw_tokens = re.findall(r"[A-Za-z0-9_']+", lower)
    for tok in raw_tokens:
        if tok in CONTRACTIONS:
            violations.append(f"{origin}: contraction '{tok}' in '{sentence}'")
        if tok in ISSUE9_BANNED_WORDS:
            violations.append(f"{origin}: unapproved word '{tok}' in '{sentence}'")
    words = [w for w in raw_tokens if w]
    if not words:
        return
    is_procedural = words[0] in IMPERATIVE_VERBS
    limit = 20 if is_procedural else 25
    if len(words) > limit:
        kind = "procedural" if is_procedural else "descriptive"
        violations.append(f"{origin}: {kind} sentence has {len(words)} words (max {limit}): '{sentence}'")


def _run_doxygen_xml_ste100(
    config: VanguardConfig,
    build_dir: pathlib.Path | None,
    doxygen_xml_dir: pathlib.Path | None,
) -> int:
    """Implement _run_doxygen_xml_ste100.

    @satisfies REQ-VG-008
    """
    root = config.source_root
    ste_cfg = config.ste100
    xml_dir = doxygen_xml_dir
    if xml_dir is None:
        cfg_xml = ste_cfg.get("doxygen_xml_dir")
        if cfg_xml:
            xml_dir = root / str(cfg_xml)
        elif build_dir is not None:
            xml_dir = build_dir / "docs" / "doxygen" / "xml"
    if xml_dir is None or not xml_dir.is_dir():
        print(f"Doxygen XML directory not found: {xml_dir}", file=sys.stderr)
        return 2

    violations: list[str] = []
    xml_files = sorted(xml_dir.glob("*.xml"))
    desc_count = 0
    tags = {"briefdescription", "detaileddescription", "parameterdescription"}
    for xf in xml_files:
        try:
            xml_root = ET.parse(xf).getroot()
        except ET.ParseError as exc:
            violations.append(f"{xf}: XML parse error: {exc}")
            continue
        for elem in xml_root.iter():
            if elem.tag not in tags:
                continue
            prose = _extract_xml_prose(elem).strip()
            if not prose:
                continue
            desc_count += 1
            for s in _split_issue9_sentences(prose):
                _check_issue9_sentence(xf.name, s, violations)

    diag_count = 0
    for diag_rel in ste_cfg.get("diagnostics_files", []):
        diag_path = root / str(diag_rel)
        if not diag_path.exists():
            violations.append(f"Diagnostics file not found: {diag_path}")
            continue
        strings = re.findall(r'return\s+"([^"]+)";', diag_path.read_text(encoding="utf-8"))
        for msg in strings:
            for s in _split_issue9_sentences(msg):
                _check_issue9_sentence(f"{diag_path.name} diagnostic", s, violations)
        diag_count += len(strings)

    print(
        f"STE100 lint summary: xml_files={len(xml_files)}, "
        f"descriptions={desc_count}, diagnostics={diag_count}, "
        f"violations={len(violations)}"
    )
    for item in violations:
        print(f"  [STE100 VIOLATION] {item}", file=sys.stderr)
    return 1 if violations else 0


def run_ste100_check(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    doxygen_xml_dir: pathlib.Path | None = None,
) -> int:
    """Run ASD-STE100 checks across configured Markdown, C++ comments, or Doxygen XML.

    @satisfies REQ-VG-008
    """
    ste_cfg = config.ste100
    if str(ste_cfg.get("mode", "markdown_comments")) == "doxygen_xml":
        return _run_doxygen_xml_ste100(config, build_dir, doxygen_xml_dir)

    root = config.source_root
    allowlist = load_allowlist(config)
    project_ids = set(str(x) for x in ste_cfg.get("project_identifiers", []))
    violations: list[str] = []
    files_checked = 0
    sentences_checked = 0

    for doc_rel in ste_cfg.get("markdown_files", []):
        doc_path = root / doc_rel
        if doc_path.exists():
            files_checked += 1
            sentences_checked += _check_markdown_file(doc_path, root, allowlist, project_ids, violations)

    for dir_rel in ste_cfg.get("markdown_dirs", []):
        base = root / dir_rel
        if base.exists():
            for md in sorted(base.rglob("*.md")):
                files_checked += 1
                sentences_checked += _check_markdown_file(md, root, allowlist, project_ids, violations)

    for entry in ste_cfg.get("comment_targets", []):
        base = root / entry["dir"]
        if not base.exists():
            continue
        for ext in entry.get("extensions", [".hpp", ".cpp"]):
            glob_pat = f"*{ext}" if ext.startswith(".") else ext
            for cpp in sorted(base.rglob(glob_pat)):
                files_checked += 1
                sentences_checked += _check_cpp_file(cpp, root, allowlist, project_ids, violations)

    if ste_cfg.get("check_doxygen_xml", False) and build_dir is not None:
        xml_dir = build_dir / "docs" / "doxygen" / "xml"
        if xml_dir.is_dir():
            for xf in sorted(xml_dir.glob("*.xml")):
                xml_root = ET.parse(xf).getroot()
                for elem in xml_root.iter():
                    if elem.tag not in {"briefdescription", "detaileddescription", "parameterdescription"}:
                        continue
                    prose = _extract_xml_prose(elem).strip()
                    if not prose:
                        continue
                    for s in _split_sentences(prose):
                        sentences_checked += 1
                        _check_sentence(xf.name, 0, s, False, violations)

    if violations:
        print("ASD-STE100 violations found:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print(f"ASD-STE100 check passed ({files_checked} files, {sentences_checked} sentences checked).")
    return 0
