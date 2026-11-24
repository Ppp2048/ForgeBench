# architecture-skills: technology stack

| Concern | Choice | Evidence |
|---|---|---|
| Format | Claude Code plugin, 4 Markdown skills with references | `.claude-plugin/`, `skills/` |
| Diagrams | ASCII C4 inside Markdown | `architecture-md` description |
| Evals | `claude plugin eval`, YAML cases, shell scaffolds, Markdown graders | `evals/` |
| Example | Python service (Flask-style API + Redis worker + Postgres) | `examples/image-resizer/` |

## Install requirements

Claude Code with plugin support. Evals need `claude plugin eval` and Bash for `setup.sh` [O].

## Maturity and maintenance

v0.1.0 but 39 commits over ten months, active (last 2026-11-14), and the only skill pack here
with a recorded multi-model eval run [O].
