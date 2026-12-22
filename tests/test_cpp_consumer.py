"""Real compiled C++23 consumer integration tests covering every Vanguard C++ gate."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vanguard.abi import verify_abi_refinement
from vanguard.config import load_config
from vanguard.dag_check import run_dag_check
from vanguard.doxygen_check import run_doxygen_check
from vanguard.format_check import run_format_check
from vanguard.ste100_check import run_ste100_check
from vanguard.test_matrix import CANONICAL_TEST_CATEGORIES, run_test_matrix, verify_executed_test_closure
from vanguard.traceability import audit_requirements_and_traceability, audit_zero_orphan_code

_CRC_HPP = """\
#pragma once
/// @file
/// Checksum helpers for telemetry frames.

#include <cstddef>
#include <cstdint>

/// Core low-level helpers.
namespace core {

/// Compute an additive checksum over bytes.
/// @param data Pointer to input bytes.
/// @param len Number of bytes to sum.
/// @return Checksum value.
/// @satisfies REQ-CPP-001
inline constexpr uint32_t checksum(const uint8_t* data, size_t len) noexcept
{
    if (data == nullptr)
        return 0U;
    uint32_t acc = 0U;
    for (size_t i = 0; i < len; ++i)
        acc += static_cast<uint32_t>(data[i]);
    return acc;
}

} // namespace core
"""

_PACKET_HPP = """\
#pragma once
/// @file
/// Telemetry packet declarations and metric checks.

#include <cstddef>
#include <cstdint>

#include "core/crc.hpp"

/// Telemetry packet definitions.
namespace telemetry {

/// Packet kind selector.
/// @satisfies REQ-CPP-002
enum class PacketKind : uint32_t {
    Telemetry = 0U, ///< Telemetry frame kind.
    Command = 1U, ///< Command frame kind.
};

/// Header size in bytes.
inline constexpr uint64_t kHeaderBytes = 8U;

/// Fixed packet header layout.
/// @satisfies REQ-CPP-002
struct PacketHeader {
    uint64_t timestamp_s; ///< Frame timestamp in seconds.
    uint64_t payload_bytes; ///< Payload length in bytes.
};

static_assert(sizeof(PacketHeader) == 16U);
static_assert(offsetof(PacketHeader, payload_bytes) == 8U);

/// Check whether a pressure reading stays within safe limits.
/// @param pressure_pa Pressure reading in pascals.
/// @return True when pressure stays within safe limits.
/// @satisfies REQ-CPP-002
inline constexpr bool valid_pressure_pa(int32_t pressure_pa) noexcept
{
    return pressure_pa >= 0 && pressure_pa <= 200000;
}

/// Compute a packet checksum via core helpers.
/// @param data Pointer to packet bytes.
/// @param len Number of packet bytes.
/// @return Checksum value.
/// @satisfies REQ-CPP-002
inline constexpr uint32_t packet_checksum(const uint8_t* data, size_t len) noexcept
{
    return core::checksum(data, len);
}

} // namespace telemetry
"""

_LIB_CLAMP_HPP = """\
#pragma once
/// @file
/// Isolated helper library header.

#include <cstdint>

/// Clamp an integer value to inclusive bounds.
/// @param value Input value.
/// @param low Lower bound.
/// @param high Upper bound.
/// @return Clamped value.
inline constexpr int32_t clamp_i32(int32_t value, int32_t low, int32_t high) noexcept
{
    if (value < low)
        return low;
    if (value > high)
        return high;
    return value;
}
"""

_TEST_PACKET_CPP = """\
#include <gtest/gtest.h>

#include <cstdint>

#include "telemetry/packet.hpp"

TEST(VerifyPacket, ValidatesBoundsAndChecksum)
{
    const uint8_t bytes[3] = { 1U, 2U, 3U };
    EXPECT_EQ(telemetry::packet_checksum(nullptr, 0U), 0U);
    EXPECT_EQ(telemetry::packet_checksum(bytes, 3U), 6U);
    EXPECT_TRUE(telemetry::valid_pressure_pa(101325));
    EXPECT_FALSE(telemetry::valid_pressure_pa(-1));
    EXPECT_FALSE(telemetry::valid_pressure_pa(250000));
    EXPECT_EQ(static_cast<uint32_t>(telemetry::PacketKind::Telemetry), 0U);
    EXPECT_EQ(static_cast<uint32_t>(telemetry::PacketKind::Command), 1U);
}
"""

_FUZZ_PACKET_CPP = """\
#include <cstddef>
#include <cstdint>

#include "telemetry/packet.hpp"

extern "C" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size)
{
    const uint32_t sum = telemetry::packet_checksum(data, size);
    const int32_t pressure_pa = static_cast<int32_t>(sum);
    (void)telemetry::valid_pressure_pa(pressure_pa);
    return 0;
}
"""

_CONSUMER_SYSML = """\
package ConsumerModel {
    doc /* Normative model for the compiled C++23 consumer fixture. */

    part def PacketKindSpec {
        doc /* Packet kind enum ABI specification. */
        attribute Telemetry : Integer = 0;
        attribute Command : Integer = 1;
    }

    part def PacketLayoutSpec {
        doc /* Packet header layout ABI specification. */
        attribute kHeaderBytes : Integer = 8;
        attribute kPacketHeaderSize : Integer = 16;
        attribute kPayloadOffset : Integer = 8;
        attribute kBodyBytes : Integer = 8;
    }

    part def ModuleDagSpec {
        doc /* Allowed module include DAG edges. */
        attribute coreDeps : String = "";
        attribute telemetryDeps : String = "core";
    }

    part packetKind : PacketKindSpec;
    part packetLayout : PacketLayoutSpec;
    part moduleDag : ModuleDagSpec;

    requirement def <'REQ-CPP-001'> CoreChecksumRule {
        doc /* Core checksum returns zero for null input and sums valid bytes. */
        @NormativeRef {
            'standard' = "ISO/IEC 14882";
            volume = "1";
            clause = "Core Checksum";
            normType = "shall";
        }
    }

    requirement def <'REQ-CPP-002'> TelemetryPacketRule {
        doc /* Telemetry packet validates metric pressure limits and layout. */
        @NormativeRef {
            'standard' = "ISO/IEC 14882";
            volume = "1";
            clause = "Telemetry Packet";
            normType = "shall";
        }
    }

    verification def VerifyCoreChecksum {
        doc /* Verifies core checksum under CTest, coverage, and sanitisers. */
        @VerificationTrace {
            requirementId = "REQ-CPP-001";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "include/core/crc.hpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/host/test_packet.cpp";
            testCategories = "unit, integration, coverage, fuzz, security";
            testTargets = "unit_ctest, int_ctest, cov_cpp, fuzz_cpp, sec_cpp";
        }
    }

    verification def VerifyTelemetryPacket {
        doc /* Verifies telemetry packet under CTest, coverage, and sanitisers. */
        @VerificationTrace {
            requirementId = "REQ-CPP-002";
            subsystem = "Telemetry";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "include/telemetry/packet.hpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/host/test_packet.cpp";
            testCategories = "unit, integration, coverage, fuzz, security";
            testTargets = "unit_ctest, int_ctest, cov_cpp, fuzz_cpp, sec_cpp";
        }
    }
}
"""

_GTEST_MODEL_SYSML = """\
requirement <R01> packet_rule { subject system : Telemetry; }
assert satisfy packet_rule by player;
verification def VerifyPacket { subject sut : Telemetry; objective { verify packet_rule; } }
"""

_CMAKE_LISTS = """\
cmake_minimum_required(VERSION 3.20)
project(cpp_consumer LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
enable_testing()

add_executable(packet_tests tests/host/test_packet.cpp)
target_include_directories(packet_tests PRIVATE "${CMAKE_SOURCE_DIR}/include")
target_link_libraries(packet_tests PRIVATE gtest gtest_main pthread)

add_test(NAME packet_unit_tests COMMAND packet_tests)
set_tests_properties(packet_unit_tests PROPERTIES LABELS "unit;integration")
"""


def _require_cpp_tools(test_case: unittest.TestCase) -> dict[str, str]:
    """Locate required host C++ compilers, linters, and build tools."""
    required = {
        "gxx": "/usr/bin/g++",
        "gcov": "/usr/bin/gcov",
        "clangxx": "/usr/bin/clang++",
        "clang_format": "/usr/bin/clang-format",
        "doxygen": "/usr/bin/doxygen",
        "cmake": "/usr/bin/cmake",
        "ctest": "/usr/bin/ctest",
    }
    missing = [name for name, path in required.items() if not pathlib.Path(path).is_file()]
    if not pathlib.Path("/usr/include/gtest/gtest.h").is_file():
        missing.append("gtest.h")
    if missing:
        test_case.skipTest(f"Host lacks C++ toolchain items: {missing}")
    return required


class CppConsumerEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self._old_ccache = os.environ.get("CCACHE_DISABLE")
        os.environ["CCACHE_DISABLE"] = "1"
        self.tools = _require_cpp_tools(self)

    def tearDown(self) -> None:
        if self._old_ccache is None:
            os.environ.pop("CCACHE_DISABLE", None)
        else:
            os.environ["CCACHE_DISABLE"] = self._old_ccache

    def _stage_consumer(self, root: pathlib.Path, build_dir: pathlib.Path) -> None:
        for rel in (
            "include/core",
            "include/telemetry",
            "lib/math",
            "tests/host",
            "tests/fuzz",
            "models/sysml",
            "model",
        ):
            (root / rel).mkdir(parents=True, exist_ok=True)
        build_dir.mkdir(parents=True, exist_ok=True)

        crc_path = root / "include/core/crc.hpp"
        pkt_path = root / "include/telemetry/packet.hpp"
        clamp_path = root / "lib/math/clamp.hpp"
        test_path = root / "tests/host/test_packet.cpp"
        fuzz_path = root / "tests/fuzz/fuzz_packet.cpp"

        crc_path.write_text(_CRC_HPP, encoding="utf-8")
        pkt_path.write_text(_PACKET_HPP, encoding="utf-8")
        clamp_path.write_text(_LIB_CLAMP_HPP, encoding="utf-8")
        test_path.write_text(_TEST_PACKET_CPP, encoding="utf-8")
        fuzz_path.write_text(_FUZZ_PACKET_CPP, encoding="utf-8")
        (root / "models/sysml/consumer.sysml").write_text(_CONSUMER_SYSML, encoding="utf-8")
        (root / "model/GtestModel.sysml").write_text(_GTEST_MODEL_SYSML, encoding="utf-8")
        (root / "CMakeLists.txt").write_text(_CMAKE_LISTS, encoding="utf-8")

        subprocess.run(
            [
                self.tools["clang_format"],
                "-style=WebKit",
                "-i",
                str(crc_path),
                str(pkt_path),
                str(clamp_path),
                str(test_path),
                str(fuzz_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=30.0,
        )

        doxyfile_tpl = (ROOT / "templates/Doxyfile.in").read_text(encoding="utf-8")
        doxyfile = (
            doxyfile_tpl.replace("@PROJECT_NAME@", "CppConsumer")
            .replace("@PROJECT_BRIEF@", "Compiled C++23 verification fixture")
            .replace("@CMAKE_BINARY_DIR@", str(build_dir))
            .replace("@CMAKE_SOURCE_DIR@", str(root))
        )
        doxyfile = doxyfile.replace(f'"{root}/src"', "")
        doxyfile += '\nALIASES += "satisfies=\\par Satisfies^^"\n'
        (build_dir / "Doxyfile").write_text(doxyfile, encoding="utf-8")

        waivers = "\n".join(
            f'[[testing.waivers]]\ncategory = "{cat}"\nrationale = "Not applicable to fixture."\n'
            for cat in CANONICAL_TEST_CATEGORIES
            if cat not in ("unit", "integration", "coverage", "fuzz", "security")
        )
        toml = f"""\
[project]
name = "cpp_consumer"

[gtest]
model = "model/GtestModel.sysml"

[format]
style = "WebKit"
forbid_using_namespace = true
targets = [
    {{ dir = "include", extensions = [".hpp"] }},
    {{ dir = "tests", extensions = [".cpp"] }},
]

[doxygen]
doxyfile = "Doxyfile"
doxygen_bin = "{self.tools['doxygen']}"
compiler = "{self.tools['clangxx']}"
project_roots = ["include"]
ast_profiles = [
    {{ name = "core", umbrella_header_dirs = ["include"], flags = ["-std=c++23", "-I{{source_root}}/include"] }},
]

[ste100]
enforce_british_english = true
enforce_metric_si_units = true
check_doxygen_xml = true
comment_targets = [
    {{ dir = "include", extensions = [".hpp"] }},
]

[traceability]
impl_roots = ["include"]
extensions = [".hpp"]
ratcheted_modules = ["core", "telemetry"]
module_path_regex = "include/([a-z0-9_]+)/"
satisfies_id_regex = "\\\\bREQ-CPP-\\\\d+\\\\b"

[[abi.enums]]
label = "PacketKind"
sysml_file = "models/sysml/consumer.sysml"
sysml_part = "PacketKindSpec"
cpp_file = "include/telemetry/packet.hpp"
cpp_enum = "PacketKind"
group = "enums"

[[abi.constants]]
label = "PacketLayout"
sysml_file = "models/sysml/consumer.sysml"
sysml_part = "PacketLayoutSpec"
cpp_file = "include/telemetry/packet.hpp"
constexpr = ["kHeaderBytes"]

[abi.constants.sizeof]
kPacketHeaderSize = "PacketHeader"

[abi.constants.offsetof]
kPayloadOffset = ["PacketHeader", "payload_bytes"]

[abi.constants.derived.kBodyBytes]
op = "sub"
lhs = "kPacketHeaderSize"
rhs = "kHeaderBytes"

[dag]
sysml_file = "models/sysml/consumer.sysml"
spec_name = "ModuleDagSpec"
scan_roots = ["include"]

[dag.library_isolation]
lib_dir = "lib"
forbidden_prefixes = ["include/", "src/"]
forbidden_substrings = ["/include/", "/src/"]
extensions = [".hpp"]

[coverage]
compiler = "{self.tools['gxx']}"
gcov_bin = "{self.tools['gcov']}"
test_glob = "tests/host/*.cpp"
include_dirs = ["include"]
scope_dir = "include"
min_line_pct = 95.0
min_function_pct = 100.0
min_branch_pct = 95.0
timeout_s = 60.0

[sanitisers]
compiler = "{self.tools['clangxx']}"
include_dirs = ["include"]
timeout_s = 60.0

[[sanitisers.fuzz_targets]]
name = "fuzz_packet"
source = "tests/fuzz/fuzz_packet.cpp"
run_args = ["-runs=60", "-max_len=64", "-close_fd_mask=3"]

[[sanitisers.test_suites]]
name = "sanitiser_packet_tests"
sources = ["tests/host/test_packet.cpp"]

[testing]
profile = "library"
default_timeout_s = 60.0
{waivers}

[[testing.gates]]
id = "unit_ctest"
category = "unit"
driver = "ctest"
ctest_bin = "{self.tools['ctest']}"
label = "unit"
min_tests = 1

[[testing.gates]]
id = "int_ctest"
category = "integration"
driver = "ctest"
ctest_bin = "{self.tools['ctest']}"
label = "integration"
min_tests = 1

[[testing.gates]]
id = "cov_cpp"
category = "coverage"
driver = "cpp_coverage"

[[testing.gates]]
id = "fuzz_cpp"
category = "fuzz"
driver = "cpp_sanitisers"

[[testing.gates]]
id = "sec_cpp"
category = "security"
driver = "static_security"
scan_roots = ["include", "tests/host", "tests/fuzz"]
"""
        (root / "vanguard.toml").write_text(toml, encoding="utf-8")

    def test_real_cpp_format_doxygen_ast_ste100_and_symbol_traceability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            self._stage_consumer(root, bdir)
            cfg = load_config(root)

            self.assertEqual(run_format_check(cfg, formatter=self.tools["clang_format"]), 0)
            self.assertEqual(run_doxygen_check(cfg, bdir), 0)
            summary = json.loads((bdir / "docs/doxygen/coverage_summary.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(summary["verified_declarations"], 6)

            xml_dir = bdir / "docs/doxygen/xml"
            _, rows = audit_requirements_and_traceability(cfg, [root / "models/sysml/consumer.sysml"])
            audit = audit_zero_orphan_code(cfg, rows, doxygen_xml_dir=xml_dir)
            self.assertGreaterEqual(audit["symbols_checked"], 3)
            self.assertEqual(run_ste100_check(cfg, build_dir=bdir), 0)

            # Negative format mutation: using namespace fails closed.
            crc_path = root / "include/core/crc.hpp"
            orig_crc = crc_path.read_text(encoding="utf-8")
            crc_path.write_text(orig_crc + "\nusing namespace core;\n", encoding="utf-8")
            self.assertEqual(run_format_check(cfg, formatter=self.tools["clang_format"]), 1)

            # Negative Doxygen AST mutation: undocumented declaration fails closed.
            undoc_crc = "\n".join(
                line for line in orig_crc.splitlines() if not line.startswith(("/// Compute", "/// @param", "/// @return", "/// @satisfies"))
            ) + "\n"
            crc_path.write_text(undoc_crc, encoding="utf-8")
            self.assertEqual(run_doxygen_check(cfg, bdir), 1)

            # Negative Doxygen symbol mutation: missing @satisfies fails closed.
            crc_path.write_text(orig_crc.replace("/// @satisfies REQ-CPP-001\n", ""), encoding="utf-8")
            self.assertEqual(run_doxygen_check(cfg, bdir), 0)
            with self.assertRaises(RuntimeError):
                audit_zero_orphan_code(cfg, rows, doxygen_xml_dir=xml_dir)

    def test_real_cpp_cmake_ctest_gtest_trace_abi_and_dag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            self._stage_consumer(root, bdir)
            cfg = load_config(root)

            subprocess.run(
                [
                    self.tools["cmake"],
                    "-S",
                    str(root),
                    "-B",
                    str(bdir),
                    f"-DCMAKE_CXX_COMPILER={self.tools['gxx']}",
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=30.0,
            )
            subprocess.run(
                [self.tools["cmake"], "--build", str(bdir)],
                check=True,
                capture_output=True,
                text=True,
                timeout=30.0,
            )

            gtest_bin = bdir / "packet_tests"
            trace_proc = subprocess.run(
                [sys.executable, str(ROOT / "vanguard.py"), "gtest-trace", str(root), str(gtest_bin)],
                capture_output=True,
                text=True,
                timeout=30.0,
            )
            self.assertEqual(trace_proc.returncode, 0, trace_proc.stderr + trace_proc.stdout)
            self.assertIn("R01 packet_rule -> player -> VerifyPacket", trace_proc.stdout)

            abi_res = verify_abi_refinement(cfg)
            self.assertEqual(abi_res, {"enums": 2, "layout_constants": 4})
            self.assertEqual(run_dag_check(cfg), 0)

            # Negative DAG mutation: forbidden library include fails closed.
            clamp = root / "lib/math/clamp.hpp"
            clamp.write_text('#include "include/core/crc.hpp"\n' + _LIB_CLAMP_HPP, encoding="utf-8")
            self.assertEqual(run_dag_check(cfg), 1)

    def test_real_cpp_coverage_sanitisers_and_matrix_closure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            bdir = root / "build"
            self._stage_consumer(root, bdir)

            subprocess.run(
                [
                    self.tools["cmake"],
                    "-S",
                    str(root),
                    "-B",
                    str(bdir),
                    f"-DCMAKE_CXX_COMPILER={self.tools['gxx']}",
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=30.0,
            )
            subprocess.run(
                [self.tools["cmake"], "--build", str(bdir)],
                check=True,
                capture_output=True,
                text=True,
                timeout=30.0,
            )

            cfg = load_config(root)
            _, rows = audit_requirements_and_traceability(cfg, [root / "models/sysml/consumer.sysml"])
            report = run_test_matrix(cfg, bdir)
            self.assertEqual(report["status"], "PASS")
            verify_executed_test_closure(rows, report)

            gates = {g["id"]: g for g in report["gates"]}
            self.assertEqual(gates["cov_cpp"]["driver"], "cpp_coverage")
            self.assertEqual(gates["cov_cpp"]["details"]["line_pct"], 100.0)
            self.assertEqual(gates["cov_cpp"]["details"]["function_pct"], 100.0)
            self.assertEqual(gates["cov_cpp"]["details"]["branch_pct"], 100.0)
            self.assertEqual(gates["fuzz_cpp"]["driver"], "cpp_sanitisers")
            self.assertEqual(gates["fuzz_cpp"]["tests_run"], 2)

            # Negative C++ sanitiser mutation: failing fuzz target aborts cleanly via RuntimeError.
            bad_fuzz = root / "tests/fuzz/fuzz_packet.cpp"
            bad_fuzz.write_text(
                "#include <cstddef>\n#include <cstdint>\n#include <cstdlib>\n"
                'extern "C" int LLVMFuzzerTestOneInput(const uint8_t*, size_t) { std::abort(); }\n',
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError) as ctx:
                run_test_matrix(cfg, bdir)
            self.assertIn("cpp_sanitisers", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
