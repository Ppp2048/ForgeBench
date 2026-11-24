# RepoDNA: reusable components

**1** directly reusable · **2** through an adapter · **3** reference only · **4** not relevant.

| Capability | Evidence | Class | Use in ForgeBench |
|---|---|---|---|
| Build-system and test-framework detection | `repodna-project/src/tools.rs:290` | **2** | Run `repodna analyze --format json`, read the detected tools to seed the "how to build and test" step of each task |
| Hotspots and change history | `repodna hotspots`, `repodna-evolution` | **2** | Signal for picking feature-rich areas of a repo |
| Analyse at a commit (`--commit SHA`) | `analyze --help` | **2** | Compare repo state before and after a candidate feature |
| Artifact JSON Schema | `schemas/repodna-artifact.schema.json` | **3** | Pattern for a versioned, schema-validated ForgeBench task format |
| Findings with evidence model | `repodna-core` `Finding`, `Evidence` | **3** | Pattern for "every claim has a source" in task metadata |
| Privacy presets | `--privacy` | **3** | Pattern for stripping personal data from exported tasks |
| Lexical multi-language parser | `repodna-parser` | **3** | Fallback idea for languages codegraph lacks; not reused directly |
| Git subprocess runner | `repodna-git/src/runner.rs` | **3** | ForgeBench will call git itself; the pattern is simple |
| AI explain, reports, cards, badges, web/desktop UI | `repodna-ai`, `repodna-report`, `apps/` | **4** | |
| HTTP server | `repodna-server` | **4** | |
