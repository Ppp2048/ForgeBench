# RepoDNA: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Core language | Rust, edition 2024 | `Cargo.toml` workspace.package |
| Parsing | Custom lexical scanner with declarative language specs | `repodna-parser` |
| Git | System `git` executable via subprocess | `repodna-git/src/runner.rs` |
| Storage | SQLite (`rusqlite` 0.41, bundled) | workspace deps, `repodna-store/schema.rs` |
| HTTP server | `tiny_http` | `repodna-server/Cargo.toml:21` |
| AI (optional) | Anthropic, OpenAI, generic HTTP, command providers | `repodna-ai/src/provider/` |
| Frontend | TypeScript web app (`apps/web`), desktop app (`apps/desktop`), npm workspace | `package.json`, `apps/` |
| Browser engine | WASM (`wasm32-wasip1`, `repodna-wasm`) | README build section |
| Schemas | JSON Schema for artifact and config | `schemas/` |
| Packaging | npm, winget, release workflows | `.github/workflows/`, `packaging/` |

## Install requirements

- CLI from source: Rust (edition 2024, so 1.85+), C compiler for bundled SQLite, `git` on PATH [O].
- Web UI and desktop: Node `>=20.19` and `npm ci` [O, `package.json` engines; README].
- Published installs: `npm install --global @sanskarin/repodna`, winget [D, README:261].

## Maturity and maintenance

- 1.x versioning, frequent releases (1.5.1 on 2026-11-16, 1.5.2 on 2026-11-20) [O CHANGELOG].
- Very active: 1,163 commits in two months; dependabot enabled; CodeQL [O].
- Effectively single-author (1,130 of 1,163 commits) [O].
- Governance, security, privacy and roadmap documents present [O].
