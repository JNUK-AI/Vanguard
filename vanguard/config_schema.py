"""Fail-closed TOML manifest schema validation for Vanguard configuration files."""

from __future__ import annotations

import math
import re
from typing import Any

from .config_schema_tables import (
    DERIVED_CONST_SCHEMA,
    ENV_RESOURCES_SCHEMA,
    HOOK_NAME_PAIRS,
    HOOK_SUBTABLE_KEYS,
    get_known_top_level,
    get_nested_schema,
    get_section_schema,
)


class ManifestSchemaError(RuntimeError, ValueError):
    """Error raised when a TOML manifest violates the Vanguard configuration schema.

    @satisfies REQ-VG-006-06
    """


def _check_alias_conflicts(raw: dict[str, Any]) -> None:
    """Reject simultaneous British and legacy American sanitiser tables.

    @satisfies REQ-VG-006-06
    """
    if "sanitisers" in raw and "sanitizers" in raw:  # uk-compat
        raise ManifestSchemaError(
            "Conflicting manifest tables '[sanitisers]' and '[sanitizers]' in vanguard.toml"  # uk-compat
        )


def _validate_top_level_tables(raw: Any) -> None:
    """Verify every top-level manifest entry is a recognised TOML table.

    @satisfies REQ-VG-006-06
    """
    if not isinstance(raw, dict):
        raise ManifestSchemaError("Manifest root must be a TOML table")
    _check_alias_conflicts(raw)
    known = get_known_top_level()
    for key, value in raw.items():
        if key not in known:
            raise ManifestSchemaError(f"Unknown top-level manifest table '[{key}]'")
        if not isinstance(value, dict):
            raise ManifestSchemaError(f"Top-level manifest entry '{key}' must be a TOML table")


def _validate_section_keys(table: dict[str, Any], schema: dict[str, str], label: str) -> None:
    """Reject unrecognised keys inside a declared manifest table.

    @satisfies REQ-VG-006-06
    """
    for key in table:
        if key not in schema:
            raise ManifestSchemaError(f"Unrecognised key '{key}' in {label}")


def _is_number(value: Any) -> bool:
    """Return True when value is a finite int or float and not a boolean.

    @satisfies REQ-VG-006-07
    """
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _is_str_list(value: Any) -> bool:
    """Return True when value is a list containing only strings.

    @satisfies REQ-VG-006-07
    """
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


_SCALAR_CHECKS: dict[str, tuple[Any, str]] = {
    "str": (lambda v: isinstance(v, str), "must be a string"),
    "bool": (lambda v: isinstance(v, bool), "must be a boolean"),
    "int": (lambda v: isinstance(v, int) and not isinstance(v, bool), "must be an integer"),
    "float": (_is_number, "must be a number"),
    "list_str": (_is_str_list, "must be a list of strings"),
    "list_list_str": (
        lambda v: isinstance(v, list) and all(_is_str_list(item) for item in v),
        "must be a list of string lists",
    ),
    "str_or_list_str": (lambda v: isinstance(v, str) or _is_str_list(v), "must be a string or list of strings"),
}

_MAPPING_CHECKS: dict[str, tuple[Any, str]] = {
    "dict_str": (lambda v: isinstance(v, str), "must be a string"),
    "dict_int": (lambda v: isinstance(v, int) and not isinstance(v, bool), "must be an integer"),
    "dict_num": (_is_number, "must be a number"),
    "dict_list_str": (_is_str_list, "must be a list of strings"),
    "dict_pair_str": (lambda v: _is_str_list(v) and len(v) == 2, "must be a 2-element list of strings"),
}


def _check_scalar_or_list(value: Any, kind: str, path: str) -> None:
    """Validate scalar and homogeneous string-list manifest values.

    @satisfies REQ-VG-006-07
    """
    spec = _SCALAR_CHECKS.get(kind)
    if spec is not None and not spec[0](value):
        is_non_finite = spec[0] is _is_number and isinstance(value, float) and not math.isfinite(value)
        msg = "must be a finite number" if is_non_finite else spec[1]
        raise ManifestSchemaError(f"Key '{path}' {msg}")


def _validate_mapping_table(value: Any, kind: str, path: str) -> None:
    """Validate free-key mapping tables such as exclude_under, env, and ABI sub-tables.

    @satisfies REQ-VG-006-07
    """
    if not isinstance(value, dict):
        raise ManifestSchemaError(f"Key '{path}' must be a TOML table")
    for k, v in value.items():
        entry_path = f"{path}.{k}"
        if kind == "dict_derived":
            if not isinstance(v, dict):
                raise ManifestSchemaError(f"Key '{entry_path}' must be a TOML table")
            _validate_section_keys(v, DERIVED_CONST_SCHEMA, f"[{entry_path}]")
            _validate_section_values(v, DERIVED_CONST_SCHEMA, entry_path)
            continue
        spec = _MAPPING_CHECKS.get(kind)
        if spec is not None and not spec[0](v):
            is_non_finite = spec[0] is _is_number and isinstance(v, float) and not math.isfinite(v)
            msg = "must be a finite number" if is_non_finite else spec[1]
            raise ManifestSchemaError(f"Key '{entry_path}' {msg}")


def _validate_table_array(value: Any, schema_key: str, path: str, *, allow_single: bool = False) -> None:
    """Validate an array of TOML tables (or a single table when allow_single is True).

    @satisfies REQ-VG-006-07
    """
    schema = get_nested_schema(schema_key)
    if allow_single and isinstance(value, dict):
        _validate_section_keys(value, schema, f"[{path}]")
        _validate_section_values(value, schema, path)
        return
    if not isinstance(value, list):
        raise ManifestSchemaError(f"Key '{path}' must be an array of TOML tables")
    for idx, entry in enumerate(value):
        item_path = f"{path}[{idx}]"
        if not isinstance(entry, dict):
            raise ManifestSchemaError(f"Entry '{item_path}' must be a TOML table")
        _validate_section_keys(entry, schema, f"[{item_path}]")
        _validate_section_values(entry, schema, item_path)


def _validate_hook_tables(hooks_table: dict[str, Any]) -> None:
    """Validate [hooks] conflict pairs, sub-table types, keys, and gate list shapes.

    @satisfies REQ-VG-006-07
    """
    for underscore_key, hyphen_key in HOOK_NAME_PAIRS:
        if underscore_key in hooks_table and hyphen_key in hooks_table:
            raise ManifestSchemaError(
                f"Conflicting hook tables '[hooks.{underscore_key}]' and '[hooks.{hyphen_key}]' in vanguard.toml"
            )
    schema = get_section_schema("hooks")
    _validate_section_keys(hooks_table, schema, "[hooks]")
    for key, value in hooks_table.items():
        if schema[key] != "hook_table":
            _check_scalar_or_list(value, schema[key], f"hooks.{key}")
            continue
        _validate_single_hook_table(key, value)


def _validate_single_hook_table(key: str, value: Any) -> None:
    """Validate one hook sub-table entry inside [hooks].

    @satisfies REQ-VG-006-07
    """
    if not isinstance(value, dict):
        raise ManifestSchemaError(f"[hooks.{key}] must be a TOML table")
    _validate_section_keys(value, HOOK_SUBTABLE_KEYS, f"[hooks.{key}]")
    if "build_dir" in value:
        _check_scalar_or_list(value["build_dir"], "str", f"hooks.{key}.build_dir")
    if "gates" not in value:
        return
    if not isinstance(value["gates"], list):
        raise ManifestSchemaError(f"[hooks.{key}].gates must be a list of gate name strings")
    if not _is_str_list(value["gates"]):
        raise ManifestSchemaError(f"[hooks.{key}].gates entries must be non-empty strings")


def _validate_section_values(table: dict[str, Any], schema: dict[str, str], prefix: str) -> None:
    """Validate every key value inside a table against its declared schema descriptor.

    @satisfies REQ-VG-006-07
    """
    for key, value in table.items():
        kind = schema[key]
        path = f"{prefix}.{key}"
        if kind.startswith("table_list:"):
            _validate_table_array(value, kind.split(":", 1)[1], path)
        elif kind.startswith("table_or_list:"):
            _validate_table_array(value, kind.split(":", 1)[1], path, allow_single=True)
        elif kind.startswith("dict_"):
            _validate_mapping_table(value, kind, path)
        else:
            _check_scalar_or_list(value, kind, path)


def _validate_regex_semantics(table: dict[str, Any], prefix: str) -> None:
    """Validate regex syntax and required capture groups inside a manifest table.

    @satisfies REQ-VG-006-06
    """
    regexes = (
        "inline_req_regex",
        "satisfies_id_regex",
        "module_path_regex",
        "tcb_path_regex",
        "include_regex",
        "stdout_regex",
        "stderr_regex",
        "forbid_stdout_regex",
        "tests_run_regex",
        "expected_failure_regex",
    )
    for key in regexes:
        if key not in table:
            continue
        try:
            pat = re.compile(str(table[key]))
        except re.error as exc:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' is not a valid regex: {exc}") from exc
        if key == "tests_run_regex" and pat.groups < 1:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must contain at least one capture group")


def _check_int_floor(table: dict[str, Any], keys: tuple[str, ...], floor: int, prefix: str) -> None:
    """Validate integer minimum bounds for a group of manifest keys.

    @satisfies REQ-VG-006-06
    """
    for key in keys:
        if key in table and int(table[key]) < floor:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must be >= {floor} (got {table[key]!r})")


def _validate_numeric_and_regex_semantics(table: dict[str, Any], prefix: str) -> None:
    """Check finite positive timeouts, coverage ranges, positive counts, and regex syntax.

    @satisfies REQ-VG-006-06
    """
    timeouts = (
        "timeout_s", "timeout_sec", "default_timeout_s", "default_timeout_sec",  # si-compat
        "smt_timeout_s", "tla_timeout_s", "bmc_timeout_s", "clang_timeout_s",
        "external_timeout_s", "max_wall_s", "max_wall_sec",  # si-compat
    )
    pcts = (
        "min_line_pct", "min_function_pct", "min_branch_pct",
        "min_file_line_pct", "min_file_function_pct", "min_file_branch_pct",
    )
    pos_ints = (
        "min_tests", "min_iterations", "iterations", "tests_run", "max_rss_kb",
        "py_max_function_lines", "py_max_parameters", "py_max_nesting_depth",
        "py_max_cyclomatic_complexity", "max_words", "max_sentences",
        "max_symbols_per_leaf", "max_components_per_leaf",
    )
    for key in timeouts:
        if key in table and float(table[key]) <= 0.0:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must be > 0 (got {table[key]!r})")
    for key in pcts:
        if key in table and not (0.0 <= float(table[key]) <= 100.0):
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must lie in [0, 100] (got {table[key]!r})")
    _check_int_floor(table, pos_ints, 1, prefix)
    _check_int_floor(table, ("py_max_file_lines", "cpp_max_file_lines", "workers"), 0, prefix)
    _validate_regex_semantics(table, prefix)


def _validate_gate_semantics(gates: list[dict[str, Any]]) -> None:
    """Reject duplicate gate IDs and enforce mandatory fields for configured drivers.

    @satisfies REQ-VG-006-06
    """
    seen: set[str] = set()
    req_fields: dict[str, tuple[str, ...]] = {
        "command": ("cmd",),
        "python_unittest": ("targets",),
        "python_coverage": ("scope_dirs", "targets"),
        "python_fuzz": ("target",),
        "structured_report": ("format", "report_file"),
    }
    for idx, gate in enumerate(gates):
        prefix = f"testing.gates[{idx}]"
        gid = str(gate.get("id", "")).strip()
        if gid and gid in seen:
            raise ManifestSchemaError(f"Duplicate gate id '{gid}' at '{prefix}.id'")
        if gid:
            seen.add(gid)
        _validate_numeric_and_regex_semantics(gate, prefix)
        driver = str(gate.get("driver", "")).strip()
        for field in req_fields.get(driver, ()):
            if not gate.get(field):
                raise ManifestSchemaError(f"Key '{prefix}.{field}' is required for driver '{driver}'")
        if driver == "python_fuzz" and ":" not in str(gate.get("target", "")):
            raise ManifestSchemaError(f"Key '{prefix}.target' must use 'module:callable'")


def _validate_doxygen_ast_profiles(profiles: list[dict[str, Any]]) -> None:
    """Reject duplicate profile names and shared header or TU dirs across AST profiles.

    @satisfies REQ-VG-006-06
    """
    seen_names: set[str] = set()
    seen_dirs: dict[str, dict[str, str]] = {"umbrella_header_dirs": {}, "tu_dirs": {}}
    for idx, profile in enumerate(profiles):
        if not isinstance(profile, dict):
            continue
        cur_label = str(profile.get("name", "")).strip() or f"ast_profiles[{idx}]"
        if cur_label in seen_names:
            raise ManifestSchemaError(f"Duplicate doxygen.ast_profiles name '{cur_label}'")
        seen_names.add(cur_label)
        for field in ("umbrella_header_dirs", "tu_dirs"):
            entries = profile.get(field)
            if not isinstance(entries, list):
                continue
            mapping = seen_dirs[field]
            for raw_dir in entries:
                norm = str(raw_dir).strip().rstrip("/")
                if norm in mapping:
                    prev_label = mapping[norm]
                    raise ManifestSchemaError(
                        f"Duplicate {field} entry '{norm}' across doxygen.ast_profiles '{prev_label}' and '{cur_label}'"
                    )
                mapping[norm] = cur_label


def _validate_semantic_constraints(raw: dict[str, Any]) -> None:
    """Run semantic range, regex, duplicate-ID, and per-driver checks across manifest tables.

    @satisfies REQ-VG-006-06
    """
    for section_name, section_val in raw.items():
        if section_name == "custom":
            continue
        _validate_numeric_and_regex_semantics(section_val, section_name)
    testing = raw.get("testing")
    if isinstance(testing, dict) and isinstance(testing.get("gates"), list):
        _validate_gate_semantics(testing["gates"])
    doxygen = raw.get("doxygen")
    if isinstance(doxygen, dict) and isinstance(doxygen.get("ast_profiles"), list):
        _validate_doxygen_ast_profiles(doxygen["ast_profiles"])


def _validate_environment_section(env_table: dict[str, Any]) -> None:
    """Validate optional [environment] and [environment.resources] manifest tables.

    @satisfies REQ-VG-006-07
    """
    schema = get_section_schema("environment")
    _validate_section_keys(env_table, schema, "[environment]")
    for key, value in env_table.items():
        if key == "resources":
            if not isinstance(value, dict):
                raise ManifestSchemaError("[environment.resources] must be a TOML table")
            _validate_section_keys(value, ENV_RESOURCES_SCHEMA, "[environment.resources]")
            _validate_section_values(value, ENV_RESOURCES_SCHEMA, "environment.resources")
            for rkey in ("cpus", "memory_bytes", "pids_limit"):
                if rkey in value and value[rkey] <= 0:
                    raise ManifestSchemaError(f"Key 'environment.resources.{rkey}' must be > 0 (got {value[rkey]!r})")
        elif schema[key].startswith("dict_"):
            _validate_mapping_table(value, schema[key], f"environment.{key}")
        else:
            _check_scalar_or_list(value, schema[key], f"environment.{key}")


def validate_manifest_schema(raw: dict[str, Any]) -> None:
    """Validate a parsed vanguard.toml dictionary fail closed against the schema.

    @satisfies REQ-VG-006-07
    """
    _validate_top_level_tables(raw)
    for section_name, section_val in raw.items():
        if section_name == "custom":
            continue
        if section_name == "hooks":
            _validate_hook_tables(section_val)
            continue
        if section_name == "environment":
            _validate_environment_section(section_val)
            continue
        schema = get_section_schema(section_name)
        _validate_section_keys(section_val, schema, f"[{section_name}]")
        _validate_section_values(section_val, schema, section_name)
    _validate_semantic_constraints(raw)
