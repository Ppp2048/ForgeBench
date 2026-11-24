# limoxel: reusable components

**1** directly reusable · **2** through an adapter · **3** reference only · **4** not relevant.

| Capability | Evidence | Class | Use in ForgeBench |
|---|---|---|---|
| Go symbol extraction via `go/ast` | `repository/symbol/parser.go` | **3** | codegraph already covers Go with measured accuracy |
| Module/build-system detection from manifests | `repository/language/analyzer.go:305-315` | **3** | Pattern for ForgeBench's own build detection |
| Call graph queries (`graph call`) | CLI | **4** | Duplicates codegraph, Go only |
| Search, intel, knowledge graph | `capabilities/intelligence/` | **4** | |
| Plugin SDK, marketplace, enterprise | `plugin/`, `sdk/`, `capabilities/plugin/` | **4** | |
