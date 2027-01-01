# Verified CTest evidence for smoke gates

## 1. Executive Summary

Vanguard can now verify a smoke test result from the standard CTest suite before it schedules the same check again.
The calling runner keeps the receipt and supplies it during the same invocation.
The matrix retains its gate identifiers and its test count checks.
An invalid receipt triggers fresh execution.
A change during matrix execution stops publication.
The new checks require explicit configuration and leave existing consumers on their previous execution path.

## 2. Architectural and Behavioural Analysis

The trusted runner sets a fresh `VANGUARD_CTEST_SESSION` and runs `record-ctest`.
This command sends the CTest log to standard error and a receipt to standard output.
Pass that value directly to `test-matrix --ctest-receipt`.
The receipt identifies a unique JUnit file and binds its contents to the current input digest.
The run manifest records the original file hash.

```mermaid
flowchart TD
    Suite[Standard CTest] --> Stable{Inputs stable?}
    Stable -->|Yes| Report[Bind receipt to report]
    Stable -->|No| Run[Execute matrix driver]
    Report --> Check{Exact evidence match?}
    Check -->|No| Run
    Check -->|Yes| Import[Record the original test duration]
    Import --> Verify[Recheck before publication]
    Run --> Verify
```

## 3. Quantitative Results

Centurion designates three live tests. The previous complete matrix spent 770.667 s on these tests.
This chart shows the previous costs in seconds. These measurements exclude the independent coverage run.

![Previous duration for Ring 3, libc and native smoke tests](figures/2026-12-31-ctest-evidence.svg)

$$
T_{live}=112.005+194.623+464.039=770.667\,\mathrm{s}
$$

The benefit depends on the cost of checks that match.

$$
T_{saved}=\sum_{i\in matched} T_i - T_{validation}
$$

## 4. Verification Evidence

The integration tests use a real CTest executable.
They check fresh execution after a binary change and inspect the manifest for the imported report.
They reject incomplete results, stale inventories, a changed session, invalid durations and altered files.

## 5. Risks and Limitations

The producer, parent process and workspace form a local trust boundary.
File digests alone cannot establish the identity of a remote producer.
The consumer must declare external inputs and generated outputs accurately.
Only single-test smoke gates without separate resource budgets qualify.
