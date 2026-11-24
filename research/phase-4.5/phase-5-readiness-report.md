# Phase 5 readiness report

Date: 2026-11-24. Companion documents are in this folder. **[O]** = observed, **[I]** = inferred.

## 1. Current verified state

- **8 task packages accepted** by the hardened gate (5 fastapi-template, 3 spring-petclinic). Mutation scores
  0.81–1.0, every semantic defect killed, 2 reruns each, 0 flaky, 0 timeouts [O].
- Engine test suite: 100 passed [O]. Committed and pushed as Ppp2048 (remote `3a35830`) [O].
- Gate hardened this phase: timeouts can no longer pass `reference-passes`, `deterministic`, or count as kills [O].
- Harbor 0.27.0 venv available locally (`tool-builds/phase15`); oracle/nop runs worked in Phase 1.5 [O].
- Docker data on D: (135 GB free); C: 9.3 GB free [O].
- No LLM calls, no API keys used anywhere [O].

## 2. Open decisions, recommendations and justification

| # | Decision | Recommendation | Justification | Document |
|---|---|---|---|---|
| D1 | Harbor version and scope | Pin `harbor==0.27.0`; local export + validation only; **no publishing** | Latest stable; schema 1.4; compose and network modes needed by fastapi exist [O] | harbor-version-and-scope.md |
| D2 | LLM / agent use | **Phase 5 LLM-free** (lint, oracle, nop, negative checks). `harbor check` and agents later, each separately approved with a cap | Every Phase 5 check runs without credentials [O]; Harbor auto-collects provider keys, so strip them [O] | llm-and-agent-policy.md |
| D3 | NestJS | **Defer**; no download | Licence undeclared (no LICENSE, copied README) [O]; NestJS 7 / TS 3.8 / one spec test → weak regression signal [O]; the 8 tasks already cover the exporter paths [I] | repository-licensing-review.md, feature-coverage-review.md |
| D4 | Licensing scope | Internal + private use only; Phase 5 writes `LICENSES/` + modified-files `NOTICE.md` into every task; no public release before SBOM + qualified review | MIT / Apache-2.0 allow it with notices; images redistribute upstream source and third-party packages [O/I] | repository-licensing-review.md |
| D5 | Feature catalogue | No expansion before Phase 5; two small generator fixes (token-level mutation, F2P failure mode) as Phase 5 hardening | The 8 cover every exporter path [I] | feature-coverage-review.md |
| D6 | Quality thresholds | **Unchanged.** Add review states, raw + approved-exclusion scores (gate uses raw), operator-mix and F2P failure-mode reporting | 0 flaky, all semantic defects killed; survivors argued but unproven [O/I] | quality-gate-review.md |
| D7 | Spec governance | `origin` enum + `changes_existing_behaviour` + `spec_review` status; publishable = gate + review + licensing | All features are ForgeBench-invented; 3 rules change existing behaviour [O] | specification-governance.md |
| D8 | Base-image pinning | Pin `FROM …@sha256` as the first Phase 5 step, then re-validate all 8 tasks (~1.5 h) | Tags move; `harbor lint` flags unpinned images; digests are all known [O] | base-image-reproducibility.md |
| D9 | Execution environment | Laptop for Phase 5 (plugged in, keep-awake, ≤ 2 workers, C: check); CI smoke later; server only for agent phases | Proven sufficient for 8 tasks; standby handled by the gate [O] | execution-environment-recommendation.md |
| D10 | Cleanup | Optional; ~3 GB reclaimable on D:/tool-builds; nothing deleted | Not required for Phase 5 | cleanup-inventory.md |

## 3. Cost, security and licensing implications

- **Cost:** Phase 5 as recommended has no paid calls; local compute only (~1.5 h re-validation plus Harbor
  oracle/nop runs, estimated 2–4 h for 8 tasks [I]). Agent phases are the main future cost and are not approved here.
- **Security:** upstream code runs only in containers; Harbor commands run with provider variables stripped; trial
  logs stay local. The Postgres spike must check that no-network mode still lets the verifier reach the database.
- **Licensing:** exported tasks contain upstream source; internal use is fine with notices; public release is blocked
  by D4's conditions.

## 4. Blocking issues

- **No technical blockers.** [I]
- Known risks to resolve *inside* Phase 5:
  - Postgres in Harbor (option A compose vs fallback C) needs a short spike under public and no-network modes [I].
  - Re-validation after pinning could expose a drift if the cached layers were evicted (would trigger a pull, which
    needs your approval) [I].
  - C: free space (9.3 GB) is falling because of other software [O].
- Non-technical: the approvals below.

## 5. Final recommendation

**READY for Phase 5**, scoped as: local, LLM-free, Harbor 0.27.0, fastapi-template + spring-petclinic only, no
publishing, pinning first, thresholds unchanged, with the approvals listed below.

**Needs your approval:** D1, D2, D3, D4, D6, D8 (pinning + re-validation), D9.
**Your input requested:** whether the petclinic telephone-uniqueness task stays (D7); whether to run any cleanup now
(D10).
**Technical recommendations I will apply unless you object:** D5 generator fixes, D7 metadata fields, `LICENSES/`
folder per task, provider-variable stripping.
