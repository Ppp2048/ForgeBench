# CodeGraphContext: source code analysis

[O] observed · [D] docs · [I] inferred.

## Largest modules (lines) [O]

| File | Lines | Role |
|---|---|---|
| `cli/main.py` | 3,812 | All CLI commands |
| `tools/indexing/resolution/calls.py` | 3,197 | Call resolution |
| `tools/indexing/persistence/writer.py` | 2,714 | Graph writes |
| `tools/languages/kotlin.py` | 2,377 | Kotlin extractor |
| `tools/code_finder.py` | 1,897 | Query layer |
| `core/cgc_bundle.py` | 1,777 | Bundle import/export |
| `core/database_embedded_kuzu.py` | 1,651 | KuzuDB backend |
| `cli/config_manager.py` | 1,443 | Config files and contexts |

CLI, config and setup wizard code is ~8,000 lines; indexing and resolution ~9,000 [I].

## Parsing engine

tree-sitter (`>=0.24,<0.26`) with `tree-sitter-language-pack` (`<1.21.0`, pinned because
1.21 broke Haskell class extraction, comment in `pyproject.toml`) and `tree-sitter-c-sharp` [O].
Optional SCIP input: `tools/scip_indexer.py` detects a project language and parses an
`index.scip` produced by an external SCIP indexer (`parse`, line 540) [O].

Language modules (`tools/languages/`) [O]: c, cpp, csharp, css, dart, elisp, elixir, go,
gradle, haskell, hcl, html, java, javascript, kotlin, lua, maven, mybatis, perl, php, python,
ruby, rust, scala, solidity, svelte, swift, typescript, typescriptjsx, vue (+ helpers).

## Graph representation and schema

Kuzu-style DDL in `core/embedded_schema.py` [O]:
- **Node tables** (lines 9-41): Repository, File, Directory, Module, Function, Class,
  Variable, Trait, Interface, Macro, Struct, Enum, EnumMember, Union, Annotation, Record,
  Property, Parameter, Mixin, Extension, Object, DbTable, Datasource, DbColumn,
  RedisKeyPattern, ExternalClass, GradleModule, MavenModule, ExternalLibrary.
- **Relationship tables** (line 47 on): CONTAINS, CALLS (with `confidence` DOUBLE,
  `resolution_tier`, `confidence_label`, `resolution_method`), IMPORTS, INHERITS, IMPLEMENTS,
  INCLUDES, METACLASS, EMBEDS, PREVIEWS, …
- `Repository.commit_hash` records the indexed commit [O].

## Search systems

`code_finder.py` (name/pattern search), `execute_cypher_query` (arbitrary Cypher), an
`embedding DOUBLE[]` property on Function for vector search [O]. Embedding providers are
read from env (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `LITELLM_MODEL`, …) [O].

## MCP interface (`tool_definitions.py`) [O]

29 tools: add_code_to_graph, add_package_to_graph, analyze_architectural_evolution,
analyze_code_relationships, calculate_cyclomatic_complexity, check_job_status,
delete_repository, discover_codegraph_contexts, execute_cypher_query, find_code,
find_datasource_nodes, find_dead_code, find_java_spring_beans, find_java_spring_endpoints,
find_most_complex_functions, generate_report, get_repository_stats, list_graphs,
list_indexed_repositories, list_jobs, list_watched_paths, load_bundle,
search_registry_bundles, simulate_architectural_change, simulate_metrics, switch_context,
unwatch_directory, visualize_graph_query, watch_directory.

Note: several tools **write** (add_code_to_graph, delete_repository, watch_directory) and
`execute_cypher_query` runs arbitrary queries [O].

## CLI and SDK

CLI `cgc` / `codegraphcontext` (typer; `project.scripts`) [O]. Python package importable,
but no documented library API [I]. FastAPI HTTP API in `api/` [O].

## Hidden contracts (env vars, `grep os.environ/getenv`) [O]

`DEFAULT_DATABASE`, `CGC_RUNTIME_DB_TYPE`, `CGC_RUNTIME_DB_PATH`, `NEO4J_*`, `FALKORDB_HOST/
PORT/GRAPH_NAME/USERNAME/PASSWORD/SSL`, `NORNIC_URI/USERNAME/PASSWORD`, `OPENAI_API_KEY`,
`GEMINI_API_KEY`, `LITELLM_MODEL`, provider keys; `TREE_SITTER_LANGUAGE_PACK_CACHE_DIR`
(from the grammar package) [O, Phase 0]. Config at `~/.codegraphcontext/` (`config_manager.py:69`) [O].

## Known accuracy issues (the repo's own audits) [D]

- `CGC_CALL_GRAPH_AUDIT_REPORT.md` (2026-06-11): indexer output compared with a golden graph
  on 21 projects.
- `CGC_GRAPH_INCONSISTENCIES.md`: "100 items", a fix backlog of graph-building
  inconsistencies.
- `CGC_E2E_BUG_REPORT.md` (2026-06-09, v0.4.16): end-to-end bugs, including config bleed.
These predate the current 0.6.13; which items are fixed was not verified [I].

## Tests [O]

294 `test_*.py` files under `tests/` (unit, integration, e2e, perf, fixtures).
