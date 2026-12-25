---- MODULE VanguardGatePipeline ----
EXTENDS Naturals

Stages == {
    "INIT",
    "TOOLCHAIN",
    "SYSML",
    "ABI",
    "TRACEABILITY",
    "ORPHAN",
    "PROOF_HYGIENE",
    "SMT",
    "TLA",
    "BMC",
    "PROOF_CLOSURE",
    "TEST_MATRIX",
    "QUALITY_GATES",
    "PASS",
    "FAIL"
}

VARIABLES
    stage,
    toolchain_ok,
    sysml_ok,
    abi_ok,
    trace_ok,
    orphan_ok,
    hygiene_ok,
    smt_ok,
    tla_ok,
    bmc_ok,
    proof_closure_ok,
    test_matrix_ok,
    quality_gates_ok,
    failed_seen

vars == <<
    stage,
    toolchain_ok,
    sysml_ok,
    abi_ok,
    trace_ok,
    orphan_ok,
    hygiene_ok,
    smt_ok,
    tla_ok,
    bmc_ok,
    proof_closure_ok,
    test_matrix_ok,
    quality_gates_ok,
    failed_seen
>>

Init ==
    /\ stage = "INIT"
    /\ toolchain_ok = FALSE
    /\ sysml_ok = FALSE
    /\ abi_ok = FALSE
    /\ trace_ok = FALSE
    /\ orphan_ok = FALSE
    /\ hygiene_ok = FALSE
    /\ smt_ok = FALSE
    /\ tla_ok = FALSE
    /\ bmc_ok = FALSE
    /\ proof_closure_ok = FALSE
    /\ test_matrix_ok = FALSE
    /\ quality_gates_ok = FALSE
    /\ failed_seen = FALSE

Start ==
    /\ stage = "INIT"
    /\ stage' = "TOOLCHAIN"
    /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>

FailNow ==
    /\ stage' = "FAIL"
    /\ failed_seen' = TRUE
    /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok>>

StepToolchain ==
    /\ stage = "TOOLCHAIN"
    /\ \/ /\ stage' = "SYSML"
          /\ toolchain_ok' = TRUE
          /\ UNCHANGED <<sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED toolchain_ok

StepSysml ==
    /\ stage = "SYSML"
    /\ \/ /\ stage' = "ABI"
          /\ sysml_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED sysml_ok

StepAbi ==
    /\ stage = "ABI"
    /\ \/ /\ stage' = "TRACEABILITY"
          /\ abi_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED abi_ok

StepTrace ==
    /\ stage = "TRACEABILITY"
    /\ \/ /\ stage' = "ORPHAN"
          /\ trace_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED trace_ok

StepOrphan ==
    /\ stage = "ORPHAN"
    /\ \/ /\ stage' = "PROOF_HYGIENE"
          /\ orphan_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED orphan_ok

StepProofHygiene ==
    /\ stage = "PROOF_HYGIENE"
    /\ \/ /\ stage' = "SMT"
          /\ hygiene_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED hygiene_ok

StepSmt ==
    /\ stage = "SMT"
    /\ \/ /\ stage' = "TLA"
          /\ smt_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED smt_ok

StepTla ==
    /\ stage = "TLA"
    /\ \/ /\ stage' = "BMC"
          /\ tla_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, bmc_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED tla_ok

StepBmc ==
    /\ stage = "BMC"
    /\ \/ /\ stage' = "PROOF_CLOSURE"
          /\ bmc_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, proof_closure_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED bmc_ok

StepProofClosure ==
    /\ stage = "PROOF_CLOSURE"
    /\ \/ /\ stage' = "TEST_MATRIX"
          /\ proof_closure_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED proof_closure_ok

StepTestMatrix ==
    /\ stage = "TEST_MATRIX"
    /\ \/ /\ stage' = "QUALITY_GATES"
          /\ test_matrix_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, quality_gates_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED test_matrix_ok

StepQualityGates ==
    /\ stage = "QUALITY_GATES"
    /\ \/ /\ stage' = "PASS"
          /\ quality_gates_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, hygiene_ok, smt_ok, tla_ok, bmc_ok, proof_closure_ok, test_matrix_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED quality_gates_ok

Terminal ==
    /\ stage \in {"PASS", "FAIL"}
    /\ UNCHANGED vars

Next ==
    \/ Start
    \/ StepToolchain
    \/ StepSysml
    \/ StepAbi
    \/ StepTrace
    \/ StepOrphan
    \/ StepProofHygiene
    \/ StepSmt
    \/ StepTla
    \/ StepBmc
    \/ StepProofClosure
    \/ StepTestMatrix
    \/ StepQualityGates
    \/ Terminal

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

TypeOK ==
    /\ stage \in Stages
    /\ toolchain_ok \in BOOLEAN
    /\ sysml_ok \in BOOLEAN
    /\ abi_ok \in BOOLEAN
    /\ trace_ok \in BOOLEAN
    /\ orphan_ok \in BOOLEAN
    /\ hygiene_ok \in BOOLEAN
    /\ smt_ok \in BOOLEAN
    /\ tla_ok \in BOOLEAN
    /\ bmc_ok \in BOOLEAN
    /\ proof_closure_ok \in BOOLEAN
    /\ test_matrix_ok \in BOOLEAN
    /\ quality_gates_ok \in BOOLEAN
    /\ failed_seen \in BOOLEAN

SoundPassInvariant ==
    stage = "PASS" =>
        /\ toolchain_ok
        /\ sysml_ok
        /\ abi_ok
        /\ trace_ok
        /\ orphan_ok
        /\ hygiene_ok
        /\ smt_ok
        /\ tla_ok
        /\ bmc_ok
        /\ proof_closure_ok
        /\ test_matrix_ok
        /\ quality_gates_ok
        /\ ~failed_seen

FailClosedInvariant ==
    failed_seen => stage /= "PASS"

Termination == <>(stage \in {"PASS", "FAIL"})
====
