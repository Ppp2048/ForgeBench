# codegraph: architecture

[O] observed in source · [D] repo docs · [I] inferred.

## Component architecture

```
                 ┌──────────────── codegraph.exe (one process) ────────────────┐
  CLI args ───►  │ main.rs / cli.rs (clap)          mcp.rs (JSON-RPC on stdio) │ ◄── MCP client
                 │        │                                 │                  │
                 │        ▼                                 ▼                  │
                 │   index.rs ──► extract.rs ──► resolve.rs / resolve_types.rs │
                 │   (walk +       (tree-sitter     (bind refs to defs,        │
                 │    rayon)        queries/*.scm)   confidence per edge)      │
                 │        │              │                 │                  │
                 │        └──────────────┴──────► store.rs (rusqlite) ◄── query.rs ──► output.rs / render.rs
                 │                                      │                       (text, JSON, DOT, Mermaid)
                 │   watch.rs (notify) ── re-index on change                    │
                 └──────────────────────────────────────┼──────────────────────┘
                                                        ▼
                                          <data_dir>/graph.db (SQLite + FTS5)
```

All modules are `pub mod` in `src/lib.rs:10-40` [O]. The `graph` Cargo feature builds the
store, resolver, indexer and queries **without** the CLI, MCP server and watcher
(`Cargo.toml:54-56`) [O]; that is what the browser build `crates/codegraph-web` uses [O].

## Module dependencies [I from `use` statements and file roles]

`main → cli, config, index, query, mcp, watch, output` ·
`index → extract, resolve, store, config, util` ·
`extract → lang, model, tsfix, macros, infer` ·
`resolve → resolve_types, store, model` ·
`query → store, model` ·
`mcp → query, index, config` · `render → query`.

## Data flow: indexing

1. `index.rs:148` builds an `ignore::WalkBuilder` per root: honours `.gitignore`,
   hidden entries, `skip_dirs`, refuses symlinks and secret files [O, CHANGELOG security notes].
2. Files are read through `util::read_bounded` (size cap `max_file_kb`) [O, CHANGELOG].
3. `index.rs:757` parses files in parallel with rayon; `extract.rs` runs per-language
   tree-sitter queries from `queries/<lang>/` and emits symbols and unresolved edges [O].
4. `resolve.rs` binds each edge to a target symbol and records confidence [O].
5. `store.rs` writes `repos/files/symbols/edges` and keeps the trigram FTS index in sync [O].
6. Incremental: file `hash` + `mtime` skip unchanged files; a change to module-layout files
   (`markers`, e.g. `go.mod`, `Cargo.toml`) re-indexes the whole repo (`store.rs:33-35`) [O].

## Sequence: `codegraph callers X` (or MCP `codegraph_callers`)

```
client ─► main/mcp ─► query::resolve_target(spec) ─► SELECT symbols (exact/qualified/prefix)
                     ─► query::call_tree(dir=callers) ─► SELECT edges WHERE to_symbol=?  (repeat per depth)
                     ─► output.rs ─► text tree or {"ok":…} JSON
```
[O: `query.rs:292`, `query.rs:1127`]

## Storage architecture

One SQLite file at `data_dir()/graph.db` (`config.rs:169-178`) [O]. Data dir defaults
under the user config dir; overridable with `KIT_DATA_DIR` / `KIT_CONFIG_DIR`
(`config.rs:157-172`) [O]. Schema: see `source-code-analysis.md`.

## Execution architecture

- Single process, no daemon required. `watch` (notify) is an optional long-running mode [O].
- `mcp` runs a stdio server with **read-only** tools that auto-refresh the index [D, `--help`].
- A process/owner token in `repos.owner` + `write_started` detects concurrent or crashed
  writers on the same DB (`store.rs:27-31`) [O].
- wasm32 build exists for a browser demo (`crates/codegraph-web`) [O].
