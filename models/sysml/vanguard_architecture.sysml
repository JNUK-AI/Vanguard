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
            Enforces BMC harness hygiene, traced header linkage, and TLA+ specification hygiene.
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

    part def CliDispatcher {
        doc /* Loads vanguard.toml and dispatches fail-closed verification subcommands. */
        port reportIn : VerificationReportPort;
    }

    action def RunSysmlVerifyPipeline {
        doc /* Executes toolchain, model, ABI, traceability, granularity, orphan, formal proof, test-matrix, and closure stages. */
    }

    part def VanguardSuite {
        doc /* Top-level Vanguard self-hosting verification suite assembly. */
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
        part cliDispatcher : CliDispatcher;
        action pipeline : RunSysmlVerifyPipeline;
    }

    part vanguardInstance : VanguardSuite;
}
