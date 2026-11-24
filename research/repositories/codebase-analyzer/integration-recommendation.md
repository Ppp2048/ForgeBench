# codebase-analyzer: integration recommendation

**Recommendation: not part of ForgeBench. Keep as an optional research aid, disabled by
default.**

- ForgeBench's pipeline must be deterministic and repeatable; prompt-only skills that depend
  on an agent's reading cannot provide that.
- Its useful content is the checklists. Capture the relevant ones (hidden contracts,
  artifact classification) as requirements for ForgeBench's own profiler instead of running
  the skills.
- Its SessionStart hook steers every session and its skills write into analysed repos.
  Disable the plugin when not actively using it:

```bash
claude plugin disable codebase-analyzer@ai-plugins
```
