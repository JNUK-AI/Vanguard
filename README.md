![Vanguard emblem](docs/assets/vanguard-emblem.webp)

# Vanguard

**Vanguard** is a config-driven formal verification and quality-gate suite for `SysML` v2 projects. It uses only Python 3.11+ standard library modules (`ast`, `ctypes`, `decimal`, `hashlib`, `importlib`, `json`, `re`, `resource`, `runpy`, `subprocess`, `tokenize`, `tomllib`, `xml.etree`).

Vanguard drives `toolchain.lock` pinning, `SysML` v2 validation, `@NormativeRef` and `@VerificationTrace` traceability, and ABI refinement checks. It also runs `Z3` `SMT`, `TLA+`/`TLC`, and `ESBMC` bounded model checking with vacuity probes. Quality gates cover WebKit formatting, Doxygen AST coverage, `ASD-STE100`, British English, metric SI units, `gcov` branch coverage, `ASan`/`UBSan`/`libFuzzer`, and full-spectrum test matrices.

It also ships `16` agent workflow skills for automatic incident escalation, consumer policy checks, and escape-record governance. See [Automatic Incident Escalation and Agent Skills](#automatic-incident-escalation-and-agent-skills).

## Motivation and Philosophy

**Vanguard** distils personal practices from safety-critical aerospace, defence, embedded, and broadcast quality-control engineering. Artificial Intelligence (AI) agent behaviour, coding style, and output quality vary across harnesses, models, and sessions. Unchecked output drifts from specifications, introduces unfamiliar patterns, and slows code review. Vanguard enforces strict, fail-closed rules so every file follows one consistent structure and style.

This uniformity prevents surprises during inspection and speeds up context retrieval across any part of the codebase. Every change traces to `SysML` v2 requirements and models, passes automated checks and formal proofs, and includes a written engineering report. This project stays deliberately opinionated, single-maintainer, and `MIT`-licensed. If the rules do not fit your workflow, fork the repository.

## Prerequisites and Tool Setup

Install system packages before running Vanguard quality gates or provisioning formal solvers.

**Fedora (`dnf`):**

```bash
sudo dnf install -y python3 python3-pip java-21-openjdk-headless clang clang-tools-extra gcc-c++ cmake ninja-build doxygen gtest-devel cargo rust git curl
```

**Debian Trixie and Ubuntu (`apt`):**

```bash
sudo apt-get update && sudo apt-get install -y python3 python3-venv python3-pip openjdk-21-jre-headless clang clang-format g++ cmake ninja-build doxygen libgtest-dev cargo rustc git curl
```

C++23 AST analysis in `code-standards` loads `libclang` directly through Python `ctypes` by default (bundled with `clang` and `libclang1`). Set `clang_ast_backend = "json"` in `[code_standards]` to force the streaming JSON fallback.

**Formal verification tools:**

Install the pinned `syster` `SysML` v2 validator with `--locked` (required on Debian Trixie `rustc 1.85`) and add Cargo binaries to `PATH`. Then provision `Z3` and `TLA+` tools `v1.7.4` (`TLC` `2.19`) into `${VANGUARD_TOOLS_DIR}` (default `.cache/verify-tools`):

```bash
cargo install --locked syster-cli --version 0.5.1-alpha
export PATH="$HOME/.cargo/bin:$PATH"
python3 scripts/provision_tools.py --write-lock
```

By default, `scripts/provision_tools.py` sets `--tools-dir` to `<vanguard-repo>/.cache/verify-tools` and `--lock-file` to `<vanguard-repo>/verification/toolchain.lock`.
When Vanguard is a Git submodule inside a consumer repository, do not run it with defaults inside `tools/vanguard/`.
Pass `--tools-dir` (or set `VANGUARD_TOOLS_DIR`) to target the consumer repository's cache directory.

Add `export PATH="$HOME/.cargo/bin:$PATH"` to your shell profile (`~/.bashrc` or `~/.zshrc`) so `syster` stays available in new shells.

**`ESBMC` bounded model checker (optional):**

Repositories without C++ `BMC` harnesses do not need `esbmc`. `scripts/provision_tools.py` does not bundle it. For projects that set `[proofs].bmc_dirs`, install `esbmc` from one of these sources:

- Prebuilt static archives (recommended for `SHA-256` pinning): [ESBMC GitHub Releases](https://github.com/esbmc/esbmc/releases).
- Ubuntu `PPA`: `sudo add-apt-repository ppa:esbmc/esbmc && sudo apt update && sudo apt install esbmc`.
- Homebrew: `brew install esbmc`.

When using a downloaded archive, add its `bin/` directory to `PATH` and verify the binary:

```bash
export PATH="$HOME/.cargo/bin:/path/to/esbmc/bin:$PATH"
esbmc --version
```

Pin `esbmc` in `verification/toolchain.lock` with `executable`, `version`, and `sha256` fields under `"tools"`.

**Rootless Podman (optional, no `KVM` required):**

Use rootless Podman for offline containerised verification without `/dev/kvm`.
`KVM` applies only to optional `QEMU` `VM` boot tests.
Install Podman with `sudo dnf install -y podman` on Fedora or `sudo apt-get install -y podman` on Debian and Ubuntu.
Stage pinned tools, build `containers/full/Containerfile`, and print the immutable `@sha256:` image digest:

```bash
mkdir -p /tmp/vanguard-image-ctx/tools
cp containers/full/Containerfile /tmp/vanguard-image-ctx/Containerfile
cp -L .cache/verify-tools/bin/syster /tmp/vanguard-image-ctx/tools/syster
cp -L .cache/verify-tools/tlc/tla2tools.jar /tmp/vanguard-image-ctx/tools/tla2tools.jar
podman build -t localhost/vanguard-full:local -f /tmp/vanguard-image-ctx/Containerfile /tmp/vanguard-image-ctx
podman inspect --format '{{index .RepoDigests 0}}' localhost/vanguard-full:local
rm -rf /tmp/vanguard-image-ctx
```

Enable offline Podman runs in `vanguard.toml` (or an opt-in override passed via `--config`):

```toml
[environment]
provider = "oci"
runtime = "podman"
image = "localhost/vanguard-full@sha256:<observed-digest>"
platform = "linux/amd64"
require_for_release = false

[environment.resources]
cpus = 4
memory_bytes = 8000000000
pids_limit = 2048
```

Verify the image identity and run offline checks (`--pull=never --network=none --read-only`):

```bash
python3 vanguard.py environment-check .
python3 vanguard.py sysml-verify . build/podman_out --container
```

## Consumption via Git Submodule

Add Vanguard to a project repository:

```bash
git submodule add https://github.com/JNUK-AI/Vanguard.git tools/vanguard
```

Provision formal tools into the consumer repository's cache directory rather than the submodule cache:

```bash
python3 tools/vanguard/scripts/provision_tools.py --tools-dir .cache/verify-tools
```

Passing `--write-lock` records only `sysml_validator`, `z3`, and `tlc` in `--lock-file`.
Consumer repositories that also pin compilers or `esbmc` must preserve or add those entries manually.

Create a `vanguard.toml` manifest at the repository root and register CTest gates in `CMakeLists.txt`:

```cmake
include("${CMAKE_SOURCE_DIR}/tools/vanguard/cmake/VanguardGates.cmake")
vanguard_register_gates(
    VANGUARD_DIR "${CMAKE_SOURCE_DIR}/tools/vanguard"
    CONFIG "${CMAKE_SOURCE_DIR}/vanguard.toml"
    ENABLE_TEST_MATRIX
)
```

## CLI Subcommands

Invoke subcommands directly through `python3 tools/vanguard/vanguard.py`:

- `gtest-trace <source_root> <executables>...`: Check allocations and verification objectives against active suites in compiled GoogleTest executables.
- `sysml-verify <source_root> [build_dir] [--container]`: Validate toolchain pins, `SysML` v2 models, ABI refinement, traceability, granularity, proofs, test matrices, and closure.
- `record-ctest <source_root> <build_dir> --exclude REGEX` runs CTest and prints a receipt for eligible smoke checks.
- `test-matrix <source_root> [build_dir] [--container] [--ctest-receipt RECEIPT]`: Execute all configured domain-profile testing gates, explicit waivers, resource budgets, and executed-test closure.
- `format <source_root>`: Verify WebKit formatting with `clang-format --dry-run --Werror`.
- `doxygen <source_root> <build_dir>`: Run `doxygen` and verify 100% Clang JSON-AST declaration comment coverage.
- `ste100 <source_root> [build_dir]`: Check `ASD-STE100`, British English, and metric SI unit rules across Markdown, `SysML`, Python, C++ `///` comments, and optional Doxygen XML.
- `coverage <source_root> <build_dir>`: Compile host tests with `g++ --coverage` and check aggregate and per-file `gcov` thresholds.
- `sanitisers <source_root> <build_dir>`: Build and run `libFuzzer` and `ASan`/`UBSan` host test suites, checking optional `require_all_glob` completeness.
- `dag <source_root>`: Check module include or Python import Directed Acyclic Graph (DAG) rules and reusable-library isolation.
- `commit-report <source_root> [build_dir]`: Classify commits and validate or scaffold scientific Markdown engineering reports with diagrams, SVG charts, and LaTeX mathematics.
- `code-standards <source_root> [build_dir]`: Enforce Clean Code metrics and MISRA C++:2023 static rules with audited C++23 feature exemptions.
- `init-project <target_dir>`: Bootstrap new C++23 and Python repositories with uniform Vanguard standards, models, configs, and Git hooks.
- `hook-run <hook_name> [source_root] [build_dir]`: Execute manifest-configured quality gates for `pre-commit`, `commit-msg`, or `pre-push` Git hooks.
- `install-hooks <source_root>`: Install the Git `pre-commit`, `commit-msg`, and `pre-push` hook templates.
- `workbench <source_root> [--host H] [--port P] [--no-browser] [--read-only]`: Launch the offline local browser `GUI` workbench for inspecting, editing, and tracing `SysML` v2 models.
- `release-bundle <source_root> <build_dir> [--evidence-json F] [--output F] [--check-readiness] [--container]`: Assemble canonical v2 release assurance bundles and block ineligible releases.
- `evidence-check <source_root> <build_dir> [--bundle F] [--evidence-json F]`: Validate release bundles, matrix plans, typed counters, provenance digests, and run manifests fail closed.
- `environment-check <source_root> [--json-out F]`: Verify configured `OCI` image digests, platform support, runtime availability, tool inventories, and `toolchain.lock`.
- `escape-check <source_root> [--escapes-dir D] [--investigation F]`: Validate project-local defect escape records, lifecycle transitions, cause codes, evidence links, and optional multi-finding investigation manifests.
- `rule-audit <source_root> [--registry F]`: Audit verification rule ownership, namespace disjointness, bidirectional requirement links, and promoted rule controls.
- `rule-test <source_root> [--manifest F] [--id RULE] [--profile P]`: Run isolated manifest-driven rule corpus fixtures with exact diagnostics and paired legitimate controls.
- `assurance-history <source_root> [build_dir] [--history-dir D]`: Replay immutable assurance history observations and report eleven operational measures without composite scores.
- `consumer-check <source_root> --manifest F`: Execute pinned versus candidate consumer overlays inside disposable snapshots without altering consumer worktrees or gitlinks.
- `assurance-debt <source_root> [--metadata F]`: Inventory `TCB` files, waivers, open escapes, and supplemental exceptions while blocking expired mandatory items.
- `incident-policy <source_root> [--check | --diff | --apply] [--vanguard-rel PATH] [--target FILE] [--json-out F]`: Inspect, diff, or atomically install the managed `AGENTS.md` incident escalation block and verify coordinator skill availability.
- `incident-eval <source_root> [--corpus D] [--policy F] [--results F] [--manifest F] [--manifest-out F] [--predecessor-run-id ID] [--stage-out D] [--guide prior|candidate] [--expected-identity F] [--verify-identity] [--group-by-profile] [--legacy-v2 F] [--json-out F]`: Validate corpus, stage workspaces (`UNQUALIFIED`), inspect legacy `v2` (`UNQUALIFIED`), or score `v3` results offline (`QUALIFIED` exits `0`).

## Resource Limits and Memory Safety

Vanguard applies default memory and time caps to every solver subprocess in `sysml-verify`. Configure these keys under `[proofs]` in `vanguard.toml`:

| Key | Default | Enforcement |
| :--- | :--- | :--- |
| `smt_max_mem_mb` | `4096` | `RLIMIT_AS` virtual memory cap (`4096 MB`) on each `Z3` script. |
| `smt_timeout_s` | `120.0` | Wall-clock timeout (`120 s`, falls back to `timeout_s`) on each `Z3` script. |
| `tla_max_heap` | `"2g"` | Java Virtual Machine (`JVM`) `-Xmx` heap cap on `TLC`. |
| `tla_timeout_s` | `120.0` | Wall-clock timeout (`120 s`, falls back to `timeout_s`) on each `TLA+` check. |
| `bmc_max_mem_mb` | `6144` | `ESBMC` `--memlimit` flag and kernel `RLIMIT_AS` cap (`6144 MB`). |
| `bmc_timeout_s` | `120.0` | `ESBMC` `--timeout` flag (falls back to `timeout_s`) plus a `15 s` outer kill grace. |
| `vacuity_macro` | `"BMC_VACUITY_PROBE"` | Preprocessor macro passed as `-D<macro>` during the second `BMC` vacuity run. |
| `vacuity_probe_id` | `"VANGUARD_VACUITY_PROBE"` | Required violated property identifier during `BMC` vacuity probe runs. |

`TLC` uses `-Xmx` instead of `ulimit -v`. OpenJDK reserves large uncommitted virtual address ranges at startup even when resident memory stays small.

Set memory and time caps during manual `ESBMC` debugging:

```bash
bash -c "ulimit -v 4194304 && esbmc --memlimit 4g --timeout 60s --z3 ..."
```

Add `// @esbmc-extra-flags: --memlimit ... --timeout ...` to override the default caps for one harness.

Guard each `BMC` vacuity probe assertion with `vacuity_macro` (`#ifdef BMC_VACUITY_PROBE`) and pass the configured identifier (`__ESBMC_assert(0, "VANGUARD_VACUITY_PROBE");`). Add `// @esbmc-vacuity-probe-id: <ID>` to override the identifier for one harness. Vanguard rejects unrelated property failures, solver errors, crashes, and timeouts as inconclusive.

Under `[proofs]`, Vanguard also enforces `BMC` and `TLA+` hygiene flags (`forbid_bmc_silent_assume_return`, `require_bmc_symbolic_inputs`, `bmc_static_harnesses`, `forbid_no_unwinding_assertions`, `unwinding_waivers`, `require_bmc_component_linkage`, `bmc_linkage_prefixes`, `require_bmc_source_linkage`, `bmc_source_linkage_prefixes`, `bmc_source_linkage_waivers`, `forbid_tla_tautology_invariants`, `require_all_tla_liveness`, `require_liveness_for_named_tla`).

## Full-Spectrum Testing Taxonomy

Vanguard tracks eleven canonical software testing disciplines in `[testing]`:

`unit`, `smoke`, `integration`, `system`, `coverage`, `fuzz`, `performance`, `security`, `resilience`, `usability`, and `accessibility`.

Projects select a domain profile (`full`, `application`, `cli_tool`, `service`, `library`, or `embedded`). Omitted categories fail closed unless `[[testing.waivers]]` declares a non-empty rationale. Requirements bind to disciplines with `testCategories` and `testTargets` inside `@VerificationTrace`. C++ repositories can wire `ctest`, `cpp_coverage`, and `cpp_sanitisers` directly as matrix drivers.

**Verification integrity rules:**

- `python_unittest` and `python_coverage` count only passing test methods. Skipped tests earn zero closure credit.
- `junit_xml` validates each `<testcase>` once and rejects hidden failures or skipped cases. Set `allow_summary_only = true` to accept leaf-suite summaries.
- `metrics_json` rejects `NaN`, infinities, booleans, missing keys, and inverted bounds.
- `structured_report` verifies `*.provenance.json` sidecars from `write_report_provenance`. Default `reuse_policy` is `"strict"`; `"cached"` permits reused run identifiers when digests match.
- Coverage gates compare raw covered and total counts with decimal arithmetic. Zero denominators display as `n/a (0/0)`.
- `max_rss_kb` budgets measure each gate inside an isolated supervisor process to prevent cross-gate memory leakage.

## Clean Code, MISRA C++:2023, and Project Bootstrap

Every current and new project follows [rules/CODING_STANDARDS.md](rules/CODING_STANDARDS.md). Vanguard encourages OOP where suitable and enforces Clean Code limits (`<= 50` body lines, `<= 5` parameters, `<= 4` nesting levels, `<= 12` cyclomatic complexity) across Python and C++23. It also enforces MISRA C++:2023 rules, Rule of Zero or Five, `const` defaults, obvious-only `auto`, architecture-aligned namespaces, and 15 approved C++23 exemptions.

Annotate unavoidable C++23 conflicts inline with `// misra-cpp23-exempt: <RULE-ID> (<feature-key>) - <rationale>`. Unregistered feature keys or missing rationales fail closed.

```bash
# Bootstrap a new project with uniform Vanguard rules, templates, and hooks
python3 vanguard.py init-project /path/to/repo --profile cpp23 --install-hooks
python3 vanguard.py init-project /path/to/repo --profile python --install-hooks

# Enforce Clean Code and MISRA C++:2023 checks
python3 vanguard.py code-standards .
```

`load_config()` validates every `vanguard.toml` manifest fail closed against Vanguard's schema. It rejects unknown tables, unrecognised keys, alias conflicts, and wrong value types. Store custom downstream metadata or local hook parameters inside `[custom]`. Both `init-project` profiles scaffold schema-valid manifests, atomic `SysML` models, `DAG` specs, `TCB` records, and library test matrices.

## Commit Engineering Reports

Every substantive commit includes a versioned Markdown report at `docs/reports/commits/YYYY-MM-DD-<slug>.md` (configurable in `[commit_report]`). Prefix filenames with today's ISO date and exclude time. The `commit-msg` hook, `ENABLE_COMMIT_REPORT` CMake option, and `commit-report` subcommand enforce this rule fail closed.

Reports open with an Executive Summary, add architectural or sequence diagrams, include quantitative charts or linked vector SVG figures, and present LaTeX mathematics. Vanguard automatically exempts chore-only paths, conventional chore prefixes without substantive triggers, and small trivial edits. Use a `Report-Exempt: <rationale>` trailer with at least three words for justified exceptions.

```bash
# Scaffold a report and companion SVG diff profile chart for staged changes
python3 vanguard.py commit-report . --init --staged --slug my-change

# Verify staged changes or committed history
python3 vanguard.py commit-report . --staged --commit-msg-file .git/COMMIT_EDITMSG
python3 vanguard.py commit-report . --rev HEAD
```

## Git Hook Configuration

Declare commit-time and push-time quality gates under `[hooks]` in `vanguard.toml`.
The installed Git hook templates dispatch `vanguard.py hook-run <hook-name>` and load these lists directly.

```toml
[hooks.pre_commit]
gates = ["format", "ste100", "code-standards", "dag", "escape-check", "rule-audit", "rule-test"]

[hooks.commit_msg]
gates = ["commit-report"]

[hooks.pre_push]
gates = ["sysml-verify"]
build_dir = "build"
```

Set `build_dir` in a hook table or `[hooks]` when a hook executes build-dependent gates.
Run a hook policy manually with `python3 vanguard.py hook-run pre-commit`.
Set `module = "path/to/hooks.py"` under `[hooks]` to register optional Python callbacks (`extra_abi_checks`, `post_traceability_audit`, `extra_sysml_audits`) during `sysml-verify`.

## Additional Manifest Sections

Configure declarative ABI equivalence, Doxygen AST profiles, and module `DAG` isolation in `vanguard.toml`:

- `[abi]`: Declare `[[abi.enums]]` (`sysml_file`, `sysml_part`, `cpp_file`, `cpp_enum`, `ordinal_fallback`, `group`) and `[[abi.constants]]` (`constexpr`, `sizeof`, `offsetof`, and `derived` `add`/`sub` expressions).
- `[doxygen]`: Set `doxyfile`, `project_roots`, and `[[doxygen.ast_profiles]]` (`name`, `flags` supporting `{source_root}` and `{clang_resource_dir}`, `umbrella_header_dirs`, `tu_dirs`).
- `[format]`: Set `formatter` to resolve a pinned `clang-format` binary and configure `[[format.targets]]` directories and extensions.
- `[dag]`: Set `sysml_file`, `spec_name` (`ModuleDagSpec`), `enforce_in_sysml_verify`, and `python_package` for Python import checks. For C++ modules, configure `scan_roots`, `extensions`, `include_regex`, `module_path_regex`, and `[[dag.library_isolation]]`.

## Release Evidence, Offline Environments, and Assurance Governance

Vanguard enforces typed v2 release evidence under `evidence_schema.py` and `evidence_identity.py`.
Bundles reconcile executed gates against the resolved plan, verify provenance digests and run manifests, and split volatile execution metadata from canonical content.
Coverage drivers write `meets_thresholds` on passing summaries, and mutation drivers classify seven distinct outcomes against isolated unmodified baselines.

Configure `[environment]` in `vanguard.toml` to run verification inside disposable offline rootless Podman containers (`--pull=never --network=none --read-only`).
Native execution stays the default when `[environment]` is omitted.
Build the pinned Fedora 44 image from `containers/full/Containerfile`; Podman requires zero `KVM` (`KVM` applies only to optional `QEMU` `VM` boot tests).

Vanguard tracks defect escapes under `verification/escapes/`, rule ownership under `verification/rules/registry.json`, and isolated corpus fixtures under `tests/rule_corpus/`.
`assurance-history` stores immutable observations under `build/verification/history/` and reports eleven operational measures with explicit unavailable zero-denominator ratios.

See the [`VG-01` baseline](data/assurance-history/v1/README.md) for offline replay, exact command output and the eleven metric values.
Run the [Warspite pilot and paired comparison](data/assurance-history/v1/README.md#vg-02-paired-report) to check the read-only implementation.

`consumer-check` runs opt-in disposable overlay comparisons without mutating consumer repositories or gitlinks.
`change_impact.py` keeps diff selection strictly advisory with full-gate fallback on unresolved edges.
`assurance-debt` preserves `verification/TCB.md` and `[[testing.waivers]]` while blocking expired mandatory exceptions without auto-renewal.
Discover all `16` workflow skills under `.agents/skills/*/SKILL.md`.

## Automatic Incident Escalation and Agent Skills

Vanguard routes Large Language Model (`LLM`) agents into structured incident triage on the first relevant turn without waiting for a second prompt.
Root `AGENTS.md` and `templates/AGENTS.md.in` carry a managed v1 escalation block pointing directly to `.agents/skills/engineering-incident-response/SKILL.md`.
Ordinary caught unit failures, planned features, style preferences, and hypothetical examples do not trigger escalation.

The `engineering-incident-response` coordinator sequences specialist skills inline in the active turn without recursive re-entry.
These cover `defect-escape-analysis`, `verification-integrity-review`, `assurance-debt-review`, `verification-rule-development`, `regression-corpus-maintenance`, `cross-project-validation`, and `release-assurance-review`.
Read-only reviews leave the checkout untouched and emit provisional records inline.
When a pinned submodule omits the coordinator skill, the agent applies inline triage and reports the missing path.

**Consumer adoption (opt-in):**

Existing repositories keep full control over local guides and submodule pins.
Submodule updates alone never modify an existing `AGENTS.md` file.
Check drift, preview a reviewable diff, or install atomically with the submodule path (see [docs/guides/incident-escalation-migration.md](docs/guides/incident-escalation-migration.md)):

```bash
python3 tools/vanguard/vanguard.py incident-policy . --check --vanguard-rel tools/vanguard
python3 tools/vanguard/vanguard.py incident-policy . --diff --vanguard-rel tools/vanguard
python3 tools/vanguard/vanguard.py incident-policy . --apply --vanguard-rel tools/vanguard
```

**Escape-record workflow:**

For authorised investigations, persist confirmed escapes under `verification/escapes/<ESC-ID>.json` and keep provisional findings outside that directory.
Reconcile multi-finding manifests and check debt expiry before closing an investigation:

```bash
python3 tools/vanguard/vanguard.py escape-check . --investigation path/to/investigation.json
python3 tools/vanguard/vanguard.py assurance-debt .
```

The validator rejects omitted finding dispositions, duplicate entries, broken links, closed `ESC-UNKNOWN` records, and empty registries on non-empty investigations.

**Harness-agnostic qualification modes (`incident-eval`):**

Routine Vanguard work and escape record creation require zero qualification runs and zero profile labels.
Vanguard never reads, stores, or transmits live conversations, prompts, responses, or session logs.
Any unchanged harness participates through closed-schema `v3` offline observations bound to a fresh campaign manifest.
Profile labels stay optional descriptive metadata outside keys, denominators, and verdicts (`--group-by-profile` adds an advisory summary only).
Corpus-only, `--stage-out`, `--legacy-v2`, and non-canonical runs print `[UNQUALIFIED]` because they prove zero canonical release qualification.

In `--results` mode, `incident-eval` always verifies complete candidate identity digests and exits `0` only on `QUALIFIED`.
Verdict precedence enforces `INVALID > FAIL > INCOMPLETE > UNQUALIFIED > QUALIFIED`.
Diagnostics emit stable reason codes without reflecting rejected keys, values, paths, or parser excerpts.
Outputs reject path, symlink, and hard-link aliases to inputs and write atomically with `0o600` permissions.

```bash
# Corpus check (UNQUALIFIED diagnostic)
python3 vanguard.py incident-eval .

# Stage isolated workspaces with a separate campaign manifest outside stage
python3 vanguard.py incident-eval . --stage-out build/qual_stage --manifest-out build/qual_manifest.json

# Score closed-schema v3 observations with mandatory identity verification (exits 0 only on QUALIFIED)
python3 vanguard.py incident-eval . --results obs_v3.json --manifest build/qual_manifest.json --json-out verdict.json

# Inspect historical v2 records without promotion (always UNQUALIFIED, exits 1)
python3 vanguard.py incident-eval . --legacy-v2 build/verification/incident-qualification/candidate_verdict.json
```

## Self-Hosting Verification

Vanguard verifies its own models, traceability bijection, Python AST symbols, `Z3` `SMT` proofs, `TLA+` pipeline, test matrix, and docs:

```bash
python3 scripts/provision_tools.py --write-lock
python3 vanguard.py install-hooks .
python3 -m unittest discover -s tests -v
python3 vanguard.py dag .
python3 vanguard.py ste100 .
python3 vanguard.py code-standards .
python3 vanguard.py commit-report . --rev HEAD
python3 vanguard.py test-matrix . build
python3 vanguard.py sysml-verify . build
python3 vanguard.py environment-check .
python3 vanguard.py escape-check .
python3 vanguard.py rule-audit .
python3 vanguard.py rule-test .
python3 vanguard.py assurance-history . build
python3 vanguard.py assurance-debt .
python3 vanguard.py incident-policy . --check
python3 vanguard.py incident-eval .
```

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md): Pipeline stages, module map, traceability layers, test matrix, and proof summary.
- [AGENTS.md](AGENTS.md): Contributor and agent workflow, requirement ownership map, and mandatory checks.
- [verification/CORRESPONDENCE_AUDIT.md](verification/CORRESPONDENCE_AUDIT.md): Level 1 formal verification correspondence matrix for all `278` requirements.
- [docs/guides/incident-escalation-migration.md](docs/guides/incident-escalation-migration.md): Opt-in migration guide for automatic incident escalation in consuming repositories.
- [docs/guides/evidence-migration.md](docs/guides/evidence-migration.md): Migration guide from legacy v1 reports to typed v2 release bundles.
- [docs/guides/offline-environment-operator.md](docs/guides/offline-environment-operator.md): Offline `OCI` environment build, inventory, and qualification operator guide.
- [rules/VERIFICATION_RULES.md](rules/VERIFICATION_RULES.md): Baseline verification rules for consuming projects.
- [rules/CODING_STANDARDS.md](rules/CODING_STANDARDS.md): Shared Clean Code and MISRA C++:2023 rules with C++23 exemptions.
- [verification/TCB.md](verification/TCB.md): Trusted Computing Base (`TCB`) boundary and soundness limits.

## GoogleTest profile

Use `vanguard_register_gtest` for models with `requirement <R01>`, `assert satisfy`, and `objective { verify ...; }`.
This profile checks links and declarations. Run the tests separately with `CTest`.
Use `sysml-verify` for formal proofs.

```toml
[gtest]
model = "model/Game.sysml"
single_host = false
contracts = ["attribute speed : ScalarValues::Real;"]
```

```cmake
find_package(Python3 3.11 REQUIRED COMPONENTS Interpreter)
include("${VANGUARD_DIR}/cmake/VanguardGates.cmake")
vanguard_register_gtest(TARGETS game_tests SOURCE_LIST "${manifest}")
```

Pass one absolute path per line in the source list for `check-format`.
Use `TRACE_ALL` to run the trace check during each build.
Use `DEMO` with a separate test target to check suite isolation.
The default `single_host = true` requires one allocation per requirement.
Set it to `false` to permit both `editor` and `player`.

```sh
python3 vanguard.py gtest-trace . build/game_tests
```

Add `FORMAL` to `vanguard_register_gtest` to register `sysml_verify` and the `verify_all` target.
Set `include_vanguard_normative = true` in `[sysml]` to include the shared metadata definitions.
Use `runtime` for traces with a test file and no formal proof.
Use `verified` for the documented proof scope.

### Per-requirement proofs

Set `per_requirement = true` under `[proofs]` for one symbolic obligation per requirement.
Name each module after the requirement ID, for example `R01.py`.
Match the module docstring to `proofScope` in the verification trace.
Keep the runtime test reference and the corresponding objective together for the GoogleTest profile.
Use the [driver](verification/check_obligation.py) with the pinned `Z3` interpreter.

Define four Boolean expressions in each module.
Use `domain` for assumptions and `claim` for the property.
Supply a reachable `witness` and a `mutant` with a faulty rule.
The driver rejects counterexamples to the claim, infeasible witnesses and undetected mutants.
The report includes concrete models for both satisfiable queries.
Replay the three queries from each `smt2` record with `z3 -smt2 -in`.

## Naming

Vanguard honours `HMS` Vanguard, the last Royal Navy battleship (1946), and reflects verification leading at the front of every project.

### Requirements explorer

Run `python3 vanguard.py workbench ../Centurion --read-only`, then choose **Diagrams → Explorer**.
Search for `REQ-CPP23-15-01-L01` to follow a preprocessing requirement into source, tests and proof declarations.
See the [graph contract, evidence states and browser checks](data/workbench/v1/README.md).

Choose **Diagrams → Projects** to inspect the archived project relationships.
Select **Vanguard verifies Warspite** to see the recorded checks and their revisions.
The [migration record](data/migration/v1/README.md) explains the bootstrap, comparisons and rollback.
