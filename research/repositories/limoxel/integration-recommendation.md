# limoxel: integration recommendation

**Recommendation: do not use.** Keep only as a reference for manifest-based module
detection.

- Its only symbol-level capability is Go, which codegraph already covers with published
  accuracy and confidence levels.
- Callee resolution includes unresolved local-variable calls.
- It has no persistence, no MCP and no git history, and it has been inactive since 2026-09-21.
- Most of its code is a plugin platform ForgeBench does not need.

Revisit only if a future release adds multi-language symbol extraction with measured accuracy.
