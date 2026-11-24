# Repository intelligence report

- Source: `https://github.com/fastapi/full-stack-fastapi-template.git` (remote)
- Commit: `77e550a73bb49dd2967622c5ed11bf7a49603c93` (2026-11-16T13:14:57Z)
- Shallow clone: False; dirty working tree: False
- Engine: forgebench-intel 0.1.0, manifest schema 1.0.0

Generated deterministically from `manifest.json` and `artifacts/`. Every number below is a count of extracted facts; see the artifacts for evidence (file, lines, method, confidence, basis).

## Languages

| Language | Files | Bytes | Share | Support |
|---|---|---|---|---|
| TypeScript | 109 | 329305 | 73.1% | full |
| Python | 43 | 93881 | 20.8% | full |
| HTML | 4 | 21300 | 4.7% | detected |
| CSS | 1 | 4311 | 1.0% | detected |
| Shell | 8 | 1609 | 0.4% | detected |

## Summary

| Metric | Value |
|---|---|
| files_in_snapshot | 248 |
| files_analysable | 237 |
| files_parsed | 152 |
| files_with_parse_errors | 0 |
| adapter_failures | 0 |
| files_skipped | 11 |
| symbols | 1084 |
| imports | 777 |
| call_edges | 453 |
| endpoints | 23 |
| orm_models | 2 |
| test_cases | 119 |
| frameworks | Alembic, FastAPI, Jinja2, Pydantic, React, SQLModel, TanStack Query, Typer, Zod, psycopg |
| test_frameworks | Playwright, coverage.py, pytest |
| package_managers | Bun, uv |

## Frameworks (from declared dependencies)

| Framework | Category | Versions | Evidence |
|---|---|---|---|
| Alembic | migrations | 1.20.0 | backend/pyproject.toml |
| FastAPI | web | 0.141.1 | backend/pyproject.toml |
| Jinja2 | templating | 3.1.6 | backend/pyproject.toml |
| Pydantic | validation | 2.13.5 | backend/pyproject.toml |
| React | ui | 19.3.1 | frontend/package.json |
| SQLModel | orm | 0.0.47 | backend/pyproject.toml |
| TanStack Query | data-fetching | 5.105.0 | frontend/package.json |
| Typer | cli | 0.27.2 | pyproject.toml |
| Zod | validation | 4.6.7 | frontend/package.json |
| psycopg | database-driver | 3.3.6 | backend/pyproject.toml |

## Call graph

2724 call sites: 564 resolved inside the repo (453 unique edges), 793 to external packages, 1367 unresolved.

| Resolution rule | Edges |
|---|---|
| class-attribute | 18 |
| import-binding | 321 |
| module-attribute | 45 |
| same-file | 68 |
| self-method | 1 |

| Unresolved reason | Call sites |
|---|---|
| builtin | 112 |
| call-of-parameter | 1 |
| dynamic-callee | 10 |
| not-found | 73 |
| unknown-receiver | 634 |

## Dependencies

373 file edges, 76 module edges, 49 external packages, 16 stdlib modules; cycles: 0 file-level, 2 module-level.

- Module cycle (4): app -> app.api -> app
- Module cycle (11): frontend/src -> frontend/src/routes -> frontend/src

## API endpoints

| Methods | Path | Framework | Handler | Auth evidence | Response |
|---|---|---|---|---|---|
| GET | /api/v1/items/ | FastAPI | backend/app/api/routes/items.py:13 | yes | ItemsPublic |
| POST | /api/v1/items/ | FastAPI | backend/app/api/routes/items.py:61 | yes | ItemPublic |
| DELETE | /api/v1/items/{id} | FastAPI | backend/app/api/routes/items.py:99 | yes | Message |
| GET | /api/v1/items/{id} | FastAPI | backend/app/api/routes/items.py:48 | yes | ItemPublic |
| PUT | /api/v1/items/{id} | FastAPI | backend/app/api/routes/items.py:75 | yes | ItemPublic |
| POST | /api/v1/login/access-token | FastAPI | backend/app/api/routes/login.py:23 |  | Token |
| POST | /api/v1/login/test-token | FastAPI | backend/app/api/routes/login.py:45 | yes | UserPublic |
| POST | /api/v1/password-recovery-html-content/{email} | FastAPI | backend/app/api/routes/login.py:100 | yes | Any |
| POST | /api/v1/password-recovery/{email} | FastAPI | backend/app/api/routes/login.py:53 |  | Message |
| POST | /api/v1/private/users/ | FastAPI | backend/app/api/routes/private.py:23 |  | UserPublic |
| POST | /api/v1/reset-password/ | FastAPI | backend/app/api/routes/login.py:77 |  | Message |
| GET | /api/v1/users/ | FastAPI | backend/app/api/routes/users.py:32 | yes | UsersPublic |
| POST | /api/v1/users/ | FastAPI | backend/app/api/routes/users.py:54 | yes | UserPublic |
| DELETE | /api/v1/users/me | FastAPI | backend/app/api/routes/users.py:132 | yes | Message |
| GET | /api/v1/users/me | FastAPI | backend/app/api/routes/users.py:124 | yes | UserPublic |
| PATCH | /api/v1/users/me | FastAPI | backend/app/api/routes/users.py:81 | yes | UserPublic |
| PATCH | /api/v1/users/me/password | FastAPI | backend/app/api/routes/users.py:103 | yes | Message |
| POST | /api/v1/users/signup | FastAPI | backend/app/api/routes/users.py:146 |  | UserPublic |
| DELETE | /api/v1/users/{user_id} | FastAPI | backend/app/api/routes/users.py:214 | yes | Message |
| GET | /api/v1/users/{user_id} | FastAPI | backend/app/api/routes/users.py:162 | yes | UserPublic |
| PATCH | /api/v1/users/{user_id} | FastAPI | backend/app/api/routes/users.py:182 | yes | UserPublic |
| GET | /api/v1/utils/health-check/ | FastAPI | backend/app/api/routes/utils.py:29 |  | bool |
| POST | /api/v1/utils/test-email/ | FastAPI | backend/app/api/routes/utils.py:11 | yes | Message |


## Data models

| Model | ORM | Table | Fields | Defined at |
|---|---|---|---|---|
| Item | SQLModel | item | 5 | backend/app/models.py:87 |
| User | SQLModel | user | 7 | backend/app/models.py:51 |


## Migrations

- alembic in `backend/app/alembic/versions`: 5 files

## Tests

11 test files, 119 test cases, 4 fixtures, 2 factories/helpers; levels {'e2e': 61, 'integration': 58}.

| Inferred command (not executed) | cwd | Framework | Confidence |
|---|---|---|---|
| backend/scripts/test.sh | . | script | low |
| backend/scripts/tests-start.sh | . | script | low |
| bun run test | . | npm-script | high |
| bun run test | frontend | npm-script | high |
| bun run test:ui | . | npm-script | high |
| bun run test:ui | frontend | npm-script | high |
| scripts/test-local.sh | . | script | low |
| scripts/test.sh | . | script | low |
| uv run pytest | backend | pytest | high |

## Architecture (rule-based, inferred)

| Layer | Files |
|---|---|
| api | 19 |
| data-access | 1 |
| data-model | 1 |
| infrastructure | 8 |
| migration | 6 |
| service | 12 |
| test | 27 |
| ui | 64 |
| unclassified | 11 |
| utility | 3 |

| Subsystem | Files | LOC | Endpoints | Models | Main layers |
|---|---|---|---|---|---|
| js:frontend | 3 | 142 | 0 | 0 | unclassified:3 |
| js:frontend/src | 86 | 9529 | 0 | 0 | ui:56, api:10, infrastructure:8 |
| js:packages/react-email | 8 | 388 | 0 | 0 | ui:8 |
| python:app | 25 | 1513 | 23 | 2 | api:9, migration:6, service:4 |
| python:hooks | 1 | 8 | 0 | 0 | unclassified:1 |
| python:scripts | 2 | 215 | 0 | 0 | unclassified:2 |
| tests | 27 | 2307 | 0 | 0 | test:27 |

Entry points:

- npm-script: dev -> vite
- npm-script: dev -> bun run --filter frontend dev
- npm-script: dev -> email dev --port 3333
- python-main-guard: backend/app/initial_data.py
- python-main-guard: scripts/add_latest_release_date.py
- python-main-guard: scripts/prepare_release.py
- web-app-object: backend/app/main.py

External integrations:

- auth/crypto: jwt
- email/sms: emails
- http-client: axios
- observability: sentry_sdk
- orm/query: sqlalchemy, sqlmodel
- template/frontend: jinja2, react, react-dom, react-hook-form, react-icons

## Diagnostics

- Files with parse errors: 0
- Adapter failures: 0
- Skipped files by reason: {'binary': 9, 'excluded': 2}
- Languages detected but not structurally analysed: HTML, CSS, Shell

## Limitations

- All call-graph edges are inferred from syntax (evidence_type 'static-syntactic'); none is compiler- or type-checker-confirmed.
- Python and JavaScript receivers of unknown type are resolved only by unique name (confidence 'low') or left unresolved.
- Java overload selection by argument types is not performed; overloads resolve to the first declaration with confidence 'medium'.
- TypeScript path aliases are read from tsconfig/jsconfig 'paths' and 'baseUrl' only; project references and 'extends' chains are not followed.
- Dynamic imports with non-literal specifiers, reflection, dependency injection wiring and metaprogramming are not resolved.
- Conditional registration (e.g. a router mounted only inside an 'if settings.ENV == ...' block) is reported as unconditional; the condition is not recorded.
- Framework detection for APIs and ORMs is rule-based for the frameworks listed in the documentation; other frameworks are not detected.
- Layer, role and subsystem assignments are heuristic (basis 'inferred') and are meant for interpretation, not as verified architecture.
- pnpm-lock.yaml and Gradle lockfiles are detected but locked versions are not parsed.
- Test commands are inferred from configuration and never executed during discovery.
- Submodule contents are never mixed into the parent analysis; they are listed with their pinned commit.
