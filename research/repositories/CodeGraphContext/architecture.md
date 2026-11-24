# CodeGraphContext: architecture

[O] observed · [D] docs · [I] inferred.

## Component architecture (from `src/codegraphcontext/` packages) [O]

```
   cgc CLI (typer)            MCP server (stdio)         HTTP API (FastAPI)      viz server
   cli/main.py 3.8k lines     server.py + tool_          api/app.py, router.py,  viz/server.py
          │                   definitions.py (29 tools)  mcp_sse.py, auth.py          │
          └────────────────────────┬───────────────────────────┬──────────────────────┘
                                   ▼                           ▼
                tools/  graph_builder.py ─► languages/*.py (33 tree-sitter extractors)
                        indexing/resolution/ (calls.py 3.2k, inheritance.py 1.3k)
                        indexing/persistence/writer.py (2.7k)
                        scip_indexer.py (optional SCIP input)
                        code_finder.py (queries)
                                   │
                                   ▼
                core/database.py  ── backend selected at runtime ──┐
          ┌──────────────┬──────────────┬───────────────┬─────────┴────┬──────────────┐
     FalkorDB Lite   FalkorDB remote   KuzuDB (embedded)  LadybugDB   Neo4j / Nornic
     (Unix only)     (Redis protocol)  database_embedded_kuzu.py      (server/Docker)
```

Other core pieces: `jobs.py` (background indexing jobs), `watcher.py` (watchdog),
`cgc_bundle.py` + `bundle_registry.py` (pre-built graph "bundles" downloadable from a
registry), `simulator.py` (architectural change simulation) [O].

## Data flow: `cgc index <path>`

1. CLI resolves a "context" and a DB backend (`DEFAULT_DATABASE`, `CGC_RUNTIME_DB_TYPE`,
   config) [O, run output "Using database: kuzudb (source: …)"].
2. Files filtered by `.cgcignore` (`core/cgcignore.py`) and `pathspec` [O].
3. Per-language extractor in `tools/languages/` walks the tree-sitter tree [O]. Grammars come
   from `tree-sitter-language-pack`, downloaded on first use into a cache folder [O, Phase 0 error].
4. `indexing/resolution/calls.py` resolves call targets and assigns `confidence`,
   `resolution_tier`, `confidence_label`, `resolution_method` on `CALLS` edges
   (`embedded_schema.py:81-82`) [O].
5. `indexing/persistence/writer.py` writes nodes and relationships to the backend [O].
6. Timing table printed per phase (`calls_resolve`, `calls_write`, `framework_links`) [O, run].

## Storage architecture

A property graph with ~30 node tables and many relationship tables, defined once in
`core/embedded_schema.py` and applied to each backend [O]. Main relationships: `CONTAINS`,
`CALLS`, `IMPORTS`, `INHERITS`, `IMPLEMENTS`, `INCLUDES`, `METACLASS`, `EMBEDS`,
`PREVIEWS` [O]. Function nodes store `source`, `cyclomatic_complexity`, `http_method`,
`http_path` and an `embedding` vector [O].

## Execution architecture

- CLI (`cgc`), MCP over stdio, MCP over SSE via FastAPI (`api/mcp_sse.py`), a visualisation
  web server, Docker image and k8s manifests (`Dockerfile`, `docker-compose.yml`, `k8s/`) [O].
- Long-running jobs with `check_job_status` / `list_jobs` MCP tools [O].
- Context switching: multiple graphs, one active at a time (`switch_context`) [O].
