package VanguardArchitecture {
    doc /* Structural architecture and execution pipeline for the Vanguard verification suite. */

    port def VerificationReportPort {
        doc /* Port carrying pass or fail verification verdicts between pipeline stages. */
    }

    part def ToolchainVerifier {
        doc /* Verifies pinned tool digests and exact versions from toolchain.lock. */
        port reportOut : VerificationReportPort;
    }

    part def SysmlValidator {
        doc /* Validates SysML v2 models, direct doc blocks, wired definitions, and hygiene. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def TraceabilityAuditor {
        doc /* Audits normative references, verification traces, requirement granularity, zero-orphan code coverage, and compiled GoogleTest links. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def AbiRefinementChecker {
        doc /* Compares declarative SysML integer specifications with C++ ABI declarations. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def ProofOrchestrator {
        doc /* Runs Z3 SMT proofs, TLA+ model checks, and ESBMC harnesses with vacuity probes.
            Enforces SMT, BMC, and TLA+ specification hygiene plus traced header linkage.
            In per-requirement mode, matches each obligation to its declared scope and records
            replayable queries for counterexamples, reachable witnesses, and faulty variants. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def StyleAndQualityGateRunner {
        doc /* Executes formatting, Doxygen AST, ASD-STE100, British English, metric SI unit, coverage, sanitiser, and DAG gates. */
        port reportOut : VerificationReportPort;
    }

    part def TestMatrixRunner {
        doc /* Executes domain-profile testing gates, ten standard-library drivers including cpp_coverage and cpp_sanitisers, resource budgets, and executed-test closure across all disciplines. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def CommitReportGate {
        doc /* Classifies commit changes, validates scientific engineering reports, and generates diff visualisations. */
        port reportOut : VerificationReportPort;
    }

    part def CodeStandardsChecker {
        doc /* Enforces Clean Code metrics and MISRA C++:2023 static rules with explicit C++23 feature exemptions. */
        port reportOut : VerificationReportPort;
    }

    part def ProjectBootstrapper {
        doc /* Scaffolds new C++23 and Python repositories with shared Vanguard development standards and templates. */
        port reportOut : VerificationReportPort;
    }

    part def HookManager {
        doc /* Loads optional project-local Python hooks, resolves manifest hook policies, and installs Git hook templates. */
        port reportOut : VerificationReportPort;
    }

    part def WorkbenchModelEngine {
        doc /* Parses SysML v2 models, dependency edges, and read-only source satisfies annotations into cached workspace snapshots. */
        port reportOut : VerificationReportPort;
    }

    part def WorkbenchEditorEngine {
        doc /* Applies formatting-preserving SysML v2 edits, atomic multi-file writes, diff previews, and live candidate validation. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def WorkbenchHttpServer {
        doc /* Serves offline static assets and local loopback JSON HTTP endpoints with session token, host, security header, and 4 MB body guards. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def WorkbenchFrontendUi {
        doc /* Renders offline browser views for architecture, dependency, requirement, traceability, source inspection, and SysML v2 editing. */
        port reportOut : VerificationReportPort;
    }

    part def CliDispatcher {
        doc /* Validates vanguard.toml against the manifest schema and dispatches fail-closed verification subcommands. */
        port reportIn : VerificationReportPort;
    }

    action def RunSysmlVerifyPipeline {
        doc /* Executes toolchain, model, ABI, traceability, orphan, proof-hygiene, proof, proof-closure, test-matrix, and quality stages. */
    }

    part def ModuleDagSpec {
        doc /* Allowed intra-package Python import edges for the Vanguard module DAG. */
        attribute abiDeps : String = "config, sysml";
        attribute assurance_driversDeps : String = "config, test_matrix_runtime";
        attribute clang_astDeps : String = "libclang_abi";
        attribute cliDeps : String = "abi, code_standards, commit_report, config, coverage_check, dag_check, doxygen_check, format_check, hooks, project_init, proof_hygiene, proofs, release_assurance, sanitisers_check, ste100_check, sysml, test_matrix, toolchain, traceability, workbench_server";
        attribute code_standardsDeps : String = "clang_ast, code_standards_const, code_standards_misra, config, cpp_parser";
        attribute code_standards_constDeps : String = "";
        attribute code_standards_misraDeps : String = "clang_ast, code_standards_const, cpp_parser, misra_extra";
        attribute commit_reportDeps : String = "commit_report_scaffold, commit_report_validate, config";
        attribute commit_report_scaffoldDeps : String = "commit_report_validate, config";
        attribute commit_report_validateDeps : String = "config, ste100_check";
        attribute configDeps : String = "config_schema";
        attribute config_schemaDeps : String = "";
        attribute coverage_checkDeps : String = "config";
        attribute cpp_parserDeps : String = "";
        attribute dag_checkDeps : String = "config";
        attribute doxygen_checkDeps : String = "config";
        attribute format_checkDeps : String = "config";
        attribute hooksDeps : String = "config";
        attribute libclang_abiDeps : String = "";
        attribute libclang_astDeps : String = "libclang_abi, libclang_rules";
        attribute libclang_rulesDeps : String = "libclang_abi";
        attribute misra_extraDeps : String = "cpp_parser";
        attribute project_initDeps : String = "config, config_schema, hooks, project_init_templates";
        attribute project_init_templatesDeps : String = "config";
        attribute proof_hygieneDeps : String = "config, proofs, smt_hygiene";
        attribute proofsDeps : String = "config, toolchain";
        attribute python_coverageDeps : String = "";
        attribute release_assuranceDeps : String = "config, test_matrix_runtime";
        attribute sanitisers_checkDeps : String = "config";
        attribute smt_hygieneDeps : String = "config, proofs";
        attribute ste100_checkDeps : String = "config, ste100_prose, ste100_uk_si";
        attribute ste100_proseDeps : String = "config, ste100_uk_si";
        attribute ste100_uk_siDeps : String = "";
        attribute svg_accessibilityDeps : String = "config, test_matrix_runtime";
        attribute sysmlDeps : String = "config, toolchain";
        attribute test_matrixDeps : String = "assurance_drivers, config, svg_accessibility, test_matrix_audit, test_matrix_drivers, test_matrix_runtime";
        attribute test_matrix_auditDeps : String = "config, ste100_check, test_matrix_runtime";
        attribute test_matrix_driversDeps : String = "config, coverage_check, test_matrix_runtime";
        attribute test_matrix_runtimeDeps : String = "config";
        attribute toolchainDeps : String = "config";
        attribute traceabilityDeps : String = "config, sysml, test_matrix, traceability_audit, traceability_granularity";
        attribute traceability_auditDeps : String = "config, sysml, traceability_granularity";
        attribute traceability_granularityDeps : String = "config, ste100_check, sysml";
        attribute workbench_apiDeps : String = "config, workbench_editor, workbench_model, workbench_trace, workbench_validate";
        attribute workbench_editorDeps : String = "config, sysml, workbench_model";
        attribute workbench_modelDeps : String = "config, dag_check, sysml, traceability_granularity";
        attribute workbench_serverDeps : String = "config, workbench_api, workbench_model";
        attribute workbench_traceDeps : String = "config, sysml, traceability, traceability_audit, traceability_granularity, workbench_model";
        attribute workbench_validateDeps : String = "config, dag_check, ste100_check, sysml, toolchain, traceability, traceability_granularity, workbench_editor, workbench_model, workbench_trace";
    }

    part def VanguardSuite {
        doc /* Top-level Vanguard self-hosting verification suite assembly. */
        part moduleDagSpec : ModuleDagSpec;
        part toolchainVerifier : ToolchainVerifier;
        part sysmlValidator : SysmlValidator;
        part traceabilityAuditor : TraceabilityAuditor;
        part abiChecker : AbiRefinementChecker;
        part proofOrchestrator : ProofOrchestrator;
        part testMatrixRunner : TestMatrixRunner;
        part commitReportGate : CommitReportGate;
        part codeStandardsChecker : CodeStandardsChecker;
        part projectBootstrapper : ProjectBootstrapper;
        part qualityRunner : StyleAndQualityGateRunner;
        part hookManager : HookManager;
        part workbenchModelEngine : WorkbenchModelEngine;
        part workbenchEditorEngine : WorkbenchEditorEngine;
        part workbenchHttpServer : WorkbenchHttpServer;
        part workbenchFrontendUi : WorkbenchFrontendUi;
        part cliDispatcher : CliDispatcher;
        action pipeline : RunSysmlVerifyPipeline;
    }

    part vanguardInstance : VanguardSuite;
}
