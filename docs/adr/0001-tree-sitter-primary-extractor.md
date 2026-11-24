# ADR-0001: Tree-sitter adapters are the primary code-structure extractor

- **Status:** Accepted (Phase 2). Supersedes the extraction part of PAD-1 in
  `research/preliminary-architecture-decisions.md`.
- **Date:** 2026-11-23

## Context

PAD-1 (Phase 1) chose codegraph as the only code-structure engine. The reasons were its published
accuracy against compiler ground truth, its per-edge confidence, and that it needs no server.
PAD-1 also recorded the trade-off: codegraph covers Go, Rust, C, C++, TypeScript/JavaScript and
Python only.

Phase 2 requires Python, TypeScript/JavaScript **and Java** first. It also needs facts that
codegraph does not emit:
- decorator and annotation arguments, which carry routes, ORM tables and test markers;
- class bases with external packages;
- `__all__`;
- tsconfig path aliases;
- line-precise evidence for every fact.

Phase 1.5 also found codegraph to be single-maintainer and v0.1.x.

## Decision

ForgeBench extracts structure with its own Tree-sitter adapters, built on the pinned
`py-tree-sitter` 0.26.1 and the official grammars:

| Grammar | Version |
|---|---|
| python | 0.25.0 |
| javascript | 0.25.0 |
| typescript | 0.23.2 |
| java | 0.23.5 |

- **Adapters are pure per-file functions.** Each takes bytes and returns facts, and is cached by
  content hash.
- **Cross-file resolution lives in `RepoIndex` and `CallGraphBuilder`.** It uses explicit rules,
  and each rule has a fixed confidence.
- **Every call edge is labelled `static-syntactic` / `inferred`.** No edge claims compiler
  confirmation.
- **codegraph becomes an optional cross-check, not yet implemented.** It would compare edge sets
  for Python and TS/JS. The adapter interface stays engine-neutral, as PAD-1 and PAD-5 intended.

## Consequences

**Positive**
- Java is supported, and one code path serves all three languages.
- Every fact has a file and line evidence.
- Framework-specific facts come from the same parse.
- No external binary is needed at runtime.
- Output is deterministic, and incremental re-runs are cheap.

**Negative**
- No published accuracy numbers.
- Call resolution has no type inference, so many calls on untyped receivers remain unresolved. They
  are reported with a reason, not guessed.
- Accuracy is established by the project's own validation instead (`docs/intel/validation.md`):
  - sampled spot-checks against source;
  - grep and `pytest --collect-only` ground truth on 4 repositories.
- Each new language needs an adapter plus resolution rules.

**Follow-ups (not in Phase 2)**
- A codegraph or type-checker-backed cross-check that upgrades edge confidence where both agree.
  Candidates: pyright for Python, `tsc` for TS, javac/JDT for Java.
- Recording conditions around registrations (see validation gaps).
