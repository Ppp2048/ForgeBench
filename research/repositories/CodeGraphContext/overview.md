# CodeGraphContext (CGC): overview

[O] observed in source, config or a run · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\CodeGraphContext` |
| Remote | github.com/CodeGraphContext/CodeGraphContext |
| Commit analysed | `d95fdf4` (2026-11-21) |
| Version | 0.6.13, "Development Status :: 3 - Alpha" (`pyproject.toml`) [O] |
| License | MIT [O] |
| Language | Python ≥3.10, ~59,800 lines in `src/codegraphcontext` [O] |
| History | 2,053 commits since 2025-08-17; 268 distinct authors; main author 1,228 commits [O] |
| CI | 14 workflows incl. `test.yml`, `e2e-tests.yml`, `parser-audit.yml`, `db-parity-check.yml`, CodeQL [O] |

## What it is

An MCP server and CLI that parses repositories with tree-sitter and writes a **property
graph** (functions, classes, files, modules, calls, imports, inheritance, plus database
tables, Spring beans, Maven/Gradle modules) into one of several graph databases, then answers
questions through Cypher queries and ~29 MCP tools [O: `tool_definitions.py`,
`core/embedded_schema.py`].

## Why it matters to ForgeBench

It overlaps codegraph (symbol + call graph) but adds a richer node model, more languages
(33 language modules), SCIP-based indexing, complexity metrics, dead-code search and an
arbitrary Cypher query tool.

## Executable evidence (Phase 0)

- Installed with uv from a local clone. Failed on Python 3.14: FalkorDB Lite is not
  supported on Windows, and `kuzu` has no Windows wheel for 3.14 (the repo's own
  `pyproject.toml` comment says the same) [O].
- On Python 3.13 with KuzuDB: indexed the `image-resizer` example in 21.2 s and
  `find name resize` returned `worker.py:18` [O].
- It wrote a default config into the real home folder on first run until `USERPROFILE`
  and `HOME` were redirected [O].
