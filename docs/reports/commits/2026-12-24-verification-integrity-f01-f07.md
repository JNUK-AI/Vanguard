# Engineering Report: Verification Integrity F01–F07

- **Date:** `2026-12-24`
- **Requirements Impacted:** `REQ-VG-005`, `REQ-VG-005-03`, `REQ-VG-005-04`, `REQ-VG-009`, `REQ-VG-009-03`, `REQ-VG-009-05`, `REQ-VG-011`, `REQ-VG-011-01`..`REQ-VG-011-07`
- **Scope:** `15` non-report file(s), `+1643` / `-222` lines (`Delta = +1421` LOC)

## 1. Executive Summary

This commit releases Vanguard `v1.0.1`, remediating all seven verification-integrity findings (`F01`–`F07`) from the 24 December 2026 technical review and closing three adjacent defects discovered during the audit. Vanguard now records pass-only `unittest` and Python coverage counts via an in-process `unittest.TestResult` collector (`F01`), validates `JUnit` `XML` reports at `<testcase>` level with explicit summary-only opt-in (`F02`), and requires the exact vacuity probe identifier plus clean solver termination in `ESBMC` output (`F03`, verified live against `ESBMC` 8.9.0). It isolates per-gate peak `RSS` inside a clean-`exec` supervisor process (`F04`), replaces pre-rounded float coverage comparisons with exact `Decimal` cross-multiplication (`F05`), rejects `NaN`, infinities, booleans, missing keys, and inverted bounds in `metrics_json` (`F06`), and enforces build-context provenance sidecars (`*.provenance.json`) on imported reports (`F07`). Five new atomic `SysML` v2 leaf requirements (`REQ-VG-005-04`, `REQ-VG-009-05`, `REQ-VG-011-05`..`REQ-VG-011-07`) and strengthened `Z3` `SMT` proofs back the changes. `README.md` now documents `ESBMC` installation, pinning, probe IDs, and the hardened integrity rules. All `102` unit and integration tests, `ste100`, `code-standards` (`findings=0`), and `sysml-verify` (`70` requirements, `409` symbols, `9` `Z3` `SMT` proofs, `1` `TLA+` model, `11/11` test-matrix gates) pass.

## 2. Architectural and Behavioural Analysis

```mermaid
flowchart LR
    Model["SysML v2 Models (70 reqs)"] --> Trace["Traceability & SMT/TLA+"]
    Trace --> BMC["ESBMC Proof Runner (REQ-VG-005-04)"]
    Trace --> Matrix["Test Matrix Runner (REQ-VG-011-05..07)"]
    Matrix --> Sup["Clean-Exec wait4 Supervisor (F04)"]
    Sup --> PyCol["unittest Result Collector (F01)"]
    Sup --> CppCov["Exact Decimal Coverage (F05)"]
    Matrix --> JUnit["Case-Level JUnit XML (F02)"]
    Matrix --> Metrics["Finite Metrics Bounds (F06)"]
    Matrix --> Prov["Provenance Sidecar Check (F07)"]
    BMC --> Closure["Fail-Closed Release Closure"]
    PyCol --> Closure
    CppCov --> Closure
    JUnit --> Closure
    Metrics --> Closure
    Prov --> Closure
```

```mermaid
sequenceDiagram
    autonumber
    participant Runner as Vanguard Runner
    participant Sup as Clean-Exec Supervisor
    participant Tool as Child Gate or ESBMC
    participant Check as Outcome & Provenance Validator
    Runner->>Sup: Dispatch gate command or C++ check
    Sup->>Tool: Spawn isolated child process
    Tool-->>Sup: Exit code, stdout, stderr, rusage
    Sup-->>Runner: CompletedProcess + isolated peak RSS (kB)
    Runner->>Check: Verify pass-only count, exact ratio, probe ID, digests
    Check-->>Runner: PASS metadata or fail-closed RuntimeError
```

## 3. Mathematical and Scientific Formulation

### 3.1 Pass-Only Execution Count (`F01`, `F02`)

For a test suite yielding counts of passing ($N_{\text{pass}}$), skipped or disabled ($N_{\text{skip}}$), failing ($N_{\text{fail}}$), errored ($N_{\text{err}}$), and unexpected-success ($N_{\text{unexp}}$) test cases, requirement closure admits credit strictly when:

$$
\text{SuiteValid} \iff (N_{\text{fail}} = 0) \land (N_{\text{err}} = 0) \land (N_{\text{unexp}} = 0) \land (N_{\text{pass}} \ge N_{\text{min}}) \land (N_{\text{pass}} > 0)
$$

Skipped tests contribute zero credit to $N_{\text{pass}}$ across `python_unittest`, `python_coverage`, and `junit_xml`.

### 3.2 Named Vacuity Probe Soundness (`F03`)

Let $r_n, s_n$ be the exit code and success marker of the normal `ESBMC` run, and let $r_v, f_v, e_v, p_v$ denote the vacuity run's exit code, `VERIFICATION FAILED` marker, absence of inconclusive/error/timeout markers, and unique violated property matching the declared identifier `probe_id`. The `BMC` gate passes if and only if:

$$
P_{\text{bmc}} \iff (r_n = 0) \land s_n \land (r_v \ne 0) \land f_v \land e_v \land p_v
$$

### 3.3 Exact Decimal Coverage Threshold (`F05`)

For integer covered count $c$, integer total count $t > 0$, and exact decimal minimum percentage $\tau \in [0, 100]$, threshold evaluation avoids floating-point rounding by cross-multiplying in `Decimal`:

$$
\text{Meets}(c, t, \tau) \iff 100 \cdot c \ge \tau \cdot t
$$

At $\tau = 100$, $(c, t) = (2000, 2001)$ yields $200{,}000 < 200{,}100$ and fails even though one-decimal display rounding prints `100.0%`. Zero denominators ($t = 0$) display explicitly as `n/a (0/0)`.

### 3.4 Finite Numeric Bounds (`F06`)

For a non-boolean measurement $x$ with finite lower limit $\ell$ and finite upper limit $u$:

$$
\text{MetricValid}(x, \ell, u) \iff \text{isfinite}(x) \land \text{isfinite}(\ell) \land \text{isfinite}(u) \land (\ell \le u) \land (\ell \le x \le u)
$$

### 3.5 Imported Evidence Provenance (`F07`)

An imported report at path $R$ is accepted only when its sidecar provenance tuple $\Pi = (h_{\text{src}}, h_{\text{cfg}}, h_{\text{tool}}, \text{id}_{\text{run}}, h_{\text{rep}})$ matches the active build context $(h'_{\text{src}}, h'_{\text{cfg}}, h'_{\text{tool}}, \text{id}'_{\text{run}}, h'_{\text{rep}})$:

$$
\text{ProvOk}(\Pi, \Pi') \iff (h_{\text{src}} = h'_{\text{src}}) \land (h_{\text{cfg}} = h'_{\text{cfg}}) \land (h_{\text{tool}} = h'_{\text{tool}}) \land (h_{\text{rep}} = h'_{\text{rep}}) \land (\text{strict} \implies \text{id}_{\text{run}} = \text{id}'_{\text{run}})
$$

### 3.6 Diff Churn Statistics

$$
\Delta L = L_{\text{added}} - L_{\text{deleted}} = 1641 - 220 = 1421
$$

$$
\mu_L = 143.15\ \text{LOC/file}, \qquad \sigma_L = 224.76\ \text{LOC/file}
$$

## 4. Quantitative Findings and Visualisations

![Subsystem diff profile for verification-integrity-f01-f07](figures/2026-12-24-verification-integrity-f01-f07-diff-profile.svg)

```mermaid
xychart-beta
    title "Total Line Churn by Subsystem (LOC)"
    x-axis ["vanguard", "tests", "models", "verification", "(root)"]
    y-axis "Changed Lines" 0 --> 1150
    bar [1144, 402, 145, 133, 37]
```

| Subsystem | Files | Added | Deleted | Total Churn |
| :--- | ---: | ---: | ---: | ---: |
| `vanguard` | 4 | +972 | -172 | 1144 |
| `tests` | 3 | +396 | -6 | 402 |
| `models` | 2 | +145 | -0 | 145 |
| `verification` | 2 | +95 | -38 | 133 |
| `(root)` | 2 | +33 | -4 | 37 |

## 5. Verification Evidence

Every mandatory Vanguard verification check exited `0`:

| Command / Check | Result | Observed Metrics |
| :--- | :--- | :--- |
| `python3 -m unittest discover -s tests -v` | `PASS` | `102` tests in `32.199 s` |
| `python3 vanguard.py ste100 .` | `PASS` | `57` files, `281` sentences checked |
| `python3 vanguard.py code-standards .` | `PASS` | `python=23`, `cpp=0`, `cpp23_exemptions=0`, `findings=0` |
| `python3 vanguard.py sysml-verify . build` | `PASS` | `70` requirements (`50` verified, `17` audited TCB, `3` runtime), `24` files / `409` symbols traced, `9` `Z3` `SMT` proofs (`proof_vacuity_soundness.py` `0.072 s`, `test_taxonomy_soundness.py` `0.096 s`), `1` `TLA+` model (`0.767 s`), `11/11` matrix gates (`0` waivers) |
| Live `ESBMC` 8.9.0 `F03` probe suite | `PASS` | `valid_probe` accepted (`0.982 s`, `150`-char `[Counterexample]`); `wrong_property`, `syntax_error` (`[ERROR] PARSING ERROR`), `timeout` (`ERROR: Timed out`), and `vacuous_success` rejected |

Isolated peak `RSS` values recorded during `sysml-verify` confirm elimination of cross-gate leakage (`performance_budget` measured `31,089 kB` after `integration_pipeline` peaked at `277,308 kB`, and in-process `security_static` measured `0 kB`).

## 6. Risks, Limitations, and Trade-Offs

- **Downstream `structured_report` compatibility:** Default `reuse_policy = "strict"` rejects imported reports without matching `*.provenance.json` sidecars. Downstream consumers relying on legacy unverified reports can opt into `reuse_policy = "unverified"` with explicit `allow_unverified_report = true` and `unverified_rationale`, or `reuse_policy = "cached"` when reusing across run identifiers with matching digests.
- **Summary-only `JUnit` `XML`:** Summary-only files fail by default; downstream tools that emit no `<testcase>` elements must explicitly set `allow_summary_only = true` and record `evidence_level = "summary_only"`.
- **Clean-`exec` supervisor latency:** Spawning a fresh Python supervisor per subprocess gate removes Linux `hiwater_rss` inheritance from the parent and prior children at a cost of roughly `25 ms` per gate invocation.
- **Rollback strategy:** Revert this commit to restore the previous `65`-requirement baseline and prior gate behaviour without changing on-disk `SysML` or `CMake` interface filenames.
