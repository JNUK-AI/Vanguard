"""Fail-closed TOML manifest schema validation for Vanguard configuration files."""

from __future__ import annotations

import math
import re
from typing import Any

_HOOK_NAME_PAIRS: tuple[tuple[str, str], ...] = (
    ("pre_commit", "pre-commit"),
    ("commit_msg", "commit-msg"),
    ("pre_push", "pre-push"),
)

_HOOK_SUBTABLE_KEYS: dict[str, str] = {
    "gates": "list_str",
    "build_dir": "str",
}

_DERIVED_CONST_SCHEMA: dict[str, str] = {
    "lhs": "str",
    "rhs": "str",
    "op": "str",
}

_ABI_ENUM_SCHEMA: dict[str, str] = {
    "sysml_file": "str",
    "sysml_part": "str",
    "cpp_file": "str",
    "cpp_enum": "str",
    "label": "str",
    "group": "str",
    "ordinal_fallback": "bool",
}

_ABI_CONST_SCHEMA: dict[str, str] = {
    "sysml_file": "str",
    "sysml_part": "str",
    "cpp_file": "str",
    "label": "str",
    "constexpr": "list_str",
    "sizeof": "dict_str",
    "offsetof": "dict_pair_str",
    "derived": "dict_derived",
}

_DIR_TARGET_SCHEMA: dict[str, str] = {
    "dir": "str",
    "extensions": "list_str",
}

_AST_PROFILE_SCHEMA: dict[str, str] = {
    "name": "str",
    "flags": "list_str",
    "tu_dirs": "list_str",
    "umbrella_header_dirs": "list_str",
}

_FUZZ_TARGET_SCHEMA: dict[str, str] = {
    "name": "str",
    "kind": "str",
    "source": "str",
    "sources": "list_str",
    "flags": "list_str",
    "run_args": "list_str",
    "observer_symbols": "list_str",
    "corpus_dir": "str",
    "env": "dict_str",
    "libs": "list_str",
    "include_dirs": "list_str",
}

_MUTANT_SCHEMA: dict[str, str] = {
    "id": "str",
    "file": "str",
    "target": "str",
    "replacement": "str",
    "build_cmd": "list_str",
    "check_cmd": "list_str",
    "description": "str",
    "timeout_s": "float",
}

_TEST_SUITE_SCHEMA: dict[str, str] = {
    "name": "str",
    "sources": "list_str",
    "flags": "list_str",
    "libs": "list_str",
    "env": "dict_str",
    "require_all_glob": "str_or_list_str",
    "require_all_globs": "str_or_list_str",
}

_WAIVER_SCHEMA: dict[str, str] = {
    "category": "str",
    "rationale": "str",
    "approved_by": "str",
    "scope": "str",
}

_GATE_SCHEMA: dict[str, str] = {
    "id": "str",
    "category": "str",
    "driver": "str",
    "timeout_s": "float",
    "timeout_sec": "float",  # si-compat
    "max_wall_s": "float",
    "max_wall_sec": "float",  # si-compat
    "max_rss_kb": "int",
    "cmd": "list_str",
    "cwd": "str",
    "env": "dict_str",
    "expected_exit_code": "int",
    "stdout_regex": "str",
    "stderr_regex": "str",
    "forbid_stdout_regex": "str",
    "tests_run": "int",
    "tests_run_regex": "str",
    "build_dir": "str",
    "ctest_bin": "str",
    "label": "str",
    "min_tests": "int",
    "targets": "list_str",
    "target": "str",
    "scope_dirs": "list_str",
    "min_line_pct": "float",
    "min_function_pct": "float",
    "min_branch_pct": "float",
    "min_file_line_pct": "float",
    "min_file_function_pct": "float",
    "min_file_branch_pct": "float",
    "iterations": "int",
    "min_iterations": "int",
    "seed": "int",
    "scan_roots": "list_str",
    "allowed_dynamic_files": "list_str",
    "format": "str",
    "report_file": "str",
    "min_checks": "int",
    "allow_summary_only": "bool",
    "allow_numeric_strings": "bool",
    "disallowed_levels": "list_str",
    "disallowed_sarif_levels": "list_str",
    "sarif_files": "list_str",
    "require_provenance": "bool",
    "provenance_file": "str",
    "reuse_policy": "str",
    "expected_run_id": "str",
    "source_roots": "list_str",
    "allow_unverified_report": "bool",
    "unverified_rationale": "str",
    "min_metrics": "dict_num",
    "max_metrics": "dict_num",
    "mode": "str",
    "entrypoint": "str",
    "subcommands": "list_str",
    "extra_probes": "list_list_str",
    "british_english_allowlist": "list_str",
    "si_units_allowlist": "list_str",
    "stdout_path": "str",
    "stderr_path": "str",
    "test_glob": "str",
    "compiler": "str",
    "gcov_bin": "str",
    "flags": "list_str",
    "include_dirs": "list_str",
    "libs": "list_str",
    "binary_name": "str",
    "scope_dir": "str",
    "require_all_glob": "str_or_list_str",
    "require_all_globs": "str_or_list_str",
    "require_all_fuzz_glob": "str_or_list_str",
    "require_all_fuzz_globs": "str_or_list_str",
    "require_fuzz_assertions": "bool",
    "forbid_ndebug_in_sanitisers": "bool",
    "require_unsigned_overflow_sanitiser": "bool",
    "unsigned_overflow_ignorelist": "list_str",
    "require_stateful_differential_fuzz": "bool",
    "require_stateful_observer_readback": "bool",
    "forbid_unconditional_fuzz_error_accept": "bool",
    "min_stateful_fuzz_runs": "int",
    "min_fuzz_cov_edges": "int",
    "fault_injection": "bool",
    "stack_sources": "list_str",
    "max_function_stack_bytes": "int",
    "stack_overrides": "dict_int",
    "forbid_dynamic_stack": "bool",
    "svg_roots": "list_str",
    "svg_globs": "list_str",
    "min_text_contrast": "float",
    "min_large_text_contrast": "float",
    "min_ui_contrast": "float",
    "min_font_px": "float",
    "require_aria": "bool",
    "check_cvd": "bool",
    "min_cvd_delta": "float",
    "allowed_palette": "list_str",
    "mutants": "table_list:mutants",
    "fuzz_targets": "table_list:fuzz_targets",
    "test_suites": "table_list:test_suites",
}

_LIB_ISOLATION_SCHEMA: dict[str, str] = {
    "lib_dir": "str",
    "extensions": "list_str",
    "forbidden_prefixes": "list_str",
    "forbidden_substrings": "list_str",
}

_SANITISER_SECTION_SCHEMA: dict[str, str] = {
    "compiler": "str",
    "include_dirs": "list_str",
    "allow_empty": "bool",
    "require_all_glob": "str_or_list_str",
    "require_all_globs": "str_or_list_str",
    "require_all_fuzz_glob": "str_or_list_str",
    "require_all_fuzz_globs": "str_or_list_str",
    "require_fuzz_assertions": "bool",
    "forbid_ndebug_in_sanitisers": "bool",
    "require_unsigned_overflow_sanitiser": "bool",
    "unsigned_overflow_ignorelist": "list_str",
    "require_stateful_differential_fuzz": "bool",
    "require_stateful_observer_readback": "bool",
    "forbid_unconditional_fuzz_error_accept": "bool",
    "min_stateful_fuzz_runs": "int",
    "min_fuzz_cov_edges": "int",
    "timeout_s": "float",
    "timeout_sec": "float",  # si-compat
    "fuzz_targets": "table_list:fuzz_targets",
    "test_suites": "table_list:test_suites",
}

_SECTION_SCHEMAS: dict[str, dict[str, str]] = {
    "project": {"name": "str"},
    "toolchain": {"lock_file": "str"},
    "sysml": {
        "roots": "list_str",
        "stdlib_mode": "str",
        "stdlib_path": "str",
        "include_vanguard_normative": "bool",
        "require_direct_doc": "bool",
        "require_wired_defs": "bool",
        "strict_hygiene": "bool",
        "enable_lsp": "bool",
        "subcomponent_globs": "list_str",
    },
    "traceability": {
        "impl_roots": "list_str",
        "python_symbol_roots": "list_str",
        "inline_req_roots": "list_str",
        "inline_req_regex": "str",
        "satisfies_id_regex": "str",
        "module_path_regex": "str",
        "strict_symbol_component_match": "bool",
        "strict_tcb_paths": "bool",
        "extensions": "list_str",
        "tcb_files": "list_str",
        "tcb_globs": "list_str",
        "tcb_path_regex": "str",
        "normative_ref_fields": "list_str",
        "allow_proofless_verified": "bool",
        "require_planned_evidence": "bool",
        "valid_planned_phases": "list_str",
        "component_model_globs": "list_str",
        "ratcheted_modules": "list_str",
        "exclude_under": "dict_list_str",
    },
    "granularity": {
        "enabled": "bool",
        "max_sentences": "int",
        "max_words": "int",
        "require_single_shall": "bool",
        "max_conjunctions": "int",
        "forbid_and_or": "bool",
        "enforce_ste100_on_requirements": "bool",
        "min_children_per_parent": "int",
        "require_leaf_symbol_binding": "bool",
        "forbid_directory_components": "bool",
        "max_components_per_leaf": "int",
        "max_symbols_per_leaf": "int",
    },
    "abi": {
        "enums": "table_list:abi_enums",
        "constants": "table_list:abi_constants",
    },
    "proofs": {
        "smt_dirs": "list_str",
        "smt_globs": "list_str",
        "smt_max_mem_mb": "int",
        "smt_timeout_s": "float",
        "smt_timeout_sec": "float",  # si-compat
        "tla_dirs": "list_str",
        "tla_globs": "list_str",
        "tla_max_heap": "str",
        "tla_timeout_s": "float",
        "tla_timeout_sec": "float",  # si-compat
        "bmc_dirs": "list_str",
        "bmc_globs": "list_str",
        "bmc_include_dirs": "list_str",
        "bmc_cpp_std": "str",
        "bmc_overflow_check": "bool",
        "bmc_unsigned_overflow_check": "bool",
        "bmc_max_mem_mb": "int",
        "bmc_timeout_s": "float",
        "bmc_timeout_sec": "float",  # si-compat
        "timeout_s": "float",
        "timeout_sec": "float",  # si-compat
        "per_requirement": "bool",
        "vacuity_macro": "str",
        "vacuity_probe_id": "str",
        "bmc_linkage_prefixes": "list_str",
        "bmc_static_harnesses": "list_str",
        "forbid_bmc_silent_assume_return": "bool",
        "forbid_no_unwinding_assertions": "bool",
        "forbid_orphan_bmc": "bool",
        "forbid_orphan_smt": "bool",
        "forbid_smt_tautology": "bool",
        "forbid_tla_tautology_invariants": "bool",
        "forbid_vacuous_smt_mutant": "bool",
        "min_tla_distinct_states": "int",
        "require_all_tla_liveness": "bool",
        "require_bmc_component_linkage": "bool",
        "require_bmc_mutator_coverage": "bool",
        "bmc_mutator_coverage_mode": "str",
        "bmc_mutator_waivers": "list_str",
        "bmc_mutator_symbol_waivers": "list_str",
        "max_bmc_mutator_waivers": "int",
        "require_bmc_symbolic_inputs": "bool",
        "require_liveness_for_named_tla": "bool",
        "require_smt_solver_checks": "bool",
        "unwinding_waivers": "list_str",
    },
    "format": {
        "style": "str",
        "forbid_using_namespace": "bool",
        "targets": "table_list:dir_targets",
    },
    "doxygen": {
        "doxyfile": "str",
        "doxygen_bin": "str",
        "compiler": "str",
        "project_roots": "list_str",
        "ast_profiles": "table_list:ast_profiles",
    },
    "ste100": {
        "mode": "str",
        "markdown_files": "list_str",
        "markdown_dirs": "list_str",
        "project_identifiers": "list_str",
        "enforce_british_english": "bool",
        "enforce_metric_si_units": "bool",
        "british_english_allowlist": "list_str",
        "si_units_allowlist": "list_str",
        "acronym_allowlist": "str",
        "check_doxygen_xml": "bool",
        "doxygen_xml_dir": "str",
        "diagnostics_files": "list_str",
        "sysml_doc_roots": "list_str",
        "python_roots": "list_str",
        "extra_text_files": "list_str",
        "comment_targets": "table_list:dir_targets",
    },
    "coverage": {
        "test_glob": "str",
        "compiler": "str",
        "gcov_bin": "str",
        "flags": "list_str",
        "include_dirs": "list_str",
        "libs": "list_str",
        "binary_name": "str",
        "scope_dir": "str",
        "min_line_pct": "float",
        "min_function_pct": "float",
        "min_branch_pct": "float",
        "min_file_line_pct": "float",
        "min_file_branch_pct": "float",
        "timeout_s": "float",
        "timeout_sec": "float",  # si-compat
    },
    "sanitisers": _SANITISER_SECTION_SCHEMA,
    "sanitizers": _SANITISER_SECTION_SCHEMA,  # uk-compat
    "testing": {
        "profile": "str",
        "default_timeout_s": "float",
        "default_timeout_sec": "float",  # si-compat
        "timeout_s": "float",
        "timeout_sec": "float",  # si-compat
        "report_reuse_policy": "str",
        "run_id": "str",
        "require_explicit_waivers": "bool",
        "require_resilience_rollback_gates": "bool",
        "min_resilience_fault_gates": "int",
        "waivers": "table_list:waivers",
        "gates": "table_list:gates",
    },
    "dag": {
        "sysml_file": "str",
        "spec_name": "str",
        "python_package": "str",
        "scan_roots": "list_str",
        "include_regex": "str",
        "module_path_regex": "str",
        "extensions": "list_str",
        "library_isolation": "table_or_list:library_isolation",
    },
    "hooks": {
        "module": "str",
        "build_dir": "str",
        "pre_commit": "hook_table",
        "pre-commit": "hook_table",
        "commit_msg": "hook_table",
        "commit-msg": "hook_table",
        "pre_push": "hook_table",
        "pre-push": "hook_table",
    },
    "commit_report": {
        "report_dir": "str",
        "exempt_trailer": "str",
        "exempt_prefixes": "list_str",
        "exempt_path_globs": "list_str",
        "substantive_path_globs": "list_str",
        "min_exempt_rationale_words": "int",
        "max_trivial_changed_lines": "int",
        "max_trivial_changed_files": "int",
        "max_chore_code_lines": "int",
        "require_executive_summary_first": "bool",
        "min_executive_summary_words": "int",
        "min_visual_aides": "int",
        "require_diagram_types": "list_str",
        "required_sections": "list_str",
        "require_math_expressions": "bool",
        "reject_placeholders": "bool",
        "enforce_british_english": "bool",
        "enforce_metric_si_units": "bool",
        "enforce_in_sysml_verify": "bool",
        "require_iso_date_prefix": "bool",
        "require_commit_date_match": "bool",
    },
    "code_standards": {
        "python_roots": "list_str",
        "cpp_roots": "list_str",
        "include_dirs": "list_str",
        "system_include_dirs": "list_str",
        "cpp_defines": "list_str",
        "extra_clang_args": "list_str",
        "compile_commands": "str",
        "exclude_globs": "list_str",
        "py_max_file_lines": "int",
        "py_max_function_lines": "int",
        "py_max_parameters": "int",
        "py_max_nesting_depth": "int",
        "py_max_cyclomatic_complexity": "int",
        "cpp_max_file_lines": "int",
        "cpp_max_function_lines": "int",
        "cpp_max_parameters": "int",
        "cpp_max_nesting_depth": "int",
        "cpp_max_cyclomatic_complexity": "int",
        "max_commented_code_lines": "int",
        "enforce_assignment_alignment": "bool",
        "cpp_assignment_align_min_run": "int",
        "cpp_standard": "str",
        "clang_bin": "str",
        "clang_timeout_s": "float",
        "clang_workers": "int",
        "clang_max_json_mb": "int",
        "clang_ast_backend": "str",
        "libclang_path": "str",
        "clang_max_memory_mb": "int",
        "require_clang_ast": "bool",
        "forbid_void_cast_calls": "bool",
        "forbid_overflow_prone_ceil_div": "bool",
        "forbid_lossy_status_collapse": "bool",
        "status_collapse_enums": "list_str",
        "forbid_inclusive_span_overflow": "bool",
        "max_clean_allow_per_rule": "dict_int",
        "forbid_cross_module_field_mutation": "bool",
        "encapsulated_types": "list_str",
        "fail_on_empty_inventory": "bool",
        "external_timeout_s": "float",
        "use_clang_ast": "bool",
        "run_clang_tidy": "bool",
        "run_cppcheck": "bool",
        "require_external_tools": "bool",
        "extra_cpp23_features": "list_str",
        "enforce_namespace_matches_directory": "bool",
        "namespace_root_prefix": "str",
        "namespace_strip_prefix": "str",
        "architecture_sysml": "str",
        "architecture_modules": "list_str",
        "enforce_in_sysml_verify": "bool",
    },
    "gtest": {
        "model": "str",
        "single_host": "bool",
        "contracts": "list_str",
    },
    "workbench": {
        "allow_remote_bind": "bool",
    },
}

_NESTED_SCHEMAS: dict[str, dict[str, str]] = {
    "abi_enums": _ABI_ENUM_SCHEMA,
    "abi_constants": _ABI_CONST_SCHEMA,
    "dir_targets": _DIR_TARGET_SCHEMA,
    "ast_profiles": _AST_PROFILE_SCHEMA,
    "fuzz_targets": _FUZZ_TARGET_SCHEMA,
    "test_suites": _TEST_SUITE_SCHEMA,
    "waivers": _WAIVER_SCHEMA,
    "gates": _GATE_SCHEMA,
    "library_isolation": _LIB_ISOLATION_SCHEMA,
    "mutants": _MUTANT_SCHEMA,
}

_KNOWN_TOP_LEVEL: frozenset[str] = frozenset({*_SECTION_SCHEMAS, "custom"})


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
    for key, value in raw.items():
        if key not in _KNOWN_TOP_LEVEL:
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
    "list_list_str": (lambda v: isinstance(v, list) and all(_is_str_list(item) for item in v), "must be a list of string lists"),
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
        msg = "must be a finite number" if (spec[0] is _is_number and isinstance(value, float) and not math.isfinite(value)) else spec[1]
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
            _validate_section_keys(v, _DERIVED_CONST_SCHEMA, f"[{entry_path}]")
            _validate_section_values(v, _DERIVED_CONST_SCHEMA, entry_path)
            continue
        spec = _MAPPING_CHECKS.get(kind)
        if spec is not None and not spec[0](v):
            msg = "must be a finite number" if (spec[0] is _is_number and isinstance(v, float) and not math.isfinite(v)) else spec[1]
            raise ManifestSchemaError(f"Key '{entry_path}' {msg}")


def _validate_table_array(value: Any, schema_key: str, path: str, *, allow_single: bool = False) -> None:
    """Validate an array of TOML tables (or a single table when allow_single is True).

    @satisfies REQ-VG-006-07
    """
    schema = _NESTED_SCHEMAS[schema_key]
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
    for underscore_key, hyphen_key in _HOOK_NAME_PAIRS:
        if underscore_key in hooks_table and hyphen_key in hooks_table:
            raise ManifestSchemaError(
                f"Conflicting hook tables '[hooks.{underscore_key}]' and '[hooks.{hyphen_key}]' in vanguard.toml"
            )
    _validate_section_keys(hooks_table, _SECTION_SCHEMAS["hooks"], "[hooks]")
    for key, value in hooks_table.items():
        if _SECTION_SCHEMAS["hooks"][key] != "hook_table":
            _check_scalar_or_list(value, _SECTION_SCHEMAS["hooks"][key], f"hooks.{key}")
            continue
        _validate_single_hook_table(key, value)


def _validate_single_hook_table(key: str, value: Any) -> None:
    """Validate one hook sub-table entry inside [hooks].

    @satisfies REQ-VG-006-07
    """
    if not isinstance(value, dict):
        raise ManifestSchemaError(f"[hooks.{key}] must be a TOML table")
    _validate_section_keys(value, _HOOK_SUBTABLE_KEYS, f"[hooks.{key}]")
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
    regexes = ("inline_req_regex", "satisfies_id_regex", "module_path_regex", "tcb_path_regex", "include_regex", "stdout_regex", "stderr_regex", "forbid_stdout_regex", "tests_run_regex")
    for key in regexes:
        if key not in table:
            continue
        try:
            pat = re.compile(str(table[key]))
        except re.error as exc:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' is not a valid regex: {exc}") from exc
        if key == "tests_run_regex" and pat.groups < 1:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must contain at least one capture group")


def _validate_numeric_and_regex_semantics(table: dict[str, Any], prefix: str) -> None:
    """Check finite positive timeouts, coverage ranges, positive counts, and regex syntax.

    @satisfies REQ-VG-006-06
    """
    timeouts = ("timeout_s", "timeout_sec", "default_timeout_s", "default_timeout_sec", "smt_timeout_s", "tla_timeout_s", "bmc_timeout_s", "clang_timeout_s", "external_timeout_s", "max_wall_s", "max_wall_sec")  # si-compat
    pcts = ("min_line_pct", "min_function_pct", "min_branch_pct", "min_file_line_pct", "min_file_function_pct", "min_file_branch_pct")
    int_floors = (
        (("min_tests", "min_iterations", "iterations", "tests_run", "max_rss_kb", "py_max_function_lines", "py_max_parameters", "py_max_nesting_depth", "py_max_cyclomatic_complexity", "max_words", "max_sentences", "max_symbols_per_leaf", "max_components_per_leaf"), 1),
        (("py_max_file_lines", "cpp_max_file_lines"), 0),
    )
    for key in timeouts:
        if key in table and float(table[key]) <= 0.0:
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must be > 0 (got {table[key]!r})")
    for key in pcts:
        if key in table and not (0.0 <= float(table[key]) <= 100.0):
            raise ManifestSchemaError(f"Key '{prefix}.{key}' must lie in [0, 100] (got {table[key]!r})")
    for keys, floor in int_floors:
        for key in keys:
            if key in table and int(table[key]) < floor:
                raise ManifestSchemaError(f"Key '{prefix}.{key}' must be >= {floor} (got {table[key]!r})")
    _validate_regex_semantics(table, prefix)


def _validate_gate_semantics(gates: list[dict[str, Any]]) -> None:
    """Reject duplicate gate IDs and enforce mandatory fields for configured drivers.

    @satisfies REQ-VG-006-06
    """
    seen: set[str] = set()
    req_fields: dict[str, tuple[str, ...]] = {
        "command": ("cmd",), "python_unittest": ("targets",),
        "python_coverage": ("scope_dirs", "targets"),
        "python_fuzz": ("target",), "structured_report": ("format", "report_file"),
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
        schema = _SECTION_SCHEMAS[section_name]
        _validate_section_keys(section_val, schema, f"[{section_name}]")
        _validate_section_values(section_val, schema, section_name)
    _validate_semantic_constraints(raw)
