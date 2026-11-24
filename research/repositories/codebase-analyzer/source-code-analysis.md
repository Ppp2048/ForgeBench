# codebase-analyzer: source code analysis

[O] observed · [D] docs · [I] inferred.

## Provenance (trace-codebase-provenance applied)

- `vendor/superpowers/` is a copy of `obra/superpowers` (MIT) [O].
- `scripts/build-upstream-skills.sh` "IS the manifest of which upstream skills we ship": it
  copies selected skills from `vendor/superpowers/skills` into `skills/` [O].
- Comparison with the vendored copies: `test-driven-development/SKILL.md` is identical;
  `brainstorming`, `systematic-debugging`, `writing-plans` differ (adapted) [O, `cmp`].
- 21 analysis skills are original to this repo (not in superpowers) [O, `diff` of folder lists].
- Design docs: `docs/superpowers/specs/2026-04-07-codebase-analyzer-design.md` and two plans [O].

## Artifact classification

| Kind | Files |
|---|---|
| Core (the product) | `skills/*/SKILL.md`, `skills/*/references/*.md`, `agents/*.md` |
| Runtime glue | `hooks/hooks.json`, `hooks/run-hook.cmd`, `hooks/session-start` |
| Upstream copy | `vendor/superpowers/**` |
| Maintenance | `scripts/*.sh`, `.version-bump.json`, `.github/` templates |
| Other platforms | `.opencode/`, `.codex/` |

## Parsing, indexing, graph, search, schemas

None. The plugin has no parser, index, graph, search engine or database. All analysis is done
by the agent using its own tools (Glob, Grep, Read, Bash) as the skills instruct [O].

## Interfaces

- **Skill interface:** 32 skills invoked by name (`codebase-analyzer:<skill>`) [O].
- **Agent interface:** 3 subagents (`agents/*.md`) [O].
- **Output contract:** Markdown files in `docs/analysis/` [O].
- MCP, CLI, SDK: none [O].

## Hidden contracts (detect-hidden-contracts applied)

| Contract | Evidence |
|---|---|
| Hook needs Bash; on Windows it searches `C:\Program Files\Git\bin\bash.exe`, then PATH, else silently does nothing | `hooks/run-hook.cmd` |
| Hook emits Claude Code format only when `CLAUDE_PLUGIN_ROOT` is set | `hooks/session-start` |
| Skills assume they may write to `docs/analysis/` in the current repo | `classify-analysis-target/SKILL.md:15,71` |
| Strong steering text ("you ABSOLUTELY MUST invoke it") applies to every session | router skill |

## Tests

No test suite; `scripts/validate.sh` checks repository structure (pass/fail/warn counters) [O].
