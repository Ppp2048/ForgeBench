# codegraph: source code analysis

[O] observed · [D] docs · [I] inferred.

## Largest modules (lines, `wc -l`) [O]

| File | Lines | Role |
|---|---|---|
| `src/resolve.rs` | 3,712 | Reference resolution: imports, scopes, receivers |
| `src/resolve_types.rs` | 3,512 | Type-aware resolution (method receivers, fields) |
| `src/infer.rs` | 3,060 | Local type inference feeding the resolver |
| `src/extract.rs` | 2,749 | tree-sitter capture → symbols and raw edges |
| `src/query.rs` | 2,197 | All read queries |
| `src/macros.rs` | 1,301 | C/C++/Rust macro handling |
| `src/mcp.rs` | 1,230 | MCP JSON-RPC server + tests |
| `src/index.rs` | 1,190 | Walk, parallel parse, incremental logic |

Resolution and inference are ~10,000 lines, about 40% of the code. That is where the
accuracy claims come from [I].

## Parsing engine

tree-sitter 0.27 with per-language grammar crates (`tree-sitter-c`, `-cpp`, `-go`,
`-javascript`, `-python`, `-rust`, `-typescript`) and `.scm` query files in `queries/<lang>/`
(`Cargo.toml` dependencies) [O]. `src/tsfix.rs` patches grammar quirks [I from name, 123 lines].

## Graph representation and database schema (`src/store.rs:20-112`) [O]

| Table | Key columns |
|---|---|
| `meta` | key/value |
| `repos` | `root` (unique), `indexed_at`, `write_started`, `owner`, `markers`, counts of symbols/edges by confidence |
| `files` | `repo_id`, `path`, `lang`, `hash`, `mtime`, `size`, `lines`, `module`, `package`, `parse_errors` |
| `symbols` | `file_id`, `parent_id`, `name`, `kind`, `qname`, `qkey`, `container`, start/end line+col, `signature`, `doc`, `exported`, `recv`, `ret`, `fields` |
| `edges` | `from_symbol`, `name`, `qualifier`, `kind`, `line`, `col`, `to_symbol`, `to_file`, `confidence`, `extra` |
| `symbols_fts` | FTS5 virtual table, `tokenize='trigram'`, over `name, qname, doc` |

Enums (`src/model.rs`) [O]:
- `SymKind`: Function, Method, Class, Struct, Interface, Trait, Enum, Type, Const, Var, Module, …
- `EdgeKind`: `call`, `ref`, `impl`, `inherit`, `import`, `value`
- `Confidence`: `exact`, `likely`, `name_only`

## Search system

`query::find` (`query.rs:419`) tiers: exact → qualified → prefix → substring (FTS5 trigram) →
doc text → fuzzy [D, `--help`; O, function]. Queries >256 bytes rejected; fuzzy tier skipped
above 300,000 symbols [D, CHANGELOG].

## Query API (`pub fn` in `src/query.rs`) [O]

`find`, `def`, `refs`, `call_tree` (callers/callees), `outline`, `path`, `impact`, `hotspots`,
`graph` (DOT/Mermaid), `status`, `find_files`, `repo_containing`.

## MCP interface (`src/mcp.rs:126-242`) [O]

Eight tools: `codegraph_find`, `codegraph_def`, `codegraph_refs`, `codegraph_callers`,
`codegraph_callees`, `codegraph_outline`, `codegraph_impact`, `codegraph_status`.
No write tools. `path`, `hotspots` and `dot` are CLI only [O: absent from the tool list].

## CLI interface [O, `codegraph --help`]

`index, find, def, refs, callers, callees, outline, path, impact, hotspots, dot, status,
config, version, watch, mcp`; global `--json` emits exactly one `{"ok":…}` document.

## SDK / library interface

A Rust library crate (`src/lib.rs`) with all modules public; `index::index_sources`
(`index.rs:904`) indexes in-memory files [O]. There is no Python/JS binding and no stability
promise for the library API [I: no docs say so; version 0.1.x].

## Hidden contracts [O]

| Contract | Where |
|---|---|
| Env `KIT_CONFIG_DIR`, `KIT_DATA_DIR` choose config and DB location | `config.rs:157-172` |
| Home from `USERPROFILE` then `HOME` | `config.rs:148-150` |
| `NO_COLOR`, `CODEGRAPH_TRACE`, `CODEGRAPH_VERIFY_RESIDENT` debug switches | `main.rs:130`, `util.rs:423`, `resolve.rs:936` |
| One DB shared by all indexed repos; writers coordinate via `repos.owner` | `store.rs:27-31` |
| Changing a module-layout file forces a full repo re-index | `store.rs:33-35` |

## Tests and evaluation [O]

190 `#[test]` functions across `tests/*.rs` and `src/*.rs`. Accuracy bench in `bench/`
(SCIP ground truth, `bench/results/accuracy.json`). Agent eval harness in `evals/agent/`
compares grep-only vs codegraph tools on 31 questions; currently run against a scripted
fake LLM (`docs/AGENT-EVAL.md`) [D].
