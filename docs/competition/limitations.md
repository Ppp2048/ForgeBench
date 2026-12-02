# Known limitations

These are stated plainly so that the measured results in [results.md](results.md) are read at their real
scope.

## Scope of what is measured

1. **No AI agent has been evaluated yet.**
   - Every agent result so far comes from Harbor's oracle and nop baselines and ForgeBench's scripted control
     agents: mutants, partial implementation, coin flip, crash, stall.
   - These results validate the evaluation pipeline. They are not a measure of task difficulty for real agents.
   - Running real agents needs paid model calls, which were not approved for this work (Phase 6: "no paid runs").
   - The configuration and the policy gate for adding them exist; see
     [docs/evaluation/README.md](../evaluation/README.md#adding-a-real-agent-later).
2. **The dataset is small.**
   - It has 9 accepted tasks from 3 repositories in 2 languages (Python, Java); see [results.md](results.md).
   - It shows that the pipeline works end to end. It is not yet a benchmark with statistical power.
   - The difficulty calibration correctly reports every band as *provisional*.
3. **Human specification review is pending.**
   - Every package records `governance.spec_review.status = "pending"` (Phase 4.5 decision on specification
     governance).
   - Specifications pass automated checks (ambiguity, traceability, leakage), but no person has signed them off.

## Coverage of generation

4. **Generators are pattern- and stack-specific.** Discovery proposes many more candidates than can be turned
   into tasks:
   - FastAPI + SQLModel, full-stack-template layout (`fastapi_sqlmodel`): list-filter, child-collection,
     uniqueness-rule, csv-export.
   - Spring Boot 4 MVC + JPA with H2 seed data (`spring_mvc`): crud-gap (delete), uniqueness-rule, csv-export.
   - FastAPI + SQLModel, any APIRouter layout (`fastapi_layered`, Phase 7): crud-gap (delete) only.
   - Other patterns (ownership-transfer, soft-archive, list-sort, parent-aggregate, list-pagination, crud update)
     are discovered but declined with a recorded reason.
5. **Environment profiles exist for Maven wrapper and uv only.**
   - TypeScript/JavaScript repositories are analysed (Phase 2) and get feature candidates (Phase 3).
   - They cannot become tasks: nestjs-realworld is declined with "no environment profile".
   - Building a Node profile also needs npm and Docker Hub downloads, which were not approved.
6. **The layout-independent adapter still relies on conventions.**
   - `fastapi_layered` needs conftest fixtures named `client`, `normal_user_token_headers`,
     `superuser_token_headers` and `db`. These are the full-stack template's conventions, which FlashNotes kept.
   - It also needs a fixture `test_<entity>` in the related test file.
   - The read handler must end in `return <object>` behind a single 404 guard.
   - Repositories that differ in any of these get a recorded decline, not a task.
7. **Python base images are pinned for 3.12 and 3.14 only.** A repository whose Dockerfile asks for another
   version is declined until a digest-pinned base is added (Phase 4.5 decision D8).
8. **Generated tests and specifications follow per-pattern templates.** They are adapted to each repository's
   entities, fixtures and conventions, but tasks of the same pattern read alike. Variety comes from repositories
   and patterns, not from free-form generation.

## Test quality

9. **Mutation testing is a proxy for test strength.**
   - Operator mutants are limited to the lines the reference adds, capped at 16 per task, plus hand-written
     semantic defects.
   - Three tasks have recorded *surviving* operator mutants; see [the results](results.md#surviving-mutants-weak-spots-recorded-not-hidden).
   - A surviving mutant can signal a missing test or behavior the specification does not require. Review the
     requirement before adding an assertion. None of these survivors lowered a task below the 0.75 gate.
10. **A reference implementation is one valid solution.** The hidden tests check behaviour through the public
    interface (HTTP or MVC) and not the implementation. Even so, an agent could solve the feature in a way the
    specification allows but a test does not anticipate. The *ambiguous* feedback flag exists to catch this once
    real agents run.

## Operations

11. **The scale is a laptop.**
    - At most 2 parallel workers (decision D9).
    - Generating and validating one task takes about 4–25 minutes, mostly in test-suite runs: the Maven suites
      and the Postgres-backed pytest suites.
    - Harbor validation adds about 2–5 minutes per task.
12. **Harbor runs locally only, and nothing is published.**
    - Tasks carry the upstream licence. Their `publishable` flag is false until the repository licensing review
      is complete (Phase 4.5).
13. **Network use.** Cloning and dependency builds can use the network. The local task-validation sandbox uses
    no network or an internal network for required services. The current Harbor export has not established the
    same external-egress restriction; do not interpret separate verifier execution as an offline guarantee.
14. **Failure categories.** The *architecture* category is assigned only by manual annotation; every other
    category is automatic.
