# architecture-skills: reusable components

**1** directly reusable · **2** through an adapter · **3** reference only · **4** not relevant.

| Capability | Evidence | Class | Use in ForgeBench |
|---|---|---|---|
| `adr-md` + `glossary-md` for ForgeBench's own decisions and vocabulary | skills | **1** | Record the Phase 2 architecture decisions in `ForgeBench/docs/adr/` |
| `architecture-md` for ForgeBench's own ARCHITECTURE.md | skill | **1** | Once code exists |
| `architecture-md` on a copy of a candidate source repo | skill | **2** | Optional context for writing task instructions; run on a clone, never the original |
| Eval case layout (`setup.sh`, `prompt.md`, `case.yaml`, `graders/`) | `evals/*/` | **3** | Reference for ForgeBench's internal task layout before Harbor export |
| Multi-model results table | `evals/RESULTS.md` | **3** | Pattern for reporting ForgeBench task difficulty across models |
| `brief` | skill | **4** | |
