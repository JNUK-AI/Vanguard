package VanguardRequirements {
    doc /* Normative requirements governing Vanguard self-hosting verification and soundness. */
    private import VanguardNormative::*;

    requirement def <'REQ-VG-001'> ToolchainPinEnforcement {
        doc /* Vanguard shall verify SHA-256 digests and exact versions for every pinned tool before execution. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Toolchain Pinning";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-002'> SysmlValidationAndHygiene {
        doc /* Vanguard shall validate SysML v2 models, direct doc blocks, wired definitions, and strict hygiene rules. */
        @NormativeRef {
            'standard' = "OMG SysML v2";
            volume = "1";
            clause = "Model First";
            normType = "shall";
            uri = "https://www.omg.org/spec/SysML/2.0/";
        }
    }

    requirement def <'REQ-VG-003'> TraceabilityAndZeroOrphan {
        doc /* Vanguard shall require normative citations, verification traces, and zero orphan implementation files. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TQL-5 Traceability";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-004'> AbiRefinementEquivalence {
        doc /* Vanguard shall verify bidirectional key-set and value equality between SysML and C++ ABI declarations. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "ABI Refinement";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-005'> ProofClosureAndVacuity {
        doc /* Vanguard shall verify proof execution closure and fail any BMC harness whose vacuity probe passes. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Formal Proofs and Vacuity Checks";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-006'> FailClosedCliAndConfig {
        doc /* Vanguard shall load TOML configuration deterministically and fail closed on every verification error. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TQL-5 Determinism";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-007'> ModuleDagAndIsolation {
        doc /* Vanguard shall enforce allowed module include edges and reusable library header isolation. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Architecture Isolation";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-008'> Ste100StyleEnforcement {
        doc /* Vanguard shall merge acronym allowlists and enforce ASD-STE100 rules across prose and diagnostics. */
        @NormativeRef {
            'standard' = "ASD-STE100";
            volume = "9";
            clause = "Writing Rules";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-009'> CppQualityGateWrappers {
        doc /* Vanguard shall propagate non-zero exit codes from format, Doxygen, coverage, and sanitizer subprocesses. */
        @NormativeRef {
            'standard' = "Vanguard Rules";
            volume = "1";
            clause = "Quality Gates";
            normType = "shall";
            uri = "rules/VERIFICATION_RULES.md";
        }
    }

    requirement def <'REQ-VG-010'> HookAndEntryPointTcb {
        doc /* Vanguard shall isolate package entry points and optional project hooks within the documented TCB. */
        @NormativeRef {
            'standard' = "DO-330";
            volume = "1";
            clause = "TCB Boundary";
            normType = "shall";
            uri = "verification/TCB.md";
        }
    }
}
