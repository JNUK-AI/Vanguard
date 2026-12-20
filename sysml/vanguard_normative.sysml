package VanguardNormative {
    doc /* Shared metadata definitions for normative citations and formal verification traceability. */
    private import ScalarValues::*;

    item def NormativeSpecification {
        doc /* External normative standard or specification governing project requirements. */
        attribute identifier : String;
        attribute title : String;
        attribute version : String;
        attribute uri : String;
    }

    metadata def NormativeRef {
        doc /* Normative standard, volume, clause, and keyword attached to a requirement. */
        attribute spec_name : String;
        attribute 'standard' : String;
        attribute volume : String;
        attribute clause : String;
        attribute normType : String;
        attribute uri : String;
    }

    metadata def VerificationTrace {
        doc /* Machine-readable link from a requirement to component, proofs, and runtime tests. */
        attribute requirementId : String;
        attribute subsystem : String;
        attribute status : String;
        attribute targetPhase : String;
        attribute component : String;
        attribute smtProof : String;
        attribute bmcProof : String;
        attribute tlaModel : String;
        attribute runtimeTest : String;
    }
}
