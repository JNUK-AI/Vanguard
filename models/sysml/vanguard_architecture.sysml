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
            Uses bounded parallel worker pools (workers) with synchronised logging.
            Enforces SMT, BMC, and TLA+ specification hygiene plus traced header linkage.
            In per-requirement mode, matches each obligation to its declared scope and records
            replayable queries for counterexamples, reachable witnesses, and faulty variants. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def StyleAndQualityGateRunner {
        doc /* Executes formatting, parallel Clang AST Doxygen, ASD-STE100, British English, SI unit, parallel gcov coverage, parallel per-TU sanitiser, disjoint libFuzzer, and DAG gates. */
        port reportOut : VerificationReportPort;
    }

    part def TestMatrixRunner {
        doc /* Executes domain-profile testing gates, ten standard-library drivers including cpp_coverage and gate-isolated cpp_sanitisers (sanitisers_<gid>), resource budgets, and executed-test closure across all disciplines. */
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
        doc /* Validates vanguard.toml against the manifest schema, supports opt-in --reuse-verified-matrix in sysml-verify, and dispatches fail-closed verification subcommands. */
        port reportIn : VerificationReportPort;
    }

    part def ReleaseAssuranceEvaluator {
        doc /* Reconciles matrix plans, typed evidence, provenance digests, and run manifests before authorising release bundles or cached test_matrix_report.json reuse. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def EnvironmentVerifier {
        doc /* Validates pinned container image digests, tool inventories, target platforms, and runtime metadata. */
        port reportOut : VerificationReportPort;
    }

    part def ContainerRunner {
        doc /* Stages verified disposable workspaces and executes offline non-privileged container runs. */
        port reportIn : VerificationReportPort;
        port reportOut : VerificationReportPort;
    }

    part def EscapeRegistryAuditor {
        doc /* Validates project-local defect escape records, lifecycle transitions, cause codes, and offline evidence links. */
        port reportOut : VerificationReportPort;
    }

    part def RuleOwnershipAuditor {
        doc /* Audits machine-readable rule ownership, namespace disjointness, bidirectional links, and promoted rule controls. */
        port reportOut : VerificationReportPort;
    }

    part def RuleCorpusRunner {
        doc /* Executes isolated manifest-driven rule corpus fixtures, matches expected diagnostics, and audits finding adjudications. */
        port reportOut : VerificationReportPort;
    }

    part def AssuranceHistoryEngine {
        doc /* Stores immutable run observations, recomputes eleven operational assurance measures, and gates rule promotions. */
        port reportOut : VerificationReportPort;
    }

    part def PortfolioComparisonRunner {
        doc /* Executes disposable pinned-versus-candidate consumer overlays while preserving consumer worktrees and gitlinks. */
        port reportOut : VerificationReportPort;
    }

    part def ChangeImpactAnalyser {
        doc /* Maps repository diffs across models, code, proofs, tests, and consumers with advisory full-gate fallback. */
        port reportOut : VerificationReportPort;
    }

    part def AssuranceDebtAuditor {
        doc /* Inventories owned waivers, exclusions, assumptions, escapes, and stale evidence while blocking expired mandatory exceptions. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentRoutingEngine {
        doc /* Classifies verification omissions, preserves read-only boundaries, and guards incident stage handoffs. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentPolicyManager {
        doc /* Detects managed escalation block drift and applies atomic guide updates inside the project root. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentReconciler {
        doc /* Reconciles investigation finding registers against escape records, obligation catalogues, and closure evidence. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentQualificationRunner {
        doc /* Stages isolated behavioural scenarios and scores fresh-session incident activation trials fail closed. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentQualificationPolicy {
        doc /* Validates neutral trial matrices, campaign manifest bindings, and independent candidate provenance digests. */
        port reportOut : VerificationReportPort;
    }

    part def IncidentQualificationEvidence {
        doc /* Enforces closed schemas, transcript-free privacy boundaries, safe diagnostics, and input-preserving atomic writes. */
        port reportOut : VerificationReportPort;
    }

    action def RunSysmlVerifyPipeline {
        doc /* Executes toolchain, model, ABI, traceability, orphan, proof-hygiene, proof, proof-closure, test-matrix, and quality stages. */
    }

    part def ModuleDagSpec {
        doc /* Allowed intra-package Python import edges for the Vanguard module DAG. */
        attribute abiDeps : String = "config, sysml";
        attribute adjudicationDeps : String = "config, rule_registry";
        attribute assurance_driversDeps : String = "config, mutation_control, test_matrix_runtime";
        attribute assurance_historyDeps : String = "adjudication, config, escape_registry, evidence_identity, rule_registry";
        attribute assurance_debtDeps : String = "config, escape_registry, evidence_identity, rule_registry, traceability";
        attribute change_impactDeps : String = "config, dag_check, sysml, traceability, traceability_granularity";
        attribute mutation_controlDeps : String = "config";
        attribute clang_astDeps : String = "ast_cache, libclang_abi";
        attribute cliDeps : String = "abi, ctest_evidence, assurance_debt, assurance_history, code_standards, commit_report, config, consumer_portfolio, coverage_check, dag_check, doxygen_check, environment_identity, environment_runner, escape_registry, evidence_identity, evidence_schema, format_check, hooks, incident_eval, incident_policy, incident_reconcile, project_init, proof_hygiene, proofs, release_assurance, rule_corpus, rule_registry, sanitisers_check, ste100_check, sysml, test_matrix, toolchain, traceability, workbench_server";
        attribute code_standardsDeps : String = "clang_ast, code_standards_const, code_standards_misra, config, cpp_parser";
        attribute code_standards_constDeps : String = "";
        attribute code_standards_misraDeps : String = "clang_ast, code_standards_const, cpp_parser, misra_extra";
        attribute commit_reportDeps : String = "commit_report_scaffold, commit_report_validate, config";
        attribute commit_report_scaffoldDeps : String = "commit_report_validate, config";
        attribute commit_report_validateDeps : String = "config, ste100_check";
        attribute ctest_evidenceDeps : String = "config, test_matrix_runtime";
        attribute object_evidenceDeps : String = "";
        attribute configDeps : String = "config_schema";
        attribute config_schemaDeps : String = "config_schema_tables";
        attribute config_schema_tablesDeps : String = "";
        attribute consumer_portfolioDeps : String = "config, environment_runner, evidence_identity, rule_registry";
        attribute evidence_identityDeps : String = "config, ctest_evidence, test_matrix_runtime";
        attribute ast_cacheDeps : String = "";
        attribute build_cacheDeps : String = "";
        attribute evidence_schemaDeps : String = "config, coverage_check";
        attribute coverage_checkDeps : String = "build_cache, config";
        attribute cpp_parserDeps : String = "";
        attribute dag_checkDeps : String = "config";
        attribute doxygen_checkDeps : String = "ast_cache, config";
        attribute environment_compareDeps : String = "config, environment_identity, evidence_identity";
        attribute environment_identityDeps : String = "config, toolchain";
        attribute environment_runnerDeps : String = "config, environment_identity, environment_workspace, test_matrix_runtime";
        attribute environment_workspaceDeps : String = "config, evidence_identity, test_matrix_runtime";
        attribute escape_registryDeps : String = "config, evidence_identity";
        attribute format_checkDeps : String = "config";
        attribute hooksDeps : String = "config";
        attribute incident_routingDeps : String = "";
        attribute incident_policyDeps : String = "config";
        attribute incident_reconcileDeps : String = "config, escape_registry";
        attribute incident_evalDeps : String = "config, incident_eval_evidence, incident_eval_policy, incident_routing";
        attribute incident_eval_evidenceDeps : String = "";
        attribute incident_eval_policyDeps : String = "config, evidence_identity, incident_eval_evidence, incident_routing";
        attribute libclang_abiDeps : String = "";
        attribute libclang_astDeps : String = "libclang_abi, libclang_rules";
        attribute libclang_rulesDeps : String = "libclang_abi";
        attribute misra_extraDeps : String = "cpp_parser";
        attribute project_initDeps : String = "config, config_schema, hooks, project_init_templates";
        attribute project_init_templatesDeps : String = "config";
        attribute proof_cacheDeps : String = "config";
        attribute proof_hygieneDeps : String = "config, proofs, smt_hygiene";
        attribute proofsDeps : String = "config, proof_cache, toolchain";
        attribute python_coverageDeps : String = "";
        attribute release_assuranceDeps : String = "config, evidence_identity, evidence_schema, test_matrix, test_matrix_runtime";
        attribute rule_corpusDeps : String = "adjudication, code_standards, code_standards_misra, config, config_schema, cpp_parser, escape_registry, libclang_ast, misra_extra, proof_hygiene, rule_registry, sanitisers_check, smt_hygiene, test_matrix, test_matrix_runtime, traceability";
        attribute rule_promotionDeps : String = "assurance_history, config, rule_corpus, rule_registry";
        attribute rule_registryDeps : String = "config, escape_registry";
        attribute sanitisers_checkDeps : String = "build_cache, config";
        attribute smt_hygieneDeps : String = "config, proofs";
        attribute ste100_checkDeps : String = "config, ste100_prose, ste100_uk_si";
        attribute ste100_proseDeps : String = "config, ste100_uk_si";
        attribute ste100_uk_siDeps : String = "";
        attribute svg_accessibilityDeps : String = "config, test_matrix_runtime";
        attribute sysmlDeps : String = "config, toolchain";
        attribute test_matrixDeps : String = "assurance_drivers, ctest_evidence, config, evidence_identity, svg_accessibility, test_matrix_audit, test_matrix_drivers, test_matrix_runtime";
        attribute test_matrix_auditDeps : String = "config, ste100_check, test_matrix_runtime";
        attribute test_matrix_driversDeps : String = "config, coverage_check, test_matrix_runtime";
        attribute test_matrix_runtimeDeps : String = "config";
        attribute toolchainDeps : String = "config";
        attribute traceabilityDeps : String = "config, sysml, test_matrix, traceability_audit, traceability_granularity";
        attribute traceability_auditDeps : String = "config, sysml, traceability_granularity";
        attribute traceability_granularityDeps : String = "config, ste100_check, sysml";
        attribute workbench_apiDeps : String = "config, workbench_editor, workbench_evidence, workbench_export, workbench_trace, workbench_validate";
        attribute workbench_editorDeps : String = "config, sysml, workbench_model";
        attribute workbench_evidenceDeps : String = "";
        attribute workbench_exportDeps : String = "config, workbench_model";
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
        part releaseAssuranceEvaluator : ReleaseAssuranceEvaluator;
        part environmentVerifier : EnvironmentVerifier;
        part containerRunner : ContainerRunner;
        part escapeRegistryAuditor : EscapeRegistryAuditor;
        part ruleOwnershipAuditor : RuleOwnershipAuditor;
        part ruleCorpusRunner : RuleCorpusRunner;
        part assuranceHistoryEngine : AssuranceHistoryEngine;
        part portfolioComparisonRunner : PortfolioComparisonRunner;
        part changeImpactAnalyser : ChangeImpactAnalyser;
        part assuranceDebtAuditor : AssuranceDebtAuditor;
        part incidentRoutingEngine : IncidentRoutingEngine;
        part incidentPolicyManager : IncidentPolicyManager;
        part incidentReconciler : IncidentReconciler;
        part incidentQualificationRunner : IncidentQualificationRunner;
        part incidentQualificationPolicy : IncidentQualificationPolicy;
        part incidentQualificationEvidence : IncidentQualificationEvidence;
        part workbenchEditorEngine : WorkbenchEditorEngine;
        part workbenchHttpServer : WorkbenchHttpServer;
        part workbenchFrontendUi : WorkbenchFrontendUi;
        part cliDispatcher : CliDispatcher;
        action pipeline : RunSysmlVerifyPipeline;
    }

    part vanguardInstance : VanguardSuite;
}
