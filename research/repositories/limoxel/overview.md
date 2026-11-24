# limoxel: overview

[O] observed in source, config or a run · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\limoxel` |
| Remote | github.com/unhield/limoxel |
| Commit analysed | `8ed1772` (2026-09-21) |
| Version | 1.5.1 (`limoxel --version`) [O] |
| License | MIT [O] |
| Language | Go 1.26.5, **no third-party modules** in `go.mod` (standard library only) [O] |
| Size | ~82,000 lines of non-test Go; 69,000 of them in `internal/capabilities` [O] |
| History | 34 commits, one author, 2026-08-04 → 2026-09-21 [O] |
| CI | `ci.yml`, `codeql.yml`, `dependency-review.yml`, `release.yml`, docs workflows [O] |

## What it is

A CLI that calls itself "Engineering Knowledge Infrastructure": it scans a repository,
detects modules and build systems, extracts symbols and relationships, and offers search,
"intelligence" (architecture explanation, reasoning) and a knowledge-graph query interface
(`graph call|dependency|module`) [O, CLI help]. It has a large plugin system with a
marketplace, enterprise and security layers (`internal/capabilities/plugin/`, 17,600 lines)
and a Go SDK (`sdk/`, `plugin/`) [O].

## Key finding

**Symbol extraction is Go-only.** `internal/capabilities/repository/symbol/parser.go` uses
Go's own `go/parser` and `go/ast`, and `parseGoFile` is the only file parser there [O].
Other languages are only detected at module level from manifests (npm, Cargo, Maven, Gradle,
Python) in `repository/language/analyzer.go:305-315` [O].

## Executable evidence

- Python sample (Phase 0): `Total Symbols: 0` [O].
- Go repo (a local clone of limoxel itself): 7,526 symbols, 20,202 relationships in about
  14 s; `graph call parseGoFile` returned 1 caller (`(*Engine).ParseIncremental`) and
  17 callees [O]. It wrote no files into the analysed repo [O, `git status`].
