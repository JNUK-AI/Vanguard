"""ASD-STE100, British English, and metric SI unit checker for docs, models, and source code."""

from __future__ import annotations

import io
import json
import pathlib
import re
import sys
import tokenize
import xml.etree.ElementTree as ET

from .config import VANGUARD_ROOT, VanguardConfig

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

# Exact lowercase American -> British English spelling map (rigorous intentionally omitted).
US_TO_UK_SPELLING: dict[str, str] = {
    "analyze": "analyse", "analyzes": "analyses", "analyzed": "analysed",  # uk-compat
    "analyzing": "analysing", "analyzer": "analyser", "analyzers": "analysers",  # uk-compat
    "artifact": "artefact", "artifacts": "artefacts",  # uk-compat
    "authorize": "authorise", "authorizes": "authorises", "authorized": "authorised",  # uk-compat
    "authorizing": "authorising", "authorization": "authorisation",  # uk-compat
    "unauthorized": "unauthorised",  # uk-compat
    "behavior": "behaviour", "behaviors": "behaviours", "behavioral": "behavioural",  # uk-compat
    "canceled": "cancelled", "canceling": "cancelling",  # uk-compat
    "catalog": "catalogue", "catalogs": "catalogues", "cataloged": "catalogued",  # uk-compat
    "categorize": "categorise", "categorizes": "categorises", "categorized": "categorised",  # uk-compat
    "categorizing": "categorising", "categorization": "categorisation",  # uk-compat
    "center": "centre", "centers": "centres", "centered": "centred", "centering": "centring",  # uk-compat
    "centralize": "centralise", "centralizes": "centralises", "centralized": "centralised",  # uk-compat
    "centralizing": "centralising",  # uk-compat
    "color": "colour", "colors": "colours", "colored": "coloured", "coloring": "colouring",  # uk-compat
    "customize": "customise", "customizes": "customises", "customized": "customised",  # uk-compat
    "customizing": "customising", "customization": "customisation", "customizations": "customisations",  # uk-compat
    "defense": "defence", "defenses": "defences",  # uk-compat
    "dialog": "dialogue", "dialogs": "dialogues",  # uk-compat
    "favor": "favour", "favors": "favours", "favored": "favoured", "favoring": "favouring",  # uk-compat
    "favorable": "favourable",  # uk-compat
    "finalize": "finalise", "finalizes": "finalises", "finalized": "finalised", "finalizing": "finalising",  # uk-compat
    "gray": "grey",  # uk-compat
    "honor": "honour", "honors": "honours", "honored": "honoured", "honoring": "honouring",  # uk-compat
    "initialize": "initialise", "initializes": "initialises", "initialized": "initialised",  # uk-compat
    "initializing": "initialising", "initializer": "initialiser", "initialization": "initialisation",  # uk-compat
    "labeled": "labelled", "labeling": "labelling",  # uk-compat
    "labor": "labour", "labors": "labours",  # uk-compat
    "localize": "localise", "localizes": "localises", "localized": "localised",  # uk-compat
    "localizing": "localising", "localization": "localisation",  # uk-compat
    "maximize": "maximise", "maximizes": "maximises", "maximized": "maximised", "maximizing": "maximising",  # uk-compat
    "minimize": "minimise", "minimizes": "minimises", "minimized": "minimised", "minimizing": "minimising",  # uk-compat
    "modeled": "modelled", "modeling": "modelling", "modeler": "modeller",  # uk-compat
    "neighbor": "neighbour", "neighbors": "neighbours",  # uk-compat
    "normalize": "normalise", "normalizes": "normalises", "normalized": "normalised",  # uk-compat
    "normalizing": "normalising", "normalization": "normalisation",  # uk-compat
    "offense": "offence", "offenses": "offences",  # uk-compat
    "optimize": "optimise", "optimizes": "optimises", "optimized": "optimised",  # uk-compat
    "optimizing": "optimising", "optimization": "optimisation", "optimizations": "optimisations",  # uk-compat
    "organize": "organise", "organizes": "organises", "organized": "organised",  # uk-compat
    "organizing": "organising", "organization": "organisation",  # uk-compat
    "prioritize": "prioritise", "prioritizes": "prioritises", "prioritized": "prioritised",  # uk-compat
    "prioritizing": "prioritising",  # uk-compat
    "recognize": "recognise", "recognizes": "recognises", "recognized": "recognised",  # uk-compat
    "recognizing": "recognising",  # uk-compat
    "rigor": "rigour", "rigors": "rigours",  # uk-compat
    "sanitize": "sanitise", "sanitizes": "sanitises", "sanitized": "sanitised",  # uk-compat
    "sanitizing": "sanitising", "sanitizer": "sanitiser", "sanitizers": "sanitisers",  # uk-compat
    "serialize": "serialise", "serializes": "serialises", "serialized": "serialised",  # uk-compat
    "serializing": "serialising", "serialization": "serialisation",  # uk-compat
    "signaled": "signalled", "signaling": "signalling",  # uk-compat
    "specialize": "specialise", "specializes": "specialises", "specialized": "specialised",  # uk-compat
    "specializing": "specialising", "specialization": "specialisation",  # uk-compat
    "standardize": "standardise", "standardizes": "standardises", "standardized": "standardised",  # uk-compat
    "standardizing": "standardising", "standardization": "standardisation",  # uk-compat
    "summarize": "summarise", "summarizes": "summarises", "summarized": "summarised",  # uk-compat
    "summarizing": "summarising",  # uk-compat
    "synchronize": "synchronise", "synchronizes": "synchronises", "synchronized": "synchronised",  # uk-compat
    "synchronizing": "synchronising", "synchronization": "synchronisation",  # uk-compat
    "tokenize": "tokenise", "tokenizes": "tokenises", "tokenized": "tokenised",  # uk-compat
    "tokenizing": "tokenising", "tokenizer": "tokeniser", "tokenizers": "tokenisers",  # uk-compat
    "traveled": "travelled", "traveling": "travelling",  # uk-compat
    "utilize": "utilise", "utilizes": "utilises", "utilized": "utilised", "utilizing": "utilising",  # uk-compat
}

UK_COMPAT_MARKER = "uk-compat"
UK_EXEMPT_TOKENS = {
    "fsanitize",
    "addresssanitizer",  # uk-compat
    "undefinedbehaviorsanitizer",  # uk-compat
    "leaksanitizer",  # uk-compat
    "threadsanitizer",  # uk-compat
    "classtemplatespecializationdecl",  # uk-compat
    "no_color",  # uk-compat
    "syside_license_key",  # uk-compat
    "syside_license_file",  # uk-compat
    "find_program",
    "uk-compat",
}

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_ANSI_ESC_RE = re.compile(r"(?:\x1b|\\x1b)\[[0-9;]*[A-Za-z]")
_HEX_LITERAL_RE = re.compile(r"\b0x[0-9A-Fa-f]+\b")
_CAMEL_BOUNDARY_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_INLINE_CODE_RE = re.compile(r"`[^`]*`")
_SYSML_DOC_RE = re.compile(r"doc\s*/\*(.*?)\*/", re.DOTALL)
_SYSML_LINE_COMMENT_RE = re.compile(r"//[^\n]*")
_SYSML_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)

SI_COMPAT_MARKER = "si-compat"

NON_METRIC_TO_SI: dict[str, str] = {
    "inch": "mm or m", "inches": "mm or m",  # si-compat
    "feet": "m", "yards": "m", "miles": "km or m",  # si-compat
    "furlong": "m", "furlongs": "m", "fathom": "m", "fathoms": "m",  # si-compat
    "pounds": "kg", "lbs": "kg", "lbm": "kg", "lbf": "N",  # si-compat
    "ounce": "g or kg", "ounces": "g or kg",  # si-compat
    "ftlb": "N*m", "inlb": "N*m",  # si-compat
    "psi": "Pa or kPa", "psia": "Pa or kPa", "psig": "Pa or kPa",  # si-compat
    "ksi": "MPa", "inhg": "Pa",  # si-compat
    "gallon": "m^3 or L", "gallons": "m^3 or L",  # si-compat
    "quart": "m^3 or L", "quarts": "m^3 or L",  # si-compat
    "pint": "m^3 or L", "pints": "m^3 or L",  # si-compat
    "acres": "m^2", "sqft": "m^2", "sqin": "mm^2", "cuft": "m^3", "cuin": "cm^3",  # si-compat
    "mph": "m/s", "knots": "m/s", "horsepower": "W or kW",  # si-compat
    "btu": "J or kJ", "btus": "J or kJ",  # si-compat
    "fahrenheit": "K or degC", "rankine": "K",  # si-compat
    "uscustomaryunits": "SI", "imperialunits": "SI",  # si-compat
}

NON_SI_TO_SI: dict[str, str] = {
    "erg": "J", "ergs": "J", "dyne": "N", "dynes": "N",  # si-compat
    "calorie": "J or kJ", "calories": "J or kJ", "kcal": "kJ",  # si-compat
    "poise": "Pa*s", "centipoise": "mPa*s",  # si-compat
    "stokes": "m^2/s", "centistokes": "mm^2/s",  # si-compat
    "gauss": "T", "oersted": "A/m", "oersteds": "A/m",  # si-compat
    "maxwell": "Wb", "maxwells": "Wb",  # si-compat
    "angstrom": "nm", "angstroms": "nm", "micron": "um", "microns": "um",  # si-compat
    "torr": "Pa", "mmhg": "Pa", "cmhg": "Pa",  # si-compat
    "kilopond": "N", "kgf": "N",  # si-compat
    "curie": "Bq", "curies": "Bq", "roentgen": "C/kg", "roentgens": "C/kg",  # si-compat
    "kib": "kB", "kibibyte": "kB", "kibibytes": "kB",  # si-compat
    "mib": "MB", "mebibyte": "MB", "mebibytes": "MB",  # si-compat
    "gib": "GB", "gibibyte": "GB", "gibibytes": "GB",  # si-compat
    "tib": "TB", "tebibyte": "TB", "tebibytes": "TB",  # si-compat
}

_NUMERIC_IMPERIAL_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:\s*|-)(?:ft|yd|yds|mi|nmi|lb|oz|gal|qt|pt|fl\s*oz|bbl|kip|kips|"  # si-compat
    r"slug|slugs|stone|stones|ton|tons|acre|foot|yard|mile|pound|knot|kt|kts|hp|mil|mils|ft/s|in/s)\b"  # si-compat
    r"|\d+(?:\.\d+)?\s*(?:\u00b0\s*[FR]\b|deg\s*[FR]\b)",  # si-compat
    re.IGNORECASE,
)
_NUMERIC_NON_SI_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:cal|atm|atmospheres?|bar|mbar|millibars?|rads?|rems?)\b"  # si-compat
    r"|\d+(?:\.\d+)?\s*[\u00c5\u212b]",  # si-compat
    re.IGNORECASE,
)
_NUMERIC_INFORMAL_SI_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:sec|secs|mins|hr|hrs|cc|mps|kph|kmh|sqm|cum)\b",  # si-compat
    re.IGNORECASE,
)
_ID_INFORMAL_TIME_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_(?:sec|secs|hrs|mins)\b")  # si-compat
_BAD_KILO_PREFIX_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:KB|KM|KG|KHZ|KPA|KW|KJ|KV|KA)\b")  # si-compat
_UNSPACED_SI_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:ms|ns|\u00b5s|kB|MB|GB|TB|Hz|kHz|MHz|GHz|Pa|kPa|MPa|GPa|kJ|MJ|kW|MW|mV|kV|mA|mm|cm|km|mg|kg)\b"  # si-compat
)
_UNSPACED_SECONDS_RE = re.compile(r"(?<![A-Za-z0-9_.%])(\d+(?:\.\d+)?)s\b")  # si-compat
_FSTRING_UNSPACED_S_RE = re.compile(r"\}s\b")  # si-compat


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
    file_rel: str,
    line_no: int,
    raw_line: str,
    allowlist: set[str],
    defined: set[str],
    project_ids: set[str],
    violations: list[str],
) -> None:
    """Check one prose line for unexpanded uppercase acronyms.

    @satisfies REQ-VG-008-01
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


def _check_british_english_text(
    file_rel: str,
    line_no: int,
    text: str,
    violations: list[str],
    *,
    exempt_tokens: set[str] | None = None,
    split_identifiers: bool = True,
) -> int:
    """Check one text fragment for American English spellings outside exempt tokens.

    @satisfies REQ-VG-008-02
    """
    if UK_COMPAT_MARKER in text:
        return 0
    exempt = UK_EXEMPT_TOKENS if exempt_tokens is None else (UK_EXEMPT_TOKENS | exempt_tokens)
    scrubbed = _URL_RE.sub(" ", text)
    scrubbed = re.sub(r"-fsanitize(?:=[A-Za-z0-9_,+-]+)?", " ", scrubbed)
    scrubbed = re.sub(r"\[[^\]]+\]\([^)]+\)", lambda m: m.group(0).split("](")[0][1:], scrubbed)
    checked = 0
    for match in _WORD_RE.finditer(scrubbed):
        raw_tok = match.group(0)
        if raw_tok.lower() in exempt:
            continue
        if split_identifiers:
            parts = [p for p in raw_tok.split("_") if p]
            subwords: list[str] = []
            for part in parts:
                subwords.extend(_CAMEL_BOUNDARY_RE.split(part))
        else:
            subwords = [raw_tok]
        for sub in subwords:
            low = sub.lower()
            if not low or low in exempt:
                continue
            checked += 1
            expected = US_TO_UK_SPELLING.get(low)
            if expected is not None:
                violations.append(
                    f"{file_rel}:{line_no}: british-english ('{sub}' -> '{expected}'): {text.strip()[:120]}"
                )
    return checked


def check_british_english(
    file_rel: str,
    text: str,
    *,
    kind: str = "prose",
    exempt_tokens: set[str] | None = None,
) -> list[str]:
    """Check a Markdown, SysML, Python, or plain text document for British English spelling.

    @satisfies REQ-VG-008-02
    """
    violations: list[str] = []
    if kind == "python":
        raw_lines = text.splitlines()
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        for idx, tok in enumerate(tokens):
            line_no = tok.start[0]
            if line_no - 1 < len(raw_lines) and UK_COMPAT_MARKER in raw_lines[line_no - 1]:
                continue
            if tok.type == tokenize.NAME:
                next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None
                if tok.string.lower() == "tokenize" and (  # uk-compat
                    tok.start[1] == 0
                    or "import" in raw_lines[line_no - 1]
                    or (next_tok is not None and next_tok.string == ".")
                ):
                    continue
                _check_british_english_text(
                    file_rel,
                    line_no,
                    tok.string,
                    violations,
                    exempt_tokens=exempt_tokens,
                    split_identifiers=True,
                )
            elif tok.type in (tokenize.COMMENT, tokenize.STRING):
                for offset, part in enumerate(tok.string.splitlines()):
                    part_line = line_no + offset
                    if part_line - 1 < len(raw_lines) and UK_COMPAT_MARKER in raw_lines[part_line - 1]:
                        continue
                    _check_british_english_text(
                        file_rel,
                        part_line,
                        part,
                        violations,
                        exempt_tokens=exempt_tokens,
                        split_identifiers=True,
                    )
        return violations

    if kind == "markdown":
        in_fence = False
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or UK_COMPAT_MARKER in line:
                continue
            prose_line = _INLINE_CODE_RE.sub(" ", line)
            _check_british_english_text(
                file_rel, idx, prose_line, violations, exempt_tokens=exempt_tokens, split_identifiers=True
            )
        return violations

    if kind == "sysml":
        sysml_exempt = (exempt_tokens or set()) | {"specializes"}  # uk-compat
        for idx, line in enumerate(text.splitlines(), start=1):
            if UK_COMPAT_MARKER in line:
                continue
            scrubbed = _URL_RE.sub(" ", line)
            _check_british_english_text(
                file_rel, idx, scrubbed, violations, exempt_tokens=sysml_exempt, split_identifiers=True
            )
        return violations

    for idx, line in enumerate(text.splitlines(), start=1):
        if UK_COMPAT_MARKER in line:
            continue
        _check_british_english_text(
            file_rel, idx, line, violations, exempt_tokens=exempt_tokens, split_identifiers=True
        )
    return violations


def _check_metric_si_text(
    file_rel: str,
    line_no: int,
    text: str,
    violations: list[str],
    *,
    exempt_tokens: set[str] | None = None,
    check_fstring_braces: bool = False,
) -> int:
    """Check one text fragment for non-metric, non-SI, and malformed SI unit expressions.

    @satisfies REQ-VG-008-02
    """
    if SI_COMPAT_MARKER in text:
        return 0
    exempt = set() if exempt_tokens is None else {t.lower() for t in exempt_tokens}
    scrubbed = _URL_RE.sub(" ", text)
    scrubbed = _ANSI_ESC_RE.sub(" ", scrubbed)
    scrubbed = _HEX_LITERAL_RE.sub(" ", scrubbed)
    scrubbed = re.sub(r"\[[^\]]+\]\([^)]+\)", lambda m: m.group(0).split("](")[0][1:], scrubbed)
    snippet = text.strip()[:120]
    checked = 0

    for match in _WORD_RE.finditer(scrubbed):
        raw_tok = match.group(0)
        raw_low = raw_tok.lower()
        if raw_low in exempt:
            continue
        if raw_low in NON_METRIC_TO_SI:
            checked += 1
            violations.append(
                f"{file_rel}:{line_no}: non-metric-unit ('{raw_tok}' -> '{NON_METRIC_TO_SI[raw_low]}'): {snippet}"
            )
            continue
        if raw_low in NON_SI_TO_SI:
            checked += 1
            violations.append(
                f"{file_rel}:{line_no}: non-si-unit ('{raw_tok}' -> '{NON_SI_TO_SI[raw_low]}'): {snippet}"
            )
            continue
        parts = [p for p in raw_tok.split("_") if p]
        for part in parts:
            part_low = part.lower()
            if part_low in exempt:
                continue
            if part_low in NON_METRIC_TO_SI:
                checked += 1
                violations.append(
                    f"{file_rel}:{line_no}: non-metric-unit ('{part}' -> '{NON_METRIC_TO_SI[part_low]}'): {snippet}"
                )
                continue
            if part_low in NON_SI_TO_SI:
                checked += 1
                violations.append(
                    f"{file_rel}:{line_no}: non-si-unit ('{part}' -> '{NON_SI_TO_SI[part_low]}'): {snippet}"
                )
                continue
            for sub in _CAMEL_BOUNDARY_RE.split(part):
                low = sub.lower()
                if not low or low in exempt:
                    continue
                checked += 1
                if low in NON_METRIC_TO_SI:
                    violations.append(
                        f"{file_rel}:{line_no}: non-metric-unit ('{sub}' -> '{NON_METRIC_TO_SI[low]}'): {snippet}"
                    )
                elif low in NON_SI_TO_SI:
                    violations.append(
                        f"{file_rel}:{line_no}: non-si-unit ('{sub}' -> '{NON_SI_TO_SI[low]}'): {snippet}"
                    )

    for match in _ID_INFORMAL_TIME_RE.finditer(scrubbed):
        tok = match.group(0)
        if tok.lower() in exempt:
            continue
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-symbol ('{tok}' -> use '_s', '_h', or '_min'): {snippet}"  # si-compat
        )

    for match in _NUMERIC_IMPERIAL_RE.finditer(scrubbed):
        tok = match.group(0)
        checked += 1
        violations.append(f"{file_rel}:{line_no}: non-metric-unit ('{tok}'): {snippet}")

    for match in _NUMERIC_NON_SI_RE.finditer(scrubbed):
        tok = match.group(0)
        checked += 1
        violations.append(f"{file_rel}:{line_no}: non-si-unit ('{tok}'): {snippet}")

    for match in _NUMERIC_INFORMAL_SI_RE.finditer(scrubbed):
        tok = match.group(0)
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-symbol ('{tok}' -> use SI symbols 's', 'min', 'h', 'm/s'): {snippet}"
        )

    for match in _BAD_KILO_PREFIX_RE.finditer(scrubbed):
        tok = match.group(0)
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-prefix-case ('{tok}' -> use lowercase 'k' prefix): {snippet}"
        )

    for match in _UNSPACED_SI_RE.finditer(scrubbed):
        tok = match.group(0)
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-spacing ('{tok}' -> insert space before SI unit): {snippet}"
        )

    for match in _UNSPACED_SECONDS_RE.finditer(scrubbed):
        num = match.group(1)
        if re.fullmatch(r"(?:1[89]|20)\d{2}|[01]", num):
            continue
        tok = match.group(0)
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-spacing ('{tok}' -> '{num} s'): {snippet}"
        )

    if check_fstring_braces and _FSTRING_UNSPACED_S_RE.search(scrubbed):
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-spacing ('}}s' -> '}} s'): {snippet}"  # si-compat
        )
    return checked


def check_metric_si_units(
    file_rel: str,
    text: str,
    *,
    kind: str = "prose",
    exempt_tokens: set[str] | None = None,
) -> list[str]:
    """Check Markdown, SysML, Python, or plain text for metric and SI unit compliance.

    @satisfies REQ-VG-008-02
    """
    violations: list[str] = []
    if kind == "python":
        raw_lines = text.splitlines()
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        fstring_middle = getattr(tokenize, "FSTRING_MIDDLE", None)  # uk-compat
        for idx, tok in enumerate(tokens):
            line_no = tok.start[0]
            if line_no - 1 < len(raw_lines) and SI_COMPAT_MARKER in raw_lines[line_no - 1]:
                continue
            if tok.type == tokenize.NAME:
                _check_metric_si_text(
                    file_rel, line_no, tok.string, violations, exempt_tokens=exempt_tokens
                )
            elif tok.type in (tokenize.COMMENT, tokenize.STRING):
                is_fstr = tok.type == tokenize.STRING and tok.string.lstrip().lower().startswith(("f'", 'f"', "rf'", 'rf"', "fr'", 'fr"'))
                for offset, part in enumerate(tok.string.splitlines()):
                    part_line = line_no + offset
                    if part_line - 1 < len(raw_lines) and SI_COMPAT_MARKER in raw_lines[part_line - 1]:
                        continue
                    _check_metric_si_text(
                        file_rel,
                        part_line,
                        part,
                        violations,
                        exempt_tokens=exempt_tokens,
                        check_fstring_braces=is_fstr,
                    )
            elif fstring_middle is not None and tok.type == fstring_middle:
                prev_tok = tokens[idx - 1] if idx > 0 else None
                for offset, part in enumerate(tok.string.splitlines()):
                    part_line = line_no + offset
                    if part_line - 1 < len(raw_lines) and SI_COMPAT_MARKER in raw_lines[part_line - 1]:
                        continue
                    if offset == 0 and prev_tok is not None and prev_tok.string == "}" and re.match(r"s\b", part):
                        violations.append(
                            f"{file_rel}:{part_line}: si-unit-spacing ('}}s' -> '}} s'): {part.strip()[:120]}"  # si-compat
                        )
                    _check_metric_si_text(
                        file_rel, part_line, part, violations, exempt_tokens=exempt_tokens
                    )
        return violations

    if kind == "markdown":
        in_fence = False
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or SI_COMPAT_MARKER in line:
                continue
            prose_line = _INLINE_CODE_RE.sub(" ", line)
            _check_metric_si_text(
                file_rel, idx, prose_line, violations, exempt_tokens=exempt_tokens
            )
        return violations

    for idx, line in enumerate(text.splitlines(), start=1):
        if SI_COMPAT_MARKER in line:
            continue
        _check_metric_si_text(file_rel, idx, line, violations, exempt_tokens=exempt_tokens)
    return violations


def _check_markdown_file(
    path: pathlib.Path,
    root: pathlib.Path,
    allowlist: set[str],
    project_ids: set[str],
    violations: list[str],
    *,
    enforce_uk: bool = True,
    uk_exempt: set[str] | None = None,
    enforce_si: bool = True,
    si_exempt: set[str] | None = None,
) -> int:
    """Validate one Markdown file against ASD-STE100, British English, and metric SI rules.

    @satisfies REQ-VG-008-03
    """
    rel = str(path.relative_to(root))
    raw_text = path.read_text(encoding="utf-8")
    lines = raw_text.splitlines()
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
    if enforce_uk:
        violations.extend(check_british_english(rel, raw_text, kind="markdown", exempt_tokens=uk_exempt))
    if enforce_si:
        violations.extend(check_metric_si_units(rel, raw_text, kind="markdown", exempt_tokens=si_exempt))
    return sentences_checked


def _check_cpp_file(
    path: pathlib.Path,
    root: pathlib.Path,
    allowlist: set[str],
    project_ids: set[str],
    violations: list[str],
    *,
    enforce_uk: bool = True,
    uk_exempt: set[str] | None = None,
    enforce_si: bool = True,
    si_exempt: set[str] | None = None,
) -> int:
    """Validate C++ triple-slash comments against ASD-STE100, British English, and metric SI rules.

    @satisfies REQ-VG-008-03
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
        if re.match(r"^@satisfies\b", text):
            continue
        text = re.sub(r"^@(?:brief|return)\s*", "", text)
        text = re.sub(r"^@(?:param|tparam)\s+\S+\s*", "", text)
        if not text:
            continue
        _check_line_acronyms(rel, idx, text, allowlist, defined, project_ids, violations)
        for s in _split_sentences(text):
            sentences_checked += 1
            _check_sentence(rel, idx, s, False, violations)
        if enforce_uk:
            _check_british_english_text(rel, idx, text, violations, exempt_tokens=uk_exempt)
        if enforce_si:
            _check_metric_si_text(rel, idx, text, violations, exempt_tokens=si_exempt)
    return sentences_checked


def _extract_xml_prose(elem: ET.Element) -> str:
    """Extract readable prose text from a Doxygen XML element.

    @satisfies REQ-VG-008-03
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

    @satisfies REQ-VG-008-03
    """
    cleaned = re.sub(r"\[[^\]]+\]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned) if s.strip()]


def _check_issue9_sentence(origin: str, sentence: str, violations: list[str]) -> None:
    """Validate one sentence against ASD-STE100 Issue 9 rules.

    @satisfies REQ-VG-008-03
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
    """Run ASD-STE100 Issue 9 and optional British English checks over Doxygen XML and diagnostics.

    @satisfies REQ-VG-008-03
    """
    root = config.source_root
    ste_cfg = config.ste100
    enforce_uk = bool(ste_cfg.get("enforce_british_english", True))
    uk_exempt = {str(x).lower() for x in ste_cfg.get("british_english_allowlist", [])}
    enforce_si = bool(ste_cfg.get("enforce_metric_si_units", True))
    si_exempt = {str(x).lower() for x in ste_cfg.get("si_units_allowlist", [])}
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
                if enforce_uk:
                    _check_british_english_text(xf.name, 0, s, violations, exempt_tokens=uk_exempt)
                if enforce_si:
                    _check_metric_si_text(xf.name, 0, s, violations, exempt_tokens=si_exempt)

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
                if enforce_uk:
                    _check_british_english_text(
                        f"{diag_path.name} diagnostic", 0, s, violations, exempt_tokens=uk_exempt
                    )
                if enforce_si:
                    _check_metric_si_text(
                        f"{diag_path.name} diagnostic", 0, s, violations, exempt_tokens=si_exempt
                    )
        diag_count += len(strings)

    print(
        f"STE100 lint summary: xml_files={len(xml_files)}, "
        f"descriptions={desc_count}, diagnostics={diag_count}, "
        f"violations={len(violations)}"
    )
    for item in violations:
        print(f"  [STE100 VIOLATION] {item}", file=sys.stderr)
    return 1 if violations else 0


def _iter_uk_targets(root: pathlib.Path, entries: list[str], suffixes: set[str]) -> list[pathlib.Path]:
    """Collect files matching suffixes from configured directory or single-file entries.

    @satisfies REQ-VG-008-02
    """
    seen: set[pathlib.Path] = set()
    files: list[pathlib.Path] = []
    for entry in entries:
        base = root / entry
        if not base.exists():
            continue
        if base.is_file():
            if (not suffixes or base.suffix in suffixes) and base not in seen:
                seen.add(base)
                files.append(base)
            continue
        for candidate in sorted(base.rglob("*")):
            if not candidate.is_file():
                continue
            if "__pycache__" in candidate.parts:
                continue
            if (not suffixes or candidate.suffix in suffixes) and candidate not in seen:
                seen.add(candidate)
                files.append(candidate)
    return files


def run_ste100_check(
    config: VanguardConfig,
    build_dir: pathlib.Path | None = None,
    doxygen_xml_dir: pathlib.Path | None = None,
) -> int:
    """Run ASD-STE100 and British English checks across configured repository files.

    @satisfies REQ-VG-008-03
    """
    ste_cfg = config.ste100
    if str(ste_cfg.get("mode", "markdown_comments")) == "doxygen_xml":
        return _run_doxygen_xml_ste100(config, build_dir, doxygen_xml_dir)

    root = config.source_root
    allowlist = load_allowlist(config)
    project_ids = set(str(x) for x in ste_cfg.get("project_identifiers", []))
    enforce_uk = bool(ste_cfg.get("enforce_british_english", True))
    uk_exempt = {str(x).lower() for x in ste_cfg.get("british_english_allowlist", [])}
    enforce_si = bool(ste_cfg.get("enforce_metric_si_units", True))
    si_exempt = {str(x).lower() for x in ste_cfg.get("si_units_allowlist", [])}
    violations: list[str] = []
    files_checked = 0
    sentences_checked = 0

    for doc_rel in ste_cfg.get("markdown_files", []):
        doc_path = root / doc_rel
        if doc_path.exists():
            files_checked += 1
            sentences_checked += _check_markdown_file(
                doc_path,
                root,
                allowlist,
                project_ids,
                violations,
                enforce_uk=enforce_uk,
                uk_exempt=uk_exempt,
                enforce_si=enforce_si,
                si_exempt=si_exempt,
            )

    for dir_rel in ste_cfg.get("markdown_dirs", []):
        base = root / dir_rel
        if base.exists():
            for md in sorted(base.rglob("*.md")):
                files_checked += 1
                sentences_checked += _check_markdown_file(
                    md,
                    root,
                    allowlist,
                    project_ids,
                    violations,
                    enforce_uk=enforce_uk,
                    uk_exempt=uk_exempt,
                    enforce_si=enforce_si,
                    si_exempt=si_exempt,
                )

    for entry in ste_cfg.get("comment_targets", []):
        base = root / entry["dir"]
        if not base.exists():
            continue
        for ext in entry.get("extensions", [".hpp", ".cpp"]):
            glob_pat = f"*{ext}" if ext.startswith(".") else ext
            for cpp in sorted(base.rglob(glob_pat)):
                files_checked += 1
                sentences_checked += _check_cpp_file(
                    cpp,
                    root,
                    allowlist,
                    project_ids,
                    violations,
                    enforce_uk=enforce_uk,
                    uk_exempt=uk_exempt,
                    enforce_si=enforce_si,
                    si_exempt=si_exempt,
                )

    if enforce_uk or enforce_si:
        for sysml_path in _iter_uk_targets(root, list(ste_cfg.get("sysml_doc_roots", [])), {".sysml"}):
            rel = sysml_path.relative_to(root).as_posix()
            files_checked += 1
            content = sysml_path.read_text(encoding="utf-8")
            if enforce_uk:
                violations.extend(
                    check_british_english(rel, content, kind="sysml", exempt_tokens=uk_exempt)
                )
            if enforce_si:
                violations.extend(
                    check_metric_si_units(rel, content, kind="sysml", exempt_tokens=si_exempt)
                )
        for py_path in _iter_uk_targets(root, list(ste_cfg.get("python_roots", [])), {".py"}):
            rel = py_path.relative_to(root).as_posix()
            files_checked += 1
            try:
                content = py_path.read_text(encoding="utf-8")
                if enforce_uk:
                    violations.extend(
                        check_british_english(rel, content, kind="python", exempt_tokens=uk_exempt)
                    )
                if enforce_si:
                    violations.extend(
                        check_metric_si_units(rel, content, kind="python", exempt_tokens=si_exempt)
                    )
            except (OSError, tokenize.TokenError) as exc:
                violations.append(f"{rel}:1: style-scan-error: {exc}")
        for extra_path in _iter_uk_targets(root, list(ste_cfg.get("extra_text_files", [])), set()):
            rel = extra_path.relative_to(root).as_posix()
            files_checked += 1
            content = extra_path.read_text(encoding="utf-8")
            if enforce_uk:
                violations.extend(
                    check_british_english(rel, content, kind="prose", exempt_tokens=uk_exempt)
                )
            if enforce_si:
                violations.extend(
                    check_metric_si_units(rel, content, kind="prose", exempt_tokens=si_exempt)
                )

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
                        if enforce_uk:
                            _check_british_english_text(xf.name, 0, s, violations, exempt_tokens=uk_exempt)
                        if enforce_si:
                            _check_metric_si_text(xf.name, 0, s, violations, exempt_tokens=si_exempt)

    if violations:
        print("ASD-STE100 / British English / SI unit violations found:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print(f"ASD-STE100 check passed ({files_checked} files, {sentences_checked} sentences checked).")
    return 0
