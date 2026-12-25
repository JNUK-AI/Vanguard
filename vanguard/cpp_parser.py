"""Deterministic linear-time C++23 lexer, masker, and structural metric parser."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

_NON_FUNC_KEYWORDS = frozenset({
    "if",
    "for",
    "while",
    "switch",
    "catch",
    "else",
    "do",
    "namespace",
    "class",
    "struct",
    "union",
    "enum",
    "extern",
    "return",
    "throw",
    "co_return",
    "co_yield",
    "co_await",
    "delete",
    "new",
    "sizeof",
    "alignof",
    "decltype",
    "noexcept",
    "alignas",
    "requires",
    "static_assert",
})
_CONTAINER_KEYWORDS = frozenset({"namespace", "class", "struct", "union", "extern"})
_BRANCH_KEYWORDS = frozenset({"if", "for", "while", "case", "catch"})
_BRANCH_TOKENS = _BRANCH_KEYWORDS | frozenset({"&&", "||", "?"})
_INIT_PREV_KEYWORDS = frozenset({"return", "throw", "co_return", "co_yield", "new", "else", "do"})
_INIT_PREV_PUNCT = frozenset({"=", ",", "(", "[", "{", ":", "?", "&&", "||", ";"})
_MULTI_PUNCT = frozenset({"::", "->", "&&", "||", "++", "--", "==", "!=", "<=", ">="})
_STRING_PREFIXES = frozenset({"u8", "u", "U", "L"})
_RAW_PREFIXES = frozenset({"u8R", "uR", "UR", "LR"})
_NUM_CONT = frozenset("0123456789abcdefABCDEF_.xXbBpPuUlLfFzZ")
_IDENT_START = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
_IDENT_CONT = _IDENT_START | frozenset("0123456789")
_SIMPLE_SKIP_CALLS = frozenset({"noexcept", "alignas", "decltype", "__attribute__"})
_OPEN_BRACKETS = frozenset({"(", "{", "["})
_CLOSE_TO_OPEN = {")": "(", "}": "{", "]": "["}
_OPEN_DEPTH_IDX = {"(": 0, "{": 1, "[": 2}
_CLOSE_DEPTH_IDX = {")": 0, "}": 1, "]": 2}
_ACCESS_LABELS = frozenset({"public", "private", "protected"})
_REQUIRES_CONT = frozenset({"<", "::", "&&", "||", "("})


@dataclass(frozen=True)
class CppToken:
    """Single non-whitespace lexical token from a C++23 translation unit.

    @satisfies REQ-VG-013-05
    """

    kind: str
    text: str
    start: int
    end: int
    line: int


@dataclass(frozen=True)
class CppParsedUnit:
    """Single-pass masked source, token stream, and extracted comments for a C++23 file.

    @satisfies REQ-VG-013-05
    """

    masked_text: str
    masked_lines: list[str]
    tokens: list[CppToken]
    comments: list[tuple[int, str]]


def _scan_raw_string(text: str, pos: int, line: int) -> tuple[int, int, str] | None:
    """Scan a C++11 raw string literal with optional encoding prefix.

    @satisfies REQ-VG-013-05
    """
    r_pos = pos
    for pref in ("u8", "u", "U", "L"):
        if text.startswith(pref + 'R"', pos):
            r_pos = pos + len(pref)
            break
    if text[r_pos : r_pos + 2] != 'R"':
        return None
    open_paren = text.find("(", r_pos + 2)
    delim = text[r_pos + 2 : open_paren] if open_paren != -1 else ""
    if open_paren == -1 or len(delim) > 16 or any(ch in delim for ch in "\n \t\\"):
        return None
    marker = ")" + delim + '"'
    close_idx = text.find(marker, open_paren + 1)
    end = len(text) if close_idx == -1 else close_idx + len(marker)
    chunk = text[pos:end]
    mask = "".join("\n" if ch == "\n" else " " for ch in chunk)
    return end, line + chunk.count("\n"), mask


def _scan_quoted_or_comment(text: str, pos: int, line: int) -> tuple[int, int, str, str | None]:
    """Scan a line comment, block comment, string literal, or char literal in linear time.

    @satisfies REQ-VG-013-05
    """
    n = len(text)
    two = text[pos : pos + 2]
    if two == "//":
        end = text.find("\n", pos + 2)
        end = n if end == -1 else end
        return end, line, " " * (end - pos), text[pos:end]
    if two == "/*":
        close = text.find("*/", pos + 2)
        end = n if close == -1 else close + 2
        comment = text[pos:end]
        mask = "".join("\n" if ch == "\n" else " " for ch in comment)
        return end, line + comment.count("\n"), mask, comment
    quote = text[pos]
    idx = pos + 1
    while idx < n:
        ch = text[idx]
        if ch == "\\" and idx + 1 < n:
            idx += 2
            continue
        if ch == quote:
            idx += 1
            break
        idx += 1
    chunk = text[pos:idx]
    mask = "".join("\n" if ch == "\n" else " " for ch in chunk)
    return idx, line + chunk.count("\n"), mask, None


def _scan_number_or_ident(text: str, pos: int, line: int) -> tuple[int, CppToken]:
    """Scan a C++ numeric literal (with digit separators) or identifier token.

    @satisfies REQ-VG-013-05
    """
    n = len(text)
    if text[pos].isdigit():
        idx = pos + 1
        while idx < n:
            cur = text[idx]
            if cur in _NUM_CONT or (cur in "+-" and text[idx - 1] in "eEpP"):
                idx += 1
            elif cur == "'" and idx + 1 < n and text[idx + 1].isalnum():
                idx += 2
            else:
                break
        return idx, CppToken("NUM", text[pos:idx], pos, idx, line)
    idx = pos + 1
    while idx < n and text[idx] in _IDENT_CONT:
        idx += 1
    return idx, CppToken("IDENT", text[pos:idx], pos, idx, line)


def _scan_preprocessor_line(text: str, pos: int, line: int) -> tuple[int, int, str, list[tuple[int, str]]]:
    """Scan a logical preprocessor directive line including backslash continuations.

    @satisfies REQ-VG-013-05
    """
    n = len(text)
    idx = pos
    cur_line = line
    out: list[str] = []
    comments: list[tuple[int, str]] = []
    while idx < n and text[idx] != "\n":
        ch = text[idx]
        if ch == "\\" and idx + 1 < n and text[idx + 1] == "\n":
            out.append("\\\n")
            cur_line += 1
            idx += 2
            continue
        is_comment = ch == "/" and idx + 1 < n and text[idx + 1] in ("/", "*")
        if is_comment or ch in ('"', "'"):
            nxt, next_line, mask, comment = _scan_quoted_or_comment(text, idx, cur_line)
            if comment is not None:
                comments.append((cur_line, comment))
            out.append(mask)
            idx, cur_line = nxt, next_line
            continue
        out.append(ch)
        idx += 1
    return idx, cur_line, "".join(out), comments


def _consume_code_atom(raw_text: str, pos: int, line: int) -> tuple[int, int, str, CppToken | None, tuple[int, str] | None]:
    """Consume one non-whitespace, non-preprocessor C++ token, comment, or literal.

    @satisfies REQ-VG-013-05
    """
    ch = raw_text[pos]
    if raw_text[pos : pos + 2] in ("//", "/*"):
        nxt, new_line, mask, comment = _scan_quoted_or_comment(raw_text, pos, line)
        return nxt, new_line, mask, None, (line, comment) if comment is not None else None
    raw_res = _scan_raw_string(raw_text, pos, line)
    if raw_res is not None:
        nxt, new_line, mask = raw_res
        return nxt, new_line, mask, CppToken("STR", '""', pos, nxt, line), None
    if ch in ('"', "'"):
        nxt, new_line, mask, _ = _scan_quoted_or_comment(raw_text, pos, line)
        return nxt, new_line, mask, CppToken("STR", ch * 2, pos, nxt, line), None
    if ch in _IDENT_START or ch.isdigit():
        nxt, tok = _scan_number_or_ident(raw_text, pos, line)
        is_pref = tok.text in _STRING_PREFIXES and raw_text[nxt : nxt + 1] in ('"', "'")
        return (nxt, line, " " * (nxt - pos), None, None) if is_pref else (nxt, line, raw_text[pos:nxt], tok, None)
    two = raw_text[pos : pos + 2]
    sym = two if two in _MULTI_PUNCT else ch
    return pos + len(sym), line, sym, CppToken("PUNCT", sym, pos, pos + len(sym), line), None


def parse_cpp_source(raw_text: str) -> CppParsedUnit:
    """Lex C++23 source into masked text, tokens, and comments in one linear pass.

    @satisfies REQ-VG-013-05
    """
    n = len(raw_text)
    pos = 0
    line = 1
    at_start = True
    masked_parts: list[str] = []
    tokens: list[CppToken] = []
    comments: list[tuple[int, str]] = []
    while pos < n:
        ch = raw_text[pos]
        if ch in " \t\r\f\v":
            masked_parts.append(ch)
            pos += 1
            continue
        if ch == "\n":
            masked_parts.append("\n")
            line += 1
            at_start = True
            pos += 1
            continue
        if ch == "#" and at_start:
            pos, line, chunk, pp_comments = _scan_preprocessor_line(raw_text, pos, line)
            masked_parts.append(chunk)
            comments.extend(pp_comments)
            at_start = False
            continue
        at_start = False
        pos, line, chunk, tok, comment = _consume_code_atom(raw_text, pos, line)
        masked_parts.append(chunk)
        if tok is not None:
            tokens.append(tok)
        if comment is not None:
            comments.append(comment)
    masked_text = "".join(masked_parts)
    return CppParsedUnit(masked_text, masked_text.splitlines(), tokens, comments)


def strip_cpp_comments_and_strings(text: str) -> tuple[str, list[tuple[int, str]]]:
    """Mask C++ comments and string literals with spaces while retaining line structure.

    @satisfies REQ-VG-013-05
    """
    unit = parse_cpp_source(text)
    return unit.masked_text, unit.comments


def _build_bracket_map(tokens: list[CppToken]) -> dict[int, int]:
    """Build a linear-time matching index map for (), {}, and [] tokens.

    @satisfies REQ-VG-013-05
    """
    pairs: dict[int, int] = {}
    stack: list[tuple[str, int]] = []
    for idx, tok in enumerate(tokens):
        if tok.kind != "PUNCT":
            continue
        if tok.text in _OPEN_BRACKETS:
            stack.append((tok.text, idx))
        elif tok.text in _CLOSE_TO_OPEN and stack and stack[-1][0] == _CLOSE_TO_OPEN[tok.text]:
            _, open_idx = stack.pop()
            pairs[open_idx] = idx
    return pairs


def _count_cpp_parameters(tokens: list[CppToken], open_paren: int, close_paren: int) -> int:
    """Count top-level C++ parameters inside balanced parentheses.

    @satisfies REQ-VG-013-06
    """
    inner = tokens[open_paren + 1 : close_paren]
    if not inner or (len(inner) == 1 and inner[0].text == "void"):
        return 0
    depths = [0, 0, 0, 0]
    commas = 0
    for tok in inner:
        txt = tok.text
        if txt in _OPEN_DEPTH_IDX:
            depths[_OPEN_DEPTH_IDX[txt]] += 1
        elif txt in _CLOSE_DEPTH_IDX:
            slot = _CLOSE_DEPTH_IDX[txt]
            depths[slot] = max(0, depths[slot] - 1)
        elif not any(depths[:3]):
            depths[3] = max(0, depths[3] + int(txt == "<") - int(txt == ">"))
            commas += int(txt == "," and depths[3] == 0)
    return commas + 1


def _skip_angles_back(tokens: list[CppToken], start: int, end: int) -> int:
    """Walk backwards past a balanced '<...>' template argument list.

    @satisfies REQ-VG-013-06
    """
    depth = 1
    pos = end - 1
    while pos >= start and depth > 0:
        depth += 1 if tokens[pos].text == ">" else (-1 if tokens[pos].text == "<" else 0)
        pos -= 1
    return pos


def _read_scope_prefix(tokens: list[CppToken], start: int, colons_idx: int) -> str:
    """Read a qualified namespace or class prefix ending at a '::' token.

    @satisfies REQ-VG-013-06
    """
    segments: list[str] = []
    pos = colons_idx
    while pos >= start and tokens[pos].text == "::":
        pos -= 1
        if pos >= start and tokens[pos].text == ">":
            pos = _skip_angles_back(tokens, start, pos)
        if pos < start or tokens[pos].kind != "IDENT":
            break
        segments.append(tokens[pos].text)
        pos -= 1
    segments.reverse()
    return ("::".join(segments) + "::") if segments else ""


def _extract_operator_name(tokens: list[CppToken], start: int, open_paren: int) -> str | None:
    """Extract an overloaded operator name preceding '(' or return None.

    @satisfies REQ-VG-013-06
    """
    low = max(start, open_paren - 6)
    op_idx = next((i for i in range(open_paren - 1, low - 1, -1) if tokens[i].text == "operator"), -1)
    if op_idx == -1 or any(tokens[i].text in (";", "{", "}", ",") for i in range(op_idx + 1, open_paren)):
        return None
    tail = tokens[op_idx + 1 : open_paren]
    if not tail:
        return None
    has_scope = op_idx >= start + 2 and tokens[op_idx - 1].text == "::"
    prefix = _read_scope_prefix(tokens, start, op_idx - 1) if has_scope else ""
    head = (" " + tail[0].text) if tail[0].kind == "IDENT" else tail[0].text
    return prefix + "operator" + head + "".join(t.text for t in tail[1:])


def _extract_signature_name(tokens: list[CppToken], start: int, open_paren: int) -> str | None:
    """Extract a function, method, constructor, destructor, or operator name before '('.

    @satisfies REQ-VG-013-06
    """
    if open_paren <= start:
        return None
    op_name = _extract_operator_name(tokens, start, open_paren)
    if op_name is not None:
        return op_name
    end = _skip_angles_back(tokens, start, open_paren - 1) if tokens[open_paren - 1].text == ">" else open_paren - 1
    if end < start or tokens[end].kind != "IDENT" or tokens[end].text in _NON_FUNC_KEYWORDS:
        return None
    name = tokens[end].text
    if end > start and tokens[end - 1].text == "~":
        name = "~" + name
        end -= 1
    prefix = _read_scope_prefix(tokens, start, end - 1) if end > start and tokens[end - 1].text == "::" else ""
    return prefix + name


def _skip_balanced_angles(tokens: list[CppToken], start: int, limit: int) -> int:
    """Advance past a balanced '<...>' template argument or parameter list.

    @satisfies REQ-VG-013-06
    """
    depth = 0
    pos = start
    while pos < limit:
        depth += int(tokens[pos].text == "<") - int(tokens[pos].text == ">")
        if depth == 0:
            return pos + 1
        pos += 1
    return limit


def _skip_requires_clause(
    tokens: list[CppToken],
    start: int,
    limit: int,
    pairs: dict[int, int],
) -> int:
    """Advance past a leading C++20/23 requires constraint clause.

    @satisfies REQ-VG-013-06
    """
    pos = start
    while pos < limit:
        txt = tokens[pos].text
        if txt == "requires":
            nxt = pos + 1
            for delim in ("(", "{"):
                if nxt in pairs and tokens[nxt].text == delim:
                    nxt = pairs[nxt] + 1
            return nxt
        if txt == "<":
            pos = _skip_balanced_angles(tokens, pos, limit)
            continue
        if txt == "(" and pos in pairs:
            pos = pairs[pos] + 1
            continue
        nxt_txt = tokens[pos + 1].text if pos + 1 < limit else ""
        if tokens[pos].kind == "IDENT" and nxt_txt not in _REQUIRES_CONT:
            return pos
        pos += 1
    return limit


def _advance_header_prefix(
    tokens: list[CppToken],
    idx: int,
    brace_idx: int,
    pairs: dict[int, int],
) -> int | None:
    """Advance past leading template, attribute, or requires prefixes; return -1 to reject.

    @satisfies REQ-VG-013-06
    """
    txt = tokens[idx].text
    if txt == "template" and idx + 1 < brace_idx and tokens[idx + 1].text == "<":
        return _skip_balanced_angles(tokens, idx + 1, brace_idx)
    if txt == "[" and idx in pairs:
        return pairs[idx] + 1
    if txt == "requires":
        return _skip_requires_clause(tokens, idx + 1, brace_idx, pairs)
    prev = tokens[idx - 1].text if idx > 0 else ""
    if (txt == "=" and prev != "operator") or txt == ":":
        return -1
    return None


def _match_paren_signature(
    tokens: list[CppToken],
    start: int,
    paren_idx: int,
    pairs: dict[int, int],
) -> tuple[str, int, int, int] | None:
    """Resolve the function name and balanced parameter range for a '(' token.

    @satisfies REQ-VG-013-06
    """
    prev = tokens[paren_idx - 1].text if paren_idx > start else ""
    close_first = pairs[paren_idx]
    next_is_paren = close_first + 1 in pairs and tokens[close_first + 1].text == "("
    open_p = close_first + 1 if (prev == "operator" and next_is_paren) else paren_idx
    close_p = pairs[open_p]
    name = _extract_signature_name(tokens, start, open_p)
    return (name, tokens[open_p].line, open_p, close_p) if name is not None else None


def _parse_function_header(
    tokens: list[CppToken],
    start: int,
    brace_idx: int,
    pairs: dict[int, int],
) -> tuple[str, int, int, int] | None:
    """Parse a candidate function signature in [start, brace_idx).

    @satisfies REQ-VG-013-06
    """
    idx = start
    while idx < brace_idx:
        step = _advance_header_prefix(tokens, idx, brace_idx, pairs)
        if step is not None:
            if step < 0 and idx != start:
                return None
            idx = idx + 1 if step < 0 else step
            continue
        txt = tokens[idx].text
        prev = tokens[idx - 1].text if idx > start else ""
        if txt == "(" and idx in pairs:
            if prev in _SIMPLE_SKIP_CALLS:
                idx = pairs[idx] + 1
                continue
            sig = _match_paren_signature(tokens, start, idx, pairs)
            return sig if sig is not None and sig[3] < brace_idx else None
        idx += 1
    return None


def _measure_function_body(
    tokens: list[CppToken],
    open_brace: int,
    close_brace: int,
    pairs: dict[int, int],
) -> tuple[int, int]:
    """Compute (max_nesting_depth, cyclomatic_complexity) over a function body token slice.

    @satisfies REQ-VG-013-09
    """
    complexity = 1
    depth = 0
    peak = 0
    init_closes: set[int] = set()
    for idx in range(open_brace + 1, close_brace):
        tok = tokens[idx]
        complexity += int(tok.text in _BRANCH_TOKENS)
        if tok.text == "{" and idx in pairs:
            prev = tokens[idx - 1]
            is_ident_init = prev.kind == "IDENT" and prev.text not in _BRANCH_KEYWORDS and prev.text != "try"
            is_init = is_ident_init or prev.text in _INIT_PREV_PUNCT or prev.text in _INIT_PREV_KEYWORDS or prev.text == ">"
            if is_init:
                init_closes.add(pairs[idx])
            else:
                depth += 1
                peak = max(peak, depth)
        elif tok.text == "}":
            if idx in init_closes:
                init_closes.discard(idx)
            else:
                depth = max(0, depth - 1)
    return peak, complexity


def _skip_trailing_requires(
    tokens: list[CppToken],
    idx: int,
    scope_end: int,
    pairs: dict[int, int],
) -> int:
    """Advance past a trailing requires-expression constraint body inside a signature.

    @satisfies REQ-VG-013-09
    """
    after = idx + 2
    if after < scope_end and tokens[after].text == "(" and after in pairs:
        after = pairs[after] + 1
    if after < scope_end and tokens[after].text == "{" and after in pairs:
        return pairs[after] + 1
    return after


def _handle_scope_brace(
    tokens: list[CppToken],
    stmt_start: int,
    brace_idx: int,
    pairs: dict[int, int],
    out: list[dict[str, Any]],
) -> tuple[int, int] | None:
    """Process a '{' statement terminator and return an inner container range if nested.

    @satisfies REQ-VG-013-09
    """
    close_idx = pairs[brace_idx]
    parsed = _parse_function_header(tokens, stmt_start, brace_idx, pairs)
    if parsed is not None:
        name, sig_line, open_p, close_p = parsed
        nesting, complexity = _measure_function_body(tokens, brace_idx, close_idx, pairs)
        out.append({
            "name": name,
            "line": sig_line,
            "length": max(0, tokens[close_idx].line - sig_line + 1),
            "params": _count_cpp_parameters(tokens, open_p, close_p),
            "nesting": nesting,
            "complexity": complexity,
        })
        return None
    head_kw = {t.text for t in tokens[stmt_start : min(stmt_start + 3, brace_idx)]}
    if head_kw & _CONTAINER_KEYWORDS and "enum" not in head_kw:
        return brace_idx + 1, close_idx
    return None


def _advance_scope_token(
    tokens: list[CppToken],
    idx: int,
    scope_end: int,
    pairs: dict[int, int],
) -> int:
    """Advance past non-brace tokens handled inside a scope scan step.

    @satisfies REQ-VG-013-09
    """
    txt = tokens[idx].text
    if txt in ("(", "[") and idx in pairs:
        return pairs[idx] + 1
    if txt == "requires" and idx + 1 < scope_end and tokens[idx + 1].text == "requires":
        return _skip_trailing_requires(tokens, idx, scope_end, pairs)
    if txt in _ACCESS_LABELS and idx + 1 < scope_end and tokens[idx + 1].text == ":":
        return idx + 2
    return idx + 1


def _is_mem_init_brace(
    tokens: list[CppToken],
    stmt_start: int,
    brace_idx: int,
    pairs: dict[int, int],
) -> bool:
    """Return True when '{' opens a constructor member initialiser list element.

    @satisfies REQ-VG-013-09
    """
    if brace_idx <= stmt_start or brace_idx not in pairs:
        return False
    prev = tokens[brace_idx - 1]
    if prev.kind != "IDENT" or prev.text in _NON_FUNC_KEYWORDS:
        return False
    saw_paren = False
    pos = stmt_start
    while pos < brace_idx:
        tok = tokens[pos]
        if tok.text == "(" and pos in pairs:
            saw_paren = True
            pos = pairs[pos] + 1
            continue
        if tok.text == ":" and saw_paren:
            return True
        pos += 1
    return False


def _scan_scope_functions(
    tokens: list[CppToken],
    start: int,
    end: int,
    pairs: dict[int, int],
    out: list[dict[str, Any]],
) -> None:
    """Iteratively extract function definitions across scopes in linear time.

    @satisfies REQ-VG-013-09
    """
    worklist: list[tuple[int, int]] = [(start, end)]
    while worklist:
        scope_start, scope_end = worklist.pop()
        stmt_start = idx = scope_start
        while idx < scope_end:
            txt = tokens[idx].text
            if txt == ";":
                idx = stmt_start = idx + 1
                continue
            if txt == "{":
                if _is_mem_init_brace(tokens, stmt_start, idx, pairs):
                    idx = pairs[idx] + 1
                    continue
                close_idx = pairs.get(idx, -1)
                if close_idx == -1 or close_idx >= scope_end:
                    break
                nested = _handle_scope_brace(tokens, stmt_start, idx, pairs, out)
                if nested is not None:
                    worklist.append(nested)
                idx = stmt_start = close_idx + 1
                continue
            nxt = _advance_scope_token(tokens, idx, scope_end, pairs)
            if txt in _ACCESS_LABELS and nxt == idx + 2:
                stmt_start = nxt
            idx = nxt


def extract_cpp_functions(unit: CppParsedUnit | str) -> list[dict[str, Any]]:
    """Extract C++23 function definitions and Clean Code metrics from a parsed unit or text.

    @satisfies REQ-VG-013-09
    """
    parsed = parse_cpp_source(unit) if isinstance(unit, str) else unit
    if not parsed.tokens:
        return []
    pairs = _build_bracket_map(parsed.tokens)
    functions: list[dict[str, Any]] = []
    _scan_scope_functions(parsed.tokens, 0, len(parsed.tokens), pairs, functions)
    functions.sort(key=lambda item: (int(item["line"]), str(item["name"])))
    return functions


def _read_namespace_name(tokens: list[CppToken], start: int, pairs: dict[int, int]) -> tuple[list[str], int]:
    """Read optional namespace attributes and qualified identifier chain starting after 'namespace'.

    @satisfies REQ-VG-013-09
    """
    pos = start
    while pos < len(tokens) and tokens[pos].text == "[" and pos in pairs:
        pos = pairs[pos] + 1
    parts: list[str] = []
    while pos < len(tokens) and tokens[pos].kind == "IDENT":
        parts.append(tokens[pos].text)
        has_sep = pos + 1 < len(tokens) and tokens[pos + 1].text == "::"
        pos += 2 if has_sep else 1
        if not has_sep:
            break
    return parts, pos


def extract_cpp_namespaces(unit: CppParsedUnit) -> tuple[list[tuple[int, str]], list[int]]:
    """Extract named namespace chains and anonymous namespace lines from a parsed unit.

    @satisfies REQ-VG-013-09
    """
    tokens = unit.tokens
    pairs = _build_bracket_map(tokens)
    declared: list[tuple[int, str]] = []
    anon_lines: list[int] = []
    ns_stack: list[tuple[int, str]] = []
    depth = idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok.text == "namespace":
            parts, pos = _read_namespace_name(tokens, idx + 1, pairs)
            if pos < len(tokens) and tokens[pos].text == "{":
                depth += 1
                if not parts:
                    anon_lines.append(tok.line)
                else:
                    ns_stack.append((depth, "::".join(parts)))
                    declared.append((tok.line, "::".join(name for _, name in ns_stack)))
                idx = pos + 1
                continue
            idx = pos
            continue
        if tok.text == "{":
            depth += 1
        elif tok.text == "}":
            while ns_stack and ns_stack[-1][0] == depth:
                ns_stack.pop()
            depth = max(0, depth - 1)
        idx += 1
    return declared, anon_lines
