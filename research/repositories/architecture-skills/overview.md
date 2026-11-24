# architecture-skills: overview

[O] observed · [D] repo docs · [I] inferred.

| | |
|---|---|
| Path | `D:\sideproject\architecture-skills` |
| Remote | github.com/cdvel/architecture-skills |
| Commit analysed | `fb1be75` (2026-11-14) |
| Version | 0.1.0 (`.claude-plugin/plugin.json`) [O] |
| License | MIT [O] |
| Content | 4 skills (352 lines of `SKILL.md`) + 8 reference files; 47 eval cases; an example service [O] |
| History | 39 commits since 2026-01-09 [O] |
| Status here | Installed and enabled as `architecture-skills@architecture-skills` |

## What it is

Four skills that keep architecture documentation **inside the repository**:

| Skill | Output |
|---|---|
| `architecture-md` | `docs/ARCHITECTURE.md` read from the code: components with file tables, C4 diagrams in ASCII, infrastructure, CI/CD, data flows, security and threats, configuration, data stores; updates only changed sections on regeneration |
| `adr-md` | Numbered ADRs in `docs/adr/` with status, supersession links and an index |
| `glossary-md` | `docs/GLOSSARY.md`: one table of terms with definitions and sources |
| `brief` | A chat-only architect's brief built from an existing `ARCHITECTURE.md` |

## Most relevant finding for ForgeBench

Its **eval suite is a working example of a verifiable agent task**: each case has
`setup.sh` (builds a small git repo), `prompt.md` (the instruction), `case.yaml` and a
`graders/` folder of checks, run with `claude plugin eval` [O, `evals/*/`, `evals/RESULTS.md`].
That is close to the shape ForgeBench will export to Harbor [I].

## Executable evidence

`evals/RESULTS.md` records a full run on 2026-11-14 across Opus 5.5, Sonnet 5.5 and Haiku 5.5
with per-case pass/fail and costs ($4.15 and $5.61 for reruns) [D]. Not re-run in Phase 1.
