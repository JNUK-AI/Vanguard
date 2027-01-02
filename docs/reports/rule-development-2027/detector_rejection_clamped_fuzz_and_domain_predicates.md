# Over-Broad Detector Rejection Record

- **Proposed rule:** `FUZZ_CLAMPED_ENUM_CAST`, two-valued enum binary branch bans, and domain geometry/state heuristics
- **Linked escape:** Dreadnought `ESC-2027-001`..`ESC-2027-005` (`NON-RULE-REMEDY`)
- **Counterexample:** `Dreadnought/tests/fuzz/FuzzTransport.cpp:83` legitimately casts `data[17] % 8U` to `ObjectKind` to build valid prerequisite capabilities. `HybridWorkspaceTree.hpp` legitimately branches on `(node.axis == SplitAxis::Vertical)` after entry validation. Valid span bounds checks legitimately test `ptr >= start && ptr < end`.
- **Why rejected:** Syntactic detectors for modulo-clamped enum casts, two-valued enum checks, or pointer-range comparisons create high false-positive rates on valid code. Tile stride (`256` versus `60`), narrow-titlebar `Close` hit-testing, unmatched `KeyUp` suppression, and `CalibrationRetentionGuard` LUT copying require domain-specific proofs and tests.
- **Open status:** Each Dreadnought escape (`ESC-2027-001`..`ESC-2027-005`) is closed with direct `Z3`, `ESBMC`, fuzz, and unit-test remedies plus adopted opt-in Vanguard rules.
