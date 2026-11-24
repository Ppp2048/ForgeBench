# Feature coverage review

Date: 2026-11-24. Sources: the 8 Phase 4 packages in `D:\sideproject\tool-builds\phase4\out` and the adapters in
`src/forgebench/tasks/adapters/`. **[O]** = observed, **[I]** = inferred.

## 1. Current coverage

| Repository | Selected (Phase 3) | With a generator | Accepted |
|---|---|---|---|
| fastapi-template | 11 | 5: list-filter ×2, child-collection, uniqueness-rule, csv-export | 5 [O] |
| spring-petclinic | 9 | 3: crud-gap (Owner delete), uniqueness-rule, csv-export | 3 [O] |
| **Total** | **20** | **8** | **8** |

Every one of the 12 uncovered candidates is declined explicitly by `plan_for`, with a reason [O]
(`docs/tasks/validation.md`, "Candidates not attempted").

## 2. Are the 8 enough to validate the Harbor integration?

**Yes.** Together they exercise every integration path the exporter must handle [I, from the package contents]:

| Integration concern | Covered by |
|---|---|
| Python + uv lockfile environment | 5 fastapi tasks |
| A service dependency (Postgres sidecar) | 5 fastapi tasks |
| JVM + Maven offline build, a large image (1.33 GB), slow test runs (60–120 s) | 3 petclinic tasks |
| API (JSON) vs server-rendered HTML forms | fastapi vs petclinic |
| New endpoint, modified endpoint, validation rule, destructive operation, file download | child-collection / list-filter / uniqueness / crud-gap / csv-export |
| Tests that intentionally pass on the base (justified) | 4 tasks |
| Multi-file references | petclinic uniqueness (2 files) |

Adding patterns before Phase 5 would not test any new exporter path.

## 3. Improvements to existing generators before expanding (recommended order)

| # | Issue (observed) | Why it matters | Proposed fix |
|---|---|---|---|
| 1 | **child-collection fail-to-pass failures are environment errors.** All 6 tests fail on the base with `RuntimeError: StaticFiles directory '/work/backend/app/frontend' does not exist`. The unknown route falls through to the app's catch-all frontend mount [O] | The failures do reflect the missing endpoint, but through an environment-dependent path; a different build (frontend present) would give 404 or 200 HTML instead [I] | Record the base failure mode per test (assertion / HTTP status / server error / collection error). Show it in the report, and consider a gate rule (see the quality-gate review). |
| 2 | **Unchanged default values are mutated.** `limit: int = 100 → 101` survives in 3 tasks because rewriting the handler signature makes the whole line "added" [O] | It is noise: the reference did not change that value [I] | Mutate only tokens that differ from the original line (a token-level diff against the base file). |
| 3 | **Possibly equivalent survivors in petclinic uniqueness** (default message text, a blank-telephone branch already covered by `@NotBlank`, `.strip()` on a pattern-validated field) [O] | They lower the score without signalling weak tests [I] | Review and classification process (quality-gate review), not code changes. |
| 4 | **Petclinic runtime:** 14–26 min per task, dominated by one Spring boot per mutant [O] | Harbor oracle/nop runs add more time per task [I] | Optional: reuse a warm Maven daemon or a test-slice runner. Not a blocker. |
| 5 | **Spec decision origins are free text** (`basis: "phase3 rule"`, `"adapter: …"`) [O] | Governance needs a normalised origin | Add an `origin` enum (see the specification-governance review). |

## 4. Which missing groups next (after Phase 5)

Ranked by candidates unlocked × reuse across both repositories × verification difficulty [I]:

| Priority | Pattern | Candidates | Why |
|---|---|---|---|
| 1 | timestamps (created / last-modified) | 4 (2 fastapi, 2 petclinic) | Highest count; schema change + migration (fastapi alembic) exercises a new path; deterministic with a frozen clock |
| 2 | parent-aggregate (counts) | 2 (1 + 1) | Read-only, easy to verify, both stacks |
| 3 | ownership-transfer | 2 (1 + 1) | Authorization rules; meaningful semantic defects |
| 4 | crud-gap: Pet delete (extend the existing generator) | 1 | Small extension of an accepted generator |
| 5 | list-pagination (petclinic Vets) | 1 | Petclinic already paginates owners; low novelty |
| 6 | soft-archive | 1 | Schema + query changes everywhere; larger blast radius |
| 7 | event-notification (email) | 1 | Needs an email fake and side-effect assertions; least deterministic |

## 5. Default recommendation evaluated

"Do not expand the feature catalogue before Phase 5; first prove that the existing tasks export and validate" is
**supported**. Items 1–2 in section 3 are small engine fixes that improve the existing 8 tasks. They can be
done as part of Phase 5 hardening or just before it. They do not expand the catalogue.
