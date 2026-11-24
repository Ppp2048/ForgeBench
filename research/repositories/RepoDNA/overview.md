# RepoDNA: overview

[O] observed in source, config or a run · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\RepoDNA` |
| Remote | github.com/sanskarIN/RepoDNA |
| Commit analysed | `785bbbf` (2026-11-21) |
| Version | 1.5.0 in `Cargo.toml` workspace; CHANGELOG already lists 1.5.2 (2026-11-20) [O] |
| License | Apache-2.0 with `NOTICE` and `THIRD-PARTY-NOTICES.txt` [O] |
| Languages | Rust (edition 2024) workspace of 20 crates, ~90,000 lines; TypeScript apps and packages [O] |
| History | 1,163 commits since 2026-09-24; 1,130 by one author ("Sanskar"), 31 dependabot [O] |
| CI | `ci.yml`, `codeql.yml`, `release.yml`, `npm.yml`, `pages.yml`, `winget-submit.yml`, … [O] |

## What it is

A local-first "repository intelligence" tool. It analyses a directory, archive or git URL
in fixed stages (discovery, git history, dependencies, architecture, quality, tests/build/docs,
security, evolution, insights) and stores one **artifact** per scan, then renders reports
(HTML, Markdown, JSON, SVG card), a web UI, a desktop app and a local HTTP server [O, CLI help
and Phase 0 run].

Its focus is the **whole project and its history**: hotspots by change frequency,
contributors, timeline snapshots, detected build systems and test frameworks, and findings
with evidence. It is not a precise call-graph tool: its parser is lexical, not AST-based
(`crates/repodna-parser/src/builtin.rs` builds `lexical(...)` language specs) [O].

## Why it matters to ForgeBench

ForgeBench needs to find **where features were added over time** and **how a repo is built
and tested**. RepoDNA's git-history, hotspot, timeline and build/test-detection stages are
the closest match in this set.

## Executable evidence (Phase 0)

- `cargo build --release --locked -p repodna-cli` built a 29 MB binary in 8 min 24 s [O].
- `repodna analyze` on an architecture-skills clone ran all 9 stages in under a second and
  reported findings, including "Possible secret … Password embedded in a URL" and "No
  automated tests were detected"; `repodna hotspots` worked [O].
