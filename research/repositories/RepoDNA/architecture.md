# RepoDNA: architecture

[O] observed · [D] docs · [I] inferred.

## Component architecture (crate graph from each `Cargo.toml` `[dependencies]`) [O]

```
                         repodna-cli ──► repodna-server (tiny_http) ──► repodna-app
                              │                                            │
                              ▼                                            ▼
   repodna-ai ◄──────── repodna-app ──────► repodna-engine ◄──── repodna-wasm
 (LLM explain,          (use cases)            │  pipeline.rs
  optional)                                    ▼
      ┌──────────┬───────────┬──────────┬──────────┬───────────┬──────────┬───────────┐
  discovery     git      dependencies architecture quality    security   project   evolution
      │        (shells        │          │           │          │       (build/test   │
      │         out to git)   │          │           │          │        detection)   │
      └──────────┴───────────┴────── parser (lexical) ───────────┴──────────┴───────────┘
                                         │
                                    repodna-core  (config, findings, evidence, edges, metrics)
   repodna-store (SQLite) ◄── engine     repodna-report (HTML/MD/JSON/card)   repodna-plugin
```

`repodna-core` has no internal dependencies; every other crate depends on it [O].
`repodna-engine` is the hub: it depends on 10 analysis crates [O].

## Data flow: `repodna analyze <path> [--commit SHA]`

1. **Input** (`engine/src/input.rs`): a directory, archive or git URL; `repodna-git/clone.rs`
   clones remote inputs [O by file names; I for exact behaviour].
2. **Discovery** walks files and classifies them (`repodna-discovery`) [O].
3. **Git history** shells out to the `git` executable (`repodna-git/src/runner.rs:107`,
   overridable with `REPODNA_GIT`) [O].
4. **Parsing** uses declarative lexical language specs (`repodna-parser`), extracting imports,
   symbols and file references; no syntax tree [O].
5. **Analysis crates** produce module/file edges, metrics and `Finding`s with `Evidence` [O, core types].
6. **Pipeline** (`engine/src/pipeline.rs:337 analyze`) assembles one artifact validated by
   `schemas/repodna-artifact.schema.json` [O].
7. **Store** writes a scan row + metrics + findings and the artifact JSON to SQLite [O].
8. **Report** renders HTML/Markdown/JSON/card from the stored artifact [O].

## Storage architecture (`repodna-store/src/schema.rs`) [O]

`repositories`, `scans` (holds the whole `artifact` as text plus summary counts),
`metrics` (scan, metric, value), `findings` (scan, rule, severity, title), `cache_entries`.
The scan artifact is the source of truth; tables are summaries for listing and comparison [I].

## Execution architecture

- CLI binary (`repodna`), optional local HTTP server (`tiny_http`, `repodna-server`) used by
  the web UI, a desktop app (`apps/desktop`), and a WASM build (`repodna-wasm`,
  `packages/wasm`) for the browser [O].
- Optional AI "explain" through Anthropic, OpenAI, an HTTP endpoint or a command
  (`repodna-ai/src/provider/`), off unless configured [O, CLI help].
- Plugins: `repodna-plugin` crate plus examples `plugins/zig-language`, `plugins/license-headers` [O].
