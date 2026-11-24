# RepoDNA: source code analysis

[O] observed · [D] docs · [I] inferred.

## Crate sizes (lines of Rust, `find | wc -l`) [O]

| Crate | Lines | Role |
|---|---|---|
| repodna-ai | 15,110 | Optional LLM explanations, ranking, prompts, 4 providers |
| repodna-report | 10,592 | HTML/Markdown/JSON/card rendering |
| repodna-core | 9,291 | Config, findings, evidence, graph edge types, globbing |
| repodna-engine | 7,090 | Pipeline orchestration |
| repodna-architecture | 5,707 | Module grouping, layers |
| repodna-git | 5,538 | Git subprocess runner, log, history, clone |
| repodna-parser | 5,319 | Lexical language specs and scanner |
| repodna-cli | 5,305 | Command line |
| repodna-project | 4,002 | Build systems and test frameworks |
| others | ~25,000 | dependencies, evolution, quality, discovery, server, store, security, plugin, testkit, wasm |

The AI and report crates are about 30% of the code; the analysis core is smaller than the
total suggests [I].

## Parsing engine

Declarative **lexical** specs, not tree-sitter: `lexical("rust", "Rust", &["rs"], syntax,
BodyStyle::Braces)` (`repodna-parser/src/builtin.rs:122`) [O]. It finds imports, symbol
declarations, main guards and references from token patterns (`analyze.rs`, `tokens.rs`) [O].

Built-in languages (functions in `builtin.rs`) [O]: Rust, C, C++, Java, C#, Kotlin, Scala,
Python, Go, PHP, Swift, Dart, Ruby, Shell, PowerShell, Lua, Perl, R, Elixir, Groovy,
Solidity, SQL, plus JavaScript and TypeScript (`js_like`). 24 in total, broad but shallow.

## Graph representation

`repodna-core` types `FileEdge`, `ModuleEdge`, `EdgeKind`, `ModuleRecord`, `ModuleKind` [O].
These are **file- and module-level** dependency edges from imports, not symbol-level call
edges [I from type names and the lexical parser].

## Git history

`repodna-git` runs the system `git` (`runner.rs:107`, env `REPODNA_GIT`) and parses log,
refs and trees (`log.rs`, `history.rs`, `refs.rs`, `tree.rs`) [O]. `analyze --commit <SHA>`,
`--tag`, `--branch` analyse a specific revision [O, `analyze --help`]. Evolution and
timeline stages reconstruct snapshots over history (`repodna-evolution`) [O].

## Build and test detection

`repodna-project/src/tools.rs:290 test_frameworks()` detects test frameworks "from
dependencies, configs and files" (test name at `tools.rs:548`); `build_systems()` likewise [O].
It **detects** frameworks; it does not run tests or map tests to code [O: no runner found].

## Database schema

See `architecture.md` (Storage). Five tables; the full analysis is stored as one JSON
artifact per scan [O].

## Interfaces

- **CLI** [O, `--help`]: analyze, report, architecture, dependencies, history, hotspots,
  timeline, findings, show, compare, card, badge, onboarding, explain, ci, export, import,
  list, init, config, plugins, cache, clean, doctor. `analyze --format json` prints the
  complete artifact; `--privacy local|share|public` controls what is included.
- **HTTP API** (`repodna-server`, tiny_http) with `/api/repositories/…` routes [O].
- **Artifact schema** `schemas/repodna-artifact.schema.json` (versioned `schemaVersion`) [O].
- **MCP:** none found [O: no MCP code or dependency].
- **SDK:** Rust crates are internal (`publish = false` in workspace package) [O]; npm packages
  `packages/schema`, `packages/visualization`, `packages/wasm` [O].

## Hidden contracts [O]

| Contract | Where |
|---|---|
| Needs `git` on PATH, or `REPODNA_GIT` | `repodna-git/src/runner.rs:104-107` |
| User config + project `repodna.toml` both read unless `--no-user-config` / `--no-project-config` | CLI help |
| Analyses stored in a user-level store by default (we sandboxed it via `USERPROFILE` in Phase 0) | Phase 0 run |

## Tests [O]

848 `#[test]` functions across crates; fixtures in `fixtures/`; benchmarks in `benchmarks/`.
CodeQL and CI workflows present.
