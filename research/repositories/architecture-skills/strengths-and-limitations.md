# architecture-skills: strengths and limitations

## Strengths

- **Evaluated:** 47 cases with recorded results per model; Opus and Sonnet pass nearly all,
  Haiku fails several `adr-md` cases [D, RESULTS.md].
- **Markdown output with `path:line` citations and commit-stamped frontmatter,** so docs can be
  diffed and checked for staleness [D].
- **Incremental regeneration** that preserves hand-written blocks [D].
- **ADR + glossary workflow** fits ForgeBench's own decision records [O].
- **Eval case format** (scaffold script, prompt, graders) is a ready reference for verifiable
  tasks [O].

## Limitations

- Agent-driven, not deterministic; results vary by model (Haiku failures) [D].
- Writes into the target repo's `docs/`; for external repos, run on a copy [O].
- No code-level tooling; relies on the agent reading code [O].
- Graders are natural-language checks scored by a model, not executable tests [I]. ForgeBench
  tasks need executable tests.
