"""ASD-STE100 sentence rules, acronym allowlists, and Doxygen XML prose scanners."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import pathlib
import re
import sys
from typing import Any
import xml.etree.ElementTree as ET

from .config import VANGUARD_ROOT, VanguardConfig
from .ste100_uk_si import _check_british_english_text, _check_metric_si_text

FORBIDDEN_MODALS = re.compile(r"\b(should|might|could|may)\b", re.IGNORECASE)


FORBIDDEN_LATIN = re.compile(r"\b(e\.g\.|i\.e\.|etc\.)", re.IGNORECASE)


FORBIDDEN_PASSIVE = re.compile(
    r"\b((?:has|have|had)\s+been|(?:is|are|was|were)\s+being|(?:be|been)\s+[a-z]+ed)\b",
    re.IGNORECASE,
)


FORBIDDEN_WORDS = re.compile(
    r"\b(utilize|utilizes|utilized|utilizing|utilise|utilises|utilised|utilising|"  # uk-compat
    r"commence|commences|terminate|terminates|"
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
    "utilize", "utilizes", "utilized", "utilizing",  # uk-compat
    "utilise", "utilises", "utilised", "utilising",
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
    "add", "allocate", "analyse", "append", "assert", "build", "categorise", "check",
    "classify", "clear", "compile", "compute", "construct", "convert",
    "create", "decode", "define", "emit", "encode", "enforce", "enter",
    "evaluate", "execute", "exit", "find", "format", "generate", "get",
    "increment", "initialise", "insert", "inspect", "link", "load", "lower",
    "mangle", "map", "match", "move", "normalise", "open", "organise", "parse", "pop", "print",
    "push", "read", "record", "register", "reject", "remove", "report",
    "require", "resolve", "return", "run", "sanitise", "scan", "select", "set", "skip",
    "solve", "sort", "start", "stop", "store", "summarise", "test", "tokenise", "track",
    "translate", "update", "use", "validate", "verify", "write",
}


_XML_PROSE_TAGS = frozenset({"briefdescription", "detaileddescription", "parameterdescription"})


@dataclass(frozen=True)
class _StyleOptions:
    """Configuration options shared across repository style file scanners.

    @satisfies REQ-VG-008-01
    """

    root: pathlib.Path
    allowlist: set[str] = field(default_factory=set)
    project_ids: set[str] = field(default_factory=set)
    enforce_uk: bool = True
    uk_exempt: set[str] = field(default_factory=set)
    enforce_si: bool = True
    si_exempt: set[str] = field(default_factory=set)


def _load_allowlist_file(path: pathlib.Path) -> set[str]:
    """Load acronym tokens from a JSON allowlist file.

    @satisfies REQ-VG-008-01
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

    @satisfies REQ-VG-008-01
    """
    tokens = _load_allowlist_file(VANGUARD_ROOT / "data" / "acronym-allowlist.json")
    local_rel = config.ste100.get("acronym_allowlist")
    if local_rel:
        tokens.update(_load_allowlist_file(config.source_root / str(local_rel)))
    return tokens


def _frontmatter_end_line(lines: list[str]) -> int:
    """Return the 1-based closing line of a leading YAML frontmatter block, or 0.

    @satisfies REQ-VG-008-01
    """
    if not lines or lines[0].strip() != "---":
        return 0
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return idx + 1
    return 0


def _strip_markdown_markup(text: str) -> str:
    """Replace inline Markdown markup so word counts inspect prose only.

    @satisfies REQ-VG-008-01
    """
    text = re.sub(r"`[^`]*`", "CODE", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return text


def _split_sentences(text: str) -> list[str]:
    """Split prose text into sentences while preserving decimal numbers.

    @satisfies REQ-VG-008-01
    """
    protected = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", text)
    parts = re.split(r"(?<=[.!?])\s+", protected.strip())
    return [p.replace("<DOT>", ".").strip() for p in parts if p.strip()]


def _register_line_definitions(line: str, defined: set[str]) -> None:
    """Record acronyms introduced in parentheses for subsequent line checks.

    @satisfies REQ-VG-008-01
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
    """Remove code spans, paths, quotes, and hex literals before acronym scanning.

    @satisfies REQ-VG-008-01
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
    location: tuple[str, int],
    raw_line: str,
    options: _StyleOptions,
    defined: set[str],
    violations: list[str],
) -> None:
    """Check one prose line for unexpanded uppercase acronyms.

    @satisfies REQ-VG-008-01
    """
    file_rel, line_no = location
    _register_line_definitions(raw_line, defined)
    prose = _strip_code_and_symbols_for_acronyms(raw_line)
    for match in ACRONYM_TOKEN.finditer(prose):
        token = match.group(1)
        if re.fullmatch(r"[0-9]+[A-Z]+", token):
            continue
        if token in options.project_ids or token in options.allowlist or token in defined:
            continue
        violations.append(f"{file_rel}:{line_no}: unexpanded-acronym ({token}): {raw_line.strip()}")


def _check_sentence(
    file_rel: str,
    line_no: int,
    raw_sentence: str,
    is_procedural: bool,
    violations: list[str],
) -> None:
    """Validate one sentence against ASD-STE100 length, modal, voice, and word rules.

    @satisfies REQ-VG-008-01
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


def _extract_xml_prose(elem: ET.Element) -> str:
    """Extract readable prose text from a Doxygen XML element.

    @satisfies REQ-VG-008-05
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
    """Split Doxygen XML or diagnostic prose into Issue 9 sentences.

    @satisfies REQ-VG-008-05
    """
    cleaned = re.sub(r"\[[^\]]+\]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]


def _check_issue9_sentence(origin: str, sentence: str, violations: list[str]) -> None:
    """Validate one sentence against ASD-STE100 Issue 9 rules.

    @satisfies REQ-VG-008-05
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


def _resolve_doxygen_xml_dir(
    config: VanguardConfig,
    build_dir: pathlib.Path | None,
    doxygen_xml_dir: pathlib.Path | None,
) -> pathlib.Path | None:
    """Resolve the Doxygen XML directory from explicit path, config, or build directory.

    @satisfies REQ-VG-008-05
    """
    if doxygen_xml_dir is not None:
        return doxygen_xml_dir
    cfg_xml = config.ste100.get("doxygen_xml_dir")
    if cfg_xml:
        return config.source_root / str(cfg_xml)
    if build_dir is not None:
        return build_dir / "docs" / "doxygen" / "xml"
    return None


def _check_issue9_prose_block(
    origin: str,
    text: str,
    options: _StyleOptions,
    violations: list[str],
) -> None:
    """Run Issue 9, British English, and metric SI checks over one prose block.

    @satisfies REQ-VG-008-05
    """
    for sentence in _split_issue9_sentences(text):
        _check_issue9_sentence(origin, sentence, violations)
        if options.enforce_uk:
            _check_british_english_text(origin, 0, sentence, violations, exempt_tokens=options.uk_exempt)
        if options.enforce_si:
            _check_metric_si_text(origin, 0, sentence, violations, exempt_tokens=options.si_exempt)


def _scan_doxygen_xml_issue9(
    xml_files: list[pathlib.Path],
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Scan Doxygen XML files for Issue 9 description violations and return description count.

    @satisfies REQ-VG-008-05
    """
    desc_count = 0
    for xf in xml_files:
        try:
            xml_root = ET.parse(xf).getroot()
        except ET.ParseError as exc:
            violations.append(f"{xf}: XML parse error: {exc}")
            continue
        for elem in xml_root.iter():
            if elem.tag not in _XML_PROSE_TAGS:
                continue
            prose = _extract_xml_prose(elem).strip()
            if not prose:
                continue
            desc_count += 1
            _check_issue9_prose_block(xf.name, prose, options, violations)
    return desc_count


def _scan_diagnostics_issue9(
    ste_cfg: dict[str, Any],
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Scan configured C++ diagnostic files for Issue 9 message violations.

    @satisfies REQ-VG-008-05
    """
    diag_count = 0
    for diag_rel in ste_cfg.get("diagnostics_files", []):
        diag_path = options.root / str(diag_rel)
        if not diag_path.exists():
            violations.append(f"Diagnostics file not found: {diag_path}")
            continue
        strings = re.findall(r'return\s+"([^"]+)";', diag_path.read_text(encoding="utf-8"))
        for msg in strings:
            _check_issue9_prose_block(f"{diag_path.name} diagnostic", msg, options, violations)
        diag_count += len(strings)
    return diag_count


def _run_doxygen_xml_ste100(
    config: VanguardConfig,
    build_dir: pathlib.Path | None,
    doxygen_xml_dir: pathlib.Path | None,
) -> int:
    """Run ASD-STE100 Issue 9 and optional British English checks over Doxygen XML and diagnostics.

    @satisfies REQ-VG-008-05
    """
    ste_cfg = config.ste100
    xml_dir = _resolve_doxygen_xml_dir(config, build_dir, doxygen_xml_dir)
    if xml_dir is None or not xml_dir.is_dir():
        print(f"Doxygen XML directory not found: {xml_dir}", file=sys.stderr)
        return 2
    options = _StyleOptions(
        root=config.source_root,
        enforce_uk=bool(ste_cfg.get("enforce_british_english", True)),
        uk_exempt={str(x).lower() for x in ste_cfg.get("british_english_allowlist", [])},
        enforce_si=bool(ste_cfg.get("enforce_metric_si_units", True)),
        si_exempt={str(x).lower() for x in ste_cfg.get("si_units_allowlist", [])},
    )
    violations: list[str] = []
    xml_files = sorted(xml_dir.glob("*.xml"))
    desc_count = _scan_doxygen_xml_issue9(xml_files, options, violations)
    diag_count = _scan_diagnostics_issue9(ste_cfg, options, violations)
    print(
        f"STE100 lint summary: xml_files={len(xml_files)}, "
        f"descriptions={desc_count}, diagnostics={diag_count}, "
        f"violations={len(violations)}"
    )
    for item in violations:
        print(f"  [STE100 VIOLATION] {item}", file=sys.stderr)
    return 1 if violations else 0


def _scan_build_doxygen_xml(
    build_dir: pathlib.Path,
    options: _StyleOptions,
    violations: list[str],
) -> int:
    """Validate Doxygen XML prose generated in a build directory and return sentence count.

    @satisfies REQ-VG-008-05
    """
    xml_dir = build_dir / "docs" / "doxygen" / "xml"
    if not xml_dir.is_dir():
        return 0
    sentences_checked = 0
    for xf in sorted(xml_dir.glob("*.xml")):
        xml_root = ET.parse(xf).getroot()
        for elem in xml_root.iter():
            if elem.tag not in _XML_PROSE_TAGS:
                continue
            prose = _extract_xml_prose(elem).strip()
            if not prose:
                continue
            for sentence in _split_sentences(prose):
                sentences_checked += 1
                _check_sentence(xf.name, 0, sentence, False, violations)
                if options.enforce_uk:
                    _check_british_english_text(xf.name, 0, sentence, violations, exempt_tokens=options.uk_exempt)
                if options.enforce_si:
                    _check_metric_si_text(xf.name, 0, sentence, violations, exempt_tokens=options.si_exempt)
    return sentences_checked

