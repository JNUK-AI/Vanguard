"""Deterministic mutation fuzz harnesses for Vanguard parsers and style checks."""

from __future__ import annotations

import random

from vanguard.code_standards import (
    _extract_cpp_functions,
    _strip_cpp_comments_and_strings,
    parse_cpp23_exemption,
)
from vanguard.commit_report import validate_report_text
from vanguard.config import VanguardConfig
from vanguard.ste100_check import check_british_english, check_metric_si_units
from vanguard.sysml import extract_block, has_direct_doc, mask_sysml_comments, strip_sysml_comments
from vanguard.traceability import parse_attrs, trace_gtest

import pathlib

_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789_{}'\"/*\\;:,.<>=- \n\t"
    "\u00e9\u2603"
)

_SEED_CORPUS = (
    'package Demo { doc /* Valid. */ part def W { doc /* D. */ } part w : W; }',
    'attribute s : String = "/* not comment */ { } \\""; // end',
    '/* unterminated block comment { doc /* x */',
    '// line comment with } and "unclosed quote',
    'requirement <R01> walk { subject s : Game; } assert satisfy walk by player;',
    "@NormativeRef { 'standard' = \"ISO}\"; volume = \"1\"; clause = \"2\"; normType = \"shall\"; }",
    "This prose uses colour, behaviour, and sanitiser.",
    'const char* s = R"d(void f(int a) { if (a) {} })d"; int n = 1\'000\'000;',
    "template <typename T = std::vector<int>> auto op(T a) -> T { return a; }",
    "auto bad(int x) -> A -> B -> C -> D -> E -> F -> G;",
    "struct S { int operator()(int a, int b) const { return a + b; } };",
    "namespace a::b { void broken(int x, int y { if (x) {",
)


def _mutate(rng: random.Random, base: str) -> str:
    """Apply deterministic byte-like edits to a seed string."""
    chars = list(base)
    ops = rng.randint(1, 5)
    for _ in range(ops):
        choice = rng.randint(0, 3)
        if choice == 0 or not chars:
            pos = rng.randint(0, len(chars))
            chars.insert(pos, rng.choice(_ALPHABET))
        elif choice == 1:
            pos = rng.randrange(len(chars))
            chars[pos] = rng.choice(_ALPHABET)
        elif choice == 2:
            pos = rng.randrange(len(chars))
            del chars[pos]
        else:
            start = rng.randrange(len(chars))
            end = min(len(chars), start + rng.randint(1, 12))
            chars.extend(chars[start:end])
    return "".join(chars[:512])


def run_fuzz_suite(*, iterations: int = 400, seed: int = 1337) -> dict[str, int]:
    """Run bounded property and mutation fuzzing over Vanguard parsers and style checks."""
    rng = random.Random(seed)
    fuzz_cfg = VanguardConfig(source_root=pathlib.Path("."), config_path=pathlib.Path("vanguard.toml"), raw={})
    fuzz_report_path = pathlib.Path("docs/reports/commits/fuzz.md")
    crashes = 0
    for idx in range(iterations):
        seed_text = _SEED_CORPUS[idx % len(_SEED_CORPUS)]
        sample = _mutate(rng, seed_text) if idx >= len(_SEED_CORPUS) else seed_text
        try:
            masked = mask_sysml_comments(sample)
            if len(masked) != len(sample):
                raise AssertionError("mask_sysml_comments changed input length")
            stripped = strip_sysml_comments(sample)
            if not isinstance(stripped, str):
                raise AssertionError("strip_sysml_comments returned non-string")
            brace = sample.find("{")
            if brace != -1:
                block = extract_block(sample, brace)
                if len(block) > len(sample):
                    raise AssertionError("extract_block exceeded input length")
            has_direct_doc(sample)
            parse_attrs(sample)
            check_british_english("fuzz.md", sample, kind="markdown")
            check_metric_si_units("fuzz.md", sample, kind="markdown")
            validate_report_text(sample, fuzz_report_path, fuzz_cfg)
            masked_cpp, _ = _strip_cpp_comments_and_strings(sample)
            _extract_cpp_functions(masked_cpp)
            parse_cpp23_exemption(sample)
            try:
                trace_gtest(sample, "Walking.\n  Moves\n")
            except ValueError:
                _ = 0  # Malformed fuzz samples are expected to raise ValueError.
        except Exception:
            crashes += 1
            raise
    return {"iterations": iterations, "crashes": crashes}
