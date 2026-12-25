"""Unit, integration, security, resilience, fuzz, and performance tests for the workbench model engine."""

from __future__ import annotations

import hashlib
import os
import pathlib
import random
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.config import VanguardConfig, load_config
from vanguard.traceability import audit_requirements_and_traceability
from vanguard.workbench_model import build_model_graph, index_sysml_file, index_sysml_roots
from vanguard.workbench_trace import (
    build_workspace_snapshot,
    clear_snapshot_cache,
    get_cached_snapshot,
    scan_source_traceability,
)

SAMPLE_ARCH = """package DemoArch {
    doc /* Demo architecture package. */
    port def DataPort {
        doc /* Data stream port. */
    }
    part def Sensor {
        doc /* Sensor node. */
        port outPort : DataPort;
    }
    part def Controller {
        doc /* Controller node with /* literal */ comment text. */
        port inPort : DataPort;
        attribute note : String = "brace { inside } string";
    }
    part sensor : Sensor;
    part ctrl : Controller;
    connect sensor.outPort to ctrl.inPort;
    satisfy requirement REQ_DEMO_01 by ctrl;
    part def ModuleDagSpec {
        doc /* Allowed edges. */
        attribute alphaDeps : String = "beta";
        attribute betaDeps : String = "";
    }
}
"""

SAMPLE_REQS = """package DemoReqs {
    doc /* Demo requirements package. */
    requirement def <'REQ-DM-001'> ParentReq {
        doc /* System shall enforce deterministic telemetry processing. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "1";
            normType = "shall";
        }
    }
    requirement def <'REQ-DM-001-01'> ChildAlpha :> ParentReq {
        doc /* System shall read sensor packets within 10 ms. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "1.1";
            normType = "shall";
        }
    }
    requirement def <'REQ-DM-001-02'> ChildBeta :> ParentReq {
        doc /* System shall reject malformed telemetry frames. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "1.2";
            normType = "shall";
        }
    }
}
"""

SAMPLE_VERIF = """package DemoVerif {
    doc /* Demo verification package. */
    verification def VerifyParent {
        doc /* Parent trace. */
        @VerificationTrace {
            requirementId = "REQ-DM-001";
            subsystem = "Demo";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "src";
            runtimeTest = "tests/test_demo.py";
        }
    }
    verification def VerifyAlpha {
        doc /* Alpha trace. */
        @VerificationTrace {
            requirementId = "REQ-DM-001-01";
            parentRequirementId = "REQ-DM-001";
            subsystem = "Demo";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "src/alpha.py";
            runtimeTest = "tests/test_demo.py";
        }
    }
    verification def VerifyBeta {
        doc /* Beta trace. */
        @VerificationTrace {
            requirementId = "REQ-DM-001-02";
            parentRequirementId = "REQ-DM-001";
            subsystem = "Demo";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "src/beta.cpp";
            runtimeTest = "tests/test_demo.py";
        }
    }
}
"""


def _write_demo_workspace(root: pathlib.Path) -> VanguardConfig:
    """Create a temporary multi-language SysML workspace for workbench testing."""
    (root / "models" / "sysml").mkdir(parents=True)
    (root / "src").mkdir(parents=True)
    (root / "tests").mkdir(parents=True)
    (root / "verification").mkdir(parents=True)
    (root / "models" / "sysml" / "arch.sysml").write_text(SAMPLE_ARCH, encoding="utf-8")
    (root / "models" / "sysml" / "reqs.sysml").write_text(SAMPLE_REQS, encoding="utf-8")
    (root / "models" / "sysml" / "verif.sysml").write_text(SAMPLE_VERIF, encoding="utf-8")
    (root / "src" / "alpha.py").write_text(
        'def read_packet() -> int:\n'
        '    """Read one packet.\n\n    @satisfies REQ-DM-001-01\n    """\n'
        '    # satisfies REQ-DM-001-01\n'
        '    return 1\n\n'
        'def orphan_fn() -> int:\n'
        '    """No annotation."""\n'
        '    return 0\n\n'
        'def bad_ref() -> int:\n'
        '    """Bad ID.\n\n    @satisfies REQ-DM-999-01\n    """\n'
        '    return 2\n',
        encoding="utf-8",
    )
    (root / "src" / "beta.cpp").write_text(
        "// @satisfies REQ-DM-001-02\n"
        "bool validate_frame(int x) { return x > 0; }\n"
        "// @satisfies REQ-DM-001-01\n"
        "void wrong_owner() {}\n",
        encoding="utf-8",
    )
    (root / "src" / "orphan.py").write_text("def unused() -> None:\n    pass\n", encoding="utf-8")
    (root / "src" / "tcb_boot.py").write_text("def boot() -> None:\n    pass\n", encoding="utf-8")
    (root / "tests" / "test_demo.py").write_text("# test placeholder\n", encoding="utf-8")
    (root / "verification" / "TCB.md").write_text("- TCB_FILE: `src/tcb_boot.py`\n", encoding="utf-8")
    toml_text = (
        '[project]\nname = "demo"\n\n'
        '[sysml]\nroots = ["models/sysml"]\n\n'
        '[traceability]\nimpl_roots = ["src"]\npython_symbol_roots = ["src"]\n'
        'satisfies_id_regex = "\\\\bREQ-DM-\\\\d+(?:-\\\\d+)?\\\\b"\n'
        'tcb_files = ["verification/TCB.md"]\n'
        'tcb_path_regex = "TCB_FILE:\\\\s*`([^`]+)`"\n\n'
        '[granularity]\nenabled = true\nmax_words = 25\nmax_symbols_per_leaf = 10\n'
    )
    cfg_path = root / "vanguard.toml"
    cfg_path.write_text(toml_text, encoding="utf-8")
    return load_config(root, cfg_path)


class WorkbenchModelParsingTests(unittest.TestCase):
    """Tests for SysML v2 parsing, spans, graph extraction, and cycle detection."""

    def test_index_parses_declarations_relations_and_spans(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            indexed = index_sysml_roots(cfg)
            self.assertEqual(len(indexed["files"]), 3)
            self.assertEqual(indexed["diagnostics"], [])
            arch = next(f for f in indexed["files"] if f["file"].endswith("arch.sysml"))
            kinds = {n["kind"] for n in arch["nodes"]}
            self.assertIn("package", kinds)
            self.assertIn("part_def", kinds)
            self.assertIn("port_def", kinds)
            self.assertIn("port_usage", kinds)
            edge_kinds = {e["kind"] for e in arch["edges"]}
            self.assertEqual(edge_kinds, {"connect", "satisfy"})
            pkg_node = next(n for n in arch["nodes"] if n["kind"] == "package")
            self.assertEqual(pkg_node["span"]["start_line"], 1)
            self.assertEqual(pkg_node["span"]["start_col"], 1)

    def test_missing_root_and_empty_root_emit_diagnostics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "empty").mkdir()
            cfg_missing = VanguardConfig(root, root / "vanguard.toml", {"sysml": {"roots": ["nope"]}})
            res_missing = index_sysml_roots(cfg_missing)
            self.assertEqual(res_missing["files"], [])
            self.assertTrue(any("not found" in d["message"] for d in res_missing["diagnostics"]))
            cfg_empty = VanguardConfig(root, root / "vanguard.toml", {"sysml": {"roots": ["empty"]}})
            res_empty = index_sysml_roots(cfg_empty)
            self.assertTrue(any("No .sysml files" in d["message"] for d in res_empty["diagnostics"]))

    def test_model_graph_is_deterministic_and_extracts_dag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = _write_demo_workspace(pathlib.Path(tmp))
            g1 = build_model_graph(cfg)
            g2 = build_model_graph(cfg)
            self.assertEqual(g1, g2)
            self.assertEqual(g1["dag"], {"alpha": ["beta"], "beta": []})
            req_ids = [r["id"] for r in g1["requirements"]]
            self.assertEqual(req_ids, ["REQ-DM-001", "REQ-DM-001-01", "REQ-DM-001-02"])
            parent = g1["requirements"][0]
            self.assertTrue(parent["is_parent"])
            self.assertEqual(parent["children"], ["REQ-DM-001-01", "REQ-DM-001-02"])

    def test_graph_detects_dag_and_hierarchy_cycles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "models").mkdir()
            (root / "models" / "cycle.sysml").write_text(
                "package C {\n"
                "  part def ModuleDagSpec {\n"
                '    attribute aDeps : String = "b";\n'
                '    attribute bDeps : String = "a";\n'
                "  }\n"
                "  requirement def <'REQ-1'> R1 :> R2 { doc /* A shall hold. */ }\n"
                "  requirement def <'REQ-2'> R2 :> R1 {\n"
                "    doc /* B shall hold. */\n"
                "    @NormativeRef { 'standard' = \"S\"; }\n"
                "  }\n"
                "  verification def V1 { @VerificationTrace { requirementId = \"\"; } }\n"
                "}\n",
                encoding="utf-8",
            )
            cfg = VanguardConfig(root, root / "vanguard.toml", {"sysml": {"roots": ["models"]}})
            graph = build_model_graph(cfg)
            cats = {d["category"] for d in graph["diagnostics"]}
            self.assertIn("dag", cats)
            self.assertIn("hierarchy", cats)
            self.assertIn("normative_ref", cats)
            self.assertIn("trace", cats)

    def test_self_hosting_matches_traceability_audit(self) -> None:
        cfg = load_config(ROOT)
        sysml_files = sorted((ROOT / "models" / "sysml").rglob("*.sysml"))
        sysml_files.extend(sorted((ROOT / "sysml").rglob("*.sysml")))
        reqs, rows = audit_requirements_and_traceability(cfg, sysml_files)
        graph = build_model_graph(cfg)
        self.assertEqual(len(graph["requirements"]), len(reqs))
        self.assertEqual(len(graph["traces"]), len(rows))
        self.assertEqual({r["id"] for r in graph["requirements"]}, {r["id"] for r in reqs})


class WorkbenchTraceAndCacheTests(unittest.TestCase):
    """Tests for read-only source scanning, TCB exclusion, resilience, caching, and performance."""

    def tearDown(self) -> None:
        clear_snapshot_cache()

    def test_read_only_scan_maps_python_cpp_doxygen_and_tcb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            build_dir = root / "build"
            xml_dir = build_dir / "docs" / "doxygen" / "xml"
            xml_dir.mkdir(parents=True)
            src_cpp = (root / "src" / "beta.cpp").resolve()
            (xml_dir / "beta_8cpp.xml").write_text(
                f'<doxygen><compounddef><memberdef><name>validate_frame</name>'
                f'<location file="{src_cpp}" line="2"/>'
                f'<detaileddescription>@satisfies REQ-DM-001-02</detaileddescription>'
                f'</memberdef></compounddef></doxygen>',
                encoding="utf-8",
            )
            (root / "src" / "broken.py").write_text("def broken(:\n", encoding="utf-8")
            before = {
                p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in (root / "src").rglob("*")
                if p.is_file()
            }
            graph = build_model_graph(cfg)
            trace = scan_source_traceability(cfg, graph, build_dir)
            after = {
                p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in (root / "src").rglob("*")
                if p.is_file()
            }
            self.assertEqual(before, after)
            self.assertIn("src/tcb_boot.py", trace["tcb_files"])
            self.assertNotIn("src/tcb_boot.py", trace["orphan_files"])
            self.assertIn("src/orphan.py", trace["orphan_files"])
            self.assertTrue(any(d["requirement_id"] == "REQ-DM-999-01" for d in trace["dangling_citations"]))
            self.assertTrue(any(m["symbol"] == "wrong_owner" for m in trace["component_mismatches"]))
            self.assertTrue(any(b["source"] == "doxygen_xml" for b in trace["bindings"]))
            self.assertTrue(any(d["category"] == "python_syntax" for d in trace["diagnostics"]))

    def test_malformed_sysml_degrades_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            bad = root / "models" / "sysml" / "bad.sysml"
            bad.write_text("package Bad {\n  part def Broken {\n    /* unclosed comment\n", encoding="utf-8")
            snap = build_workspace_snapshot(cfg)
            cats = {d["category"] for d in snap["diagnostics"]}
            self.assertIn("syntax", cats)
            bad_meta = next(f for f in snap["model"]["files"] if f["file"].endswith("bad.sysml"))
            self.assertIn("unclosed comment", bad_meta["text"])
            self.assertGreaterEqual(len(snap["model"]["requirements"]), 3)

    def test_snapshot_cache_hits_and_invalidates_on_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            first = get_cached_snapshot(cfg)
            self.assertFalse(first["cached"])
            second = get_cached_snapshot(cfg)
            self.assertTrue(second["cached"])
            self.assertEqual(first["revision"], second["revision"])
            arch = root / "models" / "sysml" / "arch.sysml"
            arch.write_text(arch.read_text(encoding="utf-8") + "\n// updated\n", encoding="utf-8")
            os.utime(arch, ns=(arch.stat().st_atime_ns, arch.stat().st_mtime_ns + 1_000_000))
            third = get_cached_snapshot(cfg)
            self.assertFalse(third["cached"])
            self.assertNotEqual(first["revision"], third["revision"])

    def test_granularity_flags_oversized_requirement_and_fanout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cfg = _write_demo_workspace(root)
            req_path = root / "models" / "sysml" / "reqs.sysml"
            long_doc = " ".join(["word"] * 28)
            req_path.write_text(
                req_path.read_text(encoding="utf-8").replace(
                    "System shall reject malformed telemetry frames.",
                    f"System shall {long_doc}.",
                ),
                encoding="utf-8",
            )
            snap = build_workspace_snapshot(cfg)
            entry = snap["granularity"]["REQ-DM-001-02"]
            self.assertFalse(entry["ok"])
            self.assertGreater(snap["summary"]["granularity_fail"], 0)

    def test_large_repo_snapshot_performance_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "models" / "sysml").mkdir(parents=True)
            (root / "src").mkdir(parents=True)
            req_lines = ["package LargeReqs {"]
            ver_lines = ["package LargeVerif {"]
            for idx in range(500):
                rid = f"REQ-LG-{idx:04d}"
                sidx = idx % 200
                req_lines.append(
                    f"  requirement def <'{rid}'> Req{idx:04d} {{ doc /* System shall handle item {idx}. */ "
                    f"@NormativeRef {{ 'standard' = \"S\"; volume = \"1\"; clause = \"{idx}\"; normType = \"shall\"; }} }}"
                )
                ver_lines.append(
                    f"  verification def Ver{idx:04d} {{ @VerificationTrace {{ requirementId = \"{rid}\"; "
                    f"subsystem = \"Large\"; status = \"runtime\"; component = \"src/m{sidx:03d}.py\"; runtimeTest = \"src/m{sidx:03d}.py\"; }} }}"
                )
            req_lines.append("}")
            ver_lines.append("}")
            (root / "models" / "sysml" / "reqs.sysml").write_text("\n".join(req_lines), encoding="utf-8")
            (root / "models" / "sysml" / "verif.sysml").write_text("\n".join(ver_lines), encoding="utf-8")
            for sidx in range(200):
                (root / "src" / f"m{sidx:03d}.py").write_text(
                    f'def fn_{sidx}() -> int:\n    """Work.\n\n    @satisfies REQ-LG-{sidx:04d}\n    """\n    return {sidx}\n',
                    encoding="utf-8",
                )
            cfg_path = root / "vanguard.toml"
            cfg_path.write_text(
                '[project]\nname = "large"\n[sysml]\nroots = ["models/sysml"]\n'
                '[traceability]\nimpl_roots = ["src"]\npython_symbol_roots = ["src"]\n'
                'satisfies_id_regex = "\\\\bREQ-LG-\\\\d+\\\\b"\n[granularity]\nenabled = true\n',
                encoding="utf-8",
            )
            cfg = load_config(root, cfg_path)
            t0 = time.monotonic()
            cold = get_cached_snapshot(cfg)
            cold_ms = (time.monotonic() - t0) * 1000.0
            t1 = time.monotonic()
            warm = get_cached_snapshot(cfg)
            warm_ms = (time.monotonic() - t1) * 1000.0
            self.assertEqual(cold["summary"]["requirements_total"], 500)
            self.assertTrue(warm["cached"])
            if sys.gettrace() is None:
                self.assertLess(cold_ms, 2000.0)
                self.assertLess(warm_ms, 250.0)

    def test_parser_resilience_fuzz_200_inputs(self) -> None:
        rng = random.Random(20261225)
        tokens = ["package ", "part def ", "requirement def <'R1'> ", "doc /* ", "*/", "{", "}", '"str"', "/* ", "// x\n", ":>", "@NormativeRef { }"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "fuzz.sysml"
            for _ in range(200):
                sample = "".join(rng.choices(tokens, k=rng.randint(1, 20)))
                target.write_text(sample, encoding="utf-8")
                idx = index_sysml_file(root, target)
                self.assertIn("nodes", idx)
                self.assertIn("diagnostics", idx)


if __name__ == "__main__":
    unittest.main()
