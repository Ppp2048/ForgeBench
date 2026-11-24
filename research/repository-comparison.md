# Repository comparison

Phase 1, 2026-11-23. Each row links back to evidence in `repositories/<name>/`.
[O] observed in source or a run · [D] repo docs · [I] inferred.

## What each one is

| Repository | Kind | Language | License | Commits / authors | Last commit | Ran here? |
|---|---|---|---|---|---|---|
| codegraph | Code-graph engine: CLI + MCP | Rust | MIT | 222 / 1 | 2026-10-25 | Yes, built and queried |
| RepoDNA | Repo intelligence: history, health, reports | Rust + TS | Apache-2.0 | 1,163 / 1 (+bots) | 2026-11-21 | Yes, built and analysed |
| CodeGraphContext | Code-graph engine: graph DB + MCP | Python | MIT | 2,053 / 268 | 2026-11-21 | Yes, on Python 3.13 + KuzuDB only |
| limoxel | Repo analysis platform | Go | MIT | 34 / 1 | 2026-09-21 | Yes, built and queried |
| codebase-analyzer | Skill pack (instructions) | Markdown | MIT | 52 / – | 2026-04-08 | Read and applied by hand |
| architecture-from-codebase | Skill pack (HTML architecture doc) | Markdown + Python | MIT | 4 / – | 2026-09-15 | Installed, not run |
| architecture-skills | Skill pack (ARCHITECTURE.md, ADR, glossary) + evals | Markdown | MIT | 39 / – | 2026-11-14 | Installed; eval results read |

## Capability matrix

✅ yes · ◐ partial · ❌ no. Evidence in each repo's `source-code-analysis.md`.

| Capability ForgeBench needs | codegraph | RepoDNA | CGC | limoxel | skill packs |
|---|---|---|---|---|---|
| Symbol extraction (AST) | ✅ tree-sitter, 7 families | ◐ lexical, 24 langs | ✅ tree-sitter, 30+ | ◐ Go only | ❌ |
| Call graph with resolution | ✅ with exact/likely/name_only | ❌ module-level only | ✅ with confidence | ◐ Go, shallow | ❌ |
| Published accuracy | ✅ vs SCIP ground truth | ❌ | ❌ (own audit: 100 issues) | ❌ | ❌ |
| Impact analysis ("what breaks") | ✅ `impact` | ❌ | ◐ via Cypher | ❌ | ❌ |
| Git history / per-commit analysis | ❌ | ✅ `--commit`, history, timeline | ◐ stores `commit_hash` | ❌ | ❌ |
| Build-system detection | ❌ | ✅ | ◐ Maven/Gradle | ✅ 6 ecosystems | ❌ |
| Test-framework detection | ❌ | ✅ detection only | ❌ | ❌ | ❌ |
| Test-to-code mapping | ❌ | ❌ | ❌ | ❌ | ❌ |
| Running tests / verification | ❌ | ❌ | ❌ | ❌ | ◐ architecture-skills evals (model-graded) |
| Machine output | ✅ `--json` | ✅ JSON artifact + schema | ◐ Cypher/MCP | ✅ `--json` | ❌ |
| MCP server | ✅ 8 read-only tools | ❌ | ✅ 29 tools incl. writes | ❌ | ❌ |
| Persistent store | SQLite file | SQLite | Graph DB (5 backends) | none | Markdown in repo |
| Setup cost on Windows | Low (binary) | Medium (Rust build) | High (Py ≤3.13, Kuzu, caches) | Low (binary) | None |
| Speed (Phase 1 runs) | 0.06 s / 4 files | <1 s / small repo | 21 s / 4 files | 14 s / 605 files | – |

## Overlaps and which one wins

| Overlap | Winner | Why |
|---|---|---|
| Symbol + call graph: codegraph vs CGC vs limoxel | **codegraph** | Measured accuracy, confidence per edge, fastest, lowest setup. CGC only for languages codegraph lacks; limoxel is Go-only |
| Repo profiling: RepoDNA vs limoxel | **RepoDNA** (optional) | Git history and test-framework detection; limoxel has neither |
| Architecture docs: architecture-skills vs architecture-from-codebase vs codebase-analyzer | **architecture-skills** | Markdown output, evaluated, includes ADR and glossary |

## Gaps no tool fills (ForgeBench must build)

1. **Feature mining from history:** find commits or PRs that add a self-contained feature.
2. **Test-to-code mapping:** which tests exercise the feature's symbols.
3. **Verification:** build the repo at a commit in a container, run tests, prove they fail
   without the feature and pass with it.
4. **Task packaging and Harbor export:** instruction, environment, tests, reference solution.
5. **Task quality checks:** leakage, flaky tests, difficulty estimation.

## Smallest effective tool set

| Role | Tool | Status |
|---|---|---|
| Code-structure engine | **codegraph** (external CLI, pinned) | Core |
| ForgeBench's own docs and decisions | **architecture-skills** | Dev-time only |
| Repo triage (optional) | RepoDNA (external CLI) | Optional, not a dependency |
| Fallback for Java/C#/Kotlin/Ruby/PHP | CodeGraphContext | Deferred |
| Not used | limoxel, codebase-analyzer (pipeline), architecture-from-codebase (pipeline) | References only |

See `preliminary-architecture-decisions.md` for the reasoning and what ForgeBench builds itself.
