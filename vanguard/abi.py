"""Declarative SysML v2 to C++ ABI refinement checks."""

from __future__ import annotations

import pathlib
import re
import sys
from typing import Any

from .config import VanguardConfig
from .sysml import extract_block

PART_DEF_RE = re.compile(r"\bpart\s+def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{")
SYSML_INT_ATTR_RE = re.compile(
    r"^\s*attribute\s+([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(?:ScalarValues::)?Integer\s*=\s*(-?(?:0x[0-9A-Fa-f]+|\d+))\s*;",
    re.MULTILINE,
)


def parse_sysml_int_part(text: str, part_name: str) -> dict[str, int]:
    """Parse integer attributes inside a SysML v2 part def.

    @satisfies REQ-VG-004
    """
    for match in PART_DEF_RE.finditer(text):
        if match.group(1) == part_name:
            body = extract_block(text, match.end() - 1)
            return {m.group(1): int(m.group(2), 0) for m in SYSML_INT_ATTR_RE.finditer(body)}
    raise RuntimeError(f"Missing SysML part def '{part_name}'")


def parse_cpp_enum(text: str, enum_name: str, ordinal_fallback: bool = False) -> dict[str, int]:
    """Parse explicit (or optionally ordinal) enumerator values from a C++ enum class.

    @satisfies REQ-VG-004
    """
    if ordinal_fallback:
        match = re.search(rf"enum\s+class\s+{enum_name}(?:\s*:\s*\w+)?\s*\{{(.*?)\}};", text, re.DOTALL)
        if not match:
            raise RuntimeError(f"Missing C++ enum class '{enum_name}'")
        result: dict[str, int] = {}
        next_val = 0
        for raw_line in match.group(1).splitlines():
            line = re.sub(r"//.*", "", raw_line).strip()
            if not line:
                continue
            for item in line.split(","):
                item = item.strip()
                if not item:
                    continue
                em = re.match(r"([A-Za-z_][A-Za-z0-9_]*)(?:\s*=\s*(0x[0-9A-Fa-f]+|\d+))?$", item)
                if not em:
                    continue
                val = int(em.group(2), 0) if em.group(2) else next_val
                result[em.group(1)] = val
                next_val = val + 1
        return result

    match = re.search(rf"enum\s+class\s+{enum_name}\s*:\s*\w+\s*\{{(.*?)\}};", text, re.DOTALL)
    if not match:
        raise RuntimeError(f"Missing C++ enum class '{enum_name}'")
    result = {}
    for em in re.finditer(
        r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(0x[0-9A-Fa-f]+|\d+)(?:ULL|UL|LL|U|L)?\s*,?",
        match.group(1),
        re.MULTILINE,
    ):
        result[em.group(1)] = int(em.group(2), 0)
    return result


def parse_cpp_constexpr_int(text: str, name: str) -> int:
    """Parse an inline constexpr integer value from C++ source.

    @satisfies REQ-VG-004
    """
    match = re.search(
        rf"inline\s+constexpr\s+(?:uint64_t|int64_t|uint32_t|size_t)\s+{name}\s*=\s*(-?(?:0x[0-9A-Fa-f]+|\d+))(?:ULL|UL|LL|U|L)?\s*;",
        text,
    )
    if not match:
        raise RuntimeError(f"Missing C++ constexpr '{name}'")
    return int(match.group(1), 0)


def parse_cpp_sizeof_assert(text: str, struct_name: str) -> int:
    """Parse a static_assert(sizeof(Struct) == N) assertion.

    @satisfies REQ-VG-004
    """
    match = re.search(rf"static_assert\s*\(\s*sizeof\s*\(\s*{struct_name}\s*\)\s*==\s*(\d+)U?", text)
    if not match:
        raise RuntimeError(f"Missing static_assert(sizeof({struct_name}) == ...) assertion")
    return int(match.group(1), 10)


def parse_cpp_offsetof_assert(text: str, struct_name: str, field_name: str) -> int:
    """Parse a static_assert(offsetof(Struct, field) == N) assertion.

    @satisfies REQ-VG-004
    """
    match = re.search(
        rf"static_assert\s*\(\s*offsetof\s*\(\s*{struct_name}\s*,\s*{field_name}\s*\)\s*==\s*(\d+)U?",
        text,
    )
    if not match:
        raise RuntimeError(f"Missing static_assert(offsetof({struct_name}, {field_name}) == ...) assertion")
    return int(match.group(1), 10)


def compare_maps(label: str, model: dict[str, int], code: dict[str, int], errors: list[str]) -> int:
    """Compare SysML and C++ integer maps, recording mismatches in errors.

    @satisfies REQ-VG-004
    """
    for key in sorted(set(model) | set(code)):
        if key not in model:
            errors.append(f"{label}: missing in SysML model: {key} = {code[key]}")
        elif key not in code:
            errors.append(f"{label}: extra in SysML model (missing in C++): {key} = {model[key]}")
        elif model[key] != code[key]:
            errors.append(f"{label}: value mismatch for {key}: SysML={model[key]} vs C++={code[key]}")
    return len(code)


def _build_cpp_constant_map(cpp_text: str, spec: dict[str, Any]) -> dict[str, int]:
    """Extract constexpr, sizeof, offsetof, and derived integer constants from C++ source.

    @satisfies REQ-VG-004
    """
    code_map: dict[str, int] = {}
    for name in spec.get("constexpr", []):
        code_map[name] = parse_cpp_constexpr_int(cpp_text, name)
    for name, struct_name in spec.get("sizeof", {}).items():
        code_map[name] = parse_cpp_sizeof_assert(cpp_text, struct_name)
    for name, pair in spec.get("offsetof", {}).items():
        code_map[name] = parse_cpp_offsetof_assert(cpp_text, pair[0], pair[1])
    for name, expr in spec.get("derived", {}).items():
        lhs = code_map[expr["lhs"]]
        rhs = code_map[expr["rhs"]]
        op = expr.get("op", "sub")
        if op == "sub":
            code_map[name] = lhs - rhs
        elif op == "add":
            code_map[name] = lhs + rhs
        else:
            raise RuntimeError(f"Unsupported derived ABI op '{op}' for '{name}'")
    return code_map


def _verify_enum_specs(
    source_root: pathlib.Path, enum_specs: list[dict[str, Any]], errors: list[str]
) -> dict[str, int]:
    """Verify configured SysML-to-C++ enum specifications and return counts per group.

    @satisfies REQ-VG-004
    """
    enum_counts: dict[str, int] = {}
    for spec in enum_specs:
        sysml_text = (source_root / spec["sysml_file"]).read_text(encoding="utf-8")
        cpp_text = (source_root / spec["cpp_file"]).read_text(encoding="utf-8")
        label = str(spec.get("label", spec["cpp_enum"]))
        group = str(spec.get("group", "enums"))
        ordinal = bool(spec.get("ordinal_fallback", False))
        count = compare_maps(
            label,
            parse_sysml_int_part(sysml_text, spec["sysml_part"]),
            parse_cpp_enum(cpp_text, spec["cpp_enum"], ordinal_fallback=ordinal),
            errors,
        )
        enum_counts[group] = enum_counts.get(group, 0) + count
    return enum_counts


def _check_unbound_abi_parts(
    source_root: pathlib.Path,
    enum_specs: list[dict[str, Any]],
    const_specs: list[dict[str, Any]],
    errors: list[str],
) -> None:
    """Flag SysML ABI part definitions with integer attributes lacking [[abi]] bindings.

    @satisfies REQ-VG-004
    """
    sysml_files = sorted({str(s["sysml_file"]) for s in (*enum_specs, *const_specs)})
    bound_parts = {str(s["sysml_part"]) for s in (*enum_specs, *const_specs)}
    for rel in sysml_files:
        text = (source_root / rel).read_text(encoding="utf-8")
        for match in PART_DEF_RE.finditer(text):
            part_name = match.group(1)
            body = extract_block(text, match.end() - 1)
            if SYSML_INT_ATTR_RE.search(body) and part_name not in bound_parts:
                errors.append(
                    f"ABI_PART_UNBOUND: {rel}: part def '{part_name}' defines integer constants with no [[abi]] binding"
                )


def verify_abi_refinement(config: VanguardConfig) -> dict[str, int]:
    """Verify all declarative enum and constant ABI refinements in [abi].

    @satisfies REQ-VG-004
    """
    abi_cfg = config.abi
    enum_specs = abi_cfg.get("enums", [])
    const_specs = abi_cfg.get("constants", [])
    if not enum_specs and not const_specs:
        return {"enums": 0, "layout_constants": 0}

    source_root = config.source_root
    errors: list[str] = []
    enum_counts = _verify_enum_specs(source_root, enum_specs, errors)
    const_count = 0

    for spec in const_specs:
        sysml_text = (source_root / spec["sysml_file"]).read_text(encoding="utf-8")
        cpp_text = (source_root / spec["cpp_file"]).read_text(encoding="utf-8")
        label = str(spec.get("label", spec["sysml_part"]))
        code_map = _build_cpp_constant_map(cpp_text, spec)
        const_count += compare_maps(
            label,
            parse_sysml_int_part(sysml_text, spec["sysml_part"]),
            code_map,
            errors,
        )

    if bool(abi_cfg.get("forbid_unbound_abi_parts", False)):
        _check_unbound_abi_parts(source_root, enum_specs, const_specs, errors)

    if errors:
        for err in errors:
            print(f"[FAIL] ABI {err}", file=sys.stderr)
        raise RuntimeError(f"ABI model-to-code refinement failed ({len(errors)} mismatches)")

    result = {**enum_counts, "layout_constants": const_count}
    parts = [f"{v} {k}" for k, v in result.items()]
    print(f"[PASS] ABI model-to-code refinement verified ({', '.join(parts)})")
    return result
