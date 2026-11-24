# architecture-from-codebase: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Format | Claude Code plugin with one skill | `.claude-plugin/` |
| Output | Single offline HTML with inline SVG | `SKILL.md:10-16` |
| Diagram code | Python 3 standard library | `scripts/seqgen.py:2` |

## Install requirements

Claude Code plugin support; Python 3 if the agent runs `seqgen.py` [O].

## Maturity and maintenance

v0.1.0, 4 commits, created 2026-09-15 [O]. Small and stable, but young [I].
