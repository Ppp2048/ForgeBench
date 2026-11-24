# Validation on real repositories

**Engine:** forgebench-intel 0.1.0, manifest schema 1.0.0.

**Adapter versions:**

| Adapter | Version |
|---|---|
| python | 1 |
| javascript | 3 |
| java | 1 |

**Grammars:**

| Grammar | Version |
|---|---|
| tree-sitter | 0.26.1 |
| python | 0.25.0 |
| javascript | 0.25.0 |
| typescript | 0.23.2 |
| java | 0.23.5 |

The engine was run on four repositories. Three were cloned from their remote URLs and pinned with
`--ref`; one was analysed in place from a local git checkout. All four manifests passed
`forgebench intel validate`. The manifest, `report.md` and `spot_check.json` for each are in
[validation/](validation/). The full artifacts (0.4–3.2 MB per repository) were left in the
working area `D:\sideproject\tool-builds\phase2\final\`.

| Repository | Commit | Source | Main languages | Why it was chosen |
|---|---|---|---|---|
| fastapi/full-stack-fastapi-template | `77e550a73bb4` | remote | Python + TypeScript (React) | FastAPI + SQLModel + Alembic + pytest + Playwright, uv/bun workspaces |
| spring-projects/spring-petclinic | `500158f73241` | remote | Java | Spring MVC + JPA + JUnit 5 + Testcontainers, Maven and Gradle |
| lujakob/nestjs-realworld-example-app | `c1c2cc4e448b` | remote | TypeScript | NestJS + TypeORM, middleware-based auth, committed `dist/` |
| more-itertools/more-itertools | `e3f79f4fde5f` | local git | Python | Large single-module library (1,738 symbols), unittest suite, `.pyi` stubs; the Phase 1.5 subject |

## Headline results

| | fastapi-template | petclinic | nestjs-realworld | more-itertools |
|---|---|---|---|---|
| Files in snapshot / parsed by an adapter | 248 / 152 | 132 / 50 | 119 / 36 | 39 / 10 |
| Parse errors / adapter failures | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Symbols | 1,084 | 323 | 198 | 1,738 |
| Call edges (high / medium / low) | 453 (452 / 1 / 0) | 293 (76 / 212 / 5) | 45 (16 / 29 / 0) | 975 (930 / 42 / 3) |
| Endpoints | 23 | 17 | 21 | 0 |
| ORM models | 2 | 9 | 5 | 0 |
| Test cases | 119 | 81 | 1 | 772 |
| Total time (warm parse cache) | 1.9 s | 1.3 s | 1.3 s | 0.5 s |
| Languages at "detected" level only | HTML, CSS, Shell | CSS, HTML, SQL, SCSS | none | CSS |

## Method

Three independent checks were run.

1. **Schema and integrity.** `forgebench intel validate`, on every run.
2. **Sampled spot-check against raw source:** `scripts/spot_check.py`.
   - It reads the checkout directly, not through the engine, and uses a fixed seed, so the sample
     is the same every run.
   - Checks:
     - 40 symbols: the name appears inside the recorded line range;
     - 40 call edges: each call line lies inside the caller's range and mentions the callee;
     - all endpoints: the evidence range holds a route marker and the handler;
     - 40 test cases: the name appears inside the range, and inherited cases are checked at
       their definition;
     - all ORM models: the class and the ORM marker are present;
     - **every** evidence record in every artifact: the file exists and the range is inside it.
3. **Independent ground truth.** Counts from `git grep`, from parsing lockfiles with
   `tomllib`/`json`, and from `pytest --collect-only`, compared with the engine's counts.
   Every difference was traced to a cause.

### Spot-check results

All sampled checks pass.

| Check | fastapi-template | petclinic | nestjs-realworld | more-itertools |
|---|---|---|---|---|
| Symbols (sample) | 40/40 | 40/40 | 40/40 | 40/40 |
| Call edges (sample) | 40/40 | 40/40 | 40/40 | 40/40 |
| Endpoints (all) | 23/23 | 17/17 | 21/21 | — |
| Test cases (sample) | 40/40 | 40/40 | 1/1 | 40/40 |
| ORM models (all) | 2/2 | 9/9 | 5/5 | — |
| Evidence ranges (all) | 844/844 | 436/436 | 262/262 | 853/853 |

The first version of the checker failed on two patterns. In both cases the checker was wrong and
the engine was right, so the checker was fixed:
- TypeORM's `@Entity` sits on the line **above** the class range.
- Python constructor edges point at `Class.__init__`, but the call site reads `Class(...)`.

### Ground truth comparison

| Fact | Engine | Independent count | Verdict |
|---|---|---|---|
| fastapi: FastAPI routes | 23 | 23 `@router.<verb>(` | match. Full paths include the `/api/v1` prefix, resolved from `settings.API_V1_STR`. |
| fastapi: SQLModel tables | 2 (User, Item) | 3 `table=True` hits | match. The third hit is `writable=True` in a release script. |
| fastapi: Python test functions | 58 | 60 `def test_` | match. The 2 extra hits are API **handlers** named `test_token` and `test_email` in `routes/login.py` and `routes/utils.py`, not tests. |
| fastapi: Playwright tests | 61 | 61 `test(` | match |
| fastapi: Alembic migrations | 5, ordered by the `down_revision` chain | 5 files | match |
| fastapi: locked versions | 77/78 dependencies locked | `uv.lock` and `bun.lock` parsed separately | 0 mismatches |
| petclinic: Spring mappings | 17 | 17 `@…Mapping` | match |
| petclinic: JPA entities and mapped superclasses | 9 | 9 | match |
| petclinic: `@Test` methods | 81 | 81 | match |
| nestjs: route decorators | 21 | 21 `@Get/@Post/…(` | match, with the `/api` global prefix |
| nestjs: TypeORM entities | 5 | 5 `@Entity(` | match |
| nestjs: locked versions | 32/32 | `package-lock.json` read separately | 0 mismatches |
| more-itertools: classes | 224 | 209 in `.py` + 15 in `.pyi` | match |
| more-itertools: functions and methods | 1,430 | 1,432 `def` lines | match. The 2 extra grep hits are `def` lines inside docstring examples (`more.py:543`, `:5537`). |
| more-itertools: test cases | **772** | **772** from `pytest --collect-only` | match, after the fix below |

The `pytest --collect-only` comparison imports the test modules, which means running repository
code. It was used as a validation oracle on this already-vetted repository only. The engine never
does this.

### Semantic checks against the source

- **Endpoint auth: fastapi.**
  - `dependencies=[Depends(get_current_active_superuser)]` (users.py lines 34, 55, 184, 214) and
    `CurrentUser` parameters give `auth.required = true`.
  - `login/access-token`, `signup`, `password-recovery`, `reset-password`, `health-check` and
    `private/users` have no auth evidence.
  - `OAuth2PasswordRequestForm` (a credential input) is correctly **not** auth evidence.
- **Endpoint auth: nestjs.** The flags match `consumer.apply(AuthMiddleware).forRoutes(...)` in each
  module.
  - `GET /api/articles` → no auth; `POST /api/articles` → auth.
  - `GET`/`PUT /api/user` → auth; `POST /api/users/login` → no auth.
  - `@ApiBearerAuth()` (Swagger only) is reported under `auth.documented` and does not set
    `required`.
- **petclinic.** No security framework is declared, and no endpoint is flagged. Correct.
- **Call edges: petclinic.** 212 of 293 are `declared-type` (medium), for example
  `OwnerController.findPaginatedForOwnersLastName → OwnerRepository.findByLastNameStartingWith`
  at `OwnerController.java:145`, resolved through the declared type of the injected field
  `private final OwnerRepository owners` (line 53). That is the expected profile for constructor-injected Spring code.
- **Cycles.**
  - nestjs: a file cycle between `article.entity.ts`, `comment.entity.ts` and `user.entity.ts`.
    These are TypeORM entities that reference each other, so it is real.
  - fastapi: a module cycle `app ↔ app.core ↔ app.api(.routes)`. `app/core/db.py` imports
    `app.crud`, and `app.crud` imports `app.core.security`, so it is real at module granularity.
  - petclinic and more-itertools: none.
- **Entry points.**
  - fastapi: `backend/app/main.py` (FastAPI app object), and main guards in
    `initial_data.py` and the release scripts.
  - petclinic: `PetClinicApplication` (`@SpringBootApplication` + `main`). Three test-only mains are
    flagged `in_test_code`.
  - nestjs: `src/main.ts` (Nest bootstrap + `listen`).
  - more-itertools: none. Correct for a library.
- **Skips.** nestjs skips 71 files: 70 are a committed `dist/` build output, dropped by the default
  excludes, which is correct, and 1 is a binary (`project-logo.png`).
- **Determinism.** Two runs of more-itertools (uncached) were byte-identical. So were two runs of the
  fastapi template, one uncached and one with 152/152 files served from the parse cache.

## Defects found by validation and fixed

| Found on | Defect | Fix | Regression test |
|---|---|---|---|
| more-itertools | Test methods inherited from an in-repo mixin (`PeekableMixinTests` → `PeekableTests`, `SeekableTest`) were not counted. The engine reported 764; pytest collects 772. | Inherited `test*` methods are expanded per collected subclass with `inherited_from`; evidence is `inferred` and points at the definition. | `test_unittest_methods_inherited_from_mixins_are_expanded` |
| fastapi, nestjs | `*.lock` was a default exclude, so `uv.lock`, `bun.lock` and `yarn.lock` were never seen. | Lockfiles are no longer excluded; lockfiles over the size cap are still read by detection. | `test_bun_text_lock_and_oversized_lock_passed_separately` |
| nestjs | `package-lock.json` sorts before `package.json`, so the lock was parsed before any dependency existed and nothing got a locked version. | Manifests are parsed first and lockfiles second. | `test_package_lock_sorted_before_package_json_still_attaches` |
| fastapi | The root `uv.lock` was not applied to the workspace member `backend/pyproject.toml`. | The nearest lockfile in the manifest's directory or an ancestor applies. | `test_workspace_member_uses_root_uv_lock` |
| synthetic | `module.exports = { go }` exported only `default`. | Object keys are exported by name as well. | `test_javascript_commonjs` |

Earlier rounds of this phase fixed further defects found on the same repositories. Each has a
regression test or validation evidence:
- double-visited Python class bodies;
- TS constructor parameter properties;
- false "dirty tree" results on Windows (`core.autocrlf`);
- star-import and re-export resolution: more-itertools internal call sites went from 238 to 1,265;
- external-base methods (`self.assertEqual`);
- over-broad auth rules;
- unresolved constant route prefixes;
- test levels;
- the `hooks/` directory labelled as UI;
- duplicate pytest commands;
- Spring Boot 4 starter names;
- `Visit.java` classified as a test;
- NestJS Swagger auth decorators.

## Known gaps observed (not fixed in this phase)

- **Unresolved calls are numerous in untyped code.**
  - fastapi: 1,367 of 2,724 call sites are unresolved, mostly `unknown-receiver` in the React
    frontend and `builtin`.
  - more-itertools: 1,617 are `builtin`.
  - The reasons are reported per call. Closing the gap needs type inference, for example a
    type-checker-backed cross-check, which is out of scope here.
- **Conditional registration is not recorded.** fastapi mounts `private.router` only under
  `if settings.FASTAPI_ENV == "development"`. The engine lists `/api/v1/private/users/` as an
  ordinary endpoint. This is also listed in the manifest `limitations`.
- **Declared vs. observed test frameworks.** petclinic's `tech.test_frameworks` lists Spring Boot
  Test and Testcontainers, but not JUnit 5, which arrives only transitively. JUnit 5 does appear in
  `tests.frameworks_in_use`.
- **Subsystem labels.** These are derived from directory keys. They are serviceable for grouping but
  carry no semantic names; naming subsystems is left to the interpretation layer.

## Reproducing

```powershell
D:\sideproject\ForgeBench\.venv\Scripts\forgebench.exe intel analyze https://github.com/lujakob/nestjs-realworld-example-app.git --ref c1c2cc4e448b279ff083272df1ac50d20c3304fa --out out\nestjs --cache-dir cache --validate
```

```powershell
D:\sideproject\ForgeBench\.venv\Scripts\python.exe D:\sideproject\ForgeBench\scripts\spot_check.py out\nestjs out\nestjs\_work\checkout --json out\nestjs\spot_check.json
```

## Phase 7: an unfamiliar repository

0010aor/FlashNotes at `4f0b0de337a6` (FastAPI + SQLModel + Postgres, a `backend/src/<domain>/` layout) was
analysed with no code changes to this stage. Its manifest and features were byte-identical across two independent
runs: 19 endpoints, 6 ORM models, 130 tests; 25 candidates, 12 selected. See
[docs/competition/results.md](../competition/results.md#flashnotes).
