# limoxel: architecture

[O] observed · [D] docs · [I] inferred.

## Component architecture (non-test Go lines per package) [O]

```
 cmd/limoxel (34) ──► internal/cli (776) ──► internal/engine (771) ──► internal/platform (3,365)
                                                   │
             ┌─────────────────────────────────────┼─────────────────────────────────────┐
             ▼                                     ▼                                     ▼
  capabilities/repository (18,298)    capabilities/intelligence (15,481)    capabilities/plugin (17,634)
   discovery, language, metadata,      analysis, semantic, navigation,       marketplace, enterprise,
   indexing, symbol (Go AST),          crossrepo, knowledgegraph,            security, runtime, adapter,
   xref, dependency, graph, query      reasoning                             model
             │
  capabilities/cli (11,595): config, reporting, diagnostics      capabilities/sdk (5,922)
  internal/{parser,language,extension,filesystem,workspace} (~3,500): lifecycle + registries
  public: plugin/ (3,334), sdk/ (1,714)
```

## Data flow: `limoxel -r <repo> statistics` [I from package names, O for outputs]

1. `repository/discovery` walks files (1,315 lines).
2. `repository/language` detects modules from manifests and assigns build systems [O].
3. `repository/symbol` parses **Go files only** with `go/parser` [O].
4. `repository/xref` and `repository/dependency` build relationships (calls, deps) [O by name].
5. `repository/graph` + `intelligence/knowledgegraph` hold the in-memory graph [I].
6. `cli/reporting` prints text or JSON (`--format json`) [O, help].

## Storage architecture

No persistent database found: no SQLite or other DB in `go.mod`, and nothing was written into
the analysed repo [O]. Each command re-analyses the repo (~14 s on 605 files) [O/I].

## Execution architecture

Single static Go binary; also an interactive REPL (`-i`, `interactive`) and `open/close`
"repository session" commands [O, help]. No MCP server: no `mcp` or `jsonrpc` code found [O].
