package VanguardVerification {
    doc /* Machine-readable verification traces linking Vanguard requirements to modules, proofs, and tests. */
    private import VanguardNormative::*;

    verification def VerifyToolchainPins {
        doc /* Traces toolchain pin enforcement to SMT, TLA+, and mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-001";
            subsystem = "Toolchain";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/toolchain.py, scripts/provision_tools.py";
            smtProof = "verification/smt/toolchain_pin_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
        }
    }

    verification def VerifySysmlValidation {
        doc /* Traces SysML v2 validation, staged diagnostics and hygiene enforcement to TLA+ and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-002";
            subsystem = "SysML";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/sysml.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
        }
    }

    verification def VerifyTraceabilityAudit {
        doc /* Traces normative citation, runtime evidence, short identifiers, compiled suite mutation tests and zero-orphan checks to SMT, TLA+, and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
        }
    }

    verification def VerifyAbiRefinement {
        doc /* Traces declarative ABI refinement equivalence to SMT and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-004";
            subsystem = "ABI";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/abi.py";
            smtProof = "verification/smt/abi_refinement_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
        }
    }

    verification def VerifyProofClosureAndVacuity {
        doc /* Traces proof execution closure, per-requirement scope, query replay and vacuity probes to SMT, TLA+, and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proofs.py, verification/check_obligation.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
        }
    }

    verification def VerifyCliAndConfig {
        doc /* Traces fail-closed CLI orchestration and TOML config loading to TLA+ and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py, vanguard/config.py, vanguard.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
        }
    }

    verification def VerifyModuleDagAndIsolation {
        doc /* Traces module include DAG and library isolation checks to SMT and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-007";
            subsystem = "Architecture";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/dag_check.py";
            smtProof = "verification/smt/dag_isolation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
        }
    }

    verification def AuditSte100Checker {
        doc /* Audits ASD-STE100 allowlist merging and prose/diagnostic rules. */
        @VerificationTrace {
            requirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
        }
    }

    verification def AuditCppQualityGateWrappers {
        doc /* Audits fail-closed C++ quality gate subprocess wrappers. */
        @VerificationTrace {
            requirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/format_check.py, vanguard/doxygen_check.py, vanguard/coverage_check.py, vanguard/sanitizers_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
        }
    }

    verification def AuditHookAndEntryPointTcb {
        doc /* Audits package entry point and dynamic hook loader TCB boundary. */
        @VerificationTrace {
            requirementId = "REQ-VG-010";
            subsystem = "TCB";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/hooks.py, vanguard/__init__.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
        }
    }
}
