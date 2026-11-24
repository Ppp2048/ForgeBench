# codebase-analyzer: overview

[O] observed in files or a run · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\codebase-analyzer` |
| Remote | github.com/quangphu1912/codebase-analyzer |
| Commit analysed | `380616e` (2026-04-08) |
| Version | 0.2.0 (`.claude-plugin/plugin.json`) [O] |
| License | MIT; vendors `obra/superpowers` (MIT, © 2025 Jesse Vincent) under `vendor/superpowers` [O] |
| Content | 33 skill folders (32 skills + `_shared`), 3 agents, 1 SessionStart hook; 4,373 lines of `SKILL.md` [O] |
| History | 52 commits over two days, 2026-04-07 → 2026-04-08; no commits since [O] |
| Status here | Installed as `codebase-analyzer@ai-plugins`, enabled for Phase 1 |

## What it is

A Claude Code plugin of **instructions, not code**. It gives an agent a workflow for
analysing an unfamiliar codebase in two tracks [O, `skills/using-codebase-analyzer/SKILL.md`]:

- **Track A (recon):** identifying-tech-stack, mapping-architecture, tracing-dependencies,
  detecting-dead-code, inventorying-api-surface, analyzing-code-quality.
- **Track B (deep):** provenance and build pipeline → artifacts, data flows, agent loop →
  tool graph, feature gates, behaviour simulation, prompt influence → reconstruct-system-intent.

Plus 11 development-workflow skills copied or adapted from superpowers (brainstorming, TDD,
systematic-debugging, writing-plans, subagent-driven-development, …) [O].

## How it was used in Phase 1

Its skills were not loaded in this session (the plugin was disabled when the session
started). Their methods (tech stack, architecture, dependencies, API surface, build pipeline,
provenance, artifact classification, data flows, hidden contracts, intent) were read from the
`SKILL.md` files and applied by hand to each repository in this research [O].
