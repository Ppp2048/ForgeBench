# codegraph: integration recommendation

**Recommendation: adopt as ForgeBench's code-graph engine, used as an external CLI.**

## Why

- It is the only tool here with published, reproducible graph accuracy and per-edge
  confidence, which matter when a task's scope must be correct.
- It covers the structural questions ForgeBench needs (who calls this, what breaks if it
  is removed) with the least setup: one binary, one SQLite file, no server.
- It built and ran on this machine in Phase 0.

## How

1. Pin a version (commit `0dbef57` or a release tag) and install the binary; do not vendor source.
2. Call `codegraph --json <command>` from a small adapter module in ForgeBench. Point
   `KIT_DATA_DIR` at a per-run folder so each source repo snapshot gets its own DB.
3. Treat its output as untyped JSON at the boundary and validate it into ForgeBench's own
   model, so a codegraph upgrade cannot silently change ForgeBench's data.

## What it does not cover (ForgeBench must provide)

- Test discovery and test-to-code mapping.
- Git history: which commits added a feature, and diffs between commits.
- Languages outside its 7 families (Java, C#, Ruby, PHP, …).

## Risks

Single maintainer, v0.1.x. Mitigation: pin the version, keep the adapter thin, and keep
tree-sitter as a fallback option ForgeBench could call directly.
