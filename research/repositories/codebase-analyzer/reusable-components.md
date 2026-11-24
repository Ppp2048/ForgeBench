# codebase-analyzer: reusable components

**1** directly reusable · **2** through an adapter · **3** reference only · **4** not relevant.

| Capability | Evidence | Class | Use in ForgeBench |
|---|---|---|---|
| Recon checklists (tech stack, architecture, dependencies, API surface) | Track A skills | **3** | Inform the questions ForgeBench's deterministic repo profiler answers |
| Hidden-contract taxonomy (env, ordering, shape, temporal, error) | `detect-hidden-contracts/SKILL.md` | **3** | Checklist for what a task environment must pin (env vars, services, ordering) |
| Provenance / artifact classification heuristics | `trace-codebase-provenance`, `classify-repo-artifacts` | **3** | Rules for excluding generated, vendored and test files when choosing task targets |
| Using the skills interactively during ForgeBench research | installed plugin | **1** | Ad-hoc human-in-the-loop analysis only; not in the pipeline |
| `docs/analysis/.state` file contract | `classify-analysis-target` | **4** | |
| Agent-system skills (agent loop, prompt influence, tool graph, gates, simulate) | Track B phase 2-3 | **4** | |
| Vendored superpowers workflow skills | `vendor/`, copied skills | **4** | Duplicates mattpocock-skills already installed |
