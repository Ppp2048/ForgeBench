# CodeGraphContext: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Language | Python ≥3.10 (3.14 listed, but not usable on Windows) | `pyproject.toml` |
| Parsing | tree-sitter, tree-sitter-language-pack (<1.21), tree-sitter-c-sharp; optional SCIP | `pyproject.toml`, `scip_indexer.py` |
| Graph DBs | FalkorDB Lite, FalkorDB remote, KuzuDB, LadybugDB, Neo4j, Nornic | `core/database_*.py` |
| CLI | typer, rich, inquirerpy | dependencies |
| MCP | `mcp` package; stdio + SSE | `server.py`, `api/mcp_sse.py` |
| HTTP | FastAPI, uvicorn | dependencies, `api/` |
| Watching | watchdog | dependencies |
| Other | jsonschema, pyyaml, nbformat/nbconvert (notebooks), pathspec, requests, protobuf, cryptography | dependencies |
| Packaging | PyPI, Docker, k8s, PyInstaller spec (`cgc.spec`) | repo root |

## Install requirements

- Python 3.10–3.13 on Windows (KuzuDB has no Windows wheel for 3.14) [O + `pyproject.toml` comment].
- A graph backend: KuzuDB (embedded, pip), or Neo4j/FalkorDB server (Docker) [O].
- Network on first index to download tree-sitter grammars, unless pre-cached [O].
- Heavy default install: 27 runtime dependencies, including three DB drivers and FastAPI [O].

## Maturity and maintenance

- Alpha (0.6.x), but the oldest and most collaborative project here: 2,053 commits since
  2025-08, 268 contributors [O].
- Large CI matrix including parser audits and DB parity checks [O].
- Self-reported accuracy backlog of 100 graph inconsistencies (June 2026) [D].
