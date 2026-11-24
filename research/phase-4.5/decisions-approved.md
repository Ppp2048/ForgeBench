# Phase 4.5 decisions: approved

Approved by the user on 2026-11-24 ("approve all"), together with: "transfer whatever is needed to D drive if space
is a problem".

| # | Decision (as recommended in `phase-5-readiness-report.md`) | Status |
|---|---|---|
| D1 | Harbor `0.27.0`, local export and validation only, no publishing | Approved |
| D2 | Phase 5 LLM-free; agents and `harbor check` need a separate approval with a spend cap | Approved |
| D3 | NestJS deferred, nothing downloaded | Approved |
| D4 | Internal/private use only; every exported task carries `LICENSES/` + a modified-files notice | Approved |
| D5 | No catalogue expansion; token-level mutation + F2P failure-mode recording as hardening | Approved |
| D6 | Thresholds unchanged; review states and raw + approved-exclusion scores; gate uses the raw score | Approved |
| D7 | `origin` / `changes_existing_behaviour` / `spec_review` metadata. Petclinic telephone-uniqueness task **kept**, with `spec_review: pending` | Approved |
| D8 | Pin base images by digest first, then re-validate all 8 tasks | Approved |
| D9 | Run on the laptop: plugged in, keep-awake, ≤ 2 workers, C: check | Approved |
| D10 | Cleanup | **Not executed.** Deletions still need an item-by-item yes |

Space action taken on approval: the uv cache (1.75 GB) moved from `%LOCALAPPDATA%\uv\cache` to `D:\DevCaches\uv`, and
the user environment variable `UV_CACHE_DIR` now points there. C: free space went from 9.3 GB to 10.2 GB. ForgeBench
and Harbor commands use `D:\sideproject\tool-builds\tmp` as `TMP`/`TEMP`.
