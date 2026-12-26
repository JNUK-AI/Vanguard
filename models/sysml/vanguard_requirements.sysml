package VanguardRequirements {
    doc /* Normative atomic requirements governing Vanguard self-hosting verification and soundness. */
    private import VanguardNormative::*;

    requirement def <'REQ-VG-001'> ToolchainPinEnforcement {
        doc /* Vanguard shall verify pinned tool identity before executing verification gates. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Toolchain Pinning";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-001-01'> ToolchainLockVerification :> ToolchainPinEnforcement {
        doc /* Vanguard shall verify SHA-256 digests and exact versions for every pinned tool. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Toolchain Lock Check";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-001-02'> ToolchainProvisioningScript :> ToolchainPinEnforcement {
        doc /* Vanguard shall provision pinned verification tools into a deterministic local cache. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Toolchain Provisioning";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-002'> SysmlValidationAndHygiene {
        doc /* Vanguard shall validate SysML v2 models against strict structural and semantic rules. */
        @NormativeRef {
            'standard' = "OMG SysML v2";
            volume = "1";
            clause = "Model First";
            normType = "shall";
            uri = "https://www.omg.org/spec/SysML/2.0/";
        }
    }

    requirement def <'REQ-VG-002-01'> SysmlLexicalHygieneAndDocs :> SysmlValidationAndHygiene {
        doc /* Vanguard shall mask SysML comments while checking direct doc blocks and strict hygiene rules. */
        @NormativeRef {
            'standard' = "OMG SysML v2";
            volume = "1";
            clause = "Model Hygiene";
            normType = "shall";
            uri = "https://www.omg.org/spec/SysML/2.0/";
        }
    }

    requirement def <'REQ-VG-002-02'> SysmlValidatorDiagnostics :> SysmlValidationAndHygiene {
        doc /* Vanguard shall reject validator diagnostics across every configured and staged model directory. */
        @NormativeRef {
            'standard' = "OMG SysML v2";
            volume = "1";
            clause = "Validator Diagnostics";
            normType = "shall";
            uri = "https://www.omg.org/spec/SysML/2.0/";
        }
    }

    requirement def <'REQ-VG-002-03'> SysmlLspProtocolChecks :> SysmlValidationAndHygiene {
        doc /* Vanguard shall parse JSON-RPC diagnostics and isolate staged SysML directories during LSP validation. */
        @NormativeRef {
            'standard' = "OMG SysML v2";
            volume = "1";
            clause = "LSP Validation";
            normType = "shall";
            uri = "https://www.omg.org/spec/SysML/2.0/";
        }
    }

    requirement def <'REQ-VG-003'> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall enforce complete bidirectional traceability from requirements to implementation symbols. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TQL-5 Traceability";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-003-01'> RequirementCitationBijection :> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall require a normative reference and matching trace for every requirement. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Citation Bijection";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-003-02'> ZeroOrphanCodeAudit :> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall reject orphan implementation files and untraced symbols across configured roots. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Zero Orphan Code";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-003-03'> GoogleTestSuiteBijection :> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall match each allocated GoogleTest requirement to one distinct active suite. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "GoogleTest Traceability";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-003-04'> RequirementGranularityEnforcement :> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall enforce atomic requirement prose, acyclic decomposition, and bounded leaf fan-out. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29148";
            volume = "1";
            clause = "Requirement Granularity";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-003-05'> TraceabilitySymbolAudits :> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall extract Python AST and Doxygen XML symbol bindings during zero-orphan audits. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Symbol Traceability";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-004'> AbiRefinementEquivalence {
        doc /* Vanguard shall verify bidirectional key-set and value equality across SysML and C++ ABI declarations. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "ABI Refinement";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005'> ProofClosureAndVacuity {
        doc /* Vanguard shall enforce executed proof closure and non-vacuous formal verification queries. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Formal Proofs and Vacuity Checks";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-01'> ProofRunnerClosureAndVacuity :> ProofClosureAndVacuity {
        doc /* Vanguard shall bound solver memory, verify proof execution closure, and fail vacuous BMC harnesses. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Proof Runner Closure";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-02'> PerRequirementSmtObligations :> ProofClosureAndVacuity {
        doc /* Vanguard shall check one replayable non-vacuous SMT obligation per scoped requirement. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Per-Requirement Obligations";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-03'> ProofSubprocessHelpers :> ProofClosureAndVacuity {
        doc /* Vanguard shall execute bounded SMT, TLA+, and BMC subprocesses with vacuity probe checks. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Bounded Proof Execution";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-04'> BmcVacuityProbeIdentity :> ProofClosureAndVacuity {
        doc /* Vanguard shall require the named vacuity probe identifier in ESBMC failure output and reject crashes or timeouts. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "BMC Vacuity Probe Identity";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-05'> BmcHarnessHygieneAndLinkage :> ProofClosureAndVacuity {
        doc /* Vanguard shall audit BMC harnesses for symbolic inputs, sound assumptions, unwinding waivers, and traced header linkage. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "BMC Harness Hygiene and Linkage";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-06'> TlaSpecificationHygiene :> ProofClosureAndVacuity {
        doc /* Vanguard shall reject TLA+ specifications with tautological invariants or missing configured temporal properties. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "TLA+ Specification Hygiene";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-07'> SmtProofHygiene :> ProofClosureAndVacuity {
        doc /* Vanguard shall reject orphan, tautological, solver-free, and vacuous-mutant SMT proof scripts. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "SMT Proof Hygiene";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-08'> BmcMutatorCoverageHygiene :> ProofClosureAndVacuity {
        doc /* Vanguard shall verify that BMC harnesses invoke at least one state-mutating function from each opted-in traced header. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "BMC Mutator Coverage Hygiene";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006'> FailClosedCliAndConfig {
        doc /* Vanguard shall load TOML configuration deterministically and fail closed on verification errors. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TQL-5 Determinism";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-01'> CliSubcommandOrchestration :> FailClosedCliAndConfig {
        doc /* Vanguard shall dispatch verification subcommands in sequence and exit non-zero on failure. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-02'> CliLauncherEntryPoint :> FailClosedCliAndConfig {
        doc /* Vanguard shall invoke the package CLI entry point with its process exit code. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "CLI Entry Point";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-03'> CoreConfigManifestLoading :> FailClosedCliAndConfig {
        doc /* Vanguard shall validate loaded TOML manifests against the configuration schema and expose core verification sections. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Core Configuration";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-04'> QualityConfigSectionAccessors :> FailClosedCliAndConfig {
        doc /* Vanguard shall expose validated quality, style, testing, and hook sections from loaded manifests. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Quality Configuration";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-05'> HookRunCliDispatch :> FailClosedCliAndConfig {
        doc /* Vanguard shall dispatch manifest-configured Git hook gates fail closed through the hook-run subcommand. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Hook CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-06'> ManifestTableAndKeyValidation :> FailClosedCliAndConfig {
        doc /* Vanguard shall reject unknown top-level manifest tables, non-table sections, and unrecognised section keys outside custom tables. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Manifest Table and Key Schema";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-07'> ManifestValueTypeValidation :> FailClosedCliAndConfig {
        doc /* Vanguard shall reject manifest values and nested sub-tables that violate declared scalar, list, or mapping types. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Manifest Value Type Schema";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-08'> WorkbenchCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch an opt-in workbench subcommand with host, port, browser, and read-only options while preserving existing subcommands. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Workbench CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-09'> ReleaseAssuranceBundle :> FailClosedCliAndConfig {
        doc /* Vanguard shall assemble reproducible release assurance bundles and block release readiness when mandatory gates, evidence, or traceability fail. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Release Assurance Bundle";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-007'> ModuleDagAndIsolation {
        doc /* Vanguard shall enforce allowed module include or Python import edges and reusable library header isolation. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Architecture Isolation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008'> Ste100StyleEnforcement {
        doc /* Vanguard shall enforce ASD-STE100 rules, British English, and metric SI units. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Writing Rules";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008-01'> Ste100ProseAndAllowlists :> Ste100StyleEnforcement {
        doc /* Vanguard shall merge acronym allowlists and validate ASD-STE100 prose sentences. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Sentence Rules";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008-02'> BritishEnglishAndSiUnitRules :> Ste100StyleEnforcement {
        doc /* Vanguard shall reject American English spellings and non-SI unit expressions. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Spelling and SI Units";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008-03'> StyleScannerTargets :> Ste100StyleEnforcement {
        doc /* Vanguard shall execute style checks across Markdown, SysML, Python, C++, and Doxygen XML. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Scanner Targets";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008-04'> StyleTextNormalisation :> Ste100StyleEnforcement {
        doc /* Vanguard shall scan prose, comments, and diagnostics for British English and SI compliance. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Text Normalisation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008-05'> DoxygenXmlStyleChecks :> Ste100StyleEnforcement {
        doc /* Vanguard shall validate ASD-STE100 style across Doxygen XML descriptions and C++ diagnostic literals. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Doxygen Style Checks";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009'> CppQualityGateWrappers {
        doc /* Vanguard shall return clean non-zero exit codes from C++ quality gate subprocesses. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Quality Gates";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-01'> WebKitFormatGate :> CppQualityGateWrappers {
        doc /* Vanguard shall verify WebKit formatting across configured C++ files with clang-format. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Format Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-02'> DoxygenAstCoverageGate :> CppQualityGateWrappers {
        doc /* Vanguard shall verify complete Clang AST comment coverage after generating Doxygen XML. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Doxygen Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-03'> GcovBranchCoverageGate :> CppQualityGateWrappers {
        doc /* Vanguard shall enforce aggregate and per-file gcov line, function, and branch thresholds with timeouts. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Coverage Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-04'> SanitiserAndFuzzGate :> CppQualityGateWrappers {
        doc /* Vanguard shall verify sanitiser suite completeness, reject empty suites, and run bounded libFuzzer targets. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Sanitiser Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-05'> ExactCoverageThresholdChecks :> CppQualityGateWrappers {
        doc /* Vanguard shall compare exact coverage counts against decimal thresholds without pre-rounding and report zero denominators explicitly. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Exact Coverage Thresholds";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-06'> StatefulFuzzAndOverflowPolicies :> CppQualityGateWrappers {
        doc /* Vanguard shall enforce stateful observer readback, fuzz coverage floors, corpus paths, and scoped unsigned overflow ignorelists. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Stateful Fuzz and Overflow Policies";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-010'> HookAndEntryPointTcb {
        doc /* Vanguard shall isolate package markers and optional project hooks within the TCB. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TCB Boundary";
            normType = "shall";
            uri = "verification/TCB.md";
        }
    }

    requirement def <'REQ-VG-010-01'> DynamicHookLoaderTcb :> HookAndEntryPointTcb {
        doc /* Vanguard shall load optional project hooks and install Git hook templates inside the TCB. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Hook Loader";
            normType = "shall";
            uri = "verification/TCB.md";
        }
    }

    requirement def <'REQ-VG-010-02'> PackageMarkerTcb :> HookAndEntryPointTcb {
        doc /* Vanguard shall keep the top-level package marker free of runtime logic. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Package Marker";
            normType = "shall";
            uri = "verification/TCB.md";
        }
    }

    requirement def <'REQ-VG-010-03'> ConfigDrivenHookPolicy :> HookAndEntryPointTcb {
        doc /* Vanguard shall resolve and validate manifest-declared Git hook gate lists fail closed. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Hook Policy Resolution";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011'> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall enforce eleven testing disciplines with explicit waivers and executed-test closure. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Test Taxonomy and Execution Closure";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-01'> TestMatrixPlanAndClosure :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall enforce domain profiles, justified waivers, resource budgets, and executed-test closure. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Matrix Plan and Closure";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-02'> ExecutionAndCoverageDrivers :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall execute bounded command, CTest, C++, coverage, and fuzz matrix drivers. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Execution Drivers";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-03'> SecurityReportAndUxDrivers :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall execute static security, structured report, usability, and accessibility drivers. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Quality Matrix Drivers";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-04'> MatrixSecurityAndUxHelpers :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall audit Python static security patterns, structured test reports, and CLI ergonomics. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Security and UX Helpers";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-05'> IsolatedMemoryAndOutcomeAccounting :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall isolate per-gate peak memory measurements and count only passing tests during requirement closure. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Isolated Budgets and Passing Counts";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-06'> CaseLevelJunitAndFiniteMetrics :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall validate case-level JUnit records, explicit summary policies, and finite numeric metric bounds. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Case-Level JUnit and Finite Metrics";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-07'> ReportEvidenceProvenance :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall verify source, configuration, toolchain, run, and byte digests on imported test reports. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Imported Evidence Provenance";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-08'> StackBudgetAndSourceMutationDrivers :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall execute C++ stack budget and isolated source mutation drivers with fail-closed verdicts. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Stack Budget and Mutation Drivers";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-09'> SvgColourContrastAndCvdAnalysis :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall compute WCAG 2.1 luminance contrast, CSS paint resolution, and colour-vision deficiency separation for SVG elements. */
        @NormativeRef {
            'standard' = "W3C WCAG 2.1";
            volume = "1";
            clause = "Contrast and CVD Analysis";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-10'> SvgAccessibilityTestMatrixDriver :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall execute the opt-in svg_accessibility driver enforcing ARIA semantics, font minimums, contrast, CVD, and optional palette tokens. */
        @NormativeRef {
            'standard' = "W3C WCAG 2.1";
            volume = "1";
            clause = "SVG Accessibility Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-11'> PythonCoverageCollection :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall measure Python line, callable invocation, and bytecode branch coverage without crediting module imports or line-only transitions. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Python Coverage Collection";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-12'> PythonBranchControlFlowTracking :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall track instruction-level Python branch outcomes across control flow constructs and reject unsupported coverage semantics. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Python Branch Control Flow Tracking";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012'> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall enforce technical engineering reports with visual and mathematical analysis for substantive commits. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Commit Engineering Reports";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012-01'> CommitChangeClassification :> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall classify repository diffs as exempt chores, trivial fixes, or substantive engineering changes. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Commit Classification";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012-02'> EngineeringReportValidation :> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall validate executive summary placement, visual diagrams, mathematical detail, and local figures in reports. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Engineering Report Validation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012-03'> EngineeringReportScaffolding :> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall generate scientific engineering report scaffolds with quantitative diff charts and diagram templates. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Engineering Report Scaffolding";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012-04'> ReportVisualAndMathChecks :> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall verify Mermaid diagrams, SVG figures, and LaTeX mathematics in engineering reports. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Report Visuals and Math";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-012-05'> ReportGateExecution :> CommitEngineeringReportEnforcement {
        doc /* Vanguard shall execute commit report validation across staged changes, commits, and standalone files. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Report Gate Execution";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-013'> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce Clean Code metrics and MISRA C++:2023 rules with explicit C++23 exemptions. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Clean Code and MISRA C++:2023";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-01'> CleanCodeMetricAnalysis :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce Clean Code function and file limits and C++23 vertical assignment alignment across source code. */
        @NormativeRef {
            'standard' = "Clean Code";
            volume = "1";
            clause = "Clean Code Metrics";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-02'> MisraCpp23Compliance :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce MISRA C++:2023 static rules across C++23 headers and sources while honouring documented feature exemptions. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "MISRA C++:2023 Baseline";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-03'> CodeStandardsGateRunner :> CodeStandardsEnforcement {
        doc /* Vanguard shall orchestrate Clean Code and MISRA C++:2023 gates with fail-closed diagnostics and JSON reports. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Code Standards Orchestration";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-04'> Cpp23OopConstAndAutoRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce Rule of Five, virtual destructors, obvious auto, safe implicit casts, logical operand parentheses, and aligned namespaces. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "OOP Const and Auto Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-05'> CppDeterministicLexing :> CodeStandardsEnforcement {
        doc /* Vanguard shall tokenise C++23 sources and mask comments in linear time without regex backtracking. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Deterministic C++ Lexing";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-06'> CppSignatureParsing :> CodeStandardsEnforcement {
        doc /* Vanguard shall parse C++23 function signatures, templates, operators, and parameter lists with balanced-delimiter scanning. */
        @NormativeRef {
            'standard' = "Clean Code";
            volume = "1";
            clause = "Signature Parsing";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-09'> CppScopeAndNamespaceMetrics :> CodeStandardsEnforcement {
        doc /* Vanguard shall extract C++23 function body metrics and namespace chains across nested scopes in linear time. */
        @NormativeRef {
            'standard' = "Clean Code";
            volume = "1";
            clause = "Scope and Namespace Metrics";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-07'> ClangCompilationContext :> CodeStandardsEnforcement {
        doc /* Vanguard shall load compilation databases and resolve safe C++23 compiler flags for analysed files. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Compilation Context Resolution";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-08'> BoundedStreamingClangAst :> CodeStandardsEnforcement {
        doc /* Vanguard shall execute bounded parallel Clang AST analysis with header batching and explicit failure reporting. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Bounded AST Analysis";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-10'> Cpp23ConstnessDefaults :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce C++23 const defaults on non-static methods and unmodified parameters while excluding static member functions. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Const Defaults and Static Exclusion";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-11'> MisraControlFlowAndLexicalRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce else-branch comments, switch fallthrough checks, condition assignment bans, octal bans, and single-declaration rules. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Control Flow and Lexical Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-12'> MisraAstSafetyRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall enforce explicit conversions, initialisers, signed bitwise bans, noexcept lifetimes, float equality, shadowing, and recursion checks. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "AST Safety Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-13'> LibclangWorkerExecution :> CodeStandardsEnforcement {
        doc /* Vanguard shall discover libclang and parse C++23 translation units in isolated memory-bounded worker processes. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Native Libclang Worker";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-14'> LibclangSourceProvenance :> CodeStandardsEnforcement {
        doc /* Vanguard shall traverse native Clang cursors, prune non-project declarations, and attribute findings by spelling provenance. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "AST Source Provenance";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-15'> LibclangCoreMisraRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall evaluate core MISRA C++:2023 cast, constructor, global, switch, OOP, and constness rules on native cursors. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Native Core AST Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-16'> LibclangTypeAndExprRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall evaluate auto, implicit conversion, logical precedence, and explicit conversion rules on native cursors. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Native Expression AST Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-17'> LibclangSafetyMisraRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall evaluate initialiser, bitwise, float equality, noexcept, comma, sizeof, shadowing, and recursion rules on native cursors. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Native Safety AST Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-18'> LibclangSubprocessDispatch :> CodeStandardsEnforcement {
        doc /* Vanguard shall execute isolated libclang worker subprocesses and track JSON fallback spelling locations fail closed. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Libclang Subprocess Dispatch";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-19'> LibclangAbiBindings :> CodeStandardsEnforcement {
        doc /* Vanguard shall define ctypes ABI structures and symbol binders for the native libclang interface. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Libclang ABI Bindings";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-20'> LibclangConstMethodAnalysis :> CodeStandardsEnforcement {
        doc /* Vanguard shall detect explicit and implicit member mutations on native Clang cursors before flagging missing const qualifiers. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Native Const Method Analysis";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-21'> Cpp23ConstnessHelpers :> CodeStandardsEnforcement {
        doc /* Vanguard shall provide helper predicates for C++23 member mutation and parameter constness analysis. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Constness Analysis Helpers";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-22'> Cpp23MisraSemanticHelpers :> CodeStandardsEnforcement {
        doc /* Vanguard shall provide semantic helper predicates for Clang AST MISRA and namespace checks. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Semantic MISRA Helpers";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-23'> LibclangApiAndProvenance :> CodeStandardsEnforcement {
        doc /* Vanguard shall wrap native libclang API bindings and cursor provenance queries without cyclic imports. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Libclang API Wrapper";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-24'> MisraExtraAstHelpers :> CodeStandardsEnforcement {
        doc /* Vanguard shall provide helper predicates for extended Clang AST safety and recursion checks. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Extended AST Safety Helpers";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-25'> ExtendedCorrectnessMisraRules :> CodeStandardsEnforcement {
        doc /* Vanguard shall detect lossy status collapses, inclusive span overflows, and cross-module field mutations in C++ sources. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Extended Correctness Rules";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-014'> ProjectOnboardingScaffolding {
        doc /* Vanguard shall bootstrap new C++23 and Python repositories with uniform development standards, test matrices, and verification gates. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Project Bootstrap";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-014-01'> ProjectTemplateRendering :> ProjectOnboardingScaffolding {
        doc /* Vanguard shall assemble complete project file maps with schema-valid manifests, starter models, and TCB records. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Project Templates";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-014-02'> ProjectWorkspaceBootstrap :> ProjectOnboardingScaffolding {
        doc /* Vanguard shall scaffold repository directories, atomic starter models, and Git hooks without overwriting existing files unless forced. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Project Scaffolding";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-014-03'> ProjectStarterArtefactTemplates :> ProjectOnboardingScaffolding {
        doc /* Vanguard shall render C++23 and Python starter manifests, models, sources, and test suites satisfying Vanguard gates. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Starter Artefact Templates";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-015'> OfflineSysmlWorkbench {
        doc /* Vanguard shall provide an offline browser GUI workbench for inspecting, editing, and tracing SysML v2 project models. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Offline Workbench";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-01'> WorkbenchSysmlParsing :> OfflineSysmlWorkbench {
        doc /* The workbench model engine shall parse SysML v2 packages, definitions, usages, connections, and source spans across configured model roots. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench SysML Parsing";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-02'> WorkbenchModelGraphExtraction :> OfflineSysmlWorkbench {
        doc /* The workbench model engine shall extract requirement hierarchies, normative references, architecture dependency attributes, and verification traces into a deterministic graph. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Model Graph";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-03'> WorkbenchReadOnlySourceTrace :> OfflineSysmlWorkbench {
        doc /* The workbench traceability engine shall scan project source files read-only to map satisfies annotations, symbol locations, orphans, and dangling references. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Source Traceability";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-04'> WorkbenchSnapshotCache :> OfflineSysmlWorkbench {
        doc /* The workbench traceability engine shall build and cache a workspace snapshot with verification status, granularity metrics, and diagnostics within 2000 ms. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Snapshot Cache";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-05'> WorkbenchStructuredEditing :> OfflineSysmlWorkbench {
        doc /* The workbench editor engine shall apply structured edits to SysML v2 requirements, architecture elements, dependency edges, and verification traces while preserving formatting. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Structured Editing";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-06'> WorkbenchSafeAtomicWrites :> OfflineSysmlWorkbench {
        doc /* The workbench editor engine shall restrict all file writes to configured SysML roots using atomic replacement and SHA256 optimistic concurrency checks. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Safe Atomic Writes";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-07'> WorkbenchDiffAndImpactPreview :> OfflineSysmlWorkbench {
        doc /* The workbench validation engine shall preview unified diffs and impact summaries on candidate SysML v2 edits before writing files to disk. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Diff Preview";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-08'> WorkbenchCandidateValidation :> OfflineSysmlWorkbench {
        doc /* The workbench validation engine shall check candidate SysML v2 edits against syntax, hygiene, granularity, dependency acyclicity, and traceability gates within 1500 ms. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Candidate Validation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-09'> WorkbenchReadOnlyApi :> OfflineSysmlWorkbench {
        doc /* The workbench API shall serve read-only JSON endpoints for workspace snapshots, model queries, source file inspection, and traceability exports. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Read-Only API";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-10'> WorkbenchMutatingApi :> OfflineSysmlWorkbench {
        doc /* The workbench API shall serve mutating JSON endpoints for edit previews, live validation, atomic model saves, and session undo history. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Mutating API";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-11'> WorkbenchHttpServerLifecycle :> OfflineSysmlWorkbench {
        doc /* The workbench HTTP server shall bind loopback addresses by default, serve offline static assets, and stop cleanly on interrupt signals. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench HTTP Server Lifecycle";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-12'> WorkbenchHttpSecurityBoundary :> OfflineSysmlWorkbench {
        doc /* The workbench HTTP server shall enforce per-session request tokens, host validation, offline security headers, and a 4 MB body limit. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench HTTP Security";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-13'> WorkbenchHtmlShell :> OfflineSysmlWorkbench {
        doc /* The workbench HTML shell shall render semantic landmarks, offline local script modules, keyboard skip controls, and zero external network references. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench HTML Shell";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-14'> WorkbenchStylesheetThemes :> OfflineSysmlWorkbench {
        doc /* The workbench stylesheet shall provide high-contrast dark and light engineering themes, accessible focus rings, and responsive split-pane layouts using local fonts. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Stylesheet Themes";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-15'> WorkbenchAppController :> OfflineSysmlWorkbench {
        doc /* The workbench application controller shall coordinate workspace polling, global search, undo state, read-only indicators, and keyboard navigation across all views. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench App Controller";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-16'> WorkbenchSvgGraphRenderer :> OfflineSysmlWorkbench {
        doc /* The workbench diagram renderer shall draw interactive SVG architecture, dependency, requirement hierarchy, and traceability graphs with pan, zoom, filtering, and export. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench SVG Diagrams";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-17'> WorkbenchTraceabilityMatrix :> OfflineSysmlWorkbench {
        doc /* The workbench traceability view shall display searchable requirement matrices, verification coverage badges, orphan diagnostics, and a read-only source satisfies inspector. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Traceability Matrix";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-015-18'> WorkbenchModelEditorUi :> OfflineSysmlWorkbench {
        doc /* The workbench editor view shall edit SysML v2 definitions, requirements, and traces using structured forms or raw text with live diff previews. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Workbench Editor UI";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }
}
