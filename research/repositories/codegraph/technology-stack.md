# codegraph: technology stack

All rows observed in `Cargo.toml` unless marked.

| Concern | Choice |
|---|---|
| Language | Rust 2021, MSRV 1.85 |
| Parsing | tree-sitter 0.27 + grammars for C, C++, Go, JavaScript, Python, Rust, TypeScript |
| Storage | SQLite via `rusqlite` 0.40 (`bundled`), FTS5 trigram |
| Parallelism | `rayon` |
| File walking | `ignore` (ripgrep's walker, honours `.gitignore`) |
| Watching | `notify` 8 |
| CLI | `clap` 4 derive |
| Serialization | `serde`, `serde_json`, `toml` |
| Hashing | `xxhash-rust` (xxh3) for file hashes |
| Allocator | `mimalloc` (optional) |
| Browser build | wasm32-unknown-unknown, `crates/codegraph-web` |
| Task runner | `Taskfile.yml` (go-task), optional |
| CI | GitHub Actions `ci.yml`, `release.yml` |

## Install requirements

- From source: Rust 1.85+ and a C compiler (SQLite and grammars are C) [D README:42].
  On Windows that means the MSVC Build Tools [O, Phase 0 link failure before install].
- Prebuilt packages are described in `docs/INSTALL.md` / `docs/PACKAGES.md` [D; not tested].
- Runtime: none beyond the binary; the DB is created on first `index` [O].

## Maturity and maintenance

- Version 0.1.2, single maintainer, 222 commits in one month (2026-09-25 → 2026-10-25) [O].
- Active, very recent and fast-moving; API may change [I].
- Strong test and benchmark culture: 190 unit/integration tests, accuracy and scale benches,
  security hardening entries in the changelog [O].
