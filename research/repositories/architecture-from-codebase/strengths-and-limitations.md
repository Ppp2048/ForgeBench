# architecture-from-codebase: strengths and limitations

## Strengths

- **Clear, complete section menu** for describing a system, including rationale and
  trade-off tables [O].
- **Provenance rule:** every claim marked observed or inferred and linked to source [O].
- **Self-contained output** that opens offline [O].

## Limitations

- **Output is HTML,** which is hard to diff, parse or feed into a pipeline [I].
- **Agent-driven and non-deterministic;** no tests or evals [O].
- **GitHub/`main` assumption** in source links [O].
- **Overlaps architecture-skills `architecture-md`,** which writes Markdown and has evals [O].
