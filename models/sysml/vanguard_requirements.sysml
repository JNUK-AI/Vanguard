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
        doc /* Vanguard shall verify SHA-256 digests and exact versions for pinned tools with documented path translation without modifying lock files. */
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
        doc /* Vanguard shall execute bounded parallel proof pools, enforce memory caps, verify closure, and fail vacuous BMC harnesses. */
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
        doc /* Vanguard shall execute isolated SMT, TLA+, and BMC proof items with synchronised logging and vacuity probe checks. */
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

    requirement def <'REQ-VG-005-09'> BmcSourceLinkageHygiene :> ProofClosureAndVacuity {
        doc /* Vanguard shall verify that BMC harnesses link traced component implementation sources through directives or includes. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "BMC Source Linkage Hygiene";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-10'> ProofContentCache :> ProofClosureAndVacuity {
        doc /* Vanguard shall cache passed proof results by toolchain, configuration, and transitive input digests, bypassing cache when disabled. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Proof Content Cache";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005-11'> BmcOverflowCheckHygiene :> ProofClosureAndVacuity {
        doc /* Vanguard shall reject unwaived BMC harnesses that omit arithmetic overflow flags under opt-in overflow hygiene policy. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "BMC Overflow Check Hygiene";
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
        doc /* Vanguard shall dispatch verification subcommands, support provenance-verified matrix reuse, and exit non-zero on failure. */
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
        doc /* Vanguard shall validate manifest tables, keys, and semantic constraints against modular schema definitions fail closed. */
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
        doc /* The release evaluator shall assemble canonical release bundles and block readiness on missing gates, mismatched provenance, or invalid evidence. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Release Assurance Bundle";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-10'> ReleaseEvidenceCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch release-bundle and evidence-check subcommands and return non-zero status for ineligible bundles. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Release Evidence CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-11'> ConfigSchemaTableDefinitions :> FailClosedCliAndConfig {
        doc /* The schema table module shall declare typed manifest sections, worker limits, nested tables, and mutation expectation keys. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Manifest Schema Table Definitions";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-12'> EnvironmentConfigAccessor :> FailClosedCliAndConfig {
        doc /* The configuration loader shall expose the optional versioned environment section and default to native execution when omitted. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Environment Configuration";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-13'> EnvironmentCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch environment-check and container execution flags for test-matrix, sysml-verify, and release-bundle fail closed. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Environment CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-14'> EscapeAndRuleCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch escape-check and rule-audit subcommands and exit non-zero on registry validation failures. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Escape and Rule CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-15'> EffectivenessCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch rule-test and assurance-history subcommands with rule selection, profile filtering, and fail-closed exits. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Effectiveness CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-16'> PortfolioAndDebtCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch consumer-check and assurance-debt subcommands while returning non-zero status on incompatible overlays or expired mandatory exceptions. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "Portfolio and Debt CLI Dispatch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006-17'> IncidentCliDispatch :> FailClosedCliAndConfig {
        doc /* The CLI shall dispatch incident-policy, investigation reconciliation, and incident-eval subcommands fail closed within 500 ms and 64 MB memory for local checks. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident CLI Dispatch";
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
        doc /* Vanguard shall verify complete Clang AST comment coverage using bounded parallel workers after generating Doxygen XML. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Doxygen Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-03'> GcovBranchCoverageGate :> CppQualityGateWrappers {
        doc /* Vanguard shall compile and measure gcov line, function, and branch thresholds using bounded parallel workers with timeouts. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Coverage Gate";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-04'> SanitiserAndFuzzGate :> CppQualityGateWrappers {
        doc /* Vanguard shall verify suite completeness, compile sanitiser units in parallel, reject empty suites, and run bounded libFuzzer targets. */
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

    requirement def <'REQ-VG-009-07'> IncrementalCppObjectCache :> CppQualityGateWrappers {
        doc /* Vanguard shall reuse unchanged compiled object files using dependency files and command digests, rebuilding when cache is disabled. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incremental C++ Object Cache";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-08'> IncrementalAstResultCache :> CppQualityGateWrappers {
        doc /* Vanguard shall reuse enabled AST results only when compiler input dependencies and analysis settings match. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incremental AST Result Cache";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-09'> CompilerDependencyDiscovery :> CppQualityGateWrappers {
        doc /* Vanguard shall bypass AST reuse unless it can hash every active dependency from the compiler scan. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Compiler Dependency Discovery";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-10'> FuzzIncludeUsageHygiene :> CppQualityGateWrappers {
        doc /* Vanguard shall reject fuzz targets that include project headers without referencing any declared symbol under opt-in hygiene policy. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Fuzz Include Usage Hygiene";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009-11'> StatefulFuzzSymbolCoverage :> CppQualityGateWrappers {
        doc /* Vanguard shall verify configured required symbol references across stateful differential C++ fuzz targets. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Stateful Fuzz Symbol Coverage";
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
        doc /* The matrix runner shall enforce profiles, waivers, budgets, executed-test closure, and pre-run to post-run source identity. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Matrix Plan and Closure";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-02'> ExecutionAndCoverageDrivers :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall execute bounded command, CTest, coverage, and gate-isolated sanitiser matrix drivers. */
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
        doc /* The assurance drivers shall enforce C++ stack budgets and execute isolated source mutations against passing unmodified baselines. */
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

    requirement def <'REQ-VG-011-13'> MutationOutcomeClassification :> FullSpectrumTestTaxonomyAndExecution {
        doc /* The mutation evaluator shall classify baseline failures, expected kills, survivors, timeouts, infrastructure errors, and inconclusive outcomes distinctly. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Mutation Outcome Classification";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-14'> PerGateCoverageOutputs :> FullSpectrumTestTaxonomyAndExecution {
        doc /* The coverage drivers shall write per-gate raw coverage summaries to distinct configured paths without overwriting sibling gates. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Per-Gate Coverage Outputs";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-15'> PythonRuntimeTestModuleClosure :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall verify that Python unittest runtimeTest modules appear in at least one declared passing test target. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "Executed Runtime Test Module Closure";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-16'> CTestProvenance :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall bind selected CTest results to the source, configuration, tools, environment, test inventory and input files. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "CTestProvenance";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-17'> CTestReuse :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall run the original test gate when current evidence cannot prove a complete successful execution. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "CTestReuse";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-011-18'> BootstrapObjectEvidence :> FullSpectrumTestTaxonomyAndExecution {
        doc /* Vanguard shall reuse a bootstrap object only when its content, dependencies, compiler and build settings match validated evidence. */
        @NormativeRef {
            'standard' = "ISO/IEC/IEEE 29119";
            volume = "1";
            clause = "BootstrapObjectEvidence";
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

    requirement def <'REQ-VG-013-26'> MaybeUnusedCallDiscardRule :> CodeStandardsEnforcement {
        doc /* Vanguard shall detect maybe_unused local declarations initialised from function calls in C++ sources. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Discarded Call Return Values";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-27'> ClangThreadSafetyEnforcement :> CodeStandardsEnforcement {
        doc /* Vanguard shall collect Clang thread-safety lock-ownership diagnostics for project C++ files when enabled. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Static Lock Ownership";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-28'> SentinelOnlyEnumGuardRule :> CodeStandardsEnforcement {
        doc /* Vanguard shall detect sentinel-only Invalid comparisons on scoped enumerations without range bounds in C++ functions. */
        @NormativeRef {
            'standard' = "MISRA C++:2023";
            volume = "1";
            clause = "Scoped Enum Validation Bounds";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-29'> PythonArchiveAndNetworkHygiene :> CodeStandardsEnforcement {
        doc /* Vanguard shall detect unvalidated archive extraction calls and unbounded Python network requests. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Python Archive and Network Safety";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }

    requirement def <'REQ-VG-013-30'> StandaloneHeaderSelfContainment :> CodeStandardsEnforcement {
        doc /* Vanguard shall verify standalone C++ header syntax compilation under opt-in self-containment policy. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Header Self-Containment";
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
        doc /* Vanguard shall render starter manifests, models, sources, tests, and resolved incident escalation skill paths without unresolved template placeholders. */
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

    requirement def <'REQ-VG-016'> ReleaseEvidenceIntegrity {
        doc /* Vanguard shall validate typed release evidence, normalise multi-provider coverage, bind run provenance, and emit reproducible canonical bundles. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Release Evidence Integrity";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-01'> MatrixPlanGateReconciliation :> ReleaseEvidenceIntegrity {
        doc /* The evidence validator shall reconcile executed matrix gates against the resolved plan and reject missing, duplicate, or unexpected gates. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Matrix Plan Gate Reconciliation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-02'> TypedEvidenceFieldValidation :> ReleaseEvidenceIntegrity {
        doc /* The evidence validator shall enforce typed counters, finite metrics, explicit non-applicability policies, and stable diagnostic reason codes. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Typed Evidence Field Validation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-03'> MultiProviderCoverageAdapter :> ReleaseEvidenceIntegrity {
        doc /* The coverage adapter shall normalise Python and C++ summaries using unrounded counts and reject missing applicable coverage providers. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Multi-Provider Coverage Adapter";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-04'> ProvenanceAndRevisionVerification :> ReleaseEvidenceIntegrity {
        doc /* The provenance verifier shall match matrix context digests against fresh workspace, configuration, toolchain, and Vanguard revision identities. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Provenance Verification";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-05'> RunManifestBinding :> ReleaseEvidenceIntegrity {
        doc /* The run manifest checker shall bind artefacts to one run identifier, authorise verified matrix reuse, and reject stale outputs. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Run Manifest Binding";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-016-06'> CanonicalBundleExport :> ReleaseEvidenceIntegrity {
        doc /* The bundle exporter shall separate volatile execution metadata from canonical decision content across independent clean builds. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Canonical Bundle Export";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017'> ReproducibleVerificationEnvironments {
        doc /* Vanguard shall verify pinned container environments, execute isolated disposable verification runs, and compare candidate toolchain upgrades reproducibly. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Verification Environments";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-01'> EnvironmentIdentityValidation :> ReproducibleVerificationEnvironments {
        doc /* The environment validator shall verify pinned image digests, tool inventories, target platforms, and runtime support with corrective diagnostics. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Environment Identity Validation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-02'> EnvironmentHostMetadataCapture :> ReproducibleVerificationEnvironments {
        doc /* The environment validator shall capture local runtime versions, resolved image digests, host kernel metadata, and effective resource limits. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Environment Host Metadata";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-03'> DisposableOfflineContainerLaunch :> ReproducibleVerificationEnvironments {
        doc /* The container runner shall launch disposable non-privileged offline instances with read-only inputs, redirected caches, and zero host secrets. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Disposable Container Launch";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-04'> ContainerPolicyGuards :> ReproducibleVerificationEnvironments {
        doc /* The container runner shall reject recursive container launches, automatic image pulls, and silent native fallbacks under container policy. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Container Policy Guards";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-05'> ContainerExitAndCleanup :> ReproducibleVerificationEnvironments {
        doc /* The container runner shall propagate inner exits, classify runtime faults, retain partial diagnostics, and clean run-owned resources. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Container Exit and Cleanup";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-06'> EnvironmentUpgradeComparison :> ReproducibleVerificationEnvironments {
        doc /* The environment comparator shall diff rule verdicts, proof outcomes, coverage counts, duration, and memory across candidate images. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Environment Upgrade Comparison";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-07'> ProofRegressionAndLaneSummary :> ReproducibleVerificationEnvironments {
        doc /* The environment comparator shall classify proof regressions, verify rollback digests, and mark untested qualification lanes incomplete. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Proof Regression and Lane Summary";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-017-08'> DisposableWorkspaceStaging :> ReproducibleVerificationEnvironments {
        doc /* The environment stager shall verify input digests before disposable copies, preserve submodule metadata, and gate optional device access. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Disposable Workspace Staging";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018'> DefectEscapeAndRuleOwnership {
        doc /* Vanguard shall validate project-local defect escape records and audit machine-readable verification rule registries fail closed. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Defect Escape and Rule Ownership";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-01'> EscapeSchemaAndClassification :> DefectEscapeAndRuleOwnership {
        doc /* The escape registry shall validate versioned escape schemas, immutable offline evidence links, and distinct pre-release or post-release classifications. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Escape Schema and Classification";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-02'> EscapeLifecycleAndCauses :> DefectEscapeAndRuleOwnership {
        doc /* The escape registry shall enforce lifecycle transitions, cause taxonomy codes, disposition rationales, and recurrence reopening without premature closure. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Escape Lifecycle and Causes";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-03'> EscapeIntegrityRejection :> DefectEscapeAndRuleOwnership {
        doc /* The escape registry shall reject duplicate identifiers, unknown obligation references, missing evidence, and closure under ESC-UNKNOWN cause. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Escape Integrity Rejection";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-04'> RuleRegistrySchema :> DefectEscapeAndRuleOwnership {
        doc /* The rule registry shall store existing rule identifiers, owners, severity, applicability, implementation links, limitations, status, and origin. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Registry Schema";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-05'> RuleBidirectionalLinkAudit :> DefectEscapeAndRuleOwnership {
        doc /* The rule auditor shall verify bidirectional requirement, escape, and discovered fixture links while keeping identifier namespaces distinct. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Bidirectional Links";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-018-06'> RuleOwnershipAndLifecycleAudit :> DefectEscapeAndRuleOwnership {
        doc /* The rule auditor shall reject duplicate rule identifiers, unknown owners, invalid lifecycle transitions, and promoted rules lacking controls. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Ownership and Lifecycle";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019'> RuleEffectivenessAndHistory {
        doc /* Vanguard shall execute manifest-driven rule corpora, validate finding adjudications, recompute operational metrics, and govern rule promotions. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Effectiveness and History";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-01'> RuleCorpusExecution :> RuleEffectivenessAndHistory {
        doc /* The corpus runner shall execute isolated manifest fixtures by rule and profile while matching expected diagnostics and locations. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Corpus Execution";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-02'> RuleCorpusPairedControls :> RuleEffectivenessAndHistory {
        doc /* The corpus auditor shall verify paired negative controls alongside legitimate examples and reject missing, duplicate, undiscovered, or empty fixtures. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Rule Corpus Paired Controls";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-03'> FindingAdjudicationStore :> RuleEffectivenessAndHistory {
        doc /* The adjudication store shall classify reviewed findings with reviewer, evidence, version, and date while keeping unresolved items separate. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Finding Adjudication Store";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-04'> ImmutableAssuranceHistory :> RuleEffectivenessAndHistory {
        doc /* The history store shall keep run observations immutable, deduplicate identical imports, and reject conflicting records order independently. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Immutable Assurance History";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-05'> OperationalAssuranceMetrics :> RuleEffectivenessAndHistory {
        doc /* The metrics engine shall compute eleven operational measures with numerators, denominators, SI units, and explicit unavailable ratios. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Operational Assurance Metrics";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-06'> GovernedRulePromotion :> RuleEffectivenessAndHistory {
        doc /* The promotion evaluator shall gate rule enforcement on applicability, paired controls, measured cost, resolved false positives, and consumer evidence. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Governed Rule Promotion";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-019-07'> ExtendedRuleCorpusDetectors :> RuleEffectivenessAndHistory {
        doc /* The corpus runner shall evaluate extended static, hygiene, standards, and escape detectors on isolated fixtures. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Extended Rule Corpus Detectors";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020'> CrossProjectImpactAndAssuranceDebt {
        doc /* Vanguard shall compare pinned downstream consumers safely, compute advisory change impact, and audit owned assurance debt fail closed. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Cross-Project Impact and Assurance Debt";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-01'> ConsumerOverlaySnapshotExecution :> CrossProjectImpactAndAssuranceDebt {
        doc /* The portfolio runner shall validate opt-in consumer manifests, execute disposable overlay snapshots, and preserve consumer worktrees and gitlinks unchanged. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Consumer Overlay Snapshot Execution";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-02'> ConsumerFindingClassification :> CrossProjectImpactAndAssuranceDebt {
        doc /* The portfolio comparator shall classify pinned versus candidate findings, report unavailable consumers explicitly, and separate synthetic checks from operational metrics. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Consumer Finding Classification";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-03'> ChangeImpactMapping :> CrossProjectImpactAndAssuranceDebt {
        doc /* The impact analyser shall map repository diffs across models, code, proofs, tests, and consumers with explained dependency edges. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Change Impact Mapping";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-04'> AdvisoryImpactFallback :> CrossProjectImpactAndAssuranceDebt {
        doc /* The impact analyser shall keep selection advisory and fall back to all applicable gates on unresolved dependency edges. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Advisory Impact Fallback";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-05'> AssuranceDebtInventory :> CrossProjectImpactAndAssuranceDebt {
        doc /* The debt auditor shall inventory waivers, exclusions, assumptions, open escapes, advisory findings, and stale evidence while preserving existing formats. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Assurance Debt Inventory";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-020-06'> AssuranceDebtExpiryBlocking :> CrossProjectImpactAndAssuranceDebt {
        doc /* The debt auditor shall record owners, review dates, and dispositions while blocking readiness on expired mandatory exceptions without auto-renewal. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Assurance Debt Expiry Blocking";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021'> AutomaticIncidentEscalation {
        doc /* Vanguard shall classify verification omissions, manage incident escalation policies, reconcile investigation evidence, and score fresh-session activation fail closed. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Automatic Incident Escalation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-01'> IncidentTriggerRouting :> AutomaticIncidentEscalation {
        doc /* The routing policy shall classify suspected verification omissions, proof weaknesses, silent skips, and recurrences for immediate triage without escalating ordinary caught defects. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Trigger Routing";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-02'> IncidentStageAndBoundaryGuards :> AutomaticIncidentEscalation {
        doc /* The routing coordinator shall preserve read-only boundaries, prevent repeated active stage delegation, and block unverified closure or exposure claims. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Stage and Boundary Guards";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-03'> IncidentPolicyDriftDetection :> AutomaticIncidentEscalation {
        doc /* The adoption checker shall detect missing, stale, locally modified, duplicate, or malformed managed escalation blocks and missing coordinator skill files. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Policy Drift Detection";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-04'> IncidentPolicyAtomicInstall :> AutomaticIncidentEscalation {
        doc /* The policy installer shall preview diffs and apply managed escalation blocks atomically while preserving surrounding text, line endings, and root containment. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Policy Atomic Install";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-05'> IncidentFindingReconciliation :> AutomaticIncidentEscalation {
        doc /* The investigation validator shall reconcile every source finding identifier against dispositions, obligation catalogues, and explicit cross-project links. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Finding Reconciliation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-06'> IncidentClosureEvidence :> AutomaticIncidentEscalation {
        doc /* The closure validator shall enforce reproduction, regression, approval, reopening evidence, non-empty coverage, and rejection of closed ESC-UNKNOWN records. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Closure Evidence";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-07'> IncidentScenarioStaging :> AutomaticIncidentEscalation {
        doc /* The qualification runner shall load versioned behavioural scenarios and stage isolated disposable repositories without exposing assessor answers. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Scenario Staging";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-08'> IncidentActivationScoring :> AutomaticIncidentEscalation {
        doc /* The evaluator shall score offline observations against reviewed rubrics with strict precedence and restrict release qualification to canonical candidate campaigns. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Activation Scoring";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-09'> IncidentQualificationPolicy :> AutomaticIncidentEscalation {
        doc /* The qualification policy loader shall validate neutral trial matrices, closed policy bounds, and campaign manifest bindings independently of results. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Qualification Policy";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-10'> IncidentPrivacyBoundary :> AutomaticIncidentEscalation {
        doc /* Vanguard shall exclude conversational content from qualification inputs, diagnostics, and outputs while enforcing closed schemas and bounded observation enums. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Privacy Boundary";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-11'> IncidentOutputIntegrity :> AutomaticIncidentEscalation {
        doc /* The evaluator shall preserve every input file when output paths alias inputs and isolate run artefacts with atomic writes. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Output Integrity";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-12'> IncidentIdentityIndependence :> AutomaticIncidentEscalation {
        doc /* The evaluator shall verify the complete candidate snapshot and qualification inputs independently without relying on submitted results. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Identity Independence";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-021-13'> IncidentProfileIndependence :> AutomaticIncidentEscalation {
        doc /* The evaluator shall produce identical qualification decisions for equivalent observations with any valid or absent profile. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Incident Profile Independence";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-022'> LocalTaskCorpus {
        doc /* The local evaluation corpus shall define reproducible offline tasks for assistant qualification. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-01";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-022-01'> LocalTaskContract :> LocalTaskCorpus {
        doc /* Each task contract shall constrain input fields, output format, file access, resource limits and acceptance checks. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-01";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-022-02'> LocalTaskSeparation :> LocalTaskCorpus {
        doc /* The evaluation set shall exclude worked example inputs. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-01";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-022-03'> LocalTaskRegressions :> LocalTaskCorpus {
        doc /* The corpus shall retain invalid model replies for independent rejection tests. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-01";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-023'> LocalDispatch {
        doc /* The dispatcher shall run one bounded evaluation case against a configured inference endpoint. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-02";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-023-01'> LocalDiscovery :> LocalDispatch {
        doc /* The dispatcher shall reject unavailable or ambiguous model selections before inference. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-02";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-023-02'> LocalRequest :> LocalDispatch {
        doc /* The dispatcher shall restrict each prompt to the selected contract instruction and permitted inputs within the case budget. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-02";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-023-03'> LocalOutcome :> LocalDispatch {
        doc /* Each dispatcher result shall report model, token usage, elapsed milliseconds, finish reason and outcome. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-02";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-023-04'> LocalFailure :> LocalDispatch {
        doc /* The dispatcher shall distinguish timeouts, unavailable models and truncated completions. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-02";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-024'> LocalReview {
        doc /* The reviewer shall assess one dispatcher record against its embedded evaluation contract. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-03";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-024-01'> LocalEvidence :> LocalReview {
        doc /* The reviewer shall require four named evidence rows with exists, same_revision, passed and label fields, correct classifications and complete branch coverage. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-03";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-024-02'> LocalComment :> LocalReview {
        doc /* The reviewer shall reject missing descriptions, invalid parameter order and mismatched requirement tags. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-03";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-024-03'> LocalScope :> LocalReview {
        doc /* The reviewer shall restrict preview creation to the host target for the validated case. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-03";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-024-04'> LocalIsolation :> LocalReview {
        doc /* The reviewer shall confine each preview to a disposable Git worktree without changing the primary checkout. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-03";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-025'> LocalExperiments {
        doc /* The experiment suite shall record controlled comparisons for each supported local assistant setting. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-04";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-025-01'> LocalConditions :> LocalExperiments {
        doc /* The dispatcher shall restrict experiment requests to named controls, the evidence schema, separate examples and fixed validation feedback. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-04";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-025-02'> LocalSchedule :> LocalExperiments {
        doc /* The experiment runner shall alternate paired conditions for at least three repetitions per case after separate warm-ups. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-04";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-025-03'> LocalMeasurements :> LocalExperiments {
        doc /* The runner shall retain measurements, structural checks, semantic verdicts and unsupported controls with each configuration. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-04";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-026'> LocalSavings {
        doc /* The benchmark shall compare orchestrator delivery with local assistance for identical tasks. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-05";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-026-01'> LocalPairedReview :> LocalSavings {
        doc /* Each arm shall apply identical acceptance checks and charge all generation, review and fallback attempts. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-05";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-026-02'> LocalUsage :> LocalSavings {
        doc /* The benchmark shall report separate local and cloud tokens, elapsed time and reviewer effort per accepted task. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-05";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-026-03'> LocalComparison :> LocalSavings {
        doc /* The benchmark shall withhold savings claims for incomplete accounting, unmatched deliveries or zero acceptances. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-05";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027'> AssistantQualification {
        doc /* Vanguard tooling shall publish advisory eligibility by model profile and task without overriding repository assignments. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-01'> QualificationEvidence :> AssistantQualification {
        doc /* The evaluator shall require matching benchmark inputs and archived runner hashes, first-pass quality, positive measured cloud savings and bounded review time. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-02'> QualificationReplay :> AssistantQualification {
        doc /* The evaluator shall check successful and rejected proposals in isolation without changing the primary checkout. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-03'> QualificationOffline :> AssistantQualification {
        doc /* The evaluator shall demonstrate ordinary verification with the inference endpoint disconnected. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-04'> QualificationFallback :> AssistantQualification {
        doc /* The evaluator shall route unsupported or failed cases to the orchestrator. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-05'> BoundedImplementation :> AssistantQualification {
        doc /* The evaluator shall check bounded C++23 proposals against an exhaustive reference. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-06'> BoundedTests :> AssistantQualification {
        doc /* The evaluator shall require generated unit tests to detect every designated mutant and accept the reference. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-07'> BoundedCorrection :> AssistantQualification {
        doc /* The evaluator shall verify that each correction clears the specified Vanguard findings and preserves behaviour. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-027-08'> BoundedQualification :> AssistantQualification {
        doc /* The evaluator shall determine eligibility per model profile and coding task from paired costs and fresh trials. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-028'> AutomaticDelegation {
        doc /* Codex shall retain orchestration and integration authority for local proposals. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-028-01'> DelegationScope :> AutomaticDelegation {
        doc /* The router shall select one qualified endpoint per exact task and verify its model, profile, inputs and measured artefacts before dispatch. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-028-02'> DelegationReview :> AutomaticDelegation {
        doc /* The router shall require independent host checks and Codex review before returning a proposal. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-028-03'> DelegationFallback :> AutomaticDelegation {
        doc /* The router shall permit one local attempt and one independent Codex fallback before returning unresolved work to the orchestrator. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v1/README.md";
        }
    }

    requirement def <'REQ-VG-029'> WorkPackageDelegation {
        doc /* The router shall restrict parameterised delegation to qualified work package contracts. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-01'> PackageScope :> WorkPackageDelegation {
        doc /* The dispatcher shall accept only versioned package identifiers and bounded observation counters. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-02'> PackageReplay :> WorkPackageDelegation {
        doc /* The reviewer shall verify fixtures against the Vanguard history command and the VictoriOS parser in isolation. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-03'> CodecProbe :> WorkPackageDelegation {
        doc /* The probe shall expose decoded JSON values or parse diagnostics for bounded fixture lines. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-04'> PackageReview :> WorkPackageDelegation {
        doc /* The router shall require independent Codex review after host checks for each proposed fixture. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-05'> PackageBenchmark :> WorkPackageDelegation {
        doc /* The evaluator shall compare paired deliveries including independent reviews and fallback costs per package. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-06'> PackageEligibility :> WorkPackageDelegation {
        doc /* The evaluator shall require fresh unseen inputs and offline verification before enabling each package. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-07'> PackageRouting :> WorkPackageDelegation {
        doc /* The router shall withhold parameterised tasks when the evidence or runtime identity changes. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-029-08'> PackageAudit :> WorkPackageDelegation {
        doc /* The auditor shall reproduce package decisions from saved deliveries, controls and independent reviews without inference. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v2/README.md";
        }
    }

    requirement def <'REQ-VG-030'> HistoryBaseline {
        doc /* Vanguard shall preserve a reproducible Python assurance history baseline for the Warspite pilot. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-01";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-030-01'> HistoryCases :> HistoryBaseline {
        doc /* The baseline shall distinguish valid, empty, duplicate, conflicting, malformed and missing history inputs. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-01";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-030-02'> HistoryProcess :> HistoryBaseline {
        doc /* The baseline shall preserve exact standard output, standard error and exit status for each command invocation. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-01";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-030-03'> HistoryEffects :> HistoryBaseline {
        doc /* The baseline shall record history directory changes in disposable copies while protecting the original inputs. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-01";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-030-04'> HistoryMetrics :> HistoryBaseline {
        doc /* The baseline shall capture all eleven operational measures and report failures independently of command output. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-01";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-031'> HistoryPilot {
        doc /* The Warspite pilot shall reproduce the assurance history baseline. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-02";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-031-01'> HistoryIdentity :> HistoryPilot {
        doc /* The report shall collapse identical observations by trimmed identifier. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-02";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-031-02'> HistoryMeasures :> HistoryPilot {
        doc /* The report shall compute all eleven baseline measures with their availability states. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-02";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-031-03'> HistoryDiagnostics :> HistoryPilot {
        doc /* The report shall preserve the baseline diagnostics and exit status for each fixture. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-02";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-031-04'> HistoryAccess :> HistoryPilot {
        doc /* The launcher shall restrict the pilot to explicit read grants. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 1";
            clause = "VG-02";
            normType = "shall";
            uri = "data/assurance-history/v1/README.md";
        }
    }

    requirement def <'REQ-VG-032'> PortableGraph {
        doc /* The workbench shall export a versioned graph for offline exploration. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 3";
            clause = "VG-03";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-032-01'> PortableNodes :> PortableGraph {
        doc /* The export shall preserve each unique requirement identifier and source location. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 3";
            clause = "VG-03";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-032-02'> PortableEdges :> PortableGraph {
        doc /* The export shall type each parent, component, test and proof link. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 3";
            clause = "VG-03";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-032-03'> PortableOrder :> PortableGraph {
        doc /* The export shall order stable identifiers independently of input order. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 3";
            clause = "VG-03";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-032-04'> PortableGaps :> PortableGraph {
        doc /* The export shall retain unresolved endpoints for diagnosis. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 3";
            clause = "VG-03";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-033'> EvidenceReport {
        doc /* The workbench shall distinguish evidence declarations from recorded results. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-04";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-033-01'> EvidenceIdentity :> EvidenceReport {
        doc /* The workbench shall associate results with a requirement, evidence kind and declared path. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-04";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-033-02'> EvidenceCurrency :> EvidenceReport {
        doc /* The workbench shall classify evidence by revision before considering the result. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-04";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-033-03'> EvidenceMissing :> EvidenceReport {
        doc /* The workbench shall keep declarations without runs unconfirmed. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-04";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034'> TraceExplorer {
        doc /* The workbench shall present an offline navigable graph for the current workspace. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034-01'> TraceSearch :> TraceExplorer {
        doc /* The explorer shall find each exported identifier without truncation. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034-02'> TraceNeighbour :> TraceExplorer {
        doc /* The explorer shall retain all incident links during focus changes. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034-03'> TraceInference :> TraceExplorer {
        doc /* The explorer shall distinguish transitive impact from declared links. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034-04'> TraceResults :> TraceExplorer {
        doc /* The explorer shall display run revision and evidence state for each result. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-034-05'> PaneSizing :> TraceExplorer {
        doc /* The workbench shall support pointer and keyboard resizing of the explorer and source panes. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 5";
            clause = "VG-05";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-035'> ReferenceReplay {
        doc /* The reference runner shall calculate independent expected results for the migrated workflows. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-06";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-035-01'> ReferenceScores :> ReferenceReplay {
        doc /* The reference runner shall calculate scores from saved attempts. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-06";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-035-02'> ReferenceSamples :> ReferenceReplay {
        doc /* The reference runner shall compare cycle ratios against the prior report. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-06";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-035-03'> ReferenceGeo :> ReferenceReplay {
        doc /* The reference runner shall preserve feature identifiers across each grid edge split. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-06";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-035-04'> ReferenceTotals :> ReferenceReplay {
        doc /* The reference runner shall compare conformance counts with archived totals. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-06";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-036'> NativeHistory {
        doc /* The launcher shall execute the assurance report through the standalone runtime. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-07";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-036-01'> NativeAccess :> NativeHistory {
        doc /* The launcher shall grant only the named host operations. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-07";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-036-02'> NativeErrors :> NativeHistory {
        doc /* The launcher shall preserve errors across the native transport. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-07";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-037'> EvidenceDecision {
        doc /* The verification decision shall depend on current recorded evidence. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-08";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-037-01'> EvidenceAbsent :> EvidenceDecision {
        doc /* The decision shall reject absent evidence. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-08";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-037-02'> EvidenceFailed :> EvidenceDecision {
        doc /* The decision shall reject unsuccessful results. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-08";
            normType = "shall";
            uri = "PLAN.md";
        }
    }

    requirement def <'REQ-VG-038'> ProjectMap {
        doc /* The project map shall distinguish target dependencies from captured runs. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-09";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-038-01'> ProjectModels :> ProjectMap {
        doc /* The exporter shall bind each project to a named model package. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-09";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-038-02'> ProjectLinks :> ProjectMap {
        doc /* The exporter shall preserve each directed relationship in the architecture diagram. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-09";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-038-03'> ProjectGaps :> ProjectMap {
        doc /* The exporter shall expose missing run evidence for each unsupported relationship. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-09";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-038-04'> ProjectChecks :> ProjectMap {
        doc /* The exporter shall bind each displayed check to its recorded revision. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 6";
            clause = "VG-09";
            normType = "shall";
            uri = "data/workbench/v1/README.md";
        }
    }

    requirement def <'REQ-VG-039'> DevelopmentContracts {
        doc /* Development delegation shall restrict proposals to independently verified project test cases. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-01'> DevelopmentScope :> DevelopmentContracts {
        doc /* The host shall accept only bounded typed inputs for registered project contracts. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-02'> DevelopmentOracle :> DevelopmentContracts {
        doc /* The host shall match proposed expectations against independent rules and project implementations before rendering tests. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-03'> DevelopmentInference :> DevelopmentContracts {
        doc /* Each local attempt shall use the pinned model, public inputs, generation limits and independent Codex review. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-04'> DevelopmentPolicy :> DevelopmentContracts {
        doc /* The router shall select only an approved provider with current evidence and matching tool identities. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-05'> DevelopmentQualification :> DevelopmentContracts {
        doc /* Each model shall pass paired measurements, disjoint trials, adverse controls and offline verification for each approved package. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-06'> DevelopmentReplay :> DevelopmentContracts {
        doc /* The auditor shall replay recorded verdicts and recompute package eligibility before approval. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-039-07'> DevelopmentRouting :> DevelopmentContracts {
        doc /* The router shall allow one local development proposal and one independently checked Codex fallback per request. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v3/README.md";
        }
    }

    requirement def <'REQ-VG-040'> CompilerContracts {
        doc /* Compiler delegation shall restrict proposals to independently checked synthetic tasks. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-01'> CompilerScope :> CompilerContracts {
        doc /* The router shall reject compiler inputs outside the named synthetic domains. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-02'> CompilerFixtures :> CompilerContracts {
        doc /* The host shall generate bounded compiler fixtures from validated selections and reject incorrect answers. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-03'> CompilerChecks :> CompilerContracts {
        doc /* The host shall check positive and negative compiler fixtures with two independent C++23 compilers. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-04'> CompilerAttempts :> CompilerContracts {
        doc /* Each valid proposal shall receive independent semantic review within sixty seconds. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-05'> CompilerEvidence :> CompilerContracts {
        doc /* The router shall bind compiler approvals to the measured policy, evidence, tool identities and model profiles. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-06'> CompilerMeasurement :> CompilerContracts {
        doc /* The benchmark shall charge generation, review and fallback for each paired delivery. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-07'> CompilerReplay :> CompilerContracts {
        doc /* The auditor shall reproduce approvals from paired records, separate trials and disconnected verification. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-040-08'> CompilerRouting :> CompilerContracts {
        doc /* The router shall restrict compiler requests to one approved local attempt and one reviewed Codex fallback. */
        @NormativeRef {
            'standard' = "JNUK-AI delivery plan";
            volume = "Phase 0";
            clause = "LA-06";
            normType = "shall";
            uri = "data/local-agent/v4/README.md";
        }
    }

    requirement def <'REQ-VG-041'> PortBindings {
        doc /* Vanguard shall check port names, types and connections in composition blocks. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Architecture Isolation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-042'> SourceCoverage {
        doc /* Vanguard shall detect source entry points outside configured checks. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Source Coverage";
            normType = "shall";
            uri = "rules/CODING_STANDARDS.md";
        }
    }
}
