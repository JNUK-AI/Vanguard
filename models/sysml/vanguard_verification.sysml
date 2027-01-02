package VanguardVerification {
    doc /* Machine-readable verification traces linking Vanguard parent and atomic leaf requirements to modules, proofs, and tests. */
    private import VanguardNormative::*;

    verification def VerifyToolchainPins {
        doc /* Parent trace for toolchain pin enforcement. */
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
            testCategories = "resilience, security";
            testTargets = "resilience_faults, security_static";
        }
    }

    verification def VerifyToolchainLockVerification {
        doc /* Traces toolchain.lock digest and version verification to SMT, TLA+, and mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-001-01";
            parentRequirementId = "REQ-VG-001";
            subsystem = "Toolchain";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/toolchain.py";
            smtProof = "verification/smt/toolchain_pin_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "resilience, security";
            testTargets = "resilience_faults, security_static";
        }
    }

    verification def AuditToolchainProvisioningScript {
        doc /* Audits tool provisioning bootstrap script inside the toolchain subsystem. */
        @VerificationTrace {
            requirementId = "REQ-VG-001-02";
            parentRequirementId = "REQ-VG-001";
            subsystem = "Toolchain";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "scripts/provision_tools.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "security";
            testTargets = "security_static";
        }
    }

    verification def VerifySysmlValidation {
        doc /* Parent trace for SysML v2 validation and hygiene. */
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
            testCategories = "unit, fuzz, performance";
            testTargets = "unit_core, fuzz_parsers, performance_budget";
        }
    }

    verification def VerifySysmlLexicalHygieneAndDocs {
        doc /* Traces comment-safe SysML block, doc, and hygiene checks to unit and fuzz tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-002-01";
            parentRequirementId = "REQ-VG-002";
            subsystem = "SysML";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/sysml.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, fuzz";
            testTargets = "unit_core, fuzz_parsers";
        }
    }

    verification def VerifySysmlValidatorDiagnostics {
        doc /* Traces SysML validator and staged diagnostic rejection to TLA+ and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-002-02";
            parentRequirementId = "REQ-VG-002";
            subsystem = "SysML";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/sysml.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, performance";
            testTargets = "unit_core, performance_budget";
        }
    }

    verification def VerifySysmlLspProtocolChecks {
        doc /* Traces JSON-RPC LSP diagnostic parsing and staged directory isolation to unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-002-03";
            parentRequirementId = "REQ-VG-002";
            subsystem = "SysML";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/sysml.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyTraceabilityAudit {
        doc /* Parent trace for traceability, zero-orphan, and requirement granularity enforcement. */
        @VerificationTrace {
            requirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability.py, vanguard/traceability_audit.py, vanguard/traceability_granularity.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyRequirementCitationBijection {
        doc /* Traces normative citation and trace bijection audits to SMT and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003-01";
            parentRequirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyZeroOrphanCodeAudit {
        doc /* Traces file and AST symbol zero-orphan audits to SMT and mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003-02";
            parentRequirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability_audit.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyGoogleTestSuiteBijection {
        doc /* Traces compiled GoogleTest suite-to-objective bijection checks to unit and C++ tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003-03";
            parentRequirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def VerifyRequirementGranularityEnforcement {
        doc /* Traces linguistic atomicity, hierarchy acyclicity, and leaf fan-out checks to SMT and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003-04";
            parentRequirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability_granularity.py";
            smtProof = "verification/smt/requirement_granularity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyTraceabilitySymbolAudits {
        doc /* Traces Python AST and Doxygen XML symbol binding extraction to SMT and mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-003-05";
            parentRequirementId = "REQ-VG-003";
            subsystem = "Traceability";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/traceability_audit.py";
            smtProof = "verification/smt/traceability_orphan_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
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
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def VerifyProofClosureAndVacuity {
        doc /* Parent trace for proof execution closure and vacuity probes. */
        @VerificationTrace {
            requirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proofs.py, vanguard/proof_cache.py, vanguard/proof_hygiene.py, vanguard/smt_hygiene.py, verification/check_obligation.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyProofRunnerClosureAndVacuity {
        doc /* Traces bounded parallel proof pools, execution closure, and BMC vacuity probes to SMT and TLA+. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-01";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proofs.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyPerRequirementSmtObligations {
        doc /* Traces replayable per-requirement SMT obligations to mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-02";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "verification/check_obligation.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "resilience";
            testTargets = "resilience_faults";
        }
    }

    verification def VerifyProofSubprocessHelpers {
        doc /* Traces bounded SMT, TLA+, and BMC subprocess execution and vacuity probes to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-03";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proofs.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyBmcVacuityProbeIdentity {
        doc /* Traces ESBMC vacuity probe identifier verification and inconclusive-result rejection to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-04";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proofs.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyBmcHarnessHygieneAndLinkage {
        doc /* Traces BMC symbolic input, assumption, unwinding waiver, and header linkage audits to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-05";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyTlaSpecificationHygiene {
        doc /* Traces TLA+ tautology invariant rejection and liveness property checks to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-06";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifySmtProofHygiene {
        doc /* Traces SMT proof orphan, tautology, solver presence, and vacuous-mutant checks to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-07";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/smt_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_proof_hygiene.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyBmcMutatorCoverageHygiene {
        doc /* Traces BMC mutator coverage checks for opted-in traced headers to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-08";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_proof_hygiene.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyBmcSourceLinkageHygiene {
        doc /* Traces BMC implementation source linkage audits for component harnesses to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-09";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_proof_hygiene.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyProofContentCache {
        doc /* Traces content-addressed proof result caching and fail-closed invalidation to SMT, TLA+, and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-10";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_cache.py";
            smtProof = "verification/smt/proof_vacuity_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_proof_cache.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyBmcOverflowCheckHygiene {
        doc /* Traces opt-in BMC overflow flag hygiene checks and waiver enforcement to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-005-11";
            parentRequirementId = "REQ-VG-005";
            subsystem = "Proofs";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/proof_hygiene.py";
            smtProof = "verification/smt/proof_hygiene_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_proof_hygiene.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyCliAndConfig {
        doc /* Parent trace for fail-closed CLI orchestration and TOML config loading. */
        @VerificationTrace {
            requirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py, vanguard/config.py, vanguard/config_schema.py, vanguard/config_schema_tables.py, vanguard.py, vanguard/release_assurance.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "smoke, system, coverage, usability, accessibility";
            testTargets = "smoke_cli, system_e2e, coverage_python, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyCliSubcommandOrchestration {
        doc /* Traces CLI pipeline dispatch and fail-closed exit handling to TLA+ and system tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-01";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "smoke, system, usability, accessibility";
            testTargets = "smoke_cli, system_e2e, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyCliLauncherEntryPoint {
        doc /* Traces thin CLI launcher script to smoke and accessibility probes. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-02";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "smoke, accessibility";
            testTargets = "smoke_cli, accessibility_cli";
        }
    }

    verification def VerifyCoreConfigManifestLoading {
        doc /* Traces TOML manifest schema validation and core configuration accessors to SMT, unit, and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-03";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_config_schema.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyQualityConfigSectionAccessors {
        doc /* Traces validated quality, style, testing, and hook config accessors to SMT, unit, and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-04";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_config_schema.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyHookRunCliDispatch {
        doc /* Traces manifest-driven hook-run CLI dispatch to TLA+ and system tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-05";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "unit, integration, system, usability";
            testTargets = "unit_core, integration_pipeline, system_e2e, usability_cli";
        }
    }

    verification def VerifyManifestTableAndKeyValidation {
        doc /* Traces top-level manifest table, non-table section, and section key validation to SMT and schema tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-06";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config_schema.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_config_schema.py";
            testCategories = "unit, fuzz, security, resilience";
            testTargets = "unit_core, fuzz_parsers, security_static, resilience_faults";
        }
    }

    verification def VerifyManifestValueTypeValidation {
        doc /* Traces manifest scalar, list, mapping, and nested sub-table type checks to SMT and schema tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-07";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config_schema.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_config_schema.py";
            testCategories = "unit, coverage, fuzz, resilience";
            testTargets = "unit_core, coverage_python, fuzz_parsers, resilience_faults";
        }
    }

    verification def VerifyWorkbenchCliDispatch {
        doc /* Traces opt-in workbench CLI subcommand parsing and fail-closed server dispatch to unit, smoke, system, and usability tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-08";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_integration.py";
            testCategories = "unit, smoke, integration, system, coverage, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, system_e2e, coverage_python, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyReleaseAssuranceBundle {
        doc /* Traces reproducible release assurance bundle assembly and readiness gating to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-09";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/release_assurance.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, integration, coverage, resilience";
            testTargets = "unit_core, integration_pipeline, coverage_python, resilience_faults";
        }
    }

    verification def VerifyReleaseEvidenceCliDispatch {
        doc /* Traces release-bundle and evidence-check CLI dispatch and fail-closed exits to CLI tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-10";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, smoke, integration, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyConfigSchemaTableDefinitions {
        doc /* Traces modular TOML schema table definitions to SMT proofs and schema tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-11";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config_schema_tables.py";
            smtProof = "verification/smt/manifest_schema_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_config_schema.py";
            testCategories = "unit, fuzz, coverage";
            testTargets = "unit_core, fuzz_parsers, coverage_python";
        }
    }

    verification def VerifyEnvironmentConfigAccessor {
        doc /* Traces optional versioned environment manifest accessor and native default fallback. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-12";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/config.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_identity.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyEnvironmentCliDispatch {
        doc /* Traces environment-check and container execution CLI flags fail closed. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-13";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_runner.py";
            testCategories = "unit, smoke, integration, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyEscapeAndRuleCliDispatch {
        doc /* Traces escape-check and rule-audit CLI subcommands and non-zero failure exits. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-14";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_escape_registry.py";
            testCategories = "unit, smoke, integration, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyEffectivenessCliDispatch {
        doc /* Traces rule-test and assurance-history CLI dispatch with filtering and fail-closed exits. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-15";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, smoke, integration, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyPortfolioAndDebtCliDispatch {
        doc /* Traces consumer-check and assurance-debt CLI dispatch and non-zero failure exits. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-16";
            parentRequirementId = "REQ-VG-006";
            subsystem = "Core";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_consumer_portfolio.py";
            testCategories = "unit, smoke, integration, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyModuleDagAndIsolation {
        doc /* Parent trace for module include DAG, SysML port binding, Python import DAG, and library isolation checks. */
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
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def AuditSte100Checker {
        doc /* Parent trace for ASD-STE100, British English, and metric SI unit checking. */
        @VerificationTrace {
            requirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_check.py, vanguard/ste100_prose.py, vanguard/ste100_uk_si.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, fuzz, usability";
            testTargets = "unit_core, fuzz_parsers, usability_cli";
        }
    }

    verification def AuditSte100ProseAndAllowlists {
        doc /* Audits allowlist merging and ASD-STE100 sentence rules. */
        @VerificationTrace {
            requirementId = "REQ-VG-008-01";
            parentRequirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_prose.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, usability";
            testTargets = "unit_core, usability_cli";
        }
    }

    verification def AuditBritishEnglishAndSiUnitRules {
        doc /* Audits British English spelling and metric SI unit checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-008-02";
            parentRequirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_uk_si.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, fuzz";
            testTargets = "integration_pipeline, fuzz_parsers";
        }
    }

    verification def AuditStyleScannerTargets {
        doc /* Audits Markdown, SysML, Python, C++, and Doxygen XML style scanner orchestration. */
        @VerificationTrace {
            requirementId = "REQ-VG-008-03";
            parentRequirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration, performance";
            testTargets = "integration_pipeline, performance_budget";
        }
    }

    verification def AuditStyleTextNormalisation {
        doc /* Audits British English and metric SI text scanning helpers across prose and code. */
        @VerificationTrace {
            requirementId = "REQ-VG-008-04";
            parentRequirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_uk_si.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, fuzz";
            testTargets = "integration_pipeline, fuzz_parsers";
        }
    }

    verification def AuditDoxygenXmlStyleChecks {
        doc /* Audits ASD-STE100 checks across Doxygen XML descriptions and C++ diagnostic literals. */
        @VerificationTrace {
            requirementId = "REQ-VG-008-05";
            parentRequirementId = "REQ-VG-008";
            subsystem = "Style";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ste100_prose.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def AuditCppQualityGateWrappers {
        doc /* Parent trace for C++ quality gate subprocess wrappers. */
        @VerificationTrace {
            requirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/format_check.py, vanguard/doxygen_check.py, vanguard/coverage_check.py, vanguard/sanitisers_check.py, vanguard/build_cache.py, vanguard/ast_cache.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def AuditWebKitFormatGate {
        doc /* Audits clang-format and using-namespace verification on compiled C++ fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-01";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/format_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def AuditDoxygenAstCoverageGate {
        doc /* Audits Doxygen generation and parallel Clang JSON-AST comment coverage verification. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-02";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/doxygen_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def AuditGcovBranchCoverageGate {
        doc /* Audits parallel gcov line, function, and branch threshold verification with timeouts. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-03";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/coverage_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def AuditSanitiserAndFuzzGate {
        doc /* Audits suite completeness, parallel per-TU ASan/UBSan compilation, and bounded libFuzzer execution. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-04";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/sanitisers_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def AuditExactCoverageThresholdChecks {
        doc /* Audits exact count-based coverage threshold comparisons and explicit zero-denominator reporting. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-05";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/coverage_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def AuditStatefulFuzzAndOverflowPolicies {
        doc /* Audits stateful observer readback checks, error-acceptance guards, coverage floors, and unsigned ignorelists. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-06";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/sanitisers_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditIncrementalCppObjectCache {
        doc /* Audits incremental C++ object reuse through dependency files and command digests inside the TCB. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-07";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/build_cache.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_build_cache.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditIncrementalAstResultCache {
        doc /* Audits content-addressed C++ AST result caching through transitive include digests inside the TCB. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-08";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ast_cache.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_ast_cache.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditCompilerDependencyDiscovery {
        doc /* Checks dependency discovery and rejection of incomplete compiler scans. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-09";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/ast_cache.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_ast_cache.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditFuzzIncludeUsageHygiene {
        doc /* Audits opt-in unused project include checks across configured C++ fuzz targets. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-10";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/sanitisers_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditStatefulFuzzSymbolCoverage {
        doc /* Audits required symbol reference checks across stateful differential C++ fuzz targets. */
        @VerificationTrace {
            requirementId = "REQ-VG-009-11";
            parentRequirementId = "REQ-VG-009";
            subsystem = "Quality";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/sanitisers_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def AuditHookAndEntryPointTcb {
        doc /* Parent trace for package marker and dynamic hook loader TCB boundary. */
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
            testCategories = "smoke, security, resilience";
            testTargets = "smoke_cli, security_static, resilience_faults";
        }
    }

    verification def AuditDynamicHookLoaderTcb {
        doc /* Audits optional project hook loading and Git hook template installation. */
        @VerificationTrace {
            requirementId = "REQ-VG-010-01";
            parentRequirementId = "REQ-VG-010";
            subsystem = "TCB";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/hooks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "security, resilience";
            testTargets = "security_static, resilience_faults";
        }
    }

    verification def AuditPackageMarkerTcb {
        doc /* Audits package version initialisation marker inside the TCB. */
        @VerificationTrace {
            requirementId = "REQ-VG-010-02";
            parentRequirementId = "REQ-VG-010";
            subsystem = "TCB";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/__init__.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_self_verification.py";
            testCategories = "smoke";
            testTargets = "smoke_cli";
        }
    }

    verification def AuditConfigDrivenHookPolicy {
        doc /* Audits manifest-declared Git hook policy resolution and sequential gate execution. */
        @VerificationTrace {
            requirementId = "REQ-VG-010-03";
            parentRequirementId = "REQ-VG-010";
            subsystem = "TCB";
            status = "audited_tcb";
            targetPhase = "Phase 1";
            component = "vanguard/hooks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_vanguard.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyFullSpectrumTestMatrix {
        doc /* Parent trace for eleven-discipline testing taxonomy and executed-test closure. */
        @VerificationTrace {
            requirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix.py, vanguard/ctest_evidence.py, vanguard/object_evidence.py, vanguard/test_matrix_drivers.py, vanguard/test_matrix_audit.py, vanguard/test_matrix_runtime.py, vanguard/assurance_drivers.py, vanguard/mutation_control.py, vanguard/svg_accessibility.py, vanguard/python_coverage.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, system, coverage, performance, security, resilience, usability, accessibility";
            testTargets = "integration_pipeline, system_e2e, coverage_python, performance_budget, security_static, resilience_faults, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyTestMatrixPlanAndClosure {
        doc /* Traces domain profile, waiver, budget, and executed-test closure enforcement to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-01";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, performance, resilience";
            testTargets = "integration_pipeline, performance_budget, resilience_faults";
        }
    }

    verification def VerifyExecutionAndCoverageDrivers {
        doc /* Traces command, CTest, coverage, and gate-isolated sanitiser drivers to integration and system tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-02";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_drivers.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_consumer.py";
            testCategories = "integration, system, coverage";
            testTargets = "integration_pipeline, system_e2e, coverage_python";
        }
    }

    verification def VerifySecurityReportAndUxDrivers {
        doc /* Traces static security, structured report, usability, and accessibility drivers to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-03";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_audit.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, security, usability, accessibility";
            testTargets = "integration_pipeline, security_static, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyMatrixSecurityAndUxHelpers {
        doc /* Traces Python static security scanning, structured report parsing, and CLI ergonomics helpers. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-04";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_audit.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, security, usability, accessibility";
            testTargets = "integration_pipeline, security_static, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyIsolatedMemoryAndOutcomeAccounting {
        doc /* Traces isolated per-gate peak memory measurement and pass-only Python test outcome accounting. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-05";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_runtime.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, performance, resilience";
            testTargets = "integration_pipeline, performance_budget, resilience_faults";
        }
    }

    verification def VerifyCaseLevelJunitAndFiniteMetrics {
        doc /* Traces case-level JUnit XML validation, summary policies, and finite metric bound checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-06";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_audit.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, resilience";
            testTargets = "integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyMutationOutcomeClassification {
        doc /* Traces distinct mutation outcome classification to SMT and mutation tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-13";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/mutation_control.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, resilience, coverage";
            testTargets = "unit_core, resilience_faults, coverage_python";
        }
    }

    verification def VerifyPerGateCoverageOutputs {
        doc /* Traces distinct per-gate coverage output paths to unit, integration, and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-14";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_drivers.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_coverage_validation.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyPythonRuntimeTestModuleClosure {
        doc /* Traces Python runtimeTest module presence inside declared passing test targets to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-15";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "verification/tla/VanguardGatePipeline.tla";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyCTestProvenance {
        doc /* Traces CTestProvenance to CTest integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-16";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/ctest_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, coverage";
            testTargets = "integration_pipeline, coverage_python";
        }
    }

    verification def VerifyCTestReuse {
        doc /* Traces CTestReuse to CTest integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-17";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/ctest_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, coverage";
            testTargets = "integration_pipeline, coverage_python";
        }
    }

    verification def VerifyBootstrapObjectEvidence {
        doc /* Traces BootstrapObjectEvidence to dependency and artefact integrity tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-18";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/object_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, coverage";
            testTargets = "integration_pipeline, coverage_python";
        }
    }

    verification def VerifyReportEvidenceProvenance {
        doc /* Traces source, configuration, toolchain, run, and byte digest verification on imported reports. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-07";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/test_matrix_runtime.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, security, resilience";
            testTargets = "integration_pipeline, security_static, resilience_faults";
        }
    }

    verification def VerifyStackBudgetAndSourceMutationDrivers {
        doc /* Traces stack-usage budget enforcement and isolated source mutation testing drivers to unit and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-08";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/assurance_drivers.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifySvgColourContrastAndCvdAnalysis {
        doc /* Traces SVG WCAG 2.1 luminance contrast, CSS paint resolution, and CVD simulation helpers to SMT and unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-09";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/svg_accessibility.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_svg_accessibility.py";
            testCategories = "unit, coverage, accessibility";
            testTargets = "unit_core, coverage_python, accessibility_cli";
        }
    }

    verification def VerifySvgAccessibilityTestMatrixDriver {
        doc /* Traces the opt-in svg_accessibility test-matrix driver to SMT, coverage, and accessibility unit tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-10";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/svg_accessibility.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_svg_accessibility.py";
            testCategories = "unit, coverage, accessibility";
            testTargets = "unit_core, coverage_python, accessibility_cli";
        }
    }

    verification def VerifyPythonCoverageCollection {
        doc /* Traces Python line, callable invocation, and bytecode coverage collection to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-11";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/python_coverage.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, coverage";
            testTargets = "integration_pipeline, coverage_python";
        }
    }

    verification def VerifyPythonBranchControlFlowTracking {
        doc /* Traces instruction-level Python branch control flow tracking to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-011-12";
            parentRequirementId = "REQ-VG-011";
            subsystem = "Testing";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/python_coverage.py";
            smtProof = "verification/smt/test_taxonomy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_integration_gates.py";
            testCategories = "integration, coverage";
            testTargets = "integration_pipeline, coverage_python";
        }
    }

    verification def VerifyCommitEngineeringReport {
        doc /* Parent trace for commit engineering report enforcement, classification, validation, and scaffolding. */
        @VerificationTrace {
            requirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report.py, vanguard/commit_report_validate.py, vanguard/commit_report_scaffold.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, integration, system, coverage, fuzz, security, resilience, usability";
            testTargets = "unit_core, integration_pipeline, system_e2e, coverage_python, fuzz_parsers, security_static, resilience_faults, usability_cli";
        }
    }

    verification def VerifyCommitChangeClassification {
        doc /* Traces hybrid commit change classification and exemption rules to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-012-01";
            parentRequirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report_scaffold.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyEngineeringReportValidation {
        doc /* Traces executive summary, visual aide, diagram, figure, and mathematical report validation to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-012-02";
            parentRequirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report_validate.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, fuzz, resilience";
            testTargets = "unit_core, fuzz_parsers, resilience_faults";
        }
    }

    verification def VerifyEngineeringReportScaffolding {
        doc /* Traces scientific engineering report scaffolding, SVG chart generation, and Mermaid templates to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-012-03";
            parentRequirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report_scaffold.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, system, usability";
            testTargets = "unit_core, system_e2e, usability_cli";
        }
    }

    verification def VerifyReportVisualAndMathChecks {
        doc /* Traces Mermaid, SVG figure, and LaTeX math extraction helpers to unit and fuzz tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-012-04";
            parentRequirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report_validate.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, fuzz";
            testTargets = "unit_core, fuzz_parsers";
        }
    }

    verification def VerifyReportGateExecution {
        doc /* Traces staged, commit, and standalone report gate execution helpers to tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-012-05";
            parentRequirementId = "REQ-VG-012";
            subsystem = "Reporting";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/commit_report.py";
            smtProof = "verification/smt/commit_report_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_commit_report.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyCodeStandardsEnforcement {
        doc /* Parent trace for Clean Code metrics and MISRA C++:2023 enforcement with C++23 exemptions. */
        @VerificationTrace {
            requirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards.py, vanguard/code_standards_misra.py, vanguard/code_standards_const.py, vanguard/cpp_parser.py, vanguard/clang_ast.py, vanguard/misra_extra.py, vanguard/libclang_abi.py, vanguard/libclang_ast.py, vanguard/libclang_rules.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage, fuzz, security, resilience, usability";
            testTargets = "unit_core, integration_pipeline, coverage_python, fuzz_parsers, security_static, resilience_faults, usability_cli";
        }
    }

    verification def VerifyCleanCodeMetricAnalysis {
        doc /* Traces Python and C++23 Clean Code metric checks to SMT, unit, and fuzz tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-01";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, coverage, fuzz";
            testTargets = "unit_core, coverage_python, fuzz_parsers";
        }
    }

    verification def VerifyMisraCpp23Compliance {
        doc /* Traces MISRA C++:2023 lexical, header-aware Clang AST, and C++23 exemption checks to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-02";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_misra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, fuzz, resilience";
            testTargets = "unit_core, integration_pipeline, fuzz_parsers, resilience_faults";
        }
    }

    verification def VerifyCodeStandardsGateRunner {
        doc /* Traces Clean Code and MISRA C++:2023 gate orchestration and JSON output to unit and CLI tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-03";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, security, usability";
            testTargets = "unit_core, security_static, usability_cli";
        }
    }

    verification def VerifyCpp23OopConstAndAutoRules {
        doc /* Traces Rule of Five, virtual destructors, obvious-only auto, and architecture-aligned namespace checks to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-04";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_misra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyCppDeterministicLexing {
        doc /* Traces linear-time C++23 lexing and masking to SMT, unit, fuzz, and performance tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-05";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cpp_parser.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, fuzz, performance";
            testTargets = "unit_core, fuzz_parsers, performance_budget";
        }
    }

    verification def VerifyCppSignatureParsing {
        doc /* Traces balanced-delimiter C++23 signature, template, operator, and parameter parsing to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-06";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cpp_parser.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, coverage, fuzz";
            testTargets = "unit_core, coverage_python, fuzz_parsers";
        }
    }

    verification def VerifyCppScopeAndNamespaceMetrics {
        doc /* Traces linear-time C++23 scope scanning, body metrics, and namespace extraction to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-09";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/cpp_parser.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, coverage, fuzz";
            testTargets = "unit_core, coverage_python, fuzz_parsers";
        }
    }

    verification def VerifyClangCompilationContext {
        doc /* Traces compilation database loading and safe Clang flag resolution to SMT, unit, and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-07";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/clang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def VerifyBoundedStreamingClangAst {
        doc /* Traces streaming filtered Clang AST analysis, header batching, and explicit failure checks to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-08";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/clang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyCpp23ConstnessDefaults {
        doc /* Traces C++23 non-static method and parameter constness checks with static-method exclusion to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-10";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_const.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyMisraControlFlowAndLexicalRules {
        doc /* Traces extended MISRA C++:2023 control-flow and lexical rules to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-11";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyMisraAstSafetyRules {
        doc /* Traces extended MISRA C++:2023 Clang AST safety rules to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-12";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyLibclangWorkerExecution {
        doc /* Traces libclang discovery, isolated bounded worker execution, and diagnostic rejection to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-13";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyLibclangSourceProvenance {
        doc /* Traces native cursor traversal, header pruning, and spelling-location provenance attribution to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-14";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, performance";
            testTargets = "unit_core, integration_pipeline, performance_budget";
        }
    }

    verification def VerifyLibclangCoreMisraRules {
        doc /* Traces native cursor core MISRA C++:2023 cast, constructor, global, switch, OOP, and constness rules to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-15";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_rules.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyLibclangTypeAndExprRules {
        doc /* Traces native cursor auto, implicit conversion, logical precedence, and explicit conversion rules to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-16";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_rules.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyLibclangSafetyMisraRules {
        doc /* Traces native cursor initialiser, bitwise, float equality, noexcept, comma, sizeof, shadowing, and recursion rules to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-17";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_rules.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyLibclangSubprocessDispatch {
        doc /* Traces isolated libclang worker dispatch and JSON fallback spelling tracking to SMT and performance tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-18";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/clang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyLibclangAbiBindings {
        doc /* Traces ctypes ABI structures and dynamic symbol binding helpers for libclang to SMT and performance tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-19";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_abi.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_cpp_performance.py";
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def VerifyLibclangConstMethodAnalysis {
        doc /* Traces explicit and implicit member mutation detection on native Clang cursors to SMT and C++23 tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-20";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_rules.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyCpp23ConstnessHelpers {
        doc /* Traces helper predicates for C++23 member mutation and parameter constness analysis. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-21";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_const.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCpp23MisraSemanticHelpers {
        doc /* Traces helper predicates for Clang AST MISRA and namespace checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-22";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_misra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLibclangApiAndProvenance {
        doc /* Traces native libclang API wrapper methods and cursor provenance queries. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-23";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_abi.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyMisraExtraAstHelpers {
        doc /* Traces helper predicates for extended Clang AST safety and recursion checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-24";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyExtendedCorrectnessMisraRules {
        doc /* Traces lossy status collapse, inclusive span overflow, and cross-module field mutation checks to unit and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-25";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyMaybeUnusedCallDiscardRule {
        doc /* Traces maybe_unused discarded call detection to unit and rule corpus tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-26";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards_misra.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyClangThreadSafetyEnforcement {
        doc /* Traces optional Clang thread-safety lock-ownership diagnostics to unit and rule corpus tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-27";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/libclang_ast.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards_misra.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifySentinelOnlyEnumGuardRule {
        doc /* Traces sentinel-only scoped enum comparison detection to unit and rule corpus tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-28";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/misra_extra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards_misra.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyPythonArchiveAndNetworkHygiene {
        doc /* Traces unvalidated archive extraction and unbounded Python network request checks to unit and security tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-29";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, security";
            testTargets = "unit_core, security_static";
        }
    }

    verification def VerifyStandaloneHeaderSelfContainment {
        doc /* Traces opt-in standalone C++ header self-containment compilation checks to unit and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-013-30";
            parentRequirementId = "REQ-VG-013";
            subsystem = "Standards";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards_misra.py";
            smtProof = "verification/smt/code_standards_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyProjectOnboardingScaffolding {
        doc /* Parent trace for uniform new-project bootstrapping across C++23 and Python repositories. */
        @VerificationTrace {
            requirementId = "REQ-VG-014";
            subsystem = "Onboarding";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/project_init.py, vanguard/project_init_templates.py";
            smtProof = "verification/smt/project_init_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "unit, integration, system, coverage, usability";
            testTargets = "unit_core, integration_pipeline, system_e2e, coverage_python, usability_cli";
        }
    }

    verification def VerifyProjectTemplateRendering {
        doc /* Traces complete project file map assembly and manifest schema validation to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-014-01";
            parentRequirementId = "REQ-VG-014";
            subsystem = "Onboarding";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/project_init.py";
            smtProof = "verification/smt/project_init_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_code_standards.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyProjectWorkspaceBootstrap {
        doc /* Traces workspace scaffolding, atomic models, overwrite guards, and Git hooks to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-014-02";
            parentRequirementId = "REQ-VG-014";
            subsystem = "Onboarding";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/project_init.py";
            smtProof = "verification/smt/project_init_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "unit, system, resilience, usability";
            testTargets = "unit_core, system_e2e, resilience_faults, usability_cli";
        }
    }

    verification def VerifyProjectStarterArtefactTemplates {
        doc /* Traces C++23 and Python starter manifests, models, sources, and test suite rendering to SMT and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-014-03";
            parentRequirementId = "REQ-VG-014";
            subsystem = "Onboarding";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/project_init_templates.py";
            smtProof = "verification/smt/project_init_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_system_workflow.py";
            testCategories = "unit, integration, system, coverage";
            testTargets = "unit_core, integration_pipeline, system_e2e, coverage_python";
        }
    }

    verification def VerifyOfflineSysmlWorkbench {
        doc /* Parent trace for the offline SysML v2 model, requirements, and traceability workbench. */
        @VerificationTrace {
            requirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_model.py, vanguard/workbench_trace.py, vanguard/workbench_editor.py, vanguard/workbench_validate.py, vanguard/workbench_api.py, vanguard/workbench_server.py, vanguard/workbench_assets";
            smtProof = "verification/smt/workbench_safety_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_model.py";
            testCategories = "unit, integration, coverage, performance, security, resilience, usability, accessibility";
            testTargets = "unit_core, integration_pipeline, coverage_python, performance_budget, security_static, resilience_faults, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyWorkbenchSysmlParsing {
        doc /* Traces SysML v2 declaration, usage, connection, and source-span parsing to unit and coverage tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-01";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_model.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_model.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyWorkbenchModelGraphExtraction {
        doc /* Traces requirement hierarchy, normative reference, DAG attribute, and trace graph extraction to unit and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-02";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_model.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_model.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyWorkbenchReadOnlySourceTrace {
        doc /* Traces read-only Python, C/C++, and Doxygen satisfies scanning and TCB classification to unit, integration, and security tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-03";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_trace.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_model.py";
            testCategories = "unit, integration, security, coverage";
            testTargets = "unit_core, integration_pipeline, security_static, coverage_python";
        }
    }

    verification def VerifyWorkbenchSnapshotCache {
        doc /* Traces cached workspace snapshot building, granularity metrics, and malformed-model diagnostics to unit, performance, and resilience tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-04";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_trace.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_model.py";
            testCategories = "unit, performance, resilience, coverage";
            testTargets = "unit_core, performance_budget, resilience_faults, coverage_python";
        }
    }

    verification def VerifyWorkbenchStructuredEditing {
        doc /* Traces formatting-preserving structured SysML v2 edits and coordinated requirement-trace updates to unit and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-05";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_editor.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_editor.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyWorkbenchSafeAtomicWrites {
        doc /* Traces SysML root write containment, atomic replacement, rollback, and SHA256 concurrency checks to SMT and security tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-06";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_editor.py";
            smtProof = "verification/smt/workbench_safety_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_editor.py";
            testCategories = "unit, security, resilience, coverage";
            testTargets = "unit_core, security_static, resilience_faults, coverage_python";
        }
    }

    verification def VerifyWorkbenchDiffAndImpactPreview {
        doc /* Traces dry-run unified diffs and downstream requirement and source impact summaries to unit and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-07";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_validate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_editor.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyWorkbenchCandidateValidation {
        doc /* Traces overlay syntax, hygiene, granularity, DAG, and traceability validation checks to unit, integration, and performance tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-08";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_validate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_editor.py";
            testCategories = "unit, integration, performance, resilience, coverage";
            testTargets = "unit_core, integration_pipeline, performance_budget, resilience_faults, coverage_python";
        }
    }

    verification def VerifyWorkbenchReadOnlyApi {
        doc /* Traces read-only JSON endpoints for snapshots, revisions, queries, source inspection, and exports to unit and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-09";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_api.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_server.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyWorkbenchMutatingApi {
        doc /* Traces mutating JSON endpoints for previews, validation, atomic saves, and undo history to unit, integration, and resilience tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-10";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_api.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_server.py";
            testCategories = "unit, integration, resilience, coverage";
            testTargets = "unit_core, integration_pipeline, resilience_faults, coverage_python";
        }
    }

    verification def VerifyWorkbenchHttpServerLifecycle {
        doc /* Traces loopback server binding, offline static asset serving, and clean interrupt shutdown to integration and system tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-11";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_server.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_server.py";
            testCategories = "unit, integration, system, resilience, coverage";
            testTargets = "unit_core, integration_pipeline, system_e2e, resilience_faults, coverage_python";
        }
    }

    verification def VerifyWorkbenchHttpSecurityBoundary {
        doc /* Traces session tokens, host and origin checks, offline security headers, and the 4 MB body limit to SMT and security tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-12";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_server.py";
            smtProof = "verification/smt/workbench_safety_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_server.py";
            testCategories = "unit, security, coverage";
            testTargets = "unit_core, security_static, coverage_python";
        }
    }

    verification def VerifyWorkbenchHtmlShell {
        doc /* Traces offline semantic landmarks, local script tags, skip controls, and zero external references to UI security and accessibility tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-13";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/index.html";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, security, usability, accessibility";
            testTargets = "unit_core, security_static, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyWorkbenchStylesheetThemes {
        doc /* Traces high-contrast dark and light themes, focus rings, and local font stacks to UI usability and accessibility tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-14";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/styles.css";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, usability, accessibility";
            testTargets = "unit_core, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyWorkbenchAppController {
        doc /* Traces revision polling, global search, undo controls, read-only indicators, and keyboard shortcuts to UI and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-15";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/app.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, integration, usability, accessibility";
            testTargets = "unit_core, integration_pipeline, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyWorkbenchSvgGraphRenderer {
        doc /* Traces interactive SVG diagrams, pan, zoom, filtering, local layout storage, and SVG export to UI and performance tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-16";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/graph.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, usability, accessibility, performance";
            testTargets = "unit_core, usability_cli, accessibility_cli, performance_budget";
        }
    }

    verification def VerifyWorkbenchTraceabilityMatrix {
        doc /* Traces requirement matrix search, verification badges, orphan lists, and the read-only source inspector to UI tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-17";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/matrix.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, usability, accessibility";
            testTargets = "unit_core, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyWorkbenchModelEditorUi {
        doc /* Traces structured and raw SysML v2 editing, unified diff previews, validation badges, and draft saves to UI and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-015-18";
            parentRequirementId = "REQ-VG-015";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/workbench_assets/editor.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_ui.py";
            testCategories = "unit, integration, usability";
            testTargets = "unit_core, integration_pipeline, usability_cli";
        }
    }

    verification def VerifyReleaseEvidenceIntegrity {
        doc /* Parent trace for typed release evidence validation, provenance verification, and run manifest binding. */
        @VerificationTrace {
            requirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_schema.py, vanguard/evidence_identity.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, integration, coverage, resilience";
            testTargets = "unit_core, integration_pipeline, coverage_python, resilience_faults";
        }
    }

    verification def VerifyMatrixPlanGateReconciliation {
        doc /* Traces matrix plan gate reconciliation against missing, duplicate, and unexpected gates. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-01";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_schema.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyTypedEvidenceFieldValidation {
        doc /* Traces typed counters, finite metrics, non-applicability policy checks, and reason codes. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-02";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_schema.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, fuzz, resilience";
            testTargets = "unit_core, fuzz_parsers, resilience_faults";
        }
    }

    verification def VerifyMultiProviderCoverageAdapter {
        doc /* Traces unrounded Python and C++ coverage summary normalisation to coverage and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-03";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_schema.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_coverage_validation.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyProvenanceAndRevisionVerification {
        doc /* Traces build context provenance and independent Vanguard revision verification. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-04";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_identity.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyRunManifestBinding {
        doc /* Traces run manifest creation, artefact hashing, provenance-verified matrix reuse, and stale rerun rejection. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-05";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_identity.py";
            smtProof = "verification/smt/evidence_integrity_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_release_assurance.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyCanonicalBundleExport {
        doc /* Traces separation of volatile execution metadata from canonical release decision content. */
        @VerificationTrace {
            requirementId = "REQ-VG-016-06";
            parentRequirementId = "REQ-VG-016";
            subsystem = "Assurance";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/evidence_identity.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_portability_reproducibility.py";
            testCategories = "unit, integration, system, coverage";
            testTargets = "unit_core, integration_pipeline, system_e2e, coverage_python";
        }
    }

    verification def VerifyReproducibleVerificationEnvironments {
        doc /* Parent trace for pinned container environment validation, execution, and upgrade comparison. */
        @VerificationTrace {
            requirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_identity.py, vanguard/environment_runner.py, vanguard/environment_workspace.py, vanguard/environment_compare.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_identity.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyEnvironmentIdentityValidation {
        doc /* Traces pinned image digest, tool inventory, platform, and runtime validation. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-01";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_identity.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_identity.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyEnvironmentHostMetadataCapture {
        doc /* Traces local runtime version, resolved digest, host kernel, and resource limit capture. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-02";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/environment_identity.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_identity.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyDisposableOfflineContainerLaunch {
        doc /* Traces disposable non-privileged offline container argument construction and cache isolation. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-03";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_runner.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_runner.py";
            testCategories = "unit, integration, security, resilience";
            testTargets = "unit_core, integration_pipeline, security_static, resilience_faults";
        }
    }

    verification def VerifyContainerPolicyGuards {
        doc /* Traces recursive launch, automatic pull, and silent native fallback rejection. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-04";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_runner.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_runner.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyContainerExitAndCleanup {
        doc /* Traces inner exit propagation, fault classification, and run-scoped cleanup. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-05";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/environment_runner.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_runner.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyDisposableWorkspaceStaging {
        doc /* Traces pre-copy digest verification, Git metadata preservation, and KVM mount gating. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-08";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_workspace.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_runner.py";
            testCategories = "unit, integration, security, resilience";
            testTargets = "unit_core, integration_pipeline, security_static, resilience_faults";
        }
    }

    verification def VerifyEnvironmentUpgradeComparison {
        doc /* Traces rule verdict, proof, coverage, duration, and memory diffs across candidate images. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-06";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/environment_compare.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_compare.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyProofRegressionAndLaneSummary {
        doc /* Traces proof regression holds, rollback digest verification, and incomplete lane markers. */
        @VerificationTrace {
            requirementId = "REQ-VG-017-07";
            parentRequirementId = "REQ-VG-017";
            subsystem = "Environment";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/environment_compare.py";
            smtProof = "verification/smt/environment_policy_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_environment_compare.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyDefectEscapeAndRuleOwnership {
        doc /* Parent trace for defect escape registry validation and verification rule ownership audits. */
        @VerificationTrace {
            requirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/escape_registry.py, vanguard/rule_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_escape_registry.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyEscapeSchemaAndClassification {
        doc /* Traces versioned escape schemas, offline evidence links, and release-exposure classification. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-01";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/escape_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_escape_registry.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyEscapeLifecycleAndCauses {
        doc /* Traces escape lifecycle transitions, cause codes, disposition rationales, and reopening. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-02";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/escape_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_escape_registry.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyEscapeIntegrityRejection {
        doc /* Traces duplicate ID, unknown obligation, missing evidence, and ESC-UNKNOWN closure rejection. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-03";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/escape_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_escape_registry.py";
            testCategories = "unit, resilience, fuzz";
            testTargets = "unit_core, resilience_faults, fuzz_parsers";
        }
    }

    verification def VerifyRuleRegistrySchema {
        doc /* Traces machine-readable rule registry storage for existing rule identifiers and metadata. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-04";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/rule_registry.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_registry.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyRuleBidirectionalLinkAudit {
        doc /* Traces bidirectional link checks and distinct namespace enforcement across IDs. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-05";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/rule_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_registry.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyRuleOwnershipAndLifecycleAudit {
        doc /* Traces duplicate rule ID, unknown owner, transition, and promoted control enforcement. */
        @VerificationTrace {
            requirementId = "REQ-VG-018-06";
            parentRequirementId = "REQ-VG-018";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/rule_registry.py";
            smtProof = "verification/smt/escape_rule_lifecycle_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_registry.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyRuleEffectivenessAndHistory {
        doc /* Parent trace for manifest-driven rule corpora, finding adjudications, operational metrics, and promotion gating. */
        @VerificationTrace {
            requirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/adjudication.py, vanguard/rule_corpus.py, vanguard/assurance_history.py, vanguard/rule_promotion.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, integration, coverage, resilience";
            testTargets = "unit_core, integration_pipeline, coverage_python, resilience_faults";
        }
    }

    verification def VerifyRuleCorpusExecution {
        doc /* Traces isolated manifest fixture execution and exact diagnostic location matching. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-01";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/rule_corpus.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyRuleCorpusPairedControls {
        doc /* Traces paired legitimate and negative fixture enforcement and inventory anomaly rejection. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-02";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/rule_corpus.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyFindingAdjudicationStore {
        doc /* Traces structured finding adjudications and separation of unresolved findings. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-03";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/adjudication.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyImmutableAssuranceHistory {
        doc /* Traces immutable observation storage, idempotent deduplication, and order-independent conflict rejection. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-04";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/assurance_history.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_history.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyOperationalAssuranceMetrics {
        doc /* Traces eleven operational measures with explicit numerators, denominators, SI units, and unavailable ratios. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-05";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/assurance_history.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_history.py";
            testCategories = "unit, coverage";
            testTargets = "unit_core, coverage_python";
        }
    }

    verification def VerifyGovernedRulePromotion {
        doc /* Traces promotion stage transitions, enforcement prerequisite gating, and documented demotions. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-06";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/rule_promotion.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_history.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyExtendedRuleCorpusDetectors {
        doc /* Traces extended static, hygiene, standards, and escape rule corpus detectors to unit and integration tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-019-07";
            parentRequirementId = "REQ-VG-019";
            subsystem = "Assurance";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/rule_corpus.py";
            smtProof = "verification/smt/effectiveness_history_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_rule_corpus.py";
            testCategories = "unit, integration";
            testTargets = "unit_core, integration_pipeline";
        }
    }

    verification def VerifyCrossProjectImpactAndAssuranceDebt {
        doc /* Parent trace for consumer portfolio comparisons, advisory change impact, and assurance debt auditing. */
        @VerificationTrace {
            requirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/consumer_portfolio.py, vanguard/change_impact.py, vanguard/assurance_debt.py";
            smtProof = "verification/smt/portfolio_debt_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_consumer_portfolio.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyConsumerOverlaySnapshotExecution {
        doc /* Traces opt-in consumer manifests, disposable overlay snapshots, and unchanged worktrees and gitlinks. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-01";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/consumer_portfolio.py";
            smtProof = "verification/smt/portfolio_debt_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_consumer_portfolio.py";
            testCategories = "unit, integration, security, resilience";
            testTargets = "unit_core, integration_pipeline, security_static, resilience_faults";
        }
    }

    verification def VerifyConsumerFindingClassification {
        doc /* Traces pinned-versus-candidate finding deltas, unavailable consumer reporting, and synthetic metric segregation. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-02";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/consumer_portfolio.py";
            smtProof = "verification/smt/portfolio_debt_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_consumer_portfolio.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyChangeImpactMapping {
        doc /* Traces diff-to-obligation mapping across models, code, proofs, tests, and consumers with explained edges. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-03";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/change_impact.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_change_impact.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyAdvisoryImpactFallback {
        doc /* Traces advisory selection and full applicable gate fallback on unresolved dependency edges. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-04";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/change_impact.py";
            smtProof = "verification/smt/portfolio_debt_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_change_impact.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyAssuranceDebtInventory {
        doc /* Traces unified debt inventory preserving existing TCB.md and waiver formats. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-05";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/assurance_debt.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_debt.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyAssuranceDebtExpiryBlocking {
        doc /* Traces owner, review date, disposition checks, and expired mandatory exception blocking without auto-renewal. */
        @VerificationTrace {
            requirementId = "REQ-VG-020-06";
            parentRequirementId = "REQ-VG-020";
            subsystem = "Portfolio";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/assurance_debt.py";
            smtProof = "verification/smt/portfolio_debt_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_debt.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyAutomaticIncidentEscalation {
        doc /* Parent trace for automatic defect escalation routing, adoption policies, finding reconciliation, and evaluation scoring. */
        @VerificationTrace {
            requirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_routing.py, vanguard/incident_policy.py, vanguard/incident_reconcile.py, vanguard/incident_eval.py, vanguard/incident_eval_policy.py, vanguard/incident_eval_evidence.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_routing.py";
            testCategories = "unit, integration, coverage, security, resilience";
            testTargets = "unit_core, integration_pipeline, coverage_python, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentTriggerRouting {
        doc /* Traces nine-row trigger classification and ambiguous failure routing predicates to SMT proofs and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-01";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_routing.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_routing.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyIncidentStageAndBoundaryGuards {
        doc /* Traces read-only boundaries, anti-recursion stage guards, and closure or exposure invariants to SMT proofs and tests. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-02";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_routing.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_routing.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyIncidentCliDispatch {
        doc /* Traces incident-policy, investigation reconciliation, and incident-eval CLI dispatch within local budgets. */
        @VerificationTrace {
            requirementId = "REQ-VG-006-17";
            parentRequirementId = "REQ-VG-006";
            subsystem = "CLI";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/cli.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_policy.py";
            testCategories = "unit, smoke, integration, performance, usability, accessibility";
            testTargets = "unit_core, smoke_cli, integration_pipeline, performance_budget, usability_cli, accessibility_cli";
        }
    }

    verification def VerifyIncidentPolicyDriftDetection {
        doc /* Traces managed block drift classification and missing coordinator skill detection across consumer paths. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-03";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/incident_policy.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_policy.py";
            testCategories = "unit, integration, resilience";
            testTargets = "unit_core, integration_pipeline, resilience_faults";
        }
    }

    verification def VerifyIncidentPolicyAtomicInstall {
        doc /* Traces diff previews, atomic replacement, line-ending preservation, and root containment checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-04";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/incident_policy.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_policy.py";
            testCategories = "unit, integration, security, resilience";
            testTargets = "unit_core, integration_pipeline, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentFindingReconciliation {
        doc /* Traces source finding reconciliation against dispositions, obligation catalogues, and cross-project links. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-05";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_reconcile.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_reconcile.py";
            testCategories = "unit, integration, coverage";
            testTargets = "unit_core, integration_pipeline, coverage_python";
        }
    }

    verification def VerifyIncidentClosureEvidence {
        doc /* Traces reproduction, regression, approval, reopening evidence, and non-empty registry checks. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-06";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_reconcile.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_reconcile.py";
            testCategories = "unit, resilience";
            testTargets = "unit_core, resilience_faults";
        }
    }

    verification def VerifyIncidentScenarioStaging {
        doc /* Traces versioned scenario loading and isolated workspace staging without rubric exposure. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-07";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval.py";
            testCategories = "unit, integration, system, security";
            testTargets = "unit_core, integration_pipeline, system_e2e, security_static";
        }
    }

    verification def VerifyIncidentActivationScoring {
        doc /* Traces affirmative evidence, observed skill access, exact policy reconciliation, and fail-closed verdicts. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-08";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyIncidentQualificationPolicy {
        doc /* Traces neutral 36-key policy matrices, bounds, and campaign manifest bindings. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-09";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval_policy.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentPrivacyBoundary {
        doc /* Traces closed JSON schemas, bounded observation enums, and non-reflecting diagnostics. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-10";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval_evidence.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval_privacy.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentOutputIntegrity {
        doc /* Traces output alias rejection, hard-link guards, and atomic write replacement. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-11";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval_privacy.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentIdentityIndependence {
        doc /* Traces mandatory independent candidate snapshot and digest verification. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-12";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval_policy.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval.py";
            testCategories = "unit, security, resilience";
            testTargets = "unit_core, security_static, resilience_faults";
        }
    }

    verification def VerifyIncidentProfileIndependence {
        doc /* Traces profile-independent qualification verdicts and optional comparison grouping. */
        @VerificationTrace {
            requirementId = "REQ-VG-021-13";
            parentRequirementId = "REQ-VG-021";
            subsystem = "IncidentResponse";
            status = "verified";
            targetPhase = "Phase 1";
            component = "vanguard/incident_eval.py";
            smtProof = "verification/smt/incident_escalation_soundness.py";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_incident_eval.py";
            testCategories = "unit, coverage, resilience";
            testTargets = "unit_core, coverage_python, resilience_faults";
        }
    }

    verification def VerifyLocalTaskCorpus {
        doc /* Check LocalTaskCorpus with offline fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-022";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "data/local-agent/v1/contract.json, data/local-agent/v1/evaluation.json, data/local-agent/v1/regressions.json";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_agent_corpus.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalTaskContract {
        doc /* Check LocalTaskContract with offline fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-022-01";
            parentRequirementId = "REQ-VG-022";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "data/local-agent/v1/contract.json";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_agent_corpus.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalTaskSeparation {
        doc /* Check LocalTaskSeparation with offline fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-022-02";
            parentRequirementId = "REQ-VG-022";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "data/local-agent/v1/evaluation.json";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_agent_corpus.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalTaskRegressions {
        doc /* Check LocalTaskRegressions with offline fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-022-03";
            parentRequirementId = "REQ-VG-022";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "data/local-agent/v1/regressions.json";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_agent_corpus.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalDispatch {
        doc /* Exercise LocalDispatch against a local fixture server. */
        @VerificationTrace {
            requirementId = "REQ-VG-023";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalDiscovery {
        doc /* Exercise LocalDiscovery against a local fixture server. */
        @VerificationTrace {
            requirementId = "REQ-VG-023-01";
            parentRequirementId = "REQ-VG-023";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalRequest {
        doc /* Exercise LocalRequest against a local fixture server. */
        @VerificationTrace {
            requirementId = "REQ-VG-023-02";
            parentRequirementId = "REQ-VG-023";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalOutcome {
        doc /* Exercise LocalOutcome against a local fixture server. */
        @VerificationTrace {
            requirementId = "REQ-VG-023-03";
            parentRequirementId = "REQ-VG-023";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalFailure {
        doc /* Exercise LocalFailure against a local fixture server. */
        @VerificationTrace {
            requirementId = "REQ-VG-023-04";
            parentRequirementId = "REQ-VG-023";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalReview {
        doc /* Exercise LocalReview with offline controls and rejection cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-024";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Review.cpp, scripts/local_agent/Preview.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalEvidence {
        doc /* Exercise LocalEvidence with offline controls and rejection cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-024-01";
            parentRequirementId = "REQ-VG-024";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Review.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalComment {
        doc /* Exercise LocalComment with offline controls and rejection cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-024-02";
            parentRequirementId = "REQ-VG-024";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Review.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalScope {
        doc /* Exercise LocalScope with offline controls and rejection cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-024-03";
            parentRequirementId = "REQ-VG-024";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Review.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalIsolation {
        doc /* Exercise LocalIsolation with offline controls and rejection cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-024-04";
            parentRequirementId = "REQ-VG-024";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Preview.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalExperiments {
        doc /* Exercise LocalExperiments against a controlled HTTP fixture. */
        @VerificationTrace {
            requirementId = "REQ-VG-025";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp, tests/local_experiments.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalConditions {
        doc /* Exercise LocalConditions against a controlled HTTP fixture. */
        @VerificationTrace {
            requirementId = "REQ-VG-025-01";
            parentRequirementId = "REQ-VG-025";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/Dispatcher.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalSchedule {
        doc /* Exercise LocalSchedule against a controlled HTTP fixture. */
        @VerificationTrace {
            requirementId = "REQ-VG-025-02";
            parentRequirementId = "REQ-VG-025";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_experiments.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalMeasurements {
        doc /* Exercise LocalMeasurements against a controlled HTTP fixture. */
        @VerificationTrace {
            requirementId = "REQ-VG-025-03";
            parentRequirementId = "REQ-VG-025";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_experiments.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_dispatch.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyLocalSavings {
        doc /* Check LocalSavings with deterministic offline usage records. */
        @VerificationTrace {
            requirementId = "REQ-VG-026";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_savings.py, tests/local_accounting.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_savings.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalPairedReview {
        doc /* Check LocalPairedReview with deterministic offline usage records. */
        @VerificationTrace {
            requirementId = "REQ-VG-026-01";
            parentRequirementId = "REQ-VG-026";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_savings.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_savings.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalUsage {
        doc /* Check LocalUsage with deterministic offline usage records. */
        @VerificationTrace {
            requirementId = "REQ-VG-026-02";
            parentRequirementId = "REQ-VG-026";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_accounting.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_savings.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyLocalComparison {
        doc /* Check LocalComparison with deterministic offline usage records. */
        @VerificationTrace {
            requirementId = "REQ-VG-026-03";
            parentRequirementId = "REQ-VG-026";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_accounting.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_savings.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyAssistantQualification {
        doc /* Exercise AssistantQualification with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_qualification.py, tests/local_coding.py, tests/local_coding_review.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_qualification.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyQualificationEvidence {
        doc /* Exercise QualificationEvidence with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-01";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_qualification.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyQualificationReplay {
        doc /* Exercise QualificationReplay with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-02";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_qualification.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyQualificationOffline {
        doc /* Exercise QualificationOffline with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-03";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_qualification.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyQualificationFallback {
        doc /* Exercise QualificationFallback with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-04";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_qualification.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyBoundedImplementation {
        doc /* Exercise BoundedImplementation with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-05";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_coding_review.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_coding.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyBoundedTests {
        doc /* Exercise BoundedTests with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-06";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_coding_review.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_coding.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyBoundedCorrection {
        doc /* Exercise BoundedCorrection with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-07";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_coding_review.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_coding.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyBoundedQualification {
        doc /* Exercise BoundedQualification with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-027-08";
            parentRequirementId = "REQ-VG-027";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_coding.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_coding.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyAutomaticDelegation {
        doc /* Exercise AutomaticDelegation with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-028";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_delegate.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDelegationScope {
        doc /* Exercise DelegationScope with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-028-01";
            parentRequirementId = "REQ-VG-028";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_delegate.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDelegationReview {
        doc /* Exercise DelegationReview with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-028-02";
            parentRequirementId = "REQ-VG-028";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_delegate.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDelegationFallback {
        doc /* Exercise DelegationFallback with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-028-03";
            parentRequirementId = "REQ-VG-028";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_delegate.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyWorkPackageDelegation {
        doc /* Exercise WorkPackageDelegation with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/packages.py, scripts/local_agent/JsonProbe.cpp, tests/local_packages.py, scripts/local_agent/delegate.py, tests/replay_packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageScope {
        doc /* Exercise PackageScope with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-01";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageReplay {
        doc /* Exercise PackageReplay with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-02";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCodecProbe {
        doc /* Exercise CodecProbe with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-03";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/JsonProbe.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageReview {
        doc /* Exercise PackageReview with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-04";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageBenchmark {
        doc /* Exercise PackageBenchmark with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-05";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageEligibility {
        doc /* Exercise PackageEligibility with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-06";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/local_packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageRouting {
        doc /* Exercise PackageRouting with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-07";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPackageAudit {
        doc /* Exercise PackageAudit with positive and adverse qualification records. */
        @VerificationTrace {
            requirementId = "REQ-VG-029-08";
            parentRequirementId = "REQ-VG-029";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/replay_packages.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_local_packages.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyHistoryBaseline {
        doc /* Exercise HistoryBaseline with history replay and adverse inputs. */
        @VerificationTrace {
            requirementId = "REQ-VG-030";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/assurance_baseline.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_baseline.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryCases {
        doc /* Exercise HistoryCases with history replay and adverse inputs. */
        @VerificationTrace {
            requirementId = "REQ-VG-030-01";
            parentRequirementId = "REQ-VG-030";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/assurance_baseline.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_baseline.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryProcess {
        doc /* Exercise HistoryProcess with history replay and adverse inputs. */
        @VerificationTrace {
            requirementId = "REQ-VG-030-02";
            parentRequirementId = "REQ-VG-030";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/assurance_baseline.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_baseline.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryEffects {
        doc /* Exercise HistoryEffects with history replay and adverse inputs. */
        @VerificationTrace {
            requirementId = "REQ-VG-030-03";
            parentRequirementId = "REQ-VG-030";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/assurance_baseline.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_baseline.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryMetrics {
        doc /* Exercise HistoryMetrics with history replay and adverse inputs. */
        @VerificationTrace {
            requirementId = "REQ-VG-030-04";
            parentRequirementId = "REQ-VG-030";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/assurance_baseline.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_baseline.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryPilot {
        doc /* Compare HistoryPilot with the frozen assurance history cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-031";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/history/report.ws, scripts/history/run.mjs";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryIdentity {
        doc /* Compare HistoryIdentity with the frozen assurance history cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-031-01";
            parentRequirementId = "REQ-VG-031";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/history/report.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryMeasures {
        doc /* Compare HistoryMeasures with the frozen assurance history cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-031-02";
            parentRequirementId = "REQ-VG-031";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/history/report.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryDiagnostics {
        doc /* Compare HistoryDiagnostics with the frozen assurance history cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-031-03";
            parentRequirementId = "REQ-VG-031";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/history/report.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyHistoryAccess {
        doc /* Compare HistoryAccess with the frozen assurance history cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-031-04";
            parentRequirementId = "REQ-VG-031";
            subsystem = "AssuranceHistory";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "scripts/history/run.mjs";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPortableGraph {
        doc /* Check PortableGraph against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-032";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 3";
            component = "vanguard/workbench_export.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_export.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPortableNodes {
        doc /* Check PortableNodes against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-032-01";
            parentRequirementId = "REQ-VG-032";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 3";
            component = "vanguard/workbench_export.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_export.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPortableEdges {
        doc /* Check PortableEdges against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-032-02";
            parentRequirementId = "REQ-VG-032";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 3";
            component = "vanguard/workbench_export.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_export.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPortableOrder {
        doc /* Check PortableOrder against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-032-03";
            parentRequirementId = "REQ-VG-032";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 3";
            component = "vanguard/workbench_export.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_export.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPortableGaps {
        doc /* Check PortableGaps against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-032-04";
            parentRequirementId = "REQ-VG-032";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 3";
            component = "vanguard/workbench_export.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_export.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceReport {
        doc /* Check EvidenceReport against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-033";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_evidence.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceIdentity {
        doc /* Check EvidenceIdentity against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-033-01";
            parentRequirementId = "REQ-VG-033";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_evidence.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceCurrency {
        doc /* Check EvidenceCurrency against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-033-02";
            parentRequirementId = "REQ-VG-033";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_evidence.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceMissing {
        doc /* Check EvidenceMissing against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-033-03";
            parentRequirementId = "REQ-VG-033";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_evidence.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_workbench_evidence.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyTraceExplorer {
        doc /* Check TraceExplorer against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_api.py, vanguard/workbench_assets/graph.js, vanguard/workbench_assets/explorer.mjs, vanguard/workbench_assets/app.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_explorer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyTraceSearch {
        doc /* Check TraceSearch against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034-01";
            parentRequirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_assets/explorer.mjs";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_explorer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyTraceNeighbour {
        doc /* Check TraceNeighbour against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034-02";
            parentRequirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_assets/explorer.mjs";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_explorer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyTraceInference {
        doc /* Check TraceInference against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034-03";
            parentRequirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_assets/graph.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_explorer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyTraceResults {
        doc /* Check TraceResults against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034-04";
            parentRequirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_api.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_explorer.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyPaneSizing {
        doc /* Check PaneSizing against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-034-05";
            parentRequirementId = "REQ-VG-034";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 5";
            component = "vanguard/workbench_assets/app.js";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/accept_explorer.mjs";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyReferenceReplay {
        doc /* Check ReferenceReplay against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-035";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/reference.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyReferenceScores {
        doc /* Check ReferenceScores against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-035-01";
            parentRequirementId = "REQ-VG-035";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/reference.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyReferenceSamples {
        doc /* Check ReferenceSamples against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-035-02";
            parentRequirementId = "REQ-VG-035";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/reference.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyReferenceGeo {
        doc /* Check ReferenceGeo against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-035-03";
            parentRequirementId = "REQ-VG-035";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/reference.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyReferenceTotals {
        doc /* Check ReferenceTotals against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-035-04";
            parentRequirementId = "REQ-VG-035";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/reference.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyNativeHistory {
        doc /* Check NativeHistory against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-036";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/history/bridge.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyNativeAccess {
        doc /* Check NativeAccess against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-036-01";
            parentRequirementId = "REQ-VG-036";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/history/bridge.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyNativeErrors {
        doc /* Check NativeErrors against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-036-02";
            parentRequirementId = "REQ-VG-036";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/history/bridge.cpp";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_warspite_history.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceDecision {
        doc /* Check EvidenceDecision against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-037";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/decision.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceAbsent {
        doc /* Check EvidenceAbsent against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-037-01";
            parentRequirementId = "REQ-VG-037";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/decision.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyEvidenceFailed {
        doc /* Check EvidenceFailed against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-037-02";
            parentRequirementId = "REQ-VG-037";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/decision.ws";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_migration.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyProjectMap {
        doc /* Check ProjectMap against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-038";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/projects.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_projects.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyProjectModels {
        doc /* Check ProjectModels against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-038-01";
            parentRequirementId = "REQ-VG-038";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/projects.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_projects.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyProjectLinks {
        doc /* Check ProjectLinks against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-038-02";
            parentRequirementId = "REQ-VG-038";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/projects.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_projects.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyProjectGaps {
        doc /* Check ProjectGaps against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-038-03";
            parentRequirementId = "REQ-VG-038";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/projects.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_projects.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyProjectChecks {
        doc /* Check ProjectChecks against the workbench fixtures. */
        @VerificationTrace {
            requirementId = "REQ-VG-038-04";
            parentRequirementId = "REQ-VG-038";
            subsystem = "Workbench";
            status = "runtime";
            targetPhase = "Phase 6";
            component = "scripts/migration/projects.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_projects.py";
            testCategories = "integration";
            testTargets = "integration_pipeline";
        }
    }

    verification def VerifyDevelopmentContracts {
        doc /* Exercise DevelopmentContracts with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/development.py, tests/development_qualification.py, scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentScope {
        doc /* Exercise DevelopmentScope with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-01";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/development.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentOracle {
        doc /* Exercise DevelopmentOracle with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-02";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/development.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentInference {
        doc /* Exercise DevelopmentInference with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-03";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/development.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentPolicy {
        doc /* Exercise DevelopmentPolicy with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-04";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/development.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentQualification {
        doc /* Exercise DevelopmentQualification with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-05";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/development_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentReplay {
        doc /* Exercise DevelopmentReplay with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-06";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/development_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyDevelopmentRouting {
        doc /* Exercise DevelopmentRouting with valid and adverse development cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-039-07";
            parentRequirementId = "REQ-VG-039";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_development.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerContracts {
        doc /* Exercise CompilerContracts with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py, tests/compiler_qualification.py, scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerScope {
        doc /* Exercise CompilerScope with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-01";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerFixtures {
        doc /* Exercise CompilerFixtures with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-02";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerChecks {
        doc /* Exercise CompilerChecks with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-03";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerAttempts {
        doc /* Exercise CompilerAttempts with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-04";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerEvidence {
        doc /* Exercise CompilerEvidence with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-05";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/compiler_tasks.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerMeasurement {
        doc /* Exercise CompilerMeasurement with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-06";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/compiler_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerReplay {
        doc /* Exercise CompilerReplay with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-07";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "tests/compiler_qualification.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyCompilerRouting {
        doc /* Exercise CompilerRouting with valid and adverse compiler cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-040-08";
            parentRequirementId = "REQ-VG-040";
            subsystem = "LocalAgent";
            status = "runtime";
            targetPhase = "Phase 0";
            component = "scripts/local_agent/delegate.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_compiler_contracts.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifyPortBindings {
        doc /* Exercise PortBindings with valid and adverse cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-041";
            subsystem = "Architecture";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/dag_check.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }

    verification def VerifySourceCoverage {
        doc /* Exercise SourceCoverage with valid and adverse cases. */
        @VerificationTrace {
            requirementId = "REQ-VG-042";
            subsystem = "Standards";
            status = "runtime";
            targetPhase = "Phase 1";
            component = "vanguard/code_standards.py";
            smtProof = "";
            bmcProof = "";
            tlaModel = "";
            runtimeTest = "tests/test_assurance_gates.py";
            testCategories = "unit";
            testTargets = "unit_core";
        }
    }
}
