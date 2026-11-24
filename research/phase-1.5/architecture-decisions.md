# Architecture decisions (Phase 1.5)

Builds on `../preliminary-architecture-decisions.md` (PAD-1…8). Classification:
**REUSE** use directly · **ADAPT** wrap or integrate · **BUILD** ForgeBench-specific · **DEFER** later phase.

| # | Capability | Decision | Tools | Evidence |
|---|---|---|---|---|
| 1 | Repository checkout at exact commits | **REUSE** | git (worktrees, `archive`, `-c core.autocrlf=false`) | Prototype runs |
| 2 | Feature-candidate discovery | **BUILD** on **ADAPT**ed PyDriller/git | PR-merge walk + symbol-addition + test-change rule; filters for reverts, moves, class methods | 12/15 recall, 11/14 PR precision before filters |
| 3 | PR metadata enrichment | **ADAPT** (optional) | GitHub REST API with a token | Titles separate features from refactors |
| 4 | Bug-inducing analysis (SZZ) | **Not used** for discovery | – | SZZ blamed a feature-adding commit as bug-inducing |
| 5 | Code structure (symbols, callers, impact) | **ADAPT** | codegraph CLI `--json` (PAD-1) | Phase 0/1 |
| 6 | Test candidate selection | **REUSE** (Python) | Tests changed in the PR, plus Coverage.py dynamic contexts or pytest-testmon as a check | Exact 3-test match |
| 7 | Behavioural verification (F2P/P2P) | **BUILD** | Validator: two worktrees, feature tests applied to base, pinned Docker, read-only, no network, repeated runs | VALID on PR #1166, INVALID on PR #1151 |
| 8 | Environment build per repo | **BUILD** | Dockerfile generation from detected build/test setup | Not yet exercised beyond a no-dependency repo |
| 9 | Harbor task packaging | **BUILD** (format is fixed by Harbor) | Write `task.toml` 1.4, `instruction.md`, `environment/`, `solution/solve.sh`, `tests/` with separate verifier and `artifacts` | Sample task passes lint, oracle 1.0, nop 0.0 |
| 10 | Task static checks | **REUSE** | `harbor lint --select ALL` | Ran |
| 11 | Oracle / null-agent sanity | **REUSE** | `harbor run -a oracle` / `-a nop` | Ran |
| 12 | Mutation check of F2P tests (Python) | **ADAPT** | mutmut 3.8.1 in Docker, feature functions only | 12/12 killed |
| 13 | Flakiness | **BUILD** (repeats in validator); optional **REUSE** pytest-flakefinder | | 0 unstable / 150 passes |
| 14 | Leakage checks (git history, upstream package, docs, network) | **BUILD** | | Identified in quality doc |
| 15 | LLM task review | **DEFER** | `harbor check` | Needs credentials |
| 16 | JS/TS, Java, Go support (coverage, mutation, environments) | **DEFER** | Jest/c8, JaCoCo, StrykerJS, PIT | Not tested |
| 17 | Graph database | **Not used** (PAD-2) | – | Phase 1 |
| 18 | RepoDNA triage | **DEFER** (optional) | RepoDNA CLI | Phase 1 |

## Key design consequences

- **The unit of a task is a merged PR**, identified by first-parent merges (or squash commits with
  `(#N)`), not a single commit.
- **Two-phase test logic:** cheap selection (tests changed in the PR, coverage) → expensive
  verification (execution in Docker). Only executed F2P results count.
- **Everything that touches a source repo runs in a disposable checkout** with LF line endings and
  no network, as in the prototype.
- **ForgeBench's implementation language: Python ≥3.12** (Harbor, PyDriller, Coverage.py,
  testmon and mutmut are Python; Harbor requires ≥3.12). Use 3.13 on this machine (3.14 lacks
  wheels for some tools, seen in Phase 0 with `kuzu`).

## Criteria applied

Licence (all permissive), maintenance (all active except as noted), language support (Python first),
reliability (every REUSE/ADAPT item ran successfully here), output format (JSON or Python API
preferred), integration complexity (subprocess or library), performance (measured above),
reproducibility (pinned images by digest, pinned tool versions, recorded SHAs).
