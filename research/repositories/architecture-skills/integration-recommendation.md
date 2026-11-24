# architecture-skills: integration recommendation

**Recommendation: use for ForgeBench's own documentation (ADRs, glossary, ARCHITECTURE.md),
and study its eval format as a reference for task design. Not a pipeline dependency.**

- `adr-md` and `glossary-md` should record the decisions in
  `preliminary-architecture-decisions.md` once they are confirmed.
- Its eval cases show a working "scaffold a repo → give an instruction → grade the result"
  loop. ForgeBench's tasks follow the same shape but must grade with executable tests,
  not model-judged Markdown checks.
- Of the two architecture-documentation skill packs, keep this one; architecture-from-codebase
  is optional.
