# Research plan

ForgeBench will mine existing repositories for realistic feature-development tasks,
make each one verifiable, and export it to Harbor. Phase 0 set up the workspace; this
plan covers the research before any architecture decision.

## Questions to answer

1. **Task source.** How do we find a feature-sized change in a repository's history
   (a commit range or PR) that can be removed and re-requested as a task?
2. **Verification.** Which tests prove the feature works? How do we confirm they fail
   before the change and pass after it?
3. **Repository understanding.** Which of the research tools best extracts structure
   (call graph, module boundaries, change hotspots) to pick and scope tasks?
4. **Harbor format.** What does a Harbor task contain (instruction, environment,
   tests, solution), and how are containers built and run?
5. **Licensing.** Which source repositories can be redistributed inside task
   environments, and what attribution do they need?

## Tool evaluation

Run each analysis tool on the same 2 or 3 small, well-tested repositories and compare:

| Tool | What to measure |
|---|---|
| codegraph | Call-graph accuracy, index time, MCP queries useful for scoping a task |
| CodeGraphContext | Same, plus backend setup cost on Windows (KuzuDB) |
| RepoDNA | History and hotspot analysis for choosing candidate changes |
| limoxel | Deterministic reports; whether its plugin SDK fits a pipeline |
| architecture-skills / architecture-from-codebase | Quality of generated architecture context for task instructions |
| codebase-analyzer | Recon skills as a manual baseline |

Use the tools as external dependencies or reference only. Do not copy their source.

## Steps

1. ~~Install the missing toolchains (Docker running, Rust, Go, Graphviz).~~ Done 2026-11-23.
2. Read Harbor's task format and write a short summary in `docs/`.
3. ~~Build or install each tool and record the result in `repository-inventory.md`.~~
   Done 2026-11-23: all four build and pass a smoke test.
4. Run the comparison above on 2 or 3 real repositories and record findings.
5. Write ForgeBench's first ADR (pipeline shape and language) with `architecture-skills:adr-md`.

## Out of scope for Phase 0

Any ForgeBench implementation, commits, or changes to the external repositories.
