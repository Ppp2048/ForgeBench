# codebase-analyzer: strengths and limitations

## Strengths

- **A thorough analysis checklist.** The Track A/B structure, "adversarial lens" and
  "red flags" sections push an agent to verify instead of trusting READMEs [O].
- **Useful lenses for ForgeBench research:** hidden contracts (env vars, ordering, shapes),
  provenance, artifact classification and data-flow tracing were all applied in Phase 1 [O].
- **No runtime dependencies:** text only [O].

## Limitations

- **No tools of its own.** Every result depends on the agent's grep and reading; nothing is
  deterministic or repeatable [O].
- **Writes into the analysed repo** (`docs/analysis/`) [O]. Unsafe for read-only research
  targets unless redirected.
- **Always-on steering hook** that pushes its workflow into unrelated sessions [O].
- **Overlaps** with Matt Pocock skills and built-in skills for TDD, debugging, planning and
  review [O, `skills-research/skill-comparison.md`].
- **Unmaintained since 2026-04-08** and has no evals [O].
- Several skills target AI-agent systems specifically (agent loop, prompt influence, tool
  graph, feature gates), which do not apply to most source repos ForgeBench will mine [O].
