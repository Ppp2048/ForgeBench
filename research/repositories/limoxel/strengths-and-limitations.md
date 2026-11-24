# limoxel: strengths and limitations

## Strengths

- **Zero dependencies:** standard-library Go, one static binary [O].
- **Accurate Go parsing** using Go's own parser [O].
- **Module and build-system detection** for six ecosystems [O].
- **Leaves the analysed repo untouched** and needs no database [O].

## Limitations

- **Symbol and call data for Go only** (0 symbols on Python) [O]. This alone rules it out as
  a general engine.
- **Callee resolution is shallow:** local variables appear as callees (`c.Pos`, `err.Error`) [O].
- **No persistence:** each command re-analyses (~14 s for 605 files) [O].
- **Most code is platform scaffolding** (plugin marketplace, enterprise, security) with no
  value for ForgeBench [O].
- **No MCP server, no git history, no test mapping** [O].
- **Low activity:** 34 commits, one author, no commits since 2026-09-21 [O].
- `-r` silently widens to the git root [O].
