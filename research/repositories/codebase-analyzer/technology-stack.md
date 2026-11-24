# codebase-analyzer: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Format | Claude Code plugin: Markdown skills with YAML frontmatter, agent definitions | `.claude-plugin/plugin.json`, `skills/`, `agents/` |
| Runtime glue | Bash hook via a cmd/sh polyglot wrapper | `hooks/run-hook.cmd` |
| Diagrams in skills | Graphviz DOT inside Markdown | `using-codebase-analyzer/SKILL.md` |
| Other hosts | OpenCode JS plugin, Codex instructions | `.opencode/`, `.codex/` |
| Upstream | obra/superpowers, vendored | `vendor/superpowers/` |

## Install requirements

Claude Code with plugin support; Git Bash on Windows for the hook [O]. Installed here as
`codebase-analyzer@ai-plugins` (marketplace name differs from the repo name) [O].

## Maturity and maintenance

v0.2.0, 52 commits in two days, nothing since 2026-04-08 (seven months) [O]. Prompt-only, so
it does not break with dependency changes, but its advice is unvalidated: no evals or tests [O].
