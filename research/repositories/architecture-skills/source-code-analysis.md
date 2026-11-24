# architecture-skills: source code analysis

[O] observed · [D] docs · [I] inferred.

## Files

| Path | Lines / count | Role |
|---|---|---|
| `skills/architecture-md/SKILL.md` | 69 | Ground rules, options, levels, confirmations, run, report |
| `skills/architecture-md/references/` | 4 files | `explore.md`, `sections.md`, `quality.md`, `regenerate.md` |
| `skills/adr-md/SKILL.md` + `references/` | 82 + 3 files | `new.md`, `status.md`, `template.md` |
| `skills/glossary-md/SKILL.md` + `references/draft.md` | 114 + 1 | |
| `skills/brief/SKILL.md` | 87 | |
| `evals/` | 47 cases + `RESULTS.md` | Trigger and behaviour evals |
| `examples/image-resizer/` | Python API + worker | Sample service used by evals and in our Phase 0 smoke tests |

## Eval design (the part that matters most)

Case types, from folder names [O]:
- **Behaviour** cases (19): `setup.sh` scaffolds a git repo, `prompt.md` sends the request,
  `graders/*.md` hold one check each (e.g. `architecture-md-behavior-fresh-run/graders/`:
  `doc-exists`, `frontmatter-commit`, `frontmatter-generator`, `no-glossary-created`,
  `no-glossary-reported`, `no-numbered-headings`, `path-line-reference`, `required-headings`,
  `skill-fired`).
- **Trigger** cases: the skill should fire on a request.
- **Skip** cases: the skill should not fire.

`case.yaml` declares `schema_version: "1.1"`, `name`, and `context.scaffold_script: setup.sh` [O].
Graders are natural-language checks scored by the eval runner [I from `.md` graders].

## Parsing, indexing, graph, search, schemas, MCP, CLI, SDK

None; the skills are instructions [O].

## Hidden contracts

- Treats "go ahead without asking" in a request as approval for every confirmation step
  (`adr-md/SKILL.md:61`, `architecture-md/SKILL.md:44`, `glossary-md/SKILL.md:56`) [O].
- `brief` only works after `architecture-md` has generated `ARCHITECTURE.md`, and flags
  hand-written ones [D, RESULTS.md].
- Remote URLs are recorded with embedded credentials stripped (`architecture-md/SKILL.md:50`) [O].
