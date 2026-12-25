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
from vanguard.config_schema import ManifestSchemaError, validate_manifest_schema
from vanguard.ste100_check import check_british_english, check_metric_si_units
from vanguard.sysml import extract_block, has_direct_doc, mask_sysml_comments, strip_sysml_comments
from vanguard.traceability import parse_attrs, trace_gtest
from vanguard.workbench_editor import resolve_writable_sysml_path
from vanguard.workbench_model import _check_brace_balance, _line_starts, _parse_declarations, _parse_relations
from vanguard.workbench_server import _resolve_static_asset, read_bounded_body, validate_host_header, validate_origin_header

import io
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


def _fuzz_manifest_schema(rng: random.Random, sample: str) -> None:
    """Fuzz validate_manifest_schema with mutated dictionaries expecting only ManifestSchemaError."""
    scalar_pool: list[object] = [sample, 42, 3.14, True, False, None, [sample, 1], {"k": sample}]
    section_pool = ("project", "sysml", "testing", "hooks", "custom", "dag", "abi", sample[:12] or "bad")
    sec = rng.choice(section_pool)
    payload: dict[str, object]
    mode = rng.randint(0, 3)
    if mode == 0:
        payload = {sec: rng.choice(scalar_pool)}
    elif mode == 1:
        payload = {sec: {"name": rng.choice(scalar_pool), "gates": rng.choice(scalar_pool), sample[:8]: rng.choice(scalar_pool)}}
    elif mode == 2:
        payload = {"custom": {sample[:10] or "meta": rng.choice(scalar_pool)}}
    else:
        payload = {"hooks": {"pre_commit": rng.choice(scalar_pool), "pre-commit": rng.choice(scalar_pool)}}
    try:
        validate_manifest_schema(payload)
    except ManifestSchemaError:
        _ = 0  # Malformed fuzz manifests are expected to raise ManifestSchemaError.


def _fuzz_workbench_sample(sample: str, cfg: VanguardConfig) -> None:
    """Fuzz workbench parser, write-containment, and HTTP boundary helpers."""
    starts = _line_starts(sample)
    masked = mask_sysml_comments(sample)
    _check_brace_balance("fuzz.sysml", sample, masked, starts)
    _parse_declarations("fuzz.sysml", sample, masked, starts)
    _parse_relations("fuzz.sysml", masked, starts)
    try:
        resolve_writable_sysml_path(cfg, sample)
    except ValueError:
        _ = 0  # Unsafe fuzz paths are expected to raise ValueError.
    validate_host_header(sample, "127.0.0.1", 8765)
    validate_origin_header(sample, 8765)
    read_bounded_body(io.BytesIO(sample.encode("utf-8", errors="ignore")), sample[:8])
    _resolve_static_asset(sample)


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
            _fuzz_workbench_sample(sample, fuzz_cfg)
            try:
                trace_gtest(sample, "Walking.\n  Moves\n")
            except ValueError:
                _ = 0  # Malformed fuzz samples are expected to raise ValueError.
            _fuzz_manifest_schema(rng, sample)
        except Exception:
            crashes += 1
            raise
    return {"iterations": iterations, "crashes": crashes}
