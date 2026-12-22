---- MODULE VanguardGatePipeline ----
EXTENDS Naturals

Stages == {
    "INIT",
    "TOOLCHAIN",
    "SYSML",
    "ABI",
    "TRACEABILITY",
    "ORPHAN",
    "SMT",
    "TLA",
    "BMC",
    "TEST_MATRIX",
    "EXEC_CLOSURE",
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
    smt_ok,
    tla_ok,
    bmc_ok,
    test_matrix_ok,
    closure_ok,
    failed_seen

vars == <<
    stage,
    toolchain_ok,
    sysml_ok,
    abi_ok,
    trace_ok,
    orphan_ok,
    smt_ok,
    tla_ok,
    bmc_ok,
    test_matrix_ok,
    closure_ok,
    failed_seen
>>

Init ==
    /\ stage = "INIT"
    /\ toolchain_ok = FALSE
    /\ sysml_ok = FALSE
    /\ abi_ok = FALSE
    /\ trace_ok = FALSE
    /\ orphan_ok = FALSE
    /\ smt_ok = FALSE
    /\ tla_ok = FALSE
    /\ bmc_ok = FALSE
    /\ test_matrix_ok = FALSE
    /\ closure_ok = FALSE
    /\ failed_seen = FALSE

Start ==
    /\ stage = "INIT"
    /\ stage' = "TOOLCHAIN"
    /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>

FailNow ==
    /\ stage' = "FAIL"
    /\ failed_seen' = TRUE
    /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok>>

StepToolchain ==
    /\ stage = "TOOLCHAIN"
    /\ \/ /\ stage' = "SYSML"
          /\ toolchain_ok' = TRUE
          /\ UNCHANGED <<sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED toolchain_ok

StepSysml ==
    /\ stage = "SYSML"
    /\ \/ /\ stage' = "ABI"
          /\ sysml_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED sysml_ok

StepAbi ==
    /\ stage = "ABI"
    /\ \/ /\ stage' = "TRACEABILITY"
          /\ abi_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED abi_ok

StepTrace ==
    /\ stage = "TRACEABILITY"
    /\ \/ /\ stage' = "ORPHAN"
          /\ trace_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED trace_ok

StepOrphan ==
    /\ stage = "ORPHAN"
    /\ \/ /\ stage' = "SMT"
          /\ orphan_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED orphan_ok

StepSmt ==
    /\ stage = "SMT"
    /\ \/ /\ stage' = "TLA"
          /\ smt_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, tla_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED smt_ok

StepTla ==
    /\ stage = "TLA"
    /\ \/ /\ stage' = "BMC"
          /\ tla_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, bmc_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED tla_ok

StepBmc ==
    /\ stage = "BMC"
    /\ \/ /\ stage' = "TEST_MATRIX"
          /\ bmc_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, test_matrix_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED bmc_ok

StepTestMatrix ==
    /\ stage = "TEST_MATRIX"
    /\ \/ /\ stage' = "EXEC_CLOSURE"
          /\ test_matrix_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, closure_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED test_matrix_ok

StepClosure ==
    /\ stage = "EXEC_CLOSURE"
    /\ \/ /\ stage' = "PASS"
          /\ closure_ok' = TRUE
          /\ UNCHANGED <<toolchain_ok, sysml_ok, abi_ok, trace_ok, orphan_ok, smt_ok, tla_ok, bmc_ok, test_matrix_ok, failed_seen>>
       \/ /\ FailNow
          /\ UNCHANGED closure_ok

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
    \/ StepSmt
    \/ StepTla
    \/ StepBmc
    \/ StepTestMatrix
    \/ StepClosure
    \/ Terminal

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

TypeOK ==
    /\ stage \in Stages
    /\ toolchain_ok \in BOOLEAN
    /\ sysml_ok \in BOOLEAN
    /\ abi_ok \in BOOLEAN
    /\ trace_ok \in BOOLEAN
    /\ orphan_ok \in BOOLEAN
    /\ smt_ok \in BOOLEAN
    /\ tla_ok \in BOOLEAN
    /\ bmc_ok \in BOOLEAN
    /\ test_matrix_ok \in BOOLEAN
    /\ closure_ok \in BOOLEAN
    /\ failed_seen \in BOOLEAN

SoundPassInvariant ==
    stage = "PASS" =>
        /\ toolchain_ok
        /\ sysml_ok
        /\ abi_ok
        /\ trace_ok
        /\ orphan_ok
        /\ smt_ok
        /\ tla_ok
        /\ bmc_ok
        /\ test_matrix_ok
        /\ closure_ok
        /\ ~failed_seen

FailClosedInvariant ==
    failed_seen => stage /= "PASS"

Termination == <>(stage \in {"PASS", "FAIL"})
====
