# limoxel: source code analysis

[O] observed · [D] docs · [I] inferred.

## Where the code is [O]

| Area | Lines | Notes |
|---|---|---|
| `capabilities/plugin/marketplace` | 4,745 | Plugin marketplace |
| `capabilities/plugin/enterprise` | 4,019 | Enterprise features |
| `capabilities/plugin/security` | 3,425 | Plugin security |
| `capabilities/repository/xref` | 3,368 | Cross-references |
| `capabilities/intelligence/crossrepo` | 3,197 | Cross-repo analysis |
| `capabilities/intelligence/navigation` | 3,095 | |
| `capabilities/intelligence/semantic` | 2,945 | |
| `capabilities/repository/query` | 2,500 | Search |
| `capabilities/repository/dependency` | 2,261 | |
| `capabilities/repository/graph` | 2,169 | |
| `capabilities/repository/symbol` | 1,993 | Go AST symbol extraction |

About 22% of the code is the plugin platform (marketplace, enterprise, security) [O].
The analysis that would matter to ForgeBench (symbol, xref, dependency, graph, query) is
about 12,000 lines [O].

## Parsing engine

Go standard library `go/parser` + `go/ast` (`repository/symbol/parser.go:5-6`); functions
`parseGoFile`, `extractFuncDecl`, `extractGenDecl`, `extractTypeSpec`,
`extractFuncSignature` [O]. No tree-sitter, no parser for any other language [O].

## Language support

- Symbols: Go only [O].
- Modules/build systems: Go modules, npm, Cargo, Maven, Gradle, Python
  (`repository/language/analyzer.go:305-315`) [O].

## Graph representation

Symbol IDs of the form `symbol:<package path>.<Name>` with call relationships, as shown in
`graph call` output [O]. Callee names are partly unresolved (`symbol:c.Pos`,
`symbol:err.Error` refer to local variables, not definitions) [O].

## Search

`search` command over "entities and files" (`repository/query/search.go`, uses `regexp`) [O].

## Interfaces

- **CLI**: analyze, close, info, init, open, reload, repo, scan, statistics, validate,
  search, intel, graph (`call`, `dependency`, `module`), completion, interactive, version;
  `--format json` / `--json` [O].
- **SDK**: public Go packages `sdk/` and `plugin/` for writing plugins [O].
- **MCP**: none [O].

## Hidden contracts

- `-r` is resolved to the enclosing git root, not the given subfolder (Phase 0: analysing
  `examples/image-resizer` reported the whole repo's 256 files) [O].

## Tests

122 `_test.go` files [O]. 34 commits total, so test history is short [O].
