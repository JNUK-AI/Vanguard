"""British English spelling and metric SI unit enforcement helpers."""

from __future__ import annotations

import io
import pathlib
import re
import tokenize
from typing import Any, Iterator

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


_SI_REGEX_RULES: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (_NUMERIC_IMPERIAL_RE, "non-metric-unit", ""),
    (_NUMERIC_NON_SI_RE, "non-si-unit", ""),
    (_NUMERIC_INFORMAL_SI_RE, "si-unit-symbol", " -> use SI symbols 's', 'min', 'h', 'm/s'"),
    (_BAD_KILO_PREFIX_RE, "si-prefix-case", " -> use lowercase 'k' prefix"),
    (_UNSPACED_SI_RE, "si-unit-spacing", " -> insert space before SI unit"),
)


def _scrub_si_text(text: str) -> str:
    """Strip URLs, ANSI escapes, hex literals, and Markdown link targets before SI scanning.

    @satisfies REQ-VG-008-04
    """
    scrubbed = _URL_RE.sub(" ", text)
    scrubbed = _ANSI_ESC_RE.sub(" ", scrubbed)
    scrubbed = _HEX_LITERAL_RE.sub(" ", scrubbed)
    return re.sub(r"\[[^\]]+\]\([^)]+\)", lambda m: m.group(0).split("](")[0][1:], scrubbed)


def _classify_si_word(word_low: str) -> tuple[str, str] | None:
    """Return the SI violation kind and replacement for a lowercase non-metric or non-SI word.

    @satisfies REQ-VG-008-04
    """
    if word_low in NON_METRIC_TO_SI:
        return ("non-metric-unit", NON_METRIC_TO_SI[word_low])
    if word_low in NON_SI_TO_SI:
        return ("non-si-unit", NON_SI_TO_SI[word_low])
    return None


def _check_si_word_token(
    location: tuple[str, int],
    raw_tok: str,
    exempt: set[str],
    snippet: str,
    violations: list[str],
) -> int:
    """Check one word token and its identifier subwords against non-metric and non-SI tables.

    @satisfies REQ-VG-008-04
    """
    file_rel, line_no = location
    raw_low = raw_tok.lower()
    if raw_low in exempt:
        return 0
    whole_hit = _classify_si_word(raw_low)
    if whole_hit is not None:
        violations.append(f"{file_rel}:{line_no}: {whole_hit[0]} ('{raw_tok}' -> '{whole_hit[1]}'): {snippet}")
        return 1
    checked = 0
    for part in (p for p in raw_tok.split("_") if p):
        part_low = part.lower()
        if part_low in exempt:
            continue
        part_hit = _classify_si_word(part_low)
        if part_hit is not None:
            checked += 1
            violations.append(f"{file_rel}:{line_no}: {part_hit[0]} ('{part}' -> '{part_hit[1]}'): {snippet}")
            continue
        for sub in _CAMEL_BOUNDARY_RE.split(part):
            low = sub.lower()
            if not low or low in exempt:
                continue
            checked += 1
            sub_hit = _classify_si_word(low)
            if sub_hit is not None:
                violations.append(f"{file_rel}:{line_no}: {sub_hit[0]} ('{sub}' -> '{sub_hit[1]}'): {snippet}")
    return checked


def _check_si_regex_rules(
    location: tuple[str, int],
    scrubbed: str,
    exempt: set[str],
    snippet: str,
    violations: list[str],
) -> int:
    """Run regular-expression metric and SI formatting checks on scrubbed text.

    @satisfies REQ-VG-008-04
    """
    file_rel, line_no = location
    checked = 0
    for match in _ID_INFORMAL_TIME_RE.finditer(scrubbed):
        tok = match.group(0)
        if tok.lower() in exempt:
            continue
        checked += 1
        violations.append(
            f"{file_rel}:{line_no}: si-unit-symbol ('{tok}' -> use '_s', '_h', or '_min'): {snippet}"  # si-compat
        )
    for pattern, kind, suffix in _SI_REGEX_RULES:
        for match in pattern.finditer(scrubbed):
            checked += 1
            violations.append(f"{file_rel}:{line_no}: {kind} ('{match.group(0)}'{suffix}): {snippet}")
    for match in _UNSPACED_SECONDS_RE.finditer(scrubbed):
        num = match.group(1)
        if re.fullmatch(r"(?:1[89]|20)\d{2}|[01]", num):
            continue
        checked += 1
        violations.append(f"{file_rel}:{line_no}: si-unit-spacing ('{match.group(0)}' -> '{num} s'): {snippet}")
    return checked


def _iter_token_lines(
    tok: tokenize.TokenInfo,
    raw_lines: list[str],
    marker: str,
) -> list[tuple[int, int, str]]:
    """Return non-exempt line parts of a multiline Python token as (offset, line_no, text).

    @satisfies REQ-VG-008-04
    """
    line_no = tok.start[0]
    parts: list[tuple[int, int, str]] = []
    for offset, part in enumerate(tok.string.splitlines()):
        part_line = line_no + offset
        if part_line - 1 < len(raw_lines) and marker in raw_lines[part_line - 1]:
            continue
        parts.append((offset, part_line, part))
    return parts


def _iter_markdown_prose_lines(text: str, marker: str) -> list[tuple[int, str]]:
    """Extract non-fenced, non-exempt Markdown prose lines with inline code stripped.

    @satisfies REQ-VG-008-02
    """
    results: list[tuple[int, str]] = []
    fence_state = ""
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        f_match = re.match(r"^(`{3,}|~{3,})", stripped)
        if f_match:
            tok = f_match.group(1)
            if not fence_state:
                fence_state = tok
            elif tok[0] == fence_state[0] and len(tok) >= len(fence_state) and not stripped[len(tok) :].strip():
                fence_state = ""
            continue
        if fence_state or marker in line:
            continue
        results.append((idx, _INLINE_CODE_RE.sub(" ", line)))
    return results


def _is_tokeniser_module_ref(
    tok: tokenize.TokenInfo,
    next_tok: tokenize.TokenInfo | None,
    raw_line: str,
) -> bool:
    """Return True when a Python identifier token references the standard library tokeniser module.

    @satisfies REQ-VG-008-04
    """
    if tok.string.lower() != "tokenize":  # uk-compat
        return False
    if tok.start[1] == 0 or "import" in raw_line:
        return True
    return next_tok is not None and next_tok.string == "."


def _check_british_english_python(
    file_rel: str,
    text: str,
    exempt_tokens: set[str] | None,
    violations: list[str],
) -> None:
    """Check Python identifiers, comments, and strings for British English spelling.

    @satisfies REQ-VG-008-04
    """
    raw_lines = text.splitlines()
    tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    for idx, tok in enumerate(tokens):
        line_no = tok.start[0]
        if line_no - 1 < len(raw_lines) and UK_COMPAT_MARKER in raw_lines[line_no - 1]:
            continue
        if tok.type == tokenize.NAME:
            next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None
            if _is_tokeniser_module_ref(tok, next_tok, raw_lines[line_no - 1]):
                continue
            _check_british_english_text(file_rel, line_no, tok.string, violations, exempt_tokens=exempt_tokens)
        elif tok.type in (tokenize.COMMENT, tokenize.STRING):
            for _, part_line, part in _iter_token_lines(tok, raw_lines, UK_COMPAT_MARKER):
                _check_british_english_text(file_rel, part_line, part, violations, exempt_tokens=exempt_tokens)


def _check_si_string_token(
    file_rel: str,
    tok: tokenize.TokenInfo,
    raw_lines: list[str],
    exempt_tokens: set[str] | None,
    violations: list[str],
) -> None:
    """Check one Python comment or string token for metric SI unit compliance.

    @satisfies REQ-VG-008-04
    """
    fstr_prefixes = ("f'", 'f"', "rf'", 'rf"', "fr'", 'fr"')
    is_fstr = tok.type == tokenize.STRING and tok.string.lstrip().lower().startswith(fstr_prefixes)
    for _, part_line, part in _iter_token_lines(tok, raw_lines, SI_COMPAT_MARKER):
        _check_metric_si_text(file_rel, part_line, part, violations, exempt_tokens=exempt_tokens)
        if is_fstr and SI_COMPAT_MARKER not in part and _FSTRING_UNSPACED_S_RE.search(_scrub_si_text(part)):
            violations.append(
                f"{file_rel}:{part_line}: si-unit-spacing ('}}s' -> '}} s'): {part.strip()[:120]}"  # si-compat
            )


def _check_si_fstring_token(
    file_rel: str,
    tokens: list[tokenize.TokenInfo],
    idx: int,
    raw_lines: list[str],
    exempt_tokens: set[str] | None,
) -> list[str]:
    """Check one Python f-string middle token for metric SI spacing and unit compliance.

    @satisfies REQ-VG-008-04
    """
    violations: list[str] = []
    prev_is_brace = idx > 0 and tokens[idx - 1].string == "}"
    for offset, part_line, part in _iter_token_lines(tokens[idx], raw_lines, SI_COMPAT_MARKER):
        if offset == 0 and prev_is_brace and re.match(r"s\b", part):
            violations.append(
                f"{file_rel}:{part_line}: si-unit-spacing ('}}s' -> '}} s'): {part.strip()[:120]}"  # si-compat
            )
        _check_metric_si_text(file_rel, part_line, part, violations, exempt_tokens=exempt_tokens)
    return violations


def _check_metric_si_python(
    file_rel: str,
    text: str,
    exempt_tokens: set[str] | None,
    violations: list[str],
) -> None:
    """Check Python identifiers, comments, strings, and f-strings for metric SI unit compliance.

    @satisfies REQ-VG-008-04
    """
    raw_lines = text.splitlines()
    tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    fstring_middle = getattr(tokenize, "FSTRING_MIDDLE", None)  # uk-compat
    for idx, tok in enumerate(tokens):
        line_no = tok.start[0]
        if line_no - 1 < len(raw_lines) and SI_COMPAT_MARKER in raw_lines[line_no - 1]:
            continue
        if tok.type == tokenize.NAME:
            _check_metric_si_text(file_rel, line_no, tok.string, violations, exempt_tokens=exempt_tokens)
        elif tok.type in (tokenize.COMMENT, tokenize.STRING):
            _check_si_string_token(file_rel, tok, raw_lines, exempt_tokens, violations)
        elif fstring_middle is not None and tok.type == fstring_middle:
            violations.extend(_check_si_fstring_token(file_rel, tokens, idx, raw_lines, exempt_tokens))


def _check_british_english_text(
    file_rel: str,
    line_no: int,
    text: str,
    violations: list[str],
    *,
    exempt_tokens: set[str] | None = None,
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
        for part in (p for p in raw_tok.split("_") if p):
            for sub in _CAMEL_BOUNDARY_RE.split(part):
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
        _check_british_english_python(file_rel, text, exempt_tokens, violations)
        return violations
    if kind == "markdown":
        for idx, prose_line in _iter_markdown_prose_lines(text, UK_COMPAT_MARKER):
            _check_british_english_text(file_rel, idx, prose_line, violations, exempt_tokens=exempt_tokens)
        return violations
    effective_exempt = (exempt_tokens or set()) | {"specializes"} if kind == "sysml" else exempt_tokens  # uk-compat
    for idx, line in enumerate(text.splitlines(), start=1):
        if UK_COMPAT_MARKER in line:
            continue
        candidate = _URL_RE.sub(" ", line) if kind == "sysml" else line
        _check_british_english_text(file_rel, idx, candidate, violations, exempt_tokens=effective_exempt)
    return violations


def _check_metric_si_text(
    file_rel: str,
    line_no: int,
    text: str,
    violations: list[str],
    *,
    exempt_tokens: set[str] | None = None,
) -> int:
    """Check one text fragment for non-metric, non-SI, and malformed SI unit expressions.

    @satisfies REQ-VG-008-02
    """
    if SI_COMPAT_MARKER in text:
        return 0
    exempt = set() if exempt_tokens is None else {t.lower() for t in exempt_tokens}
    scrubbed = _scrub_si_text(text)
    snippet = text.strip()[:120]
    location = (file_rel, line_no)
    checked = 0
    for match in _WORD_RE.finditer(scrubbed):
        checked += _check_si_word_token(location, match.group(0), exempt, snippet, violations)
    checked += _check_si_regex_rules(location, scrubbed, exempt, snippet, violations)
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
        _check_metric_si_python(file_rel, text, exempt_tokens, violations)
        return violations
    if kind == "markdown":
        for idx, prose_line in _iter_markdown_prose_lines(text, SI_COMPAT_MARKER):
            _check_metric_si_text(file_rel, idx, prose_line, violations, exempt_tokens=exempt_tokens)
        return violations
    for idx, line in enumerate(text.splitlines(), start=1):
        if SI_COMPAT_MARKER in line:
            continue
        _check_metric_si_text(file_rel, idx, line, violations, exempt_tokens=exempt_tokens)
    return violations


def _matches_target(candidate: pathlib.Path, suffixes: set[str], seen: set[pathlib.Path]) -> bool:
    """Return True when candidate is an unseen file matching the requested suffixes.

    @satisfies REQ-VG-008-02
    """
    if candidate in seen or not candidate.is_file():
        return False
    return not suffixes or candidate.suffix in suffixes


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
            if _matches_target(base, suffixes, seen):
                seen.add(base)
                files.append(base)
            continue
        for candidate in sorted(base.rglob("*")):
            if "__pycache__" in candidate.parts:
                continue
            if _matches_target(candidate, suffixes, seen):
                seen.add(candidate)
                files.append(candidate)
    return files

