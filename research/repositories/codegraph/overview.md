# codegraph: overview

**Evidence key:** **[O]** observed in source, config or a command run; **[D]** stated in the
repo's own docs; **[I]** inferred by us.

| | |
|---|---|
| Path | `D:\sideproject\codegraph` |
| Remote | github.com/crowbett/codegraph |
| Commit analysed | `0dbef57` (2026-10-25) |
| Version | 0.1.2 (`Cargo.toml`) [O] |
| License | MIT (`LICENSE`, `Cargo.toml`) [O] |
| Language | Rust, edition 2021, `rust-version = "1.85"` [O] |
| Size | ~25,300 lines of Rust in `src/` + `crates/codegraph-web` [O] |
| History | 222 commits, one author ("Corbett"), first commit 2026-09-25 [O, `git log`] |
| CI | `.github/workflows/ci.yml`, `release.yml` [O] |

## What it is

A single Rust binary that walks one or more repositories, parses supported files with
tree-sitter, extracts symbols and references, **resolves** references to definitions
(with a per-edge confidence of `exact`, `likely` or `name_only`), and stores the result
in one SQLite database. The same binary answers queries from a CLI or over MCP on stdio
(`src/main.rs`, `src/mcp.rs`) [O].

Languages: Go, Rust, C, C++, TypeScript/TSX, JavaScript, Python (`src/lang.rs:52-61`,
`queries/<lang>/`) [O]. The README says "8 languages" because TS and TSX count separately [I].

## Why it matters to ForgeBench

ForgeBench must scope a feature: which symbols a change touches, who calls them, and what
breaks if they are removed. codegraph answers exactly those questions (`callers`,
`callees`, `impact`, `refs`, `path`) and publishes measured accuracy against compiler
ground truth (`docs/ACCURACY.md`: 99.5% callers recall, 0.6% false call edges) [D].

## Executable evidence (Phase 0, 2026-11-23)

- `cargo build --release --locked` succeeded on Windows in about 4.5 min [O].
- On the architecture-skills `image-resizer` example: indexed 4 files, 16 symbols,
  75 edges in 0.06 s; `callers resize` returned `main` at `worker.py:38`;
  `callees main` listed 8 calls; `dot resize` rendered to SVG with Graphviz [O].
