# Repository inventory

Checked on 2026-11-23. All seven research repositories are cloned next to ForgeBench in
`D:\sideproject`, each on `main` with a clean working tree (`git status --porcelain` empty).
None were modified. No source was copied into ForgeBench. The four runnable tools were
later built and tested **outside** their repositories (see "Build and smoke test" below);
afterwards `git status --porcelain --ignored` was still empty in every repository.

| Repository | Remote | Commit (date) | License | Main language | Kind |
|---|---|---|---|---|---|
| codebase-analyzer | github.com/quangphu1912/codebase-analyzer | `380616e` (2026-04-08) | MIT | Markdown skills + Bash hooks | Claude Code plugin |
| architecture-from-codebase | github.com/super-wisdom/architecture-from-codebase | `38c5a22` (2026-09-15) | MIT | Markdown skill + SVG generator | Claude Code plugin |
| architecture-skills | github.com/cdvel/architecture-skills | `fb1be75` (2026-11-14) | MIT | Markdown skills | Claude Code plugin |
| RepoDNA | github.com/sanskarIN/RepoDNA | `785bbbf` (2026-11-21) | Apache-2.0 (has NOTICE) | Rust + TypeScript | CLI / app |
| CodeGraphContext | github.com/CodeGraphContext/CodeGraphContext | `d95fdf4` (2026-11-21) | MIT | Python | CLI + MCP server |
| limoxel | github.com/unhield/limoxel | `8ed1772` (2026-09-21) | MIT | Go | Platform + plugin SDK |
| codegraph | github.com/crowbett/codegraph | `0dbef57` (2026-10-25) | MIT | Rust | CLI + MCP server |

Full commit hashes are in the per-repository notes below.

## Per repository

### codebase-analyzer
- Commit `380616e5041e740f23395fe45bc514bc442deb2b`.
- What it is: 32 skills for codebase analysis, reverse engineering and development
  workflow, plus 3 agents. Bundles a copy of `obra/superpowers` under `vendor/`.
- Install: Claude Code plugin (`codebase-analyzer@ai-plugins`). No build step. Its
  SessionStart hook needs Bash (Git Bash is present).

### architecture-from-codebase
- Commit `38c5a228b7851b05fade65b8573af163b042e114`.
- What it is: one skill that turns a repository into a single offline HTML architecture
  reference with inline SVG diagrams and source links.
- Install: Claude Code plugin; the marketplace is at the repo root, the plugin in
  `./architecture-from-codebase`. **Not installed** (see skills-research).

### architecture-skills
- Commit `fb1be75f5ba572f718a90e1a82dc34f0f543b7fb`.
- What it is: 4 skills that write `ARCHITECTURE.md`, ADRs, a glossary and an architect's brief.
- Install: Claude Code plugin; installed and enabled.

### RepoDNA
- Commit `785bbbfe408579aff41411081ace0183cc628085`. Workspace version 1.5.0.
- What it is: local-first repository intelligence: architecture maps, history timelines,
  evidence-backed analysis reports.
- Requirements: Rust (edition 2024, so Rust 1.85+) for the `crates/*` workspace; Node
  `>=20.19` for the npm workspace. **Blocked:** Rust is not installed.
- License note: Apache-2.0 with a `NOTICE` file; any reuse must keep attribution.

### CodeGraphContext
- Commit `d95fdf41272acaa79be460fa4c1c7eb30d6300e6`. Package version 0.6.13.
- What it is: indexes code into a graph database and serves it to agents over MCP.
- Requirements: Python `>=3.10` (3.14 is listed as supported). Graph backend: FalkorDB
  Lite (default, Unix only), KuzuDB (fallback), Neo4j (needs Docker or a server). Can be
  installed with uv; not done yet.

### limoxel
- Commit `8ed17726fa732d00ceb6b98a1f07b77bb97d1009`.
- What it is: "engineering knowledge infrastructure": deterministic repository analysis
  and reporting, with a Go plugin SDK.
- Requirements: Go 1.26.5+. **Blocked:** Go is not installed.

### codegraph
- Commit `0dbef57e463cd7511376487146b875fb91b4050d`. Version 0.1.2.
- What it is: Rust CLI + MCP server that builds a tree-sitter symbol and call graph
  in SQLite, with measured accuracy against SCIP ground truth.
- Requirements: Rust 1.85+; `Taskfile.yml` uses the `task` runner (optional).
  **Blocked:** Rust is not installed.

## Build and smoke test (2026-11-23)

Everything lives in `D:\sideproject\tool-builds\` (about 1.3 GB, safe to delete):
Cargo output in `cargo-target/`, the limoxel binary in `bin/`, a Python venv in
`cgc-venv/`, logs in `logs/`, and per-tool sandbox home folders (`cg-home`, `cgc-home`,
`rd-home`) so the tools kept their state out of the real user profile. Each tool was
run against `fixture/`, a local `git clone` of architecture-skills, mostly its small
Python example `examples/image-resizer`.

| Tool | How it was built | Build | Smoke test |
|---|---|---|---|
| codegraph 0.1.2 | `cargo build --release --locked`, `CARGO_TARGET_DIR` outside the repo | OK, about 4.5 min | Indexed 4 files in 0.06 s; `callers resize` and `callees main` correct; `dot resize` rendered to SVG with Graphviz |
| RepoDNA 1.5.0 (CLI only) | `cargo build --release --locked -p repodna-cli`, same target dir | OK, 8 min 24 s; 29 MB binary | `analyze` ran all 9 stages and stored an analysis with findings; `hotspots` worked. The web UI (`npm ci`) was not built |
| limoxel 1.5.1 | `go build -o tool-builds/bin/limoxel.exe ./cmd/limoxel` with `-mod=readonly` | OK | `statistics` reported files, packages and relationships. It analysed the whole git root, not the subfolder it was given |
| CodeGraphContext 0.6.13 | local `git clone` into `tool-builds/cgc-src`, then `uv pip install` into a venv, plus `kuzu` | OK on Python 3.13 | Indexed the example in 21 s with KuzuDB; `find name resize` found `worker.py:18` |

## Errors and workarounds

- **CodeGraphContext on Python 3.14:** its default database, FalkorDB Lite, is not
  supported on Windows, and the KuzuDB fallback (`kuzu`) has no Windows wheel for 3.14,
  so it failed to build. Fixed by using Python 3.13.14 (installed with uv), installing
  `kuzu`, and setting `CGC_RUNTIME_DB_TYPE=kuzudb`.
- **CodeGraphContext grammar download:** tree-sitter grammars are downloaded on first
  use and need a cache folder; set `TREE_SITTER_LANGUAGE_PACK_CACHE_DIR`.
- **uv Python install warning:** `uv python install 3.13` printed "Missing expected target
  directory for Python minor version link", but the interpreter was installed and works
  by its full path:
  `C:\Users\KIIT0001\AppData\Roaming\uv\python\cpython-3.13.14-windows-x86_64-none\python.exe`.
- **Stray config:** one unsandboxed `cgc --version` run created an empty
  `~/.codegraphcontext/config.yaml`; it was deleted.
- **CodeGraphContext source:** installing straight from the repo could write
  `*.egg-info` into it, so a local clone was used instead.
