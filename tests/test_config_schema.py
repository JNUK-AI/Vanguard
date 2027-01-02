"""Unit, resilience, and performance tests for fail-closed vanguard.toml schema validation."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import time
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import load_config
from vanguard.config_schema import ManifestSchemaError, validate_manifest_schema


_VALID_COMPREHENSIVE_MANIFEST = """
[project]
name = "demo"

[toolchain]
lock_file = "verification/toolchain.lock"

[sysml]
roots = ["models/sysml"]
stdlib_mode = "none"
include_vanguard_normative = true
require_direct_doc = true
require_wired_defs = true
strict_hygiene = true

[traceability]
impl_roots = ["src"]
extensions = [".py"]
strict_symbol_component_match = true
strict_tcb_paths = true
[traceability.exclude_under]
src = ["__pycache__"]

[granularity]
enabled = true
max_sentences = 1
max_words = 25
max_symbols_per_leaf = 10

[abi]
[[abi.enums]]
sysml_file = "m.sysml"
sysml_part = "Codes"
cpp_file = "h.hpp"
cpp_enum = "Code"
ordinal_fallback = false
[[abi.constants]]
sysml_file = "m.sysml"
sysml_part = "Layout"
cpp_file = "h.hpp"
constexpr = ["kSize"]
[abi.constants.sizeof]
kHdr = "Hdr"
[abi.constants.offsetof]
kField = ["Hdr", "field"]
[abi.constants.derived.kBody]
lhs = "kHdr"
rhs = "kField"
op = "sub"

[proofs]
smt_dirs = ["verification/smt"]
timeout_s = 30
bmc_timeout_sec = 45  # si-compat

[format]
style = "file"
forbid_using_namespace = true
[[format.targets]]
dir = "include"
extensions = [".hpp"]

[doxygen]
doxyfile = "Doxyfile"
project_roots = ["include"]
[[doxygen.ast_profiles]]
name = "core"
flags = ["-std=c++23"]
umbrella_header_dirs = ["include"]

[ste100]
markdown_files = ["README.md"]
enforce_british_english = true
enforce_metric_si_units = true
[[ste100.comment_targets]]
dir = "include"
extensions = [".hpp"]

[coverage]
scope_dir = "include"
min_line_pct = 90
timeout_s = 60

[sanitizers]  # uk-compat
allow_empty = true
require_all_glob = "tests/*.cpp"
[[sanitizers.fuzz_targets]]  # uk-compat
name = "fuzz_a"
source = "fuzz.cpp"
run_args = ["-runs=10"]
[[sanitizers.test_suites]]  # uk-compat
name = "suite_a"
sources = ["t.cpp"]
env = { ASAN_OPTIONS = "detect_leaks=0" }

[testing]
profile = "library"
default_timeout_s = 30
[[testing.waivers]]
category = "usability"
rationale = "Library only."
[[testing.gates]]
id = "perf"
category = "performance"
driver = "structured_report"
format = "metrics_json"
report_file = "m.json"
[testing.gates.min_metrics]
throughput = 10
[testing.gates.max_metrics]
latency_ms = 25.5

[dag]
sysml_file = "arch.sysml"
[dag.library_isolation]
lib_dir = "lib"
extensions = [".hpp"]
forbidden_prefixes = ["src/"]

[hooks]
build_dir = "build"
[hooks.pre_commit]
gates = ["ste100", "dag"]

[commit_report]
report_dir = "docs/reports/commits"
min_visual_aides = 2

[code_standards]
python_roots = ["src"]
py_max_file_lines = 800

[gtest]
model = "model/Game.sysml"
single_host = false
contracts = ["attribute x : ScalarValues::Integer;"]

[custom]
owner = "team-alpha"
flags = [1, "two", true]
[custom.nested]
note = "Unrestricted downstream metadata."
"""


class ManifestSchemaTests(unittest.TestCase):
    """Verify strict schema validation across all supported Vanguard manifest tables."""

    def _assert_rejected(self, toml_text: str, pattern: str = "") -> None:
        """Load toml_text and assert ManifestSchemaError inherits RuntimeError and ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "vanguard.toml").write_text(toml_text, encoding="utf-8")
            with self.assertRaises(ManifestSchemaError) as ctx:
                load_config(root)
            self.assertIsInstance(ctx.exception, RuntimeError)
            self.assertIsInstance(ctx.exception, ValueError)
            if pattern:
                self.assertRegex(str(ctx.exception), pattern)

    def test_valid_comprehensive_manifest_and_custom_table(self) -> None:
        validate_manifest_schema(tomllib.loads(_VALID_COMPREHENSIVE_MANIFEST))

    def test_dag_library_isolation_array_of_tables_accepted(self) -> None:
        manifest = (
            '[dag]\nsysml_file = "arch.sysml"\n'
            '[[dag.library_isolation]]\nlib_dir = "lib/a"\nextensions = [".hpp"]\n'
            '[[dag.library_isolation]]\nlib_dir = "lib/b"\nforbidden_substrings = ["/app/"]\n'
        )
        validate_manifest_schema(tomllib.loads(manifest))

    def test_accepts_vacuity_macro_testing_provenance_and_cpp_gate_overlays(self) -> None:
        manifest = (
            '[proofs]\nvacuity_macro = "CUSTOM_VACUITY_MACRO"\n'
            '[testing]\nprofile = "library"\ndefault_timeout_sec = 45.0\n'  # si-compat
            'report_reuse_policy = "cached"\nrun_id = "ci-42"\n'
            '[[testing.gates]]\nid = "cov_cpp"\ncategory = "coverage"\ndriver = "cpp_coverage"\n'
            'test_glob = "tests/*.cpp"\ncompiler = "g++"\ngcov_bin = "gcov"\n'
            'flags = ["-std=c++23", "--coverage"]\ninclude_dirs = ["include"]\n'
            'libs = ["-lpthread"]\nbinary_name = "cov_bin"\nscope_dir = "include"\n'
            '[[testing.gates]]\nid = "san_cpp"\ncategory = "security"\ndriver = "cpp_sanitisers"\n'
            'compiler = "clang++"\ninclude_dirs = ["include"]\nrequire_all_glob = "tests/*.cpp"\n'
            '[[testing.gates.fuzz_targets]]\nname = "f1"\nsource = "fuzz.cpp"\n'
            '[[testing.gates.test_suites]]\nname = "s1"\nsources = ["tests/t1.cpp"]\n'
        )
        validate_manifest_schema(tomllib.loads(manifest))
        self._assert_rejected('[proofs]\nvacuity_macro = 99\n', "must be a string")
        self._assert_rejected('[testing]\nreport_reuse_policy = true\n', "must be a string")
        self._assert_rejected('[[testing.gates]]\nid = "s"\ntest_suites = "bad"\n', "array of TOML tables")

    def test_rejects_root_unknown_tables_non_tables_and_alias_conflicts(self) -> None:
        with self.assertRaisesRegex(ManifestSchemaError, "Manifest root must be a TOML table"):
            validate_manifest_schema([])  # type: ignore[arg-type]
        self._assert_rejected('[code-standards]\npython_roots = ["src"]\n', "Unknown top-level")
        self._assert_rejected('[unknown]\nflag = true\n', "Unknown top-level")
        self._assert_rejected('project = "demo"\n', "must be a TOML table")
        self._assert_rejected(
            '[sanitisers]\nallow_empty = true\n[sanitizers]\nallow_empty = true\n',  # uk-compat
            "Conflicting manifest tables",
        )

    def test_rejects_unrecognised_keys_across_sections(self) -> None:
        cases = [
            ('[traceability]\nstrict_symbol_component_matching = true\n', "Unrecognised key"),
            ('[code_standards]\nbad_key = 1\n', "Unrecognised key"),
            ('[hooks]\nbad_key = 1\n', "Unrecognised key"),
            ('[hooks.pre_commit]\nbad_key = 1\n', "Unrecognised key"),
            ('[[testing.gates]]\nid = "g"\nbogus = 1\n', "Unrecognised key"),
            ('[[testing.waivers]]\ncategory = "fuzz"\nbogus = "x"\n', "Unrecognised key"),
        ]
        for toml_text, pattern in cases:
            with self.subTest(toml_text=toml_text):
                self._assert_rejected(toml_text, pattern)

    def test_rejects_type_mismatches_and_bool_as_number(self) -> None:
        cases = [
            ('[project]\nname = 123\n', "must be a string"),
            ('[sysml]\nstrict_hygiene = "yes"\n', "must be a boolean"),
            ('[code_standards]\npy_max_file_lines = true\n', "must be an integer"),
            ('[testing]\ndefault_timeout_s = false\n', "must be a number"),
            ('[sysml]\nroots = "models/sysml"\n', "must be a list of strings"),
            ('[sysml]\nroots = [123]\n', "must be a list of strings"),
            ('[sanitisers]\nrequire_all_glob = 123\n', "must be a string or list of strings"),
            ('[traceability]\nexclude_under = ["bad"]\n', "must be a TOML table"),
            ('[traceability.exclude_under]\nsrc = "pycache"\n', "must be a list of strings"),
            ('[[sanitisers.test_suites]]\nname = "s"\n[sanitisers.test_suites.env]\nK = 1\n', "must be a string"),
            ('[[testing.gates]]\nid = "m"\n[testing.gates.min_metrics]\nx = true\n', "must be a number"),
        ]
        for toml_text, pattern in cases:
            with self.subTest(toml_text=toml_text):
                self._assert_rejected(toml_text, pattern)

    def test_rejects_malformed_nested_tables_and_hooks(self) -> None:
        cases = [
            ('[testing]\ngates = "not-a-list"\n', "array of TOML tables"),
            ('[testing]\ngates = ["bad"]\n', "must be a TOML table"),
            ('[[abi.constants]]\nsysml_file = "a"\n[abi.constants.offsetof]\nk = ["only_one"]\n', "2-element list"),
            ('[[abi.constants]]\nsysml_file = "a"\n[abi.constants.derived]\nk = "bad"\n', "must be a TOML table"),
            ('[[abi.constants]]\nsysml_file = "a"\n[abi.constants.derived.k]\nbad = "x"\n', "Unrecognised key"),
            ('[hooks.pre_commit]\ngates = ["ste100"]\n[hooks.pre-commit]\ngates = ["dag"]\n', "Conflicting hook tables"),
            ('[hooks]\npre_commit = "bad"\n', "must be a TOML table"),
            ('[hooks.pre_commit]\ngates = "ste100"\n', "must be a list"),
            ('[hooks.pre_commit]\ngates = [123]\n', "non-empty strings"),
            ('[hooks.pre_commit]\nbuild_dir = 99\n', "must be a string"),
        ]
        for toml_text, pattern in cases:
            with self.subTest(toml_text=toml_text):
                self._assert_rejected(toml_text, pattern)

    def test_schema_validation_meets_performance_budget(self) -> None:
        start = time.perf_counter()
        load_config(ROOT)
        elapsed_s = time.perf_counter() - start
        self.assertLessEqual(elapsed_s, 0.050, f"load_config() took {elapsed_s * 1000:.2f} ms (limit 50 ms)")

    def test_package_version_matches_pyproject_toml(self) -> None:
        import vanguard

        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(vanguard.__version__, pyproject["project"]["version"])

    def test_rejects_non_finite_ranges_regex_duplicates_and_missing_driver_fields(self) -> None:
        cases = (
            ('[testing]\ndefault_timeout_s = nan\n', "finite"),
            ('[testing]\ndefault_timeout_s = inf\n', "finite"),
            ('[testing]\ndefault_timeout_s = 0.0\n', "must be > 0"),
            ('[coverage]\nmin_line_pct = 100.1\n', "must lie in \\[0, 100\\]"),
            ('[coverage]\nmin_branch_pct = -0.5\n', "must lie in \\[0, 100\\]"),
            ('[code_standards]\npy_max_file_lines = -1\n', "must be >= 0"),
            ('[code_standards]\npy_max_function_lines = 0\n', "must be >= 1"),
            ('[proofs]\nworkers = -1\n', "must be >= 0"),
            ('[coverage]\nworkers = -1\n', "must be >= 0"),
            ('[sanitisers]\nworkers = -1\n', "must be >= 0"),
            ('[doxygen]\nworkers = -1\n', "must be >= 0"),
            ('[traceability]\ninline_req_regex = "[unclosed"\n', "valid regex"),
            ('[[testing.gates]]\nid = "u"\ncategory = "unit"\ndriver = "command"\ncmd = ["x"]\ntests_run_regex = "\\\\d+"\n', "capture group"),
            ('[[testing.gates]]\nid = "dup"\ncategory = "unit"\ndriver = "command"\ncmd = ["x"]\n[[testing.gates]]\nid = "dup"\ncategory = "smoke"\ndriver = "command"\ncmd = ["y"]\n', "Duplicate gate id"),
            ('[[testing.gates]]\nid = "c"\ncategory = "coverage"\ndriver = "python_coverage"\nscope_dirs = ["pkg"]\n', "required for driver"),
            ('[[testing.gates]]\nid = "f"\ncategory = "fuzz"\ndriver = "python_fuzz"\ntarget = "no_colon"\n', "module:callable"),
        )
        for toml_text, pattern in cases:
            with self.subTest(toml_text=toml_text):
                self._assert_rejected(toml_text, pattern)

    def test_accepts_escape_remediation_opt_in_keys(self) -> None:
        validate_manifest_schema(
            {
                "abi": {"forbid_unbound_abi_parts": True},
                "proofs": {
                    "forbid_shared_leaf_smt_proof": True,
                    "shared_smt_waivers": ["smt/shared.py"],
                    "require_formal_enum_coverage": True,
                    "formal_enum_coverage_waivers": ["REQ-DM-001-01"],
                    "require_owned_proof_waivers": True,
                    "require_bmc_source_linkage": True,
                    "bmc_source_linkage_prefixes": ["userspace/drivers/"],
                    "bmc_source_linkage_waivers": ["REQ-DM-001-02"],
                },
                "dag": {
                    "forbid_unused_dag_edges": True,
                    "forbid_unconnected_ports": True,
                },
                "code_standards": {"forbid_unscanned_src_entrypoints": True},
                "sanitisers": {"required_stateful_fuzz_modules": ["posix", "ipc"]},
            }
        )

    def test_rejects_duplicate_doxygen_ast_profile_names_and_dirs(self) -> None:
        disjoint = (
            '[[doxygen.ast_profiles]]\nname = "a"\n'
            'umbrella_header_dirs = ["a/include"]\ntu_dirs = ["a/src"]\n'
            '[[doxygen.ast_profiles]]\nname = "b"\n'
            'umbrella_header_dirs = ["b/include"]\ntu_dirs = ["b/src"]\n'
        )
        validate_manifest_schema(tomllib.loads(disjoint))
        dup_name = (
            '[[doxygen.ast_profiles]]\nname = "dup"\numbrella_header_dirs = ["a/include"]\n'
            '[[doxygen.ast_profiles]]\nname = "dup"\numbrella_header_dirs = ["b/include"]\n'
        )
        self._assert_rejected(dup_name, "Duplicate doxygen.ast_profiles name")
        dup_umb = (
            '[[doxygen.ast_profiles]]\nname = "a"\numbrella_header_dirs = ["shared/include"]\n'
            '[[doxygen.ast_profiles]]\nname = "b"\numbrella_header_dirs = ["shared/include/"]\n'
        )
        self._assert_rejected(dup_umb, "Duplicate umbrella_header_dirs entry")
        dup_tu = (
            '[[doxygen.ast_profiles]]\nname = "a"\ntu_dirs = ["shared/src"]\n'
            '[[doxygen.ast_profiles]]\nname = "b"\ntu_dirs = ["shared/src"]\n'
        )
        self._assert_rejected(dup_tu, "Duplicate tu_dirs entry")

    def test_accepts_non_negative_workers_across_sections(self) -> None:
        validate_manifest_schema(
            tomllib.loads(
                "[proofs]\nworkers = 0\n"
                "[coverage]\nworkers = 4\n"
                "[sanitisers]\nworkers = 2\n"
                "[doxygen]\nworkers = 4\n"
            )
        )


if __name__ == "__main__":
    unittest.main()
