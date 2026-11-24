# architecture-from-codebase: overview

[O] observed · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\architecture-from-codebase` |
| Remote | github.com/super-wisdom/architecture-from-codebase |
| Commit analysed | `38c5a22` (2026-09-15) |
| Version | 0.1.0 (`architecture-from-codebase/.claude-plugin/plugin.json`) [O] |
| License | MIT [O] |
| Content | 1 skill (`SKILL.md`, 102 lines), 2 references (178 lines), 1 Python script `seqgen.py` (135 lines, stdlib only) [O] |
| History | 4 commits, first 2026-09-15 [O] |
| Status here | Installed 2026-11-23 as `architecture-from-codebase@architecture-from-codebase` |

## What it is

A skill that guides an agent to produce **one self-contained offline HTML document** describing
a repository's architecture: layered map, tech stack, annotated sequence diagrams, subsystem
deep-dives, ER diagram, design principles and patterns, a rationale table, external
interactions and deployment topology, each with "Source ↗" links and an observed-vs-inferred
note [O, `SKILL.md` "Section menu" lines 52-62].

Diagrams are hand-built inline SVG, with `seqgen.py` providing a `Seq` class for sequence
diagrams [O].

## How it was used in Phase 1

Its section menu (component map, sequences, storage/ER, execution/deployment, rationale) and
its "honesty and provenance" rule shaped the architecture files in this research. The HTML
output format itself was not used: ForgeBench's research is Markdown so it can be diffed and
reviewed [I].
