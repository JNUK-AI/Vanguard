# Vanguard Shared Coding Standards

Every current and new project consuming Vanguard applies this single standard when creating, modifying, and maintaining source code. It combines **Clean Code** discipline for Python and C++23 with **MISRA C++:2023** safety rules and an explicit **C++23** feature exemption register.

## Uniform Development Lifecycle

1. Update `SysML` v2 models before changing code or interfaces.
2. Write small, cohesive functions within Clean Code metric caps.
3. Follow MISRA C++:2023 rules in all C++23 sources.
4. Annotate unavoidable C++23 exemptions with a registered feature key.
5. Add automated tests across the eleven testing matrix disciplines.
6. Keep formatting, Doxygen AST comments, British English, and SI units green.
7. Include a `YYYY-MM-DD-<slug>.md` commit engineering report for substantive changes.

## Clean Code Rules (Python and C++23)

Apply these structural limits to every function, method, and module:

| Rule ID | Metric or Practice | Default Limit | Rationale |
| :--- | :--- | :--- | :--- |
| `CC-001` | Function body length | `<= 50` lines | Keeps each function focused on one clear responsibility. |
| `CC-002` | Parameter count | `<= 5` parameters | Replaces wide argument lists with typed option records. |
| `CC-003` | Maximum nesting depth | `<= 4` levels | Favours guard clauses and flat early returns. |
| `CC-004` | McCabe cyclomatic complexity | `<= 12` branches | Bounds independent test paths per function. |
| `CC-005` | Error handling hygiene | No bare `except:` or silent `pass` | Fails explicitly instead of hiding runtime defects. |
| `CC-006` | Dead commented-out code | `< 3` consecutive lines | Relies on Git history instead of stale comment blocks. |
| `CC-007` | Mutable Python defaults | Disallowed | Prevents shared state leaks across function calls. |
| `CC-008` | C++23 assignment alignment | Vertical `=` (`>= 3` lines) | Aligns `=` vertically in consecutive assignment runs. |
| `CC-009` | Source file length | `<= 800` lines | Keeps modules cohesive and maintainable. |

Use intention-revealing names in British English; allow short loop or coordinate names (`i`, `j`, `k`, `x`, `y`, `z`, `m`, `n`). Replace magic numbers with named `constexpr` constants or module-level constants, excluding trivial identities (`0`, `1`, `-1`, `2`, `0.0`, `1.0`). When Clean Code decomposition pushes a leaf requirement past `10` symbols, split it into smaller atomic leaves (`<= 10` symbols each). Apply RAII for every C++ resource lifetime. Leave touched files cleaner than before each change.

Mark narrowly justified Clean Code suppressions inline with `# clean-allow: <RULE-ID>` (Python) or `// clean-allow: <RULE-ID>` (C++).

## Object-Oriented Design (OOP)

Use OOP where stateful domain entities, invariant-preserving value objects, or polymorphic abstractions clarify ownership and behaviour. Keep stateless transformations as cohesive free functions.

- Encapsulate state behind `private` members with minimal, cohesive `public` interfaces.
- Prefer composition over deep inheritance hierarchies.
- Mark concrete leaf classes `final` in C++23.
- Require a `virtual` destructor on every non-`final` polymorphic base class (`MISRA-M23-017`).
- Mark overridden virtual member functions `override` in C++23.
- Mark single-parameter converting constructors `explicit` (`MISRA-M23-014`).
- Follow the Rule of Zero, or define all five special members explicitly (`MISRA-M23-018`).
- Mark non-mutating non-static class methods `const` by default (`MISRA-M23-019`).
- Mark unmodified pointer and reference parameters `const` by default (`MISRA-M23-020`).
- Use `auto` only when the type is obvious on the right-hand side (`MISRA-M23-021`), such as `auto a = std::make_shared<Object>()` or `auto a = Get<Object>()`.
- Derive C++23 folder layout from the `SysML` architecture `ModuleDagSpec` (`ARCH-001`), and match namespaces to directory paths (`MISRA-M23-022`).
- Apply RAII for every resource lifetime, and use `deducing this` where it simplifies member overloads.

## MISRA C++:2023 Baseline Rules

Vanguard checks these MISRA C++:2023 rules across C++23 headers and source files:

| Rule ID | Scope | Constraint |
| :--- | :--- | :--- |
| `MISRA-M23-001` | Clang AST | Ban C-style casts (excluding `(void)` discards). |
| `MISRA-M23-002` | Lexical | Ban `reinterpret_cast`. |
| `MISRA-M23-003` | Lexical | Ban `const_cast`. |
| `MISRA-M23-004` | Lexical | Ban raw `new`, `delete`, `malloc`, `calloc`, `realloc`, and `free`. |
| `MISRA-M23-005` | Lexical | Ban `goto` statements. |
| `MISRA-M23-006` | Lexical | Ban `using namespace` directives. |
| `MISRA-M23-007` | Lexical | Ban function-like `#define` macros. |
| `MISRA-M23-008` | Lexical | Ban empty `catch` blocks. |
| `MISRA-M23-009` | Lexical | Ban unsafe C string functions (`strcpy`, `strcat`, `sprintf`, `gets`). |
| `MISRA-M23-010` | Lexical | Ban `NULL`; use `nullptr`. |
| `MISRA-M23-011` | Lexical | Ban `#undef` directives. |
| `MISRA-M23-012` | Lexical | Ban `<cstdarg>` and `va_list`. |
| `MISRA-M23-013` | Lexical | Require braces on single-line `if`, `for`, and `while` bodies. |
| `MISRA-M23-014` | Clang AST | Mark single-parameter converting constructors `explicit`. |
| `MISRA-M23-015` | Clang AST | Ban non-`const` mutable namespace or file-scope global variables. |
| `MISRA-M23-016` | Clang AST | Require a `default:` branch on every `switch` statement. |
| `MISRA-M23-017` | Clang AST | Require a virtual destructor on every non-`final` polymorphic base class. |
| `MISRA-M23-018` | Clang AST | Follow Rule of Zero or declare all five special member functions. |
| `MISRA-M23-019` | Clang AST | Mark non-mutating non-static class methods `const` by default. |
| `MISRA-M23-020` | Clang AST | Mark unmodified pointer and reference parameters `const` by default. |
| `MISRA-M23-021` | Clang AST | Use `auto` only when the type is obvious (explicit template, cast, constructor, or lambda). |
| `MISRA-M23-022` | Structural | Match C++23 namespaces to directory paths (`include/app/core/x.hpp` -> `app::core`); ban header anonymous namespaces. |
| `MISRA-M23-023` | Clang AST | Ban unsafe implicit conversions (float-to-int, bool conversions, narrowing, and signedness changes). |
| `MISRA-M23-024` | Clang AST | Require parentheses around non-trivial operands of logical `&&` and `||` operators. |
| `MISRA-M23-025` | Control flow | End every `if ... else if` chain with an `else` branch or explanatory comment. |
| `MISRA-M23-026` | Control flow | End every non-empty `switch` case with `break`, `return`, `throw`, or `[[fallthrough]]`. |
| `MISRA-M23-027` | Lexical | Ban assignments inside `if` or `while` conditions. |
| `MISRA-M23-028` | Lexical | Ban octal integer literals; use decimal or hexadecimal. |
| `MISRA-M23-029` | Clang AST | Ban direct `==` or `!=` floating-point comparisons. |
| `MISRA-M23-030` | Lexical | Declare only one variable per statement. |
| `MISRA-M23-031` | Clang AST | Require `explicit` on user-defined conversion operators (for example `operator bool()`). |
| `MISRA-M23-032` | Clang AST | Initialise local built-in and pointer variables at declaration. |
| `MISRA-M23-033` | Clang AST | Ban bitwise operators (`&`, `|`, `^`, `~`, `<<`, `>>`) on signed integral operands. |
| `MISRA-M23-034` | Clang AST | Require `noexcept` on destructors and move operations. |
| `MISRA-M23-035` | Clang AST | Ban comma operator (`,`) expressions. |
| `MISRA-M23-036` | Clang AST | Ban side effects inside `sizeof` operands. |
| `MISRA-M23-037` | Clang AST | Ban parameter shadowing and visually ambiguous identifiers (`l`, `O`). |
| `MISRA-M23-038` | Clang AST | Ban direct recursion inside function bodies. |
| `ARCH-001` | Architecture | Declare every C++23 module directory in the `SysML` architecture model (`ModuleDagSpec`). |

Optional external `clang-tidy` and `cppcheck` runs extend coverage with full data-flow checks when installed.

## Compilation Context and Resource Limits

Vanguard parses C++23 files with a deterministic linear-time lexer and balanced-delimiter parser. By default, Clang AST analysis loads `libclang` directly through Python `ctypes` inside isolated worker subprocesses. This avoids serialising full translation units into JSON, prunes non-project declarations directly, and attributes findings by spelling-location provenance. Vanguard keeps the streaming JSON-AST backend available as an explicit fallback with timeouts and size caps.

Configure these `[code_standards]` keys in `vanguard.toml`:

| Key | Default | Purpose |
| :--- | :--- | :--- |
| `compile_commands` | `""` | Path to `compile_commands.json` (auto-loads from `build_dir`). |
| `system_include_dirs` | `[]` | Extra `-isystem` header search directories. |
| `cpp_defines` | `[]` | Preprocessor macro definitions passed as `-D`. |
| `extra_clang_args` | `[]` | Additional Clang front-end flags. |
| `clang_ast_backend` | `"auto"` | AST backend: `"auto"` (prefers `libclang`), `"libclang"`, or `"json"`. |
| `libclang_path` | `""` | Optional explicit path to the `libclang` shared library. |
| `clang_max_memory_mb` | `0` | Optional `RLIMIT_AS` memory cap in megabytes (`MB`) per `libclang` worker (`0` is unbounded). |
| `clang_timeout_s` | `30.0` | Per-translation-unit wall-clock timeout in seconds (`s`). |
| `clang_workers` | `0` | Parallel worker count (`0` selects up to `4`). |
| `clang_max_json_mb` | `1024` | Per-translation-unit JSON-AST stream cap in megabytes (`MB`) for the `"json"` backend. |
| `require_clang_ast` | `true` | Fail with `MISRA-TOOL-MISSING` when `clang++` is absent. |
| `fail_on_empty_inventory` | `true` | Fail with `INVENTORY-EMPTY` when configured roots match zero files. |
| `external_timeout_s` | `60.0` | Wall-clock timeout in seconds (`s`) for external analysers. |
| `py_max_file_lines` | `800` | Maximum lines per Python file for `CC-009` (`0` disables). |
| `cpp_max_file_lines` | `800` | Maximum lines per C++23 file for `CC-009` (`0` disables). |
| `enforce_assignment_alignment` | `true` | Enforce vertical `=` alignment (`CC-008`) in C++23 assignment runs. |
| `cpp_assignment_align_min_run` | `3` | Minimum consecutive C++23 assignment lines required for `CC-008`. |

## C++23 Feature Exemption Register

Do not weaken MISRA C++:2023 rules globally. Exempt only the exact line where a rule conflicts with an approved C++23 feature:

```cpp
// misra-cpp23-exempt: MISRA-M23-002 (std-byteswap-unreachable) - hardware byte view
```

Every exemption annotation must cite one registered feature key and a rationale of at least two words. Unregistered feature keys or missing rationales fail closed with `MISRA-EXEMPT-INVALID`.

| Feature Key | C++23 Capability |
| :--- | :--- |
| `std-expected` | Monadic error return values with `std::expected` and `std::unexpected`. |
| `std-print` | Type-safe formatted output with `<print>`. |
| `std-mdspan` | Non-owning multidimensional array views with `std::mdspan`. |
| `std-flat-containers` | Contiguous associative containers `std::flat_map` and `std::flat_set`. |
| `deducing-this` | Explicit object parameter syntax for member functions. |
| `if-consteval` | Compile-time branch selection using `if consteval`. |
| `static-call-operator` | Stateless `static operator()` and `static operator[]` definitions. |
| `ranges-cpp23` | C++23 `<ranges>` adaptors, `zip`, `enumerate`, and `std::ranges::to`. |
| `std-move-only-function` | Move-only callable wrapper `std::move_only_function`. |
| `std-byteswap-unreachable` | `std::byteswap`, `std::unreachable`, and `std::to_underlying` utilities. |
| `auto-decay-copy` | Explicit decay-copy expression `auto(expr)`. |
| `size-t-literals` | Signed and unsigned size literals `z` and `uz`. |
| `assume-attribute` | Optimiser assumption attribute `[[assume(...)]]`. |
| `constexpr-cpp23` | Expanded `constexpr` control flow, `<cmath>`, and `<bitset>` operations. |
| `import-std` | Standard library module imports (`import std;`). |

## `VHDL` Synthesisable `RTL` and Style Standards

Enable `vhdl_roots` under `[code_standards]` to enforce `VHDL` Clean Code and `RTL` rules. The rules cover `IEEE` 1076, `IEEE` 1076.6, `DO-254`, `RMM`, Spartan-3E, `GHDL` `6.0.0`, and `VSG` `3.36.0`. Annotate justified exceptions inline with `-- clean-allow: <RULE-ID> <rationale>`.

| Rule ID | Check | Standard Reference |
| :--- | :--- | :--- |
| `CC-009` | File length `<= 800` lines. | Clean Code; `RMM` Section 5.3 |
| `VHDL-001` | Process length `<= 60` lines. | `RMM` Section 5.4; `DO-254` Section 5.3 |
| `VHDL-002` | Entity port count `<= 24`. | `RMM` Section 5.2; `IEEE` 1076-2008 Cl. 3.2.2 |
| `VHDL-003` | Process nesting depth `<= 4`. | `DO-254` Appendix B; `RMM` Section 5.4 |
| `VHDL-004` | Process cyclomatic complexity `<= 12`. | `DO-254` Appendix B; `RMM` Section 5.4 |
| `VHDL-005` | Ban legacy `std_logic_arith`, `unsigned`, and `signed` packages. | `IEEE` 1076-2008 Cl. 16; `IEEE` 1076.6 Cl. 8 |
| `VHDL-006` | Ban `wait` statements in synthesisable `RTL`. | `IEEE` 1076.6-2004 Cl. 6.1, 8 |
| `VHDL-007` | Ban `after` delay clauses in synthesisable `RTL`. | `IEEE` 1076.6-2004 Cl. 8 |
| `VHDL-008` | Require `when others =>` in every `case` block. | `IEEE` 1076.6 Cl. 6.4; `DO-254` Appendix B |
| `VHDL-009` | Ban consecutive commented-out `VHDL` code lines. | `RMM` Section 5.3; Clean Code |
| `VHDL-010` | Require `rising_edge()` or `falling_edge()` instead of `'event`. | `IEEE` 1076.6 Cl. 6.1; `RMM` Section 5.5 |
| `VHDL-011` | Require `process (all)` in combinational processes. | `IEEE` 1076-2008 Cl. 11.3; `IEEE` 1076.6 Cl. 6.3 |
| `VHDL-012` | Require `else` coverage in combinational `if` blocks. | `IEEE` 1076.6 Cl. 6.4; `DO-254` Appendix B |
| `VHDL-013` | Ban non-synthesisable `RTL` constructs. | `IEEE` 1076.6-2004 Cl. 8 |
| `VHDL-014` | Restrict synchronous processes to one clock and edge. | `IEEE` 1076.6 Cl. 6.1; `DO-254` Section 5.3 |
| `VHDL-015` | Ban `buffer` ports and internal `'Z'` assignments. | `DO-254` Appendix B; Xilinx `UG331` |
| `VHDL-016` | Enforce one entity matching the filename stem. | `RMM` Section 5.2; `IEEE` 1076-2008 Cl. 3.2 |
| `VHDL-017` | Require named `=>` port and generic map associations. | `RMM` Section 5.2, 5.6 |
| `VHDL-018` | Require synchronous active-high reset for Spartan-3E. | Xilinx `WP231`, `WP272`, `UG331`, `DS312` |
| `VHDL-019` | Ban gated or derived clock expressions. | Xilinx `UG331`; `DO-254` Section 5.3 |
| `VHDL-020` | Enforce built-in `VSG` hygiene rules. | `VSG` `3.36.0` |
| `VHDL-GHDL-LINT` | Fail on `GHDL` `-Wall -Werror` diagnostics. | `IEEE` 1076-2008 Cl. 13.2; `GHDL` `6.0.0` |
| `VHDL-VSG` | Fail on external `VSG` syntastic findings. | `VSG` `3.36.0`; `DO-254` Section 6.2 |
| `VHDL-TOOL-MISSING` | Fail closed when a required external tool is missing. | `DO-254` Table A-1 |

## Bootstrapping Projects

Scaffold a new project that inherits this complete standard:

```bash
python3 tools/vanguard/vanguard.py init-project /path/to/repo --profile cpp23 --install-hooks
python3 tools/vanguard/vanguard.py init-project /path/to/repo --profile python --install-hooks
python3 tools/vanguard/vanguard.py init-project /path/to/repo --profile vhdl --install-hooks
```

Check any project against this standard with:

```bash
python3 tools/vanguard/vanguard.py code-standards .
```
