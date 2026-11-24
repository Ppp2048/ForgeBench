# Tool comparison (Phase 1.5)

All "Tested" rows were run on 2026-11-23 on Windows 11 + Docker Desktop 29.5.3, in
`D:\sideproject\tool-builds\phase15\`. "Researched" rows were not run; no claims are made about
them beyond their documented purpose.

| Capability | Tool | Version | License | Tested? | Result here | Output format | Maintenance signal |
|---|---|---|---|---|---|---|---|
| History mining | git (`log -S`, ancestry, tags) | 2.53 | GPL-2.0 (external binary) | ✅ | Found introducing commit, PR merge and release for 5 known features | text | Core tool |
| History mining | PyDriller | 2.12 | Apache-2.0 | ✅ | 356 commits in 53.7 s; 12/15 known features; 11/14 PR candidates real | Python objects | Active project, widely used in research |
| History mining | PyDriller SZZ | 2.12 | Apache-2.0 | ✅ | Returns last-touching commits for fixed lines; not feature discovery | Python dict | – |
| PR metadata | GitHub REST API | v3 | – | ✅ | Title/body identify refactors; labels empty; 60 req/h unauthenticated | JSON | – |
| Code structure | codegraph (Phase 1) | 0.1.2 | MIT | ✅ (Phase 0/1) | Call graph, impact | JSON | Single maintainer |
| Test mapping | Coverage.py dynamic contexts | 7.17.4 | Apache-2.0 | ✅ | Feature → exactly its 3 tests; over-includes for helper functions | SQLite data file + API | Very mature |
| Test selection | pytest-testmon | 2.3.1 | MIT | ✅ | Edit → 3 of 585 tests selected, 5 s | SQLite + pytest | Active |
| Test mapping (JS/Java/Go) | Jest/istanbul, c8, JaCoCo, `go test -cover` | – | various | ❌ researched | – | – | – |
| Validation | git worktrees + Docker + pytest (prototype) | – | ours | ✅ | Genuine fail-before/pass-after; refactor rejected | JSON record | – |
| Mutation (Python) | mutmut | 3.8.1 | BSD-3-Clause | ✅ in Docker | 12/12 mutants killed in 205 s; config pitfalls | text / its own DB | Active |
| Mutation (JS/TS, Java) | StrykerJS, PIT | – | Apache-2.0 | ❌ researched | – | – | – |
| Flakiness | pytest-flakefinder | 1.1.0 | Apache | ✅ | 150/150 passes, 7.5 s | pytest | Small, stable |
| Flakiness | repeated validator runs | – | ours | ✅ | 3 runs, 0 unstable | JSON | – |
| Task format | Harbor | 0.27.0 | Apache-2.0 | ✅ | Sample task: lint clean, oracle 1.0, nop 0.0 | dirs + TOML + JSON results | Very active (API version 2026-10-30) |
| Task lint | `harbor lint` | 0.27.0 | Apache-2.0 | ✅ | Caught unpinned images and root agent | text / `--json` | – |
| Task review | `harbor check` | 0.27.0 | Apache-2.0 | ❌ needs model credentials | – | – | – |

## Licence compatibility

All tested tools are Apache-2.0, MIT or BSD-3-Clause, compatible with any ForgeBench licence when
used as dependencies or external tools. git is GPL-2.0 but is invoked as an external program, not
linked. Repositories mined for tasks carry their own licences, which must allow redistribution
inside task containers (still open, see `phase-2-readiness.md`).
