# limoxel: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Language | Go 1.26.5 | `go.mod` |
| Dependencies | none outside the standard library | `go.mod` has no `require` block |
| Parsing | `go/parser`, `go/ast` (Go only) | `repository/symbol/parser.go` |
| Storage | in memory, no database | no DB module; nothing written to the repo |
| CLI | hand-written (`internal/cli`), shell completion | CLI help |
| Extensibility | Go plugin SDK, marketplace | `plugin/`, `sdk/`, `capabilities/plugin/` |
| CI | GitHub Actions, CodeQL, dependency review | `.github/workflows/` |

## Install requirements

Go 1.26.5+ to build (`go build ./cmd/limoxel`); the result is a single binary with no
runtime dependencies [O, Phase 0].

## Maturity and maintenance

Version 1.5.1 but only 34 commits from one author over seven weeks; last commit 2026-09-21,
two months before this analysis [O]. Version number overstates maturity [I].
