# CodeGraphContext: strengths and limitations

## Strengths

- **Most languages for symbol-level graphs:** 30+ tree-sitter extractors, including Java,
  C#, Kotlin, Ruby, PHP, Swift, Scala that codegraph lacks [O].
- **Rich node model:** HTTP endpoints (`http_method`, `http_path`), Spring beans, DB tables
  and columns, Maven/Gradle modules, complexity per function [O].
- **Arbitrary Cypher queries** over the graph [O].
- **Optional SCIP ingestion** for compiler-accurate edges where a SCIP indexer exists [O].
- **Large community** and CI [O].

## Limitations

- **Setup cost and fragility on Windows:** the default DB does not run on Windows, 3.14 is
  unusable, and grammars download at runtime [O, Phase 0].
- **Slower:** 21 s on a 4-file example vs codegraph's 0.06 s, mostly startup and DB setup [O].
  Not benchmarked on large repos here.
- **Accuracy not published as numbers;** its own audit lists 100 inconsistencies [D].
- **Writes to the user profile** by default (`~/.codegraphcontext`) [O].
- **Heavy dependency tree** (27 packages, several DB drivers) [O].
- **MCP surface includes write and arbitrary-query tools,** so it would need care in any
  agent-facing setting [O].
- No test-to-code mapping and no git-history analysis beyond `commit_hash` [O].
