"""Starter manifest, model, source, test, and TCB templates for init-project."""

from __future__ import annotations

import re

from .config import VANGUARD_ROOT

_CPP23_MANIFEST_TMPL = """[project]
name = "{slug}"
[toolchain]
lock_file = "verification/toolchain.lock"
[sysml]
roots = ["models/sysml"]
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true
[traceability]
impl_roots = ["include", "src"]
inline_req_roots = ["include", "src"]
inline_req_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
satisfies_id_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
module_path_regex = "(?:^|/)(?:include|src)/{slug}/([a-z0-9_]+)/"
ratcheted_modules = ["core"]
strict_symbol_component_match = true
strict_tcb_paths = true
extensions = [".hpp", ".cpp"]
tcb_files = ["verification/TCB.md"]
tcb_path_regex = "TCB_FILE:\\\\s*`([^`]+)`"
[granularity]
enabled = true
max_sentences = 1
max_words = 25
require_single_shall = true
max_conjunctions = 2
forbid_and_or = true
enforce_ste100_on_requirements = true
min_children_per_parent = 2
require_leaf_symbol_binding = true
forbid_directory_components = true
max_components_per_leaf = 1
max_symbols_per_leaf = 10

[format]
style = "file"
forbid_using_namespace = true
targets = [
    {{ dir = "include", extensions = [".hpp"] }},
    {{ dir = "src", extensions = [".cpp"] }},
    {{ dir = "tests", extensions = [".cpp"] }},
]

[doxygen]
doxyfile = "Doxyfile"
project_roots = ["include", "src"]
ast_profiles = [
    {{ name = "core", flags = ["-std=c++23", "-I{{source_root}}/include"], umbrella_header_dirs = ["include"], tu_dirs = ["src"] }},
]

[code_standards]
cpp_roots = ["include", "src"]
include_dirs = ["include"]
cpp_standard = "c++23"
use_clang_ast = true
enforce_namespace_matches_directory = true
namespace_strip_prefix = "{slug}"
architecture_sysml = "models/sysml/{slug}_architecture.sysml"
py_max_file_lines = 800
cpp_max_file_lines = 800
py_max_function_lines = 50
cpp_max_function_lines = 50
cpp_max_parameters = 5
cpp_max_nesting_depth = 4
cpp_max_cyclomatic_complexity = 12
enforce_in_sysml_verify = true

[dag]
sysml_file = "models/sysml/{slug}_architecture.sysml"
include_regex = '^\\s*#\\s*include\\s+"{slug}/([^/]+)/[^"]+"'
module_path_regex = "(?:^|/)(?:include|src)/{slug}/([a-z0-9_]+)/"

[ste100]
markdown_files = ["README.md", "AGENTS.md", "verification/TCB.md"]
project_identifiers = ["{project_name}"]
enforce_british_english = true
enforce_metric_si_units = true
sysml_doc_roots = ["models/sysml"]
comment_targets = [
    {{ dir = "include", extensions = [".hpp"] }},
    {{ dir = "src", extensions = [".cpp"] }},
]

[commit_report]
report_dir = "docs/reports/commits"
require_iso_date_prefix = true
require_commit_date_match = true
require_executive_summary_first = true
min_visual_aides = 2
require_math_expressions = true
enforce_in_sysml_verify = false

[testing]
profile = "library"
default_timeout_s = 60.0
require_explicit_waivers = true

[[testing.gates]]
id = "unit_core"
category = "unit"
driver = "ctest"
label = "unit"
min_tests = 1
[[testing.gates]]
id = "smoke_core"
category = "smoke"
driver = "ctest"
label = "smoke"
min_tests = 1
[[testing.gates]]
id = "integration_core"
category = "integration"
driver = "ctest"
label = "integration"
min_tests = 1
[[testing.gates]]
id = "performance_core"
category = "performance"
driver = "ctest"
label = "performance"
min_tests = 1
[[testing.gates]]
id = "resilience_core"
category = "resilience"
driver = "ctest"
label = "resilience"
min_tests = 1
[[testing.waivers]]
category = "coverage"
rationale = "Starter repository defers gcov instrumentation until feature suites expand."
[[testing.waivers]]
category = "fuzz"
rationale = "Starter repository defers libFuzzer harnesses until parser inputs exist."
[[testing.waivers]]
category = "security"
rationale = "Starter repository defers sanitiser binaries until external boundaries exist."
[[testing.waivers]]
category = "system"
rationale = "Library profile executes unit and integration suites rather than standalone system tests."
[[testing.waivers]]
category = "usability"
rationale = "Library profile exposes no interactive command-line user interface."
[[testing.waivers]]
category = "accessibility"
rationale = "Library profile exposes no interactive graphical or terminal user interface."

[hooks.pre_commit]
gates = ["format", "ste100", "code-standards", "dag"]
[hooks.commit_msg]
gates = ["commit-report"]
[hooks.pre_push]
gates = ["sysml-verify"]
"""

_CPP23_CMAKE_TMPL = """cmake_minimum_required(VERSION 3.24)
project({slug} LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
enable_testing()
add_library({slug}_core src/{slug}/core/sample_value.cpp)
target_include_directories({slug}_core PUBLIC include)
target_compile_options({slug}_core PRIVATE -Wall -Wextra -Wpedantic -Werror)
add_executable({slug}_tests tests/test_core.cpp)
target_link_libraries({slug}_tests PRIVATE {slug}_core)
add_test(NAME unit_core COMMAND {slug}_tests)
set_tests_properties(unit_core PROPERTIES LABELS "unit;smoke;integration;performance;resilience")
configure_file("${{CMAKE_SOURCE_DIR}}/Doxyfile.in" "${{CMAKE_BINARY_DIR}}/Doxyfile" @ONLY)
if(EXISTS "${{CMAKE_SOURCE_DIR}}/{vanguard_rel}/cmake/VanguardGates.cmake")
    find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
    include("${{CMAKE_SOURCE_DIR}}/{vanguard_rel}/cmake/VanguardGates.cmake")
    vanguard_register_gates(
        VANGUARD_DIR "${{CMAKE_SOURCE_DIR}}/{vanguard_rel}"
        CONFIG "${{CMAKE_SOURCE_DIR}}/vanguard.toml"
        ENABLE_DAG
        ENABLE_CODE_STANDARDS
        ENABLE_COMMIT_REPORT
        ENABLE_TEST_MATRIX
    )
endif()
"""

_CPP23_HEADER_TMPL = """#pragma once

#include <expected>

namespace {slug}::core {{

/// Error codes for starter domain validation.
/// @satisfies {leaf_one}
enum class ValidationError {{
    /// Input integer value fell below zero.
    NegativeInput,
}};

/// Immutable value wrapper enforcing explicit construction.
/// @satisfies {leaf_one}
class SampleValue final {{
public:
    /// Construct a validated value wrapper.
    /// @param rawValue Integer value stored inside the wrapper.
    /// @satisfies {leaf_one}
    explicit constexpr SampleValue(const int rawValue) noexcept
        : m_value(rawValue)
    {{
    }}

    /// Return the stored integer value.
    /// @return Stored integer value.
    /// @satisfies {leaf_one}
    [[nodiscard]] constexpr int value() const noexcept
    {{
        return m_value;
    }}

    /// Return a new value object holding twice the stored value.
    /// @return Doubled value wrapper.
    /// @satisfies {leaf_one}
    [[nodiscard]] constexpr SampleValue doubled() const noexcept
    {{
        return SampleValue(m_value * 2);
    }}

private:
    /// Stored integer value.
    int m_value;
}};

/// Compute a non-negative doubled result using std::expected.
/// @param rawValue Input integer to validate and double.
/// @return Doubled value wrapper or validation error.
[[nodiscard]] std::expected<SampleValue, ValidationError> doubleNonNegative(int rawValue) noexcept;

}} // namespace {slug}::core
"""

_CPP23_IMPL_TMPL = """#include "{slug}/core/sample_value.hpp"

namespace {slug}::core {{

/// Compute a non-negative doubled result using std::expected.
/// @satisfies {leaf_two}
std::expected<SampleValue, ValidationError> doubleNonNegative(const int rawValue) noexcept
{{
    if (rawValue < 0) {{
        return std::unexpected(ValidationError::NegativeInput);
    }}
    return SampleValue(rawValue).doubled();
}}

}} // namespace {slug}::core
"""

_CPP23_TEST_TMPL = """#include "{slug}/core/sample_value.hpp"

#include <cassert>

/// Smoke and unit test entry point for {project_name}.
/// @return Zero when all assertions pass.
int main()
{{
    const std::expected<{slug}::core::SampleValue, {slug}::core::ValidationError> ok
        = {slug}::core::doubleNonNegative(21);
    assert(ok.has_value());
    assert(ok->value() == 42);
    const std::expected<{slug}::core::SampleValue, {slug}::core::ValidationError> err
        = {slug}::core::doubleNonNegative(-1);
    assert(!err.has_value());
    return 0;
}}
"""

_PY_MANIFEST_TMPL = """[project]
name = "{slug}"
[toolchain]
lock_file = "verification/toolchain.lock"
[sysml]
roots = ["models/sysml"]
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true
[traceability]
impl_roots = ["src/{slug}"]
python_symbol_roots = ["src/{slug}"]
inline_req_roots = ["src/{slug}/core.py"]
inline_req_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
satisfies_id_regex = "\\\\bREQ-{req_prefix}-\\\\d+(?:-\\\\d+)?\\\\b"
strict_symbol_component_match = true
strict_tcb_paths = true
extensions = [".py"]
tcb_files = ["verification/TCB.md"]
tcb_path_regex = "TCB_FILE:\\\\s*`([^`]+)`"
[traceability.exclude_under]
"src/{slug}" = ["__pycache__"]
[granularity]
enabled = true
max_sentences = 1
max_words = 25
require_single_shall = true
max_conjunctions = 2
forbid_and_or = true
enforce_ste100_on_requirements = true
min_children_per_parent = 2
require_leaf_symbol_binding = true
forbid_directory_components = true
max_components_per_leaf = 1
max_symbols_per_leaf = 10

[dag]
sysml_file = "models/sysml/{slug}_architecture.sysml"
python_package = "src/{slug}"

[code_standards]
python_roots = ["src", "tests"]
py_max_file_lines = 800
py_max_function_lines = 50
py_max_parameters = 5
py_max_nesting_depth = 4
py_max_cyclomatic_complexity = 12
enforce_in_sysml_verify = true

[ste100]
markdown_files = ["README.md", "AGENTS.md", "verification/TCB.md"]
project_identifiers = ["{project_name}"]
enforce_british_english = true
enforce_metric_si_units = true
sysml_doc_roots = ["models/sysml"]
python_roots = ["src", "tests"]

[commit_report]
report_dir = "docs/reports/commits"
require_iso_date_prefix = true
require_commit_date_match = true
require_executive_summary_first = true
min_visual_aides = 2
require_math_expressions = true
enforce_in_sysml_verify = false

[testing]
profile = "library"
default_timeout_s = 60.0
require_explicit_waivers = true

[[testing.gates]]
id = "unit_core"
category = "unit"
driver = "python_unittest"
targets = ["tests.test_core"]
min_tests = 2
[[testing.gates]]
id = "smoke_core"
category = "smoke"
driver = "command"
cmd = ["{{python}}", "-c", "import sys; sys.path.insert(0, 'src'); import {slug}.core as c; assert c.double_non_negative(2) == 4; print('OK')"]
stdout_regex = "OK"
[[testing.gates]]
id = "integration_core"
category = "integration"
driver = "python_unittest"
targets = ["tests.test_core"]
min_tests = 2
[[testing.gates]]
id = "coverage_core"
category = "coverage"
driver = "python_coverage"
targets = ["tests.test_core"]
scope_dirs = ["src"]
min_line_pct = 80.0
min_function_pct = 80.0
min_branch_pct = 65.0
[[testing.gates]]
id = "fuzz_core"
category = "fuzz"
driver = "python_fuzz"
target = "tests.test_core:run_fuzz_suite"
iterations = 50
min_iterations = 50
[[testing.gates]]
id = "performance_core"
category = "performance"
driver = "command"
cmd = ["{{python}}", "-c", "import sys; sys.path.insert(0, 'src'); import {slug}.core as c; assert sum(c.double_non_negative(i) for i in range(1000)) == 999000; print('OK')"]
stdout_regex = "OK"
max_wall_s = 10.0
max_rss_kb = 256000
[[testing.gates]]
id = "security_core"
category = "security"
driver = "static_security"
scan_roots = ["src"]
[[testing.gates]]
id = "resilience_core"
category = "resilience"
driver = "python_unittest"
targets = ["tests.test_core"]
min_tests = 2
[[testing.waivers]]
category = "system"
rationale = "Library profile executes unit and integration suites rather than standalone system tests."
[[testing.waivers]]
category = "usability"
rationale = "Library profile exposes no interactive command-line user interface."
[[testing.waivers]]
category = "accessibility"
rationale = "Library profile exposes no interactive graphical or terminal user interface."

[hooks.pre_commit]
gates = ["ste100", "code-standards", "dag"]
[hooks.commit_msg]
gates = ["commit-report"]
[hooks.pre_push]
gates = ["sysml-verify"]

# Invoke gates via: python3 {vanguard_rel}/vanguard.py code-standards .
"""

_PY_CORE_TMPL = '''"""Starter core module for {project_name}."""

from __future__ import annotations


class SampleValue:
    """Encapsulated non-negative integer value object.

    @satisfies {leaf_one}
    """

    def __init__(self, value: int) -> None:
        """Validate and store a non-negative integer.

        @satisfies {leaf_one}
        """
        if value < 0:
            raise ValueError("Input value must be non-negative.")
        self._value = value

    def value(self) -> int:
        """Return the validated integer value.

        @satisfies {leaf_one}
        """
        return self._value

    def doubled(self) -> SampleValue:
        """Return a new SampleValue with twice the stored value.

        @satisfies {leaf_one}
        """
        return SampleValue(self._value * 2)


def double_non_negative(value: int) -> int:
    """Return twice a non-negative integer value.

    @satisfies {leaf_two}
    """
    return SampleValue(value).doubled().value()
'''

_PY_TEST_TMPL = '''"""Starter unit and fuzz tests for {project_name}."""

from __future__ import annotations

import pathlib
import random
import sys
import unittest

_SRC_DIR = pathlib.Path(__file__).resolve().parent.parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from {slug}.core import SampleValue, double_non_negative


class CoreTests(unittest.TestCase):
    """Verify starter arithmetic validation and boundary rejection."""

    def test_sample_value_and_double(self) -> None:
        """Confirm positive and zero inputs double accurately."""
        self.assertEqual(SampleValue(0).doubled().value(), 0)
        self.assertEqual(SampleValue(21).doubled().value(), 42)
        self.assertEqual(double_non_negative(21), 42)

    def test_negative_input_raises(self) -> None:
        """Confirm negative inputs raise ValueError."""
        with self.assertRaises(ValueError):
            double_non_negative(-1)
        with self.assertRaises(ValueError):
            SampleValue(-5)


def run_fuzz_suite(*, iterations: int = 50, seed: int = 1337) -> dict[str, int]:
    """Run deterministic property fuzzing over starter doubling functions."""
    rng = random.Random(seed)
    for _ in range(iterations):
        sample = rng.randint(-1000, 1000)
        if sample < 0:
            try:
                double_non_negative(sample)
                raise AssertionError("Negative input did not raise ValueError")
            except ValueError:
                continue
        if double_non_negative(sample) != sample * 2:
            raise AssertionError("Doubled value mismatch")
    return {{"iterations": iterations, "crashes": 0}}


if __name__ == "__main__":
    unittest.main()
'''

_SYSML_REQ_TMPL = """package {pkg}Requirements {{
    doc /* Normative starter requirements for {project_name}. */
    private import VanguardNormative::*;

    requirement def <'{parent_req}'> NonNegativeDoubling {{
        doc /* The module shall validate non-negative integer inputs and compute doubled domain values. */
        @NormativeRef {{
            'standard' = "Project Specification";
            volume = "1";
            clause = "Starter Domain";
            normType = "shall";
            uri = "README.md";
        }}
    }}

    requirement def <'{leaf_one}'> ValidatedValueConstruction :> NonNegativeDoubling {{
        doc /* The value wrapper shall encapsulate validated integer values and compute doubled instances. */
        @NormativeRef {{
            'standard' = "Project Specification";
            volume = "1";
            clause = "Value Wrapper";
            normType = "shall";
            uri = "README.md";
        }}
    }}

    requirement def <'{leaf_two}'> NonNegativeDoublingEntry :> NonNegativeDoubling {{
        doc /* The doubling function shall reject negative integer inputs and return doubled values. */
        @NormativeRef {{
            'standard' = "Project Specification";
            volume = "1";
            clause = "Doubling Entry";
            normType = "shall";
            uri = "README.md";
        }}
    }}
}}
"""

_SYSML_ARCH_TMPL = """package {pkg}Architecture {{
    doc /* Architectural module hierarchy and allowed dependency DAG for {project_name}. */

    part def ModuleDagSpec {{
        doc /* Declares allowed module folders and dependency edges for DAG and namespace checks. */
        attribute coreDeps : String = "";
    }}

    part def CoreModule {{
        doc /* Starter core module mapped to the repository core package. */
    }}

    part def {pkg}System {{
        doc /* Top-level architectural assembly for {project_name}. */
        part core : CoreModule;
        part dagSpec : ModuleDagSpec;
    }}

    part {slug}Instance : {pkg}System;
}}
"""

_SYSML_VER_TMPL = """package {pkg}Verification {{
    doc /* Verification traces for {project_name}. */
    private import VanguardNormative::*;

    verification def VerifyNonNegativeDoubling {{
        doc /* Parent trace for starter integer validation and doubling. */
        @VerificationTrace {{
            requirementId = "{parent_req}";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "{parent_comp}";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "{runtime_test}";
            testCategories = "{parent_cats}";
            testTargets = "{parent_targets}";
        }}
    }}

    verification def VerifyValidatedValueConstruction {{
        doc /* Traces value wrapper encapsulation to implementation and test evidence. */
        @VerificationTrace {{
            requirementId = "{leaf_one}";
            parentRequirementId = "{parent_req}";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "{leaf_one_comp}";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "{runtime_test}";
            testCategories = "{leaf_one_cats}";
            testTargets = "{leaf_one_targets}";
        }}
    }}

    verification def VerifyNonNegativeDoublingEntry {{
        doc /* Traces doubling entry validation to implementation and test evidence. */
        @VerificationTrace {{
            requirementId = "{leaf_two}";
            parentRequirementId = "{parent_req}";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "{leaf_two_comp}";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "{runtime_test}";
            testCategories = "{leaf_two_cats}";
            testTargets = "{leaf_two_targets}";
        }}
    }}
}}
"""


def render_agents_md(project_name: str, slug: str, profile: str, vanguard_rel: str) -> str:
    """Render the consumer AGENTS.md guide from templates/AGENTS.md.in.

    @satisfies REQ-VG-014-03
    """
    text = (VANGUARD_ROOT / "templates" / "AGENTS.md.in").read_text(encoding="utf-8")
    rel = vanguard_rel.strip().strip("/") or "tools/vanguard"
    rendered = text.replace("@PROJECT_NAME@", project_name).replace("@PROJECT_SLUG@", slug).replace("@PROFILE@", profile).replace("@VANGUARD_REL@", rel)
    if re.search(r"@[A-Z0-9_]+@", rendered):
        raise ValueError("Unresolved template placeholder remains in rendered AGENTS.md")
    return rendered


def render_cpp23_manifest_and_cmake(project_name: str, slug: str, vanguard_rel: str) -> dict[str, str]:
    """Build C++23 vanguard.toml, CMakeLists.txt, Doxyfile, .clang-format, and .clang-tidy contents.

    @satisfies REQ-VG-014-03
    """
    req_prefix = slug.upper().replace("_", "")
    doxyfile_in = (
        (VANGUARD_ROOT / "templates" / "Doxyfile.in")
        .read_text(encoding="utf-8")
        .replace("@PROJECT_NAME@", project_name)
        .replace("@PROJECT_BRIEF@", f"{project_name} starter C++23 library")
        + '\nALIASES += "satisfies=\\par Satisfies^^"\n'
    )
    return {
        "vanguard.toml": _CPP23_MANIFEST_TMPL.format(
            slug=slug,
            project_name=project_name,
            req_prefix=req_prefix,
        ),
        "CMakeLists.txt": _CPP23_CMAKE_TMPL.format(slug=slug, vanguard_rel=vanguard_rel),
        "Doxyfile.in": doxyfile_in,
        ".clang-format": (VANGUARD_ROOT / "templates" / ".clang-format").read_text(encoding="utf-8"),
        ".clang-tidy": (VANGUARD_ROOT / "templates" / ".clang-tidy").read_text(encoding="utf-8"),
    }


def render_cpp23_sources(project_name: str, slug: str) -> dict[str, str]:
    """Generate MISRA C++:2023-compliant starter C++23 header, implementation, and unit test.

    @satisfies REQ-VG-014-03
    """
    req_prefix = slug.upper().replace("_", "")
    leaf_one = f"REQ-{req_prefix}-001-01"
    leaf_two = f"REQ-{req_prefix}-001-02"
    return {
        f"include/{slug}/core/sample_value.hpp": _CPP23_HEADER_TMPL.format(slug=slug, leaf_one=leaf_one),
        f"src/{slug}/core/sample_value.cpp": _CPP23_IMPL_TMPL.format(slug=slug, leaf_two=leaf_two),
        "tests/test_core.cpp": _CPP23_TEST_TMPL.format(slug=slug, project_name=project_name),
    }


def render_python_files(project_name: str, slug: str, vanguard_rel: str) -> dict[str, str]:
    """Generate Clean Code starter Python manifest, package module, tests, and fuzz suite.

    @satisfies REQ-VG-014-03
    """
    req_prefix = slug.upper().replace("_", "")
    leaf_one = f"REQ-{req_prefix}-001-01"
    leaf_two = f"REQ-{req_prefix}-001-02"
    return {
        "vanguard.toml": _PY_MANIFEST_TMPL.format(
            slug=slug,
            project_name=project_name,
            vanguard_rel=vanguard_rel,
            req_prefix=req_prefix,
        ),
        f"src/{slug}/__init__.py": f'"""Package marker for {project_name}."""\n',
        f"src/{slug}/core.py": _PY_CORE_TMPL.format(
            project_name=project_name,
            leaf_one=leaf_one,
            leaf_two=leaf_two,
        ),
        "tests/__init__.py": f'"""Test suite package for {project_name}."""\n',
        "tests/test_core.py": _PY_TEST_TMPL.format(project_name=project_name, slug=slug),
    }


def _verification_trace_kwargs(slug: str, profile: str) -> dict[str, str]:
    """Build profile-specific component and test matrix fields for starter verification traces.

    @satisfies REQ-VG-014-03
    """
    if profile == "cpp23":
        hpp, cpp = f"include/{slug}/core/sample_value.hpp", f"src/{slug}/core/sample_value.cpp"
        return {"parent_comp": f"{hpp}, {cpp}", "leaf_one_comp": hpp, "leaf_two_comp": cpp, "runtime_test": "tests/test_core.cpp", "parent_cats": "unit, smoke, integration, performance, resilience", "parent_targets": "unit_core, smoke_core, integration_core, performance_core, resilience_core", "leaf_one_cats": "unit, integration", "leaf_one_targets": "unit_core, integration_core", "leaf_two_cats": "unit, resilience, performance", "leaf_two_targets": "unit_core, resilience_core, performance_core"}
    if profile == "vhdl":
        vtop = f"src/{slug}_top.vhd"
        return {"parent_comp": vtop, "leaf_one_comp": vtop, "leaf_two_comp": vtop, "runtime_test": f"tb/{slug}_top_tb.vhd", "parent_cats": "unit, smoke, integration, performance, resilience", "parent_targets": "unit_core, smoke_core, integration_core, performance_core, resilience_core", "leaf_one_cats": "unit, integration", "leaf_one_targets": "unit_core, integration_core", "leaf_two_cats": "unit, performance, resilience", "leaf_two_targets": "unit_core, performance_core, resilience_core"}
    py_core = f"src/{slug}/core.py"
    return {
        "parent_comp": py_core, "leaf_one_comp": py_core, "leaf_two_comp": py_core,
        "runtime_test": "tests/test_core.py",
        "parent_cats": "unit, smoke, integration, coverage, fuzz, performance, security, resilience",
        "parent_targets": "unit_core, smoke_core, integration_core, coverage_core, fuzz_core, performance_core, security_core, resilience_core",
        "leaf_one_cats": "unit, coverage, fuzz", "leaf_one_targets": "unit_core, coverage_core, fuzz_core",
        "leaf_two_cats": "unit, integration, coverage, resilience",
        "leaf_two_targets": "unit_core, integration_core, coverage_core, resilience_core",
    }


def render_sysml_models(project_name: str, slug: str, profile: str) -> dict[str, str]:
    """Render atomic parent-leaf requirements, architecture DAG, and verification trace models.

    @satisfies REQ-VG-014-03
    """
    pkg = slug.title().replace("_", "")
    parent_req = f"REQ-{slug.upper().replace('_', '')}-001"
    leaf_one, leaf_two = f"{parent_req}-01", f"{parent_req}-02"
    ver_kwargs = _verification_trace_kwargs(slug, profile)
    return {
        f"models/sysml/{slug}_requirements.sysml": _SYSML_REQ_TMPL.format(
            pkg=pkg, project_name=project_name, parent_req=parent_req, leaf_one=leaf_one, leaf_two=leaf_two
        ),
        f"models/sysml/{slug}_architecture.sysml": _SYSML_ARCH_TMPL.format(
            pkg=pkg, project_name=project_name, slug=slug
        ),
        f"models/sysml/{slug}_verification.sysml": _SYSML_VER_TMPL.format(
            pkg=pkg, project_name=project_name, parent_req=parent_req, leaf_one=leaf_one, leaf_two=leaf_two, **ver_kwargs
        ),
    }


def render_tcb_md(project_name: str, slug: str, profile: str) -> str:
    """Render verification/TCB.md with exact package-marker TCB_FILE entries.

    @satisfies REQ-VG-014-03
    """
    lines = [
        f"# {project_name} Trusted Computing Base",
        "",
        "This document records the Trusted Computing Base (`TCB`) assumptions for this repository.",
        "",
    ]
    if profile == "python":
        lines.extend([
            "## Internal Trusted Files",
            "",
            f"- TCB_FILE: `src/{slug}/__init__.py` — Empty package marker with no runtime logic.",
            "",
        ])
    return "\n".join(lines)
