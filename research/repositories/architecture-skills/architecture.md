# architecture-skills: architecture

[O] observed · [D] docs · [I] inferred.

## Component architecture

```
                 ┌────────── skills/ ──────────┐
 user request ─► │ architecture-md  adr-md     │ ─► docs/ARCHITECTURE.md
                 │ glossary-md      brief      │ ─► docs/adr/NNNN-*.md + index
                 └──────┬──────────────────────┘ ─► docs/GLOSSARY.md
                        │ references/*.md loaded on demand
                        ▼
         adr-md ──(on accept: hands terms)──► glossary-md
         architecture-md ──(reads)──► GLOSSARY.md
         brief ──(reads only)──► ARCHITECTURE.md

 evals/<case>/ { case.yaml, prompt.md, setup.sh, graders/*.md }
         └─► claude plugin eval . --scaffold … ─► evals/RESULTS.md
```
[O: skill folders and references; `SKILL.md` texts; eval folders]

## Sequence: `architecture-md` on a fresh repo [O, `skills/architecture-md/SKILL.md` "Run"]

1. Resolve path, level, sections, output. Record HEAD (full and short SHA), the remote URL with
   credentials removed, and the release version.
2. Read any glossary.
3. Explore the code using `references/explore.md`.
4. Write sections from `references/sections.md`, with `path:line` citations and frontmatter
   carrying generator and commit.
5. On a later run, `references/regenerate.md` updates only changed sections and keeps
   hand-written "keep" blocks byte for byte [D, RESULTS.md case `regenerate-keep`].

## Storage and execution

Outputs are Markdown files in the target repo's `docs/`. Execution is entirely inside the
agent; `setup.sh` scripts run only during evals [O].
