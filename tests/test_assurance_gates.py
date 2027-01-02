"""Unit tests for Stage R5.1 durable Vanguard assurance rules and drivers."""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from vanguard.assurance_drivers import (
    _check_stack_row,
    _parse_su_file,
    _run_cpp_stack_budget_driver,
    _run_source_mutation_driver,
)
from vanguard.code_standards import _check_clean_allow_caps
from vanguard.config import VanguardConfig
from vanguard.config_schema import ManifestSchemaError, validate_manifest_schema
from vanguard.misra_extra import (
    check_cross_module_field_mutation,
    check_inclusive_span_overflow,
    check_lossy_status_collapse,
    check_overflow_prone_ceil_div,
)
from vanguard.proof_hygiene import _check_row_mutator_coverage
from vanguard.sanitisers_check import (
    _check_stateful_observer_and_errors,
    _prepare_corpus_arg,
    _write_unsigned_ignorelist,
)


class TestAssuranceMisraRules(unittest.TestCase):
    """Verify opt-in MISRA correctness rules and suppression caps."""

    def test_ceil_div_matches_parenthesised_variant(self) -> None:
        """Flag `(a + (b - 1U)) / b` alongside unparenthesised idioms."""
        lines = [
            "const size_t p = (req.byteLength + (kAlign - 1U)) / kAlign;",
            "const size_t q = (n / b) + (((n % b) != 0U) ? 1U : 0U);",
        ]
        hits = check_overflow_prone_ceil_div(lines)
        self.assertEqual([h[0] for h in hits], [1])
        self.assertEqual(hits[0][1], "MISRA-M23-040")

    def test_lossy_status_collapse_detection(self) -> None:
        """Flag non-Ok collapses returning Corrupt* without a switch."""
        bad = [
            "if (releaseExtent(a, r, g) != AllocStatus::Ok) {",
            "    return StreamStatus::CorruptExtent;",
            "}",
        ]
        good = [
            "const AllocStatus st = releaseExtent(a, r, g);",
            "switch (st) {",
            "case AllocStatus::Ok: return StreamStatus::Ok;",
            "default: return StreamStatus::CorruptExtent;",
            "}",
        ]
        self.assertEqual(len(check_lossy_status_collapse(bad, ("AllocStatus",))), 1)
        self.assertEqual(check_lossy_status_collapse(bad, ("OtherStatus",)), [])
        self.assertEqual(check_lossy_status_collapse(good, ("AllocStatus",)), [])

    def test_inclusive_span_overflow_detection(self) -> None:
        """Flag `(hi - lo) + 1ULL` expressions."""
        lines = [
            "const uint64_t span = (lastLba - firstLba) + 1ULL;",
            "const bool ok = checkedInclusiveSpan(firstLba, lastLba, span);",
        ]
        hits = check_inclusive_span_overflow(lines)
        self.assertEqual([h[0] for h in hits], [1])
        self.assertEqual(hits[0][1], "MISRA-M23-042")

    def test_cross_module_field_mutation(self) -> None:
        """Flag direct mutations of encapsulated fields outside the declaring header."""
        external = ["void f(ExtentAllocator* alloc) {", "alloc->entries[0].active = false;", "--alloc->entryCount;", "}"]
        other = ["void g(OtherTable* tbl) {", "tbl->entries[0].active = false;", "}"]
        owning = ["struct ExtentAllocator {", "    int entryCount;", "};", "alloc.entryCount = 0;"]
        hits = check_cross_module_field_mutation(external, ("ExtentAllocator",))
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0][1], "MISRA-M23-043")
        self.assertEqual(check_cross_module_field_mutation(other, ("ExtentAllocator",)), [])
        self.assertEqual(check_cross_module_field_mutation(owning, ("ExtentAllocator",)), [])
        self.assertEqual(check_cross_module_field_mutation(external, ()), [])

    def test_clean_allow_caps(self) -> None:
        """Fail when clean-allow suppression counts exceed configured ceilings."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            hdr = root / "a.hpp"
            hdr.write_text("// clean-allow: MISRA-M23-039\n// clean-allow: MISRA-M23-039\n", encoding="utf-8")
            self.assertEqual(len(_check_clean_allow_caps([hdr], root, {"MISRA-M23-039": 1})), 1)
            self.assertEqual(_check_clean_allow_caps([hdr], root, {"MISRA-M23-039": 2}), [])
            self.assertEqual(_check_clean_allow_caps([hdr], root, {}), [])


class TestAssuranceFuzzAndBmcPolicies(unittest.TestCase):
    """Verify stateful fuzz observer rules, ignorelists, and per-mutator BMC mode."""

    def test_stateful_observer_and_error_guards(self) -> None:
        """Reject write-only harnesses and unconditional error acceptance."""
        write_only = "if (wr.status != StreamStatus::Ok) { return; }\nassert(wr.bytesTransferred == len);\n"
        self.assertFalse(
            _check_stateful_observer_and_errors(
                "w", write_only, {"observer_symbols": ["preadStream"]}, {"require_stateful_observer_readback": True}
            )
        )
        self.assertFalse(
            _check_stateful_observer_and_errors(
                "w", write_only, {}, {"forbid_unconditional_fuzz_error_accept": True}
            )
        )
        good = (
            "if (wr.status != StreamStatus::Ok) {\n"
            "    assert(!expectsOk);\n"
            "    return;\n"
            "}\n"
            "preadStream(pool, inode, map, 0, got, len, now);\n"
            "assert(got[i] == ref[i]);\n"
        )
        self.assertTrue(
            _check_stateful_observer_and_errors(
                "g",
                good,
                {"observer_symbols": ["preadStream"]},
                {"require_stateful_observer_readback": True, "forbid_unconditional_fuzz_error_accept": True},
            )
        )

    def test_ignorelist_and_corpus_helpers(self) -> None:
        """Materialise ignorelist flags and corpus directories when configured."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            self.assertIsNone(_write_unsigned_ignorelist(bdir, {"require_unsigned_overflow_sanitiser": False}))
            flag = _write_unsigned_ignorelist(
                bdir, {"require_unsigned_overflow_sanitiser": True, "unsigned_overflow_ignorelist": ["*Blake3.hpp"]}
            )
            self.assertIsNotNone(flag)
            self.assertIn("src:*Blake3.hpp", (bdir / "vanguard_ubsan_unsigned_ignorelist.txt").read_text(encoding="utf-8"))
            corpus = _prepare_corpus_arg(cfg, bdir, {"corpus_dir": "corpus/posix"})
            self.assertEqual(len(corpus), 1)
            self.assertTrue(pathlib.Path(corpus[0]).is_dir())

    def test_bmc_mutator_coverage_all_mode(self) -> None:
        """Require every non-waived mutating function in `all` mode."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            hdr = root / "include" / "A.hpp"
            hdr.parent.mkdir(parents=True)
            hdr.write_text("void fnOne(int& x);\nvoid fnTwo(int& x);\n", encoding="utf-8")
            row = {"id": "REQ-1", "component": "include/A.hpp", "proofs": ["verification/bmc/H.cpp"]}
            texts = {"verification/bmc/H.cpp": "fnOne(a);"}
            base_policy = {"waivers": set(), "sym_waivers": set(), "prefixes": ("include/",)}
            self.assertEqual(_check_row_mutator_coverage(row, root, texts, {**base_policy, "mode": "any"}), [])
            self.assertEqual(len(_check_row_mutator_coverage(row, root, texts, {**base_policy, "mode": "all"})), 1)
            waived = {**base_policy, "mode": "all", "sym_waivers": {"include/A.hpp:fnTwo"}}
            self.assertEqual(_check_row_mutator_coverage(row, root, texts, waived), [])


class TestAssuranceDriversAndSchema(unittest.TestCase):
    """Verify stack-budget driver, source-mutation driver, and schema keys."""

    def test_parse_su_and_budget_checks(self) -> None:
        """Parse GCC `.su` records and enforce byte and dynamic-stack rules."""
        with tempfile.TemporaryDirectory() as tmp:
            su = pathlib.Path(tmp) / "probe.su"
            su.write_text("probe.cpp:3:5:void okFn()\t64\tstatic\nprobe.cpp:9:5:void bigFn()\t8192\tstatic\n", encoding="utf-8")
            rows = _parse_su_file(su)
            self.assertEqual(rows, [("void okFn()", 64, "static"), ("void bigFn()", 8192, "static")])
            self.assertIsNone(_check_stack_row(rows[0], 4096, {}, True))
            self.assertIsNotNone(_check_stack_row(rows[1], 4096, {}, True))
            self.assertIsNone(_check_stack_row(rows[1], 4096, {"bigFn": 8192}, True))
            self.assertIsNotNone(_check_stack_row(("void dynFn()", 16, "dynamic"), 4096, {}, True))

    def test_stack_budget_driver(self) -> None:
        """Run the real stack-budget driver against a minimal C++ source."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "probe.cpp").write_text("int tiny(int x) { return x + 1; }\n", encoding="utf-8")
            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            res = _run_cpp_stack_budget_driver(
                cfg,
                {"id": "stk", "category": "performance", "stack_sources": ["probe.cpp"], "max_function_stack_bytes": 4096},
                root / "build",
                30.0,
            )
            self.assertEqual(res["status"], "PASS")
            self.assertGreaterEqual(res["tests_run"], 1)
            with self.assertRaises(RuntimeError):
                _run_cpp_stack_budget_driver(
                    cfg,
                    {"id": "stk_bad", "category": "performance", "stack_sources": [], "max_function_stack_bytes": 4096},
                    root / "build",
                    30.0,
                )

    def test_source_mutation_driver(self) -> None:
        """Verify killed and surviving mutants in isolated temporary workspaces."""
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "mod.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            base = {"id": "m1", "file": "mod.py", "target": "return a + b", "replacement": "return a - b"}
            killed = _run_source_mutation_driver(
                cfg,
                {"id": "mut", "category": "resilience", "mutants": [{**base, "check_cmd": ["{python}", "-c", "import mod; assert mod.add(2, 3) == 5"]}]},
                root / "build",
                30.0,
            )
            self.assertEqual(killed["tests_run"], 1)
            with self.assertRaises(RuntimeError):
                _run_source_mutation_driver(
                    cfg,
                    {"id": "mut_surv", "category": "resilience", "mutants": [{**base, "id": "m2", "check_cmd": ["{python}", "-c", "assert True"]}]},
                    root / "build",
                    30.0,
                )

    def test_source_mutation_all_seven_outcomes_and_baseline_guard(self) -> None:
        """Exercise KILLED, SURVIVED, INVALID, BUILD_FAILED, INFRA_ERROR, TIMEOUT, and INCONCLUSIVE."""
        from vanguard.mutation_control import classify_mutant_outcome, evaluate_baseline_result

        self.assertTrue(evaluate_baseline_result(0)[0])
        self.assertIn("INVALID", evaluate_baseline_result(1)[1])
        self.assertIn("TIMEOUT", evaluate_baseline_result(None, timed_out=True)[1])
        self.assertIn("INFRA_ERROR", evaluate_baseline_result(None, infra_error="ENOENT")[1])

        spec = {"id": "m", "expected_failure_regex": "AssertionError"}
        self.assertEqual(classify_mutant_outcome(spec, {"returncode": 1, "output": "AssertionError: boom"}).outcome, "KILLED")
        self.assertEqual(classify_mutant_outcome(spec, {"returncode": 0, "output": ""}).outcome, "SURVIVED")
        self.assertEqual(classify_mutant_outcome(spec, {"invalid": True, "detail": "bad"}).outcome, "INVALID")
        self.assertEqual(classify_mutant_outcome(spec, {"build_failed": True, "detail": "err"}).outcome, "BUILD_FAILED")
        self.assertEqual(classify_mutant_outcome(spec, {"infra_error": "missing"}).outcome, "INFRA_ERROR")
        self.assertEqual(classify_mutant_outcome(spec, {"timed_out": True}).outcome, "TIMEOUT")
        self.assertEqual(classify_mutant_outcome(spec, {"returncode": 1, "output": "ImportError"}).outcome, "INCONCLUSIVE")
        self.assertEqual(classify_mutant_outcome({"id": "leg"}, {"returncode": 1, "output": "err"}, strict_match=True).outcome, "INCONCLUSIVE")
        self.assertEqual(classify_mutant_outcome({"id": "leg"}, {"returncode": 1, "output": "err"}, strict_match=False).outcome, "KILLED")

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "mod.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
            cfg = VanguardConfig(source_root=root, config_path=None, raw={})
            base = {"id": "m_base", "file": "mod.py", "target": "return a + b", "replacement": "return a - b"}
            with self.assertRaisesRegex(RuntimeError, "INVALID"):
                _run_source_mutation_driver(
                    cfg,
                    {"id": "mut_b", "category": "resilience", "mutants": [{**base, "check_cmd": ["{python}", "-c", "raise RuntimeError('bad base')"]}]},
                    root / "build",
                    30.0,
                )
            with self.assertRaisesRegex(RuntimeError, "INFRA_ERROR"):
                _run_source_mutation_driver(
                    cfg,
                    {"id": "mut_inf", "category": "resilience", "mutants": [{**base, "check_cmd": ["/nonexistent_vanguard_bin_xyz"]}]},
                    root / "build",
                    10.0,
                )
            ok = _run_source_mutation_driver(
                cfg,
                {
                    "id": "mut_ok",
                    "category": "resilience",
                    "strict_mutation_match": True,
                    "mutants": [{**base, "expected_failure_regex": "AssertionError", "check_cmd": ["{python}", "-c", "import mod; assert mod.add(2, 3) == 5"]}],
                },
                root / "build",
                30.0,
            )
            self.assertEqual(ok["details"]["outcomes"][0]["outcome"], "KILLED")

    def test_schema_accepts_new_keys_and_rejects_bad_types(self) -> None:
        """Accept all R5.1 opt-in schema keys and reject wrong value types."""
        validate_manifest_schema(
            {
                "code_standards": {
                    "forbid_lossy_status_collapse": True,
                    "status_collapse_enums": ["AllocStatus"],
                    "forbid_inclusive_span_overflow": True,
                    "forbid_sentinel_only_enum_check": True,
                    "max_clean_allow_per_rule": {"MISRA-M23-039": 0},
                    "forbid_cross_module_field_mutation": True,
                    "encapsulated_types": ["ExtentAllocator"],
                    "check_header_self_containment": True,
                },
                "sanitisers": {
                    "require_stateful_observer_readback": True,
                    "forbid_unconditional_fuzz_error_accept": True,
                    "forbid_unused_fuzz_includes": True,
                    "min_fuzz_cov_edges": 10,
                    "unsigned_overflow_ignorelist": ["*Blake3.hpp"],
                },
                "proofs": {
                    "bmc_mutator_coverage_mode": "all",
                    "bmc_mutator_symbol_waivers": ["A.hpp:foo"],
                    "require_bmc_overflow_checks": True,
                    "bmc_overflow_waivers": ["bmc/h.cpp"],
                },
                "traceability": {
                    "verify_normative_uris": True,
                },
            }
        )
        with self.assertRaises(ManifestSchemaError):
            validate_manifest_schema({"code_standards": {"max_clean_allow_per_rule": {"MISRA-M23-039": "zero"}}})

    def test_chained_pointer_member_mutation_and_src_entrypoints(self) -> None:
        """Detect chained pointer-member allocator mutations and unscanned src entrypoints."""
        from vanguard.code_standards import _check_unscanned_src_entrypoints
        from vanguard.misra_extra import discover_encapsulated_member_names
        from vanguard.sanitisers_check import _check_required_stateful_modules

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include"
            src = root / "src"
            inc.mkdir()
            src.mkdir()
            ctx_hdr = inc / "ctx.hpp"
            ctx_hdr.write_text("struct Ctx { cow::ExtentAllocator* allocator { nullptr }; };\n", encoding="utf-8")
            aliases = discover_encapsulated_member_names([ctx_hdr], ("ExtentAllocator",))
            self.assertEqual(aliases, ("allocator",))
            chained = [
                "void rollback(Ctx& dstCtx) {",
                "    dstCtx.allocator->entries[0].active = false;",
                "    dstCtx.allocator->nextFreeBlock = 18ULL;",
                "    --dstCtx.allocator->entryCount;",
                "}",
            ]
            self.assertEqual(len(check_cross_module_field_mutation(chained, ("ExtentAllocator",), aliases)), 3)
            self.assertEqual(check_cross_module_field_mutation(chained, ("ExtentAllocator",), ()), [])

            main_cpp = src / "main.cpp"
            main_cpp.write_text("int main() { return 0; }\n", encoding="utf-8")
            cfg_flag = {"forbid_unscanned_src_entrypoints": True, "exclude_globs": ()}
            unscanned = _check_unscanned_src_entrypoints(root, [ctx_hdr], cfg_flag)
            self.assertEqual([f.rule_id for f in unscanned], ["UNSCANNED_SRC_ENTRYPOINTS"])
            self.assertEqual(_check_unscanned_src_entrypoints(root, [ctx_hdr, main_cpp], cfg_flag), [])

            fuzz_cpp = root / "fuzz.cpp"
            fuzz_cpp.write_text('#include "proj/posix/Stream.hpp"\n', encoding="utf-8")
            stateful = [{"source": "fuzz.cpp"}]
            self.assertTrue(_check_required_stateful_modules(root, {"required_stateful_fuzz_modules": ["posix"]}, stateful))
            self.assertFalse(_check_required_stateful_modules(root, {"required_stateful_fuzz_modules": ["posix", "ipc"]}, stateful))
            fuzz_cpp.write_text('// compileBytecode\nint f() { return compile(); }\n', encoding="utf-8")
            sym_targets = [{"source": "fuzz.cpp", "name": "f", "required_symbols": ["compileBytecode"]}]
            self.assertFalse(_check_required_stateful_modules(root, {}, sym_targets))
            fuzz_cpp.write_text('int f() { return compileBytecode(); }\n', encoding="utf-8")
            self.assertTrue(_check_required_stateful_modules(root, {}, sym_targets))

    def test_python_runtime_test_module_closure(self) -> None:
        """Reject Python runtimeTest modules absent from declared passing Python testTargets."""
        from vanguard.test_matrix import verify_executed_test_closure

        row = {
            "id": "REQ-TEST-01",
            "runtime_test": "tests/test_privacy.py",
            "test_categories": ["unit"],
            "test_targets": ["unit_core"],
        }
        missing_report = {
            "gates": [
                {
                    "id": "unit_core",
                    "category": "unit",
                    "driver": "python_unittest",
                    "status": "PASS",
                    "tests_run": 1,
                    "details": {"passed": 1, "targets": ["tests.test_other"]},
                }
            ]
        }
        with self.assertRaises(RuntimeError):
            verify_executed_test_closure([row], missing_report)

        wired_report = {
            "gates": [
                {
                    "id": "unit_core",
                    "category": "unit",
                    "driver": "python_unittest",
                    "status": "PASS",
                    "tests_run": 1,
                    "details": {"passed": 1, "targets": ["tests.test_other", "tests.test_privacy"]},
                }
            ]
        }
        verify_executed_test_closure([row], wired_report)

    def test_port_binding_types_and_unconnected_ports(self) -> None:
        """Reject unconnected or mismatched SysML ports and accept conjugated pairs."""
        from vanguard.dag_check import _validate_port_bindings

        bad_sysml = (
            "part def A { port p1 : TypeOne; port p2 : TypeOne; }\n"
            "part def B { port q1 : TypeTwo; }\n"
            "part def Sys {\n  part a : A;\n  part b : B;\n  connect a.p1 to b.q1;\n}\n"
        )
        bad_errs = _validate_port_bindings("arch.sysml", bad_sysml)
        self.assertTrue(any("mismatch" in e for e in bad_errs))
        self.assertTrue(any("a.p2" in e for e in bad_errs))
        good_sysml = (
            "part def A { port p1 : TypeOne; }\n"
            "part def B { port q1 : ~TypeOne; }\n"
            "part def Sys {\n  part a : A;\n  part b : B;\n  connect a.p1 to b.q1;\n}\n"
        )
        self.assertEqual(_validate_port_bindings("arch.sysml", good_sysml), [])

    def test_unused_fuzz_include_and_cross_gate_src(self) -> None:
        """Reject unused stateful fuzz includes and src entrypoints omitted from sibling gates."""
        from vanguard.code_standards import _check_unscanned_src_entrypoints
        from vanguard.sanitisers_check import _check_required_stateful_modules

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "include" / "proj" / "ipc").mkdir(parents=True)
            (root / "include" / "proj" / "ipc" / "Life.hpp").write_text("int startServer(int x);\n", encoding="utf-8")
            fuzz_unused = root / "fuzz_u.cpp"
            fuzz_unused.write_text('#include "proj/ipc/Life.hpp"\nint main() { return 0; }\n', encoding="utf-8")
            san_cfg = {"include_dirs": ["include"], "required_stateful_fuzz_modules": ["ipc"]}
            self.assertFalse(_check_required_stateful_modules(root, san_cfg, [{"source": "fuzz_u.cpp"}]))
            fuzz_used = root / "fuzz_ok.cpp"
            fuzz_used.write_text('#include "proj/ipc/Life.hpp"\nint main() { return startServer(1); }\n', encoding="utf-8")
            self.assertTrue(_check_required_stateful_modules(root, san_cfg, [{"source": "fuzz_ok.cpp"}]))

            src_main = root / "src" / "main.cpp"
            src_main.parent.mkdir()
            src_main.write_text("int main() { return 0; }\n", encoding="utf-8")
            cfg = VanguardConfig(
                source_root=root,
                config_path=None,
                raw={
                    "format": {"targets": [{"dir": "include", "extensions": [".hpp"]}]},
                    "ste100": {"comment_targets": [{"dir": "include", "extensions": [".hpp"]}]},
                    "doxygen": {"project_roots": ["include"]},
                },
            )
            findings = _check_unscanned_src_entrypoints(
                root, [src_main], {"forbid_unscanned_src_entrypoints": True, "exclude_globs": ()}, cfg
            )
            msgs = "\n".join(f.message for f in findings)
            self.assertIn("format.targets", msgs)
            self.assertIn("ste100.comment_targets", msgs)
            self.assertIn("doxygen.project_roots", msgs)

    def test_all_fuzz_includes_opt_in_check(self) -> None:
        """Reject unused project includes across non-stateful fuzz targets when opted in."""
        from vanguard.sanitisers_check import _check_all_fuzz_includes

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            inc = root / "include" / "demo"
            inc.mkdir(parents=True)
            (inc / "used.hpp").write_text("int usedFn();\n", encoding="utf-8")
            (inc / "unused.hpp").write_text("int unusedFn();\n", encoding="utf-8")
            fz = root / "fuzz.cpp"
            fz.write_text('#include "demo/used.hpp"\n#include "demo/unused.hpp"\nint main() { return usedFn(); }\n', encoding="utf-8")
            targets = [{"name": "fz", "source": "fuzz.cpp"}]
            self.assertTrue(_check_all_fuzz_includes(root, {"include_dirs": ["include"]}, targets))
            self.assertFalse(_check_all_fuzz_includes(root, {"include_dirs": ["include"], "forbid_unused_fuzz_includes": True}, targets))
            fz.write_text('#include "demo/used.hpp"\nint main() { return usedFn(); }\n', encoding="utf-8")
            self.assertTrue(_check_all_fuzz_includes(root, {"include_dirs": ["include"], "forbid_unused_fuzz_includes": True}, targets))


if __name__ == "__main__":
    unittest.main()
