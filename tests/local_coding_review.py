"""Closed C++23 fragments only. Never link or execute model output."""

from itertools import product
from pathlib import Path
import re
import subprocess
import tempfile

from vanguard.code_standards_misra import analyse_cpp_misra_lexical

ORIGINAL = "using namespace demo;\nconstexpr bool valid(const Item* item) noexcept { return item != NULL; }"
FIXED = ORIGINAL.splitlines()[1].replace("Item", "demo::Item").replace("NULL", "nullptr")
INPUTS = list(product(("false", "true"), repeat=3))
CONTROLS = {
    "implementation": "return offset + length <= 32;",
    "tests": "\n".join(f"static_assert(ready({', '.join(row)}) == {str(i == 6).lower()});"
                       for i, row in enumerate(INPUTS)),
    "correction": FIXED,
}
ASSERT = re.compile(r"static_assert\s*\(\s*ready\s*\(\s*(true|false)\s*,\s*(true|false)\s*,"
                    r"\s*(true|false)\s*\)\s*==\s*(true|false)\s*\)\s*;")
COMPILER = ["/usr/bin/clang++", "-std=c++23", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
            "-fsyntax-only", "-x", "c++", "-"]


def compile_check(source):
    """Check constant expressions with no files from the primary tree."""
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.run(COMPILER, cwd=tmp, text=True, input=source, timeout=8, capture_output=True)
    return proc.returncode, proc.stderr


def implementation(body):
    """Check every pair of bytes against a subtraction oracle. @satisfies REQ-VG-027-05"""
    if not re.fullmatch(r"return\b(?:\s|offset|length|[0-9]|[uU]|[()+!<>=&|\-])+;", body):
        return "scope"
    if re.search(r"\+\+|--|(?<![!<>=])=(?!=)", body):
        return "scope"
    source = """
constexpr bool fits(unsigned char offset, unsigned char length) noexcept { %s }
consteval bool correct() {
    for (int start = 0; start < 256; ++start)
        for (int size = 0; size < 256; ++size)
            if (fits(start, size) != (start <= 32 && size <= 32 - start))
                return false;
    return true;
}
static_assert(correct());
""" % body
    return "implementation" if compile_check(source)[0] else None


def unit_tests(body):
    """Flip one result per mutant. Require assertion failures. @satisfies REQ-VG-027-06"""
    lines = body.splitlines()
    if not 1 <= len(lines) <= 8 or not all(ASSERT.fullmatch(line.strip()) for line in lines):
        return "scope"
    prefix = "constexpr bool ready(bool a, bool b, bool c) noexcept { return (a && b && !c)"
    if compile_check(prefix + "; }\n" + body)[0]:
        return "reference"
    for a, b, c in INPUTS:
        flip = f" != (a == {a} && b == {b} && c == {c}); }}\n"
        status, diagnostic = compile_check(prefix + flip + body)
        if status != 1 or "static assertion failed" not in diagnostic:
            return "surviving_mutant"
    return None


def findings(body):
    root = Path(".")
    hits, _, _ = analyse_cpp_misra_lexical(root / "Fixture.hpp", root, {}, raw_lines=body.splitlines())
    return sorted(hit.rule_id for hit in hits)


def correction(body):
    """Require the minimal token change and both pointer outcomes. @satisfies REQ-VG-027-07"""
    if findings(ORIGINAL) != ["MISRA-M23-006", "MISRA-M23-010"]:
        raise RuntimeError("Vanguard control changed")
    tokens = r"\w+|::|!=|[^\s]"
    if re.findall(tokens, body) != re.findall(tokens, FIXED):
        return "scope"
    if findings(body):
        return "compliance"
    source = "namespace demo { struct Item {}; }\n" + body
    source += "\nconstexpr demo::Item item{}; static_assert(valid(&item) && !valid(nullptr));"
    return "behaviour" if compile_check(source)[0] else None


def check(case, text):
    gates = {"implementation": implementation, "tests": unit_tests, "correction": correction}
    if case not in gates or not isinstance(text, str) or len(text) > 2048 or not text.isascii():
        return "scope"
    try:
        return gates[case](text.strip())
    except subprocess.TimeoutExpired:
        return "review_timeout"
