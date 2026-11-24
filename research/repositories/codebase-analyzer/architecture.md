# codebase-analyzer: architecture

[O] observed · [D] docs · [I] inferred.

## Component architecture

```
 Claude Code session start
        │  hooks/hooks.json: SessionStart (startup|clear|compact)
        ▼
 hooks/run-hook.cmd ─► Git Bash ─► hooks/session-start
        │  prints JSON {hookSpecificOutput.additionalContext:
        │    "<EXTREMELY_IMPORTANT> … using-codebase-analyzer SKILL.md …"}
        ▼
 Agent context ── router skill: using-codebase-analyzer (flow graph in DOT)
        │
        ├─► classify-analysis-target (always first) ─► writes docs/analysis/.state
        ├─► Track A skills ─► docs/analysis/<topic>.md
        ├─► Track B phases 1-4 ─► docs/analysis/<topic>.md
        └─► agents/: code-explorer, behavior-simulator (sonnet), code-reviewer (opus)
              tools: Glob, Grep, Read, Bash, TodoWrite
```
[O: `hooks/hooks.json`, `hooks/session-start`, `agents/*.md` frontmatter,
`skills/classify-analysis-target/SKILL.md:13-15,71`]

## Skill orchestration

- The SessionStart hook injects the router skill into every session [O].
- The router mandates `classify-analysis-target` first, then Track A, then Track B phases in
  order; an "express lane" can skip Track A [O].
- State is shared through files: `docs/analysis/.state` (each skill appends status) and one
  Markdown file per skill ("Output Contract" sections, e.g. mapping-architecture writes
  `docs/analysis/architecture.md`) [O].
- Agents are dispatched only when a task "exceeds native tool capability (5+ file reads
  across subsystems)" [O, router table].

## Storage architecture

No database. Outputs are Markdown files written **into the analysed repository** under
`docs/analysis/` [O]. ForgeBench must not let that happen inside external repos [I].

## Execution architecture

Runs entirely inside the agent; the only executable code is the Bash hook (reads a file,
prints JSON) and maintainer scripts (`scripts/build-upstream-skills.sh`, `sync-upstream.sh`,
`validate.sh`, `bump-version.sh`) [O]. Also ships an OpenCode adapter
(`.opencode/plugins/codebase-analyzer.js`) and Codex install notes [O].
