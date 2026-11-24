# RepoDNA: strengths and limitations

## Strengths

- **Git history built in:** history, hotspots by change, timeline snapshots, contributor
  activity, and analysis at any `--commit` [O].
- **Build-system and test-framework detection** from dependencies, configs and files
  (`repodna-project/src/tools.rs`) [O]. ForgeBench needs to know how to build and test a repo.
- **Broad language coverage:** 24 languages via lexical specs [O].
- **Versioned JSON artifact** with a published JSON Schema; `--format json` [O].
- **Evidence on every finding** (`Evidence`, `Finding` types) [O].
- **Privacy modes** (`local`, `share`, `public`) [O].
- **Mature engineering:** 848 tests, CodeQL, frequent releases [O].

## Limitations

- **Lexical parsing only.** Module- and file-level edges, no symbol-level call graph or
  resolution confidence [O/I]. Not suitable for precise task scoping.
- **Detects test frameworks but does not run tests** or link tests to code [O].
- **Heavy for what ForgeBench needs:** AI, reports, web, desktop and card generation are
  most of the code [O, crate sizes].
- **No MCP server** [O].
- **Rust crates are not published** (`publish = false`), so library reuse means vendoring,
  which ForgeBench rules out [O].
- Single main author [O].
- Apache-2.0 requires keeping NOTICE attribution if anything is redistributed [O].
