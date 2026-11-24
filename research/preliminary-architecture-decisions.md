# Preliminary architecture decisions

Status: **proposed** (Phase 1, 2026-11-23). These become ADRs in `docs/adr/` (via
architecture-skills `adr-md`) once confirmed. Evidence: `repository-comparison.md` and
`repositories/*/`.

## PAD-1: Use codegraph as the only code-structure engine

> **Superseded in Phase 2 (2026-11-23)** by
> [ADR-0001](../docs/adr/0001-tree-sitter-primary-extractor.md). Phase 2 requires Java and
> per-fact line evidence, which codegraph does not provide, so ForgeBench's own Tree-sitter adapters
> are now the primary extractor. codegraph remains a candidate optional cross-check; it is not yet
> implemented. The text below is kept as the Phase 1 record.

**Decision.** ForgeBench gets symbols, call graphs, references and impact sets from codegraph,
run as a pinned external binary through a thin adapter that calls `codegraph --json`.

**Why.** It is the only tool with published accuracy against compiler ground truth and per-edge
confidence; it needs no server; it built and answered queries correctly here.

**Trade-offs.** Covers Go, Rust, C, C++, TypeScript/JavaScript and Python only. Single
maintainer, v0.1.x. Mitigated by pinning and by keeping the adapter interface
engine-neutral so CodeGraphContext can be added behind it (PAD-5).

## PAD-2: Do not depend on a graph database

**Decision.** No Neo4j, Kuzu or FalkorDB. ForgeBench keeps its own data (candidate features,
tasks, verification results) in files plus SQLite, and reads code structure from codegraph's
JSON output, never from codegraph's SQLite schema directly.

**Why.** CodeGraphContext showed the cost of graph DBs on Windows (Python ≤3.13, Kuzu, cache
folders); codegraph shows SQLite is enough. Reading another tool's private schema couples
ForgeBench to its internals.

## PAD-3: Build history mining, test mapping and verification ourselves

**Decision.** ForgeBench implements:
1. Git history mining to find feature-adding commit ranges.
2. Test discovery and test-to-code mapping (using codegraph's callers/refs from test files).
3. Containerised verification: build at the base commit, run the selected tests, show they
   fail without the feature and pass with it (Docker; Harbor-compatible).
4. Task packaging and Harbor export.
5. Quality checks (flakiness reruns, leakage checks, difficulty signals).

**Why.** No researched tool does any of these (capability matrix, "Gaps").

## PAD-4: Use RepoDNA only as optional triage

**Decision.** RepoDNA may be run during repo selection to summarise languages, build system,
test frameworks and hotspots. It is not a runtime dependency.

**Why.** Useful signals, but lexical and repo-level; ForgeBench needs exact commits and exact
test commands. Apache-2.0 NOTICE applies if its output is redistributed.

## PAD-5: Language scope for the first version

**Decision.** Start with languages codegraph covers, with Python and TypeScript first.
Add CodeGraphContext behind the same adapter only if Java/C#/Kotlin/Ruby/PHP are required.

**Why.** Limits setup cost and keeps one measured engine. Python and TypeScript are inferred
priorities; confirm against Harbor's target task mix.

## PAD-6: Task format modelled on a scaffold → instruction → grader loop, graded by executable tests

**Decision.** ForgeBench's internal task layout mirrors architecture-skills' eval cases
(scaffold script, prompt, grader set, case metadata), but graders are executable tests run in
a container, not model-judged checks.

**Why.** The eval layout is a proven, readable structure; ForgeBench's goal is *verifiable*
tasks, which requires executable checks. Final layout must match Harbor (not yet researched).

## PAD-7: Every claim and task field carries provenance

**Decision.** Task metadata records source repo, commit SHAs, file paths and whether each
field was observed or inferred, following architecture-from-codebase's provenance rule and
RepoDNA's evidence model.

## PAD-8: Never write into source repositories

**Decision.** All analysis runs on local clones or worktrees in a ForgeBench work area, with
tool home and cache folders redirected (as done in Phases 0 and 1).

**Why.** codebase-analyzer and architecture-skills write into the analysed repo;
CodeGraphContext and RepoDNA write user-level state by default.

## Open questions for the next phase

1. Harbor's exact task schema, environment format and test runner (not researched yet).
2. ForgeBench's implementation language. Python fits Harbor and the subprocess-adapter design;
   confirm after reading Harbor.
3. Candidate source repositories and their licenses for redistribution inside task containers.
4. Whether codegraph's Python resolution rate (the Phase 0 `index` run reported "75 edges (17% resolved)" on the small Python sample,
   where most calls go to third-party libraries) is
   enough for Python test-to-code mapping on real repos; measure on 2-3 real repos.
