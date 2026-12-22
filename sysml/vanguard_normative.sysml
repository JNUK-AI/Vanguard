package VanguardNormative {
    doc /* Shared metadata definitions for normative citations and formal verification traceability. */

    item def NormativeSpecification {
        doc /* External normative standard or specification governing project requirements. */
        attribute identifier : ScalarValues::String;
        attribute title : ScalarValues::String;
        attribute version : ScalarValues::String;
        attribute uri : ScalarValues::String;
    }

    metadata def NormativeRef {
        doc /* Normative standard, volume, clause, and keyword attached to a requirement. */
        attribute spec_name : ScalarValues::String;
        attribute 'standard' : ScalarValues::String;
        attribute volume : ScalarValues::String;
        attribute clause : ScalarValues::String;
        attribute normType : ScalarValues::String;
        attribute uri : ScalarValues::String;
    }

    metadata def VerificationTrace {
        doc /* Machine-readable link from a requirement to component, proofs, and runtime tests. */
        attribute requirementId : ScalarValues::String;
        attribute parentRequirementId : ScalarValues::String[0..1];
        attribute subsystem : ScalarValues::String;
        attribute status : ScalarValues::String;
        attribute targetPhase : ScalarValues::String;
        attribute component : ScalarValues::String;
        attribute proofScope : ScalarValues::String[0..1];
        attribute smtProof : ScalarValues::String[0..1];
        attribute bmcProof : ScalarValues::String[0..1];
        attribute tlaModel : ScalarValues::String[0..1];
        attribute runtimeTest : ScalarValues::String[0..1];
        attribute testCategories : ScalarValues::String[0..1];
        attribute testTargets : ScalarValues::String[0..1];
    }
}
