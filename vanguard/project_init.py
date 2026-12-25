"""Project bootstrapper scaffolding uniform Vanguard standards for C++23 and Python repositories."""

from __future__ import annotations

from dataclasses import dataclass
import pathlib
import re

from .config import VANGUARD_ROOT
from .hooks import install_pre_commit_hook

_CPP23_MANIFEST_TMPL = """[project]
name = "{slug}"

[sysml]
roots = ["models/sysml"]
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true

[format]
style = "file"
forbid_using_namespace = true
targets = [{{ dir = "include", extensions = [".hpp"] }}, {{ dir = "src", extensions = [".cpp"] }}]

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

[commit_report]
report_dir = "docs/reports/commits"
require_iso_date_prefix = true
require_commit_date_match = true
require_executive_summary_first = true
min_visual_aides = 2
require_math_expressions = true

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
find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
include("${{CMAKE_SOURCE_DIR}}/{vanguard_rel}/cmake/VanguardGates.cmake")
vanguard_register_gates(
    VANGUARD_DIR "${{CMAKE_SOURCE_DIR}}/{vanguard_rel}"
    CONFIG "${{CMAKE_SOURCE_DIR}}/vanguard.toml"
    ENABLE_DAG
    ENABLE_CODE_STANDARDS
    ENABLE_COMMIT_REPORT
)
"""

_CPP23_HEADER_TMPL = """#pragma once

#include <expected>

namespace {slug}::core {{

/// Error codes for starter domain validation.
enum class ValidationError {{
    NegativeInput,
}};

/// Immutable value wrapper enforcing explicit construction.
class SampleValue final {{
public:
    /// Construct a validated value wrapper.
    /// @satisfies {req_id}
    explicit constexpr SampleValue(int rawValue) noexcept
        : m_value(rawValue)
    {{
    }}

    /// Return the stored integer value.
    [[nodiscard]] constexpr int value() const noexcept
    {{
        return m_value;
    }}

    /// Return a new value object holding twice the stored value.
    [[nodiscard]] constexpr SampleValue doubled() const noexcept
    {{
        return SampleValue(m_value * 2);
    }}

private:
    int m_value;
}};

/// Compute a non-negative doubled result using std::expected.
/// @satisfies {req_id}
[[nodiscard]] std::expected<SampleValue, ValidationError> doubleNonNegative(int rawValue) noexcept;

}} // namespace {slug}::core
"""

_CPP23_IMPL_TMPL = """#include "{slug}/core/sample_value.hpp"

namespace {slug}::core {{

std::expected<SampleValue, ValidationError> doubleNonNegative(int rawValue) noexcept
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
int main()
{{
    const std::expected<{slug}::core::SampleValue, {slug}::core::ValidationError> ok = {slug}::core::doubleNonNegative(21);
    assert(ok.has_value());
    assert(ok->value() == 42);
    const std::expected<{slug}::core::SampleValue, {slug}::core::ValidationError> err = {slug}::core::doubleNonNegative(-1);
    assert(!err.has_value());
    return 0;
}}
"""

_PY_MANIFEST_TMPL = """[project]
name = "{slug}"

[sysml]
roots = ["models/sysml"]
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true

[code_standards]
python_roots = ["src"]
py_max_file_lines = 800
py_max_function_lines = 50
py_max_parameters = 5
py_max_nesting_depth = 4
py_max_cyclomatic_complexity = 12

[ste100]
markdown_files = ["README.md", "AGENTS.md", "verification/TCB.md"]
project_identifiers = ["{project_name}"]
enforce_british_english = true
enforce_metric_si_units = true
sysml_doc_roots = ["models/sysml"]
python_roots = ["src"]

[commit_report]
report_dir = "docs/reports/commits"
require_iso_date_prefix = true
require_commit_date_match = true
require_executive_summary_first = true
min_visual_aides = 2
require_math_expressions = true

[hooks.pre_commit]
gates = ["ste100", "code-standards"]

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

    @satisfies {req_id}
    """

    def __init__(self, value: int) -> None:
        """Validate and store a non-negative integer."""
        if value < 0:
            raise ValueError("Input value must be non-negative.")
        self._value = value

    @property
    def value(self) -> int:
        """Return the validated integer value."""
        return self._value

    def doubled(self) -> SampleValue:
        """Return a new SampleValue with twice the stored value."""
        return SampleValue(self._value * 2)


def double_non_negative(value: int) -> int:
    """Return twice a non-negative integer value.

    @satisfies {req_id}
    """
    return SampleValue(value).doubled().value
'''

_PY_TEST_TMPL = '''"""Starter unit tests for {project_name}."""

from __future__ import annotations

import unittest
from {slug}.core import SampleValue, double_non_negative


class CoreTests(unittest.TestCase):
    """Verify starter arithmetic validation."""

    def test_sample_value_and_double(self) -> None:
        self.assertEqual(SampleValue(21).doubled().value, 42)
        self.assertEqual(double_non_negative(21), 42)
        with self.assertRaises(ValueError):
            double_non_negative(-1)


if __name__ == "__main__":
    unittest.main()
'''

_SYSML_REQ_TMPL = """package {pkg}Requirements {{
    doc /* Normative starter requirements for {project_name}. */
    private import VanguardNormative::*;

    requirement def <'{req_id}'> NonNegativeDoubling {{
        doc /* The system shall double non-negative integer inputs and reject negative values. */
        @NormativeRef {{
            'standard' = "Project Specification";
            volume = "1";
            clause = "Starter Logic";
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
        doc /* Starter core module mapped to include/{slug}/core and src/{slug}/core. */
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
        doc /* Traces starter domain validation to implementation and unit test evidence. */
        @VerificationTrace {{
            requirementId = "{req_id}";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "{comp}";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "{runtime_test}";
        }}
    }}
}}
"""


@dataclass(frozen=True)
class InitOptions:
    """Configuration options controlling new-project scaffolding.

    @satisfies REQ-VG-014-02
    """

    name: str | None = None
    profile: str = "cpp23"
    vanguard_rel: str = "tools/vanguard"
    install_hooks: bool = False
    force: bool = False


def _normalise_project_slug(name: str) -> str:
    """Convert a project display name into a valid lowercase identifier slug.

    @satisfies REQ-VG-014-01
    """
    cleaned = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    if not cleaned:
        return "vanguard_project"
    return f"p_{cleaned}" if cleaned[0].isdigit() else cleaned


def _render_agents_md(project_name: str, slug: str, profile: str, vanguard_rel: str) -> str:
    """Render the consumer AGENTS.md guide from templates/AGENTS.md.in.

    @satisfies REQ-VG-014-01
    """
    text = (VANGUARD_ROOT / "templates" / "AGENTS.md.in").read_text(encoding="utf-8")
    return (
        text.replace("@PROJECT_NAME@", project_name)
        .replace("@PROJECT_SLUG@", slug)
        .replace("@PROFILE@", profile)
        .replace("@VANGUARD_REL@", vanguard_rel)
    )


def _render_cpp23_manifest_and_cmake(project_name: str, slug: str, vanguard_rel: str) -> dict[str, str]:
    """Build C++23 vanguard.toml, CMakeLists.txt, .clang-format, and .clang-tidy contents.

    @satisfies REQ-VG-014-01
    """
    return {
        "vanguard.toml": _CPP23_MANIFEST_TMPL.format(slug=slug, project_name=project_name),
        "CMakeLists.txt": _CPP23_CMAKE_TMPL.format(slug=slug, vanguard_rel=vanguard_rel),
        ".clang-format": (VANGUARD_ROOT / "templates" / ".clang-format").read_text(encoding="utf-8"),
        ".clang-tidy": (VANGUARD_ROOT / "templates" / ".clang-tidy").read_text(encoding="utf-8"),
    }


def _render_cpp23_sources(project_name: str, slug: str) -> dict[str, str]:
    """Generate MISRA C++:2023-compliant starter C++23 header, implementation, and unit test.

    @satisfies REQ-VG-014-01
    """
    req_id = f"REQ-{slug.upper()}-001"
    return {
        f"include/{slug}/core/sample_value.hpp": _CPP23_HEADER_TMPL.format(slug=slug, req_id=req_id),
        f"src/{slug}/core/sample_value.cpp": _CPP23_IMPL_TMPL.format(slug=slug),
        "tests/test_core.cpp": _CPP23_TEST_TMPL.format(slug=slug, project_name=project_name),
    }


def _render_python_files(project_name: str, slug: str, vanguard_rel: str) -> dict[str, str]:
    """Generate Clean Code starter Python manifest, package module, and unittest suite.

    @satisfies REQ-VG-014-01
    """
    req_id = f"REQ-{slug.upper()}-001"
    return {
        "vanguard.toml": _PY_MANIFEST_TMPL.format(slug=slug, project_name=project_name, vanguard_rel=vanguard_rel),
        f"src/{slug}/__init__.py": f'"""Package marker for {project_name}."""\n',
        f"src/{slug}/core.py": _PY_CORE_TMPL.format(project_name=project_name, req_id=req_id),
        "tests/test_core.py": _PY_TEST_TMPL.format(project_name=project_name, slug=slug),
    }


def build_project_files(
    project_name: str,
    profile: str,
    vanguard_rel: str = "tools/vanguard",
) -> dict[str, str]:
    """Assemble the complete starter file map for a C++23 or Python project.

    @satisfies REQ-VG-014-01
    """
    if profile not in ("cpp23", "python"):
        raise ValueError(f"Unsupported project profile '{profile}' (expected 'cpp23' or 'python').")
    slug = _normalise_project_slug(project_name)
    pkg = slug.title().replace("_", "")
    req_id = f"REQ-{slug.upper()}-001"
    is_cpp = profile == "cpp23"
    files = (
        {**_render_cpp23_manifest_and_cmake(project_name, slug, vanguard_rel), **_render_cpp23_sources(project_name, slug)}
        if is_cpp
        else _render_python_files(project_name, slug, vanguard_rel)
    )
    files["AGENTS.md"] = _render_agents_md(project_name, slug, profile, vanguard_rel)
    files["README.md"] = f"# {project_name}\n\n{project_name} uses Vanguard (`{profile}` profile) for Clean Code, MISRA C++:2023 compliance, and formal verification.\n\nRead `AGENTS.md` before contributing code.\n"
    files["verification/TCB.md"] = f"# {project_name} Trusted Computing Base\n\nThis document records the Trusted Computing Base (`TCB`) assumptions for this repository.\n"
    files[f"models/sysml/{slug}_requirements.sysml"] = _SYSML_REQ_TMPL.format(pkg=pkg, project_name=project_name, req_id=req_id)
    if is_cpp:
        files[f"models/sysml/{slug}_architecture.sysml"] = _SYSML_ARCH_TMPL.format(pkg=pkg, project_name=project_name, slug=slug)
    files[f"models/sysml/{slug}_verification.sysml"] = _SYSML_VER_TMPL.format(
        pkg=pkg,
        project_name=project_name,
        req_id=req_id,
        comp=f"src/{slug}/core/sample_value.cpp" if is_cpp else f"src/{slug}/core.py",
        runtime_test="tests/test_core.cpp" if is_cpp else "tests/test_core.py",
    )
    files["docs/reports/commits/.gitkeep"] = ""
    return files


def _write_scaffold_files(
    target_dir: pathlib.Path,
    files: dict[str, str],
    *,
    force: bool = False,
) -> list[pathlib.Path]:
    """Write scaffold files to target_dir while rejecting overwrites unless force is True.

    @satisfies REQ-VG-014-02
    """
    collisions = [rel for rel in sorted(files) if (target_dir / rel).exists() and not force]
    if collisions:
        raise RuntimeError(f"Refusing to overwrite existing files without --force: {', '.join(collisions[:5])}")
    created: list[pathlib.Path] = []
    for rel, content in sorted(files.items()):
        dest = target_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        created.append(dest)
    return created


def init_project(
    target_dir: pathlib.Path,
    options: InitOptions | None = None,
) -> list[pathlib.Path]:
    """Bootstrap a target directory with uniform Vanguard standards, models, and starter code.

    @satisfies REQ-VG-014-02
    """
    opts = options or InitOptions()
    resolved = target_dir.resolve()
    files = build_project_files(opts.name or resolved.name, opts.profile, opts.vanguard_rel)
    resolved.mkdir(parents=True, exist_ok=True)
    created = _write_scaffold_files(resolved, files, force=opts.force)
    if opts.install_hooks and install_pre_commit_hook(resolved) != 0:
        raise RuntimeError("Failed to install Git hooks into target repository.")
    return created


def format_init_summary(
    target_dir: pathlib.Path,
    profile: str,
    created_files: list[pathlib.Path],
) -> str:
    """Format a concise summary of scaffolded project files.

    @satisfies REQ-VG-014-02
    """
    return f"[PASS] Bootstrapped '{target_dir.resolve()}' (profile={profile}, files={len(created_files)})"
