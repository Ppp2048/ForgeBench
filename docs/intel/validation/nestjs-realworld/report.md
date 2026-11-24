# Repository intelligence report

- Source: `https://github.com/lujakob/nestjs-realworld-example-app.git` (remote)
- Commit: `c1c2cc4e448b279ff083272df1ac50d20c3304fa` (2021-01-18T09:24:16+01:00)
- Shallow clone: False; dirty working tree: False
- Engine: forgebench-intel 0.1.0, manifest schema 1.0.0

Generated deterministically from `manifest.json` and `artifacts/`. Every number below is a count of extracted facts; see the artifacts for evidence (file, lines, method, confidence, basis).

## Languages

| Language | Files | Bytes | Share | Support |
|---|---|---|---|---|
| TypeScript | 35 | 35367 | 99.9% | full |
| JavaScript | 1 | 51 | 0.1% | full |

## Summary

| Metric | Value |
|---|---|
| files_in_snapshot | 119 |
| files_analysable | 48 |
| files_parsed | 36 |
| files_with_parse_errors | 0 |
| adapter_failures | 0 |
| files_skipped | 71 |
| symbols | 198 |
| imports | 144 |
| call_edges | 45 |
| endpoints | 21 |
| orm_models | 5 |
| test_cases | 1 |
| frameworks | NestJS, TypeORM, class-validator |
| test_frameworks | Jest, SuperTest, ts-jest |
| package_managers | Yarn, npm |

## Frameworks (from declared dependencies)

| Framework | Category | Versions | Evidence |
|---|---|---|---|
| NestJS | web | 7.0.5 | package.json |
| TypeORM | orm | 0.2.24 | package.json |
| class-validator | validation | 0.11.1 | package.json |

## Call graph

235 call sites: 46 resolved inside the repo (45 unique edges), 65 to external packages, 124 unresolved.

| Resolution rule | Edges |
|---|---|
| declared-type | 22 |
| import-binding | 14 |
| same-file | 2 |
| self-method | 7 |

| Unresolved reason | Call sites |
|---|---|
| ambiguous-method | 27 |
| builtin | 18 |
| call-of-parameter | 1 |
| unknown-receiver | 68 |

## Dependencies

70 file edges, 12 module edges, 13 external packages, 0 stdlib modules; cycles: 1 file-level, 1 module-level.

- Module cycle (3): src/article -> src/user -> src/article

## API endpoints

| Methods | Path | Framework | Handler | Auth evidence | Response |
|---|---|---|---|---|---|
| GET | /api | NestJS | src/app.controller.ts:6 |  | string |
| GET | /api/articles | NestJS | src/article/article.controller.ts:25 |  | Promise<ArticlesRO> |
| POST | /api/articles | NestJS | src/article/article.controller.ts:52 | yes |  |
| DELETE | /api/articles/:slug | NestJS | src/article/article.controller.ts:69 | yes |  |
| GET | /api/articles/:slug | NestJS | src/article/article.controller.ts:39 |  | Promise<ArticleRO> |
| PUT | /api/articles/:slug | NestJS | src/article/article.controller.ts:60 | yes |  |
| GET | /api/articles/:slug/comments | NestJS | src/article/article.controller.ts:44 |  | Promise<CommentsRO> |
| POST | /api/articles/:slug/comments | NestJS | src/article/article.controller.ts:77 | yes |  |
| DELETE | /api/articles/:slug/comments/:id | NestJS | src/article/article.controller.ts:85 | yes |  |
| DELETE | /api/articles/:slug/favorite | NestJS | src/article/article.controller.ts:102 | yes |  |
| POST | /api/articles/:slug/favorite | NestJS | src/article/article.controller.ts:94 | yes |  |
| GET | /api/articles/feed | NestJS | src/article/article.controller.ts:34 | yes | Promise<ArticlesRO> |
| GET | /api/profiles/:username | NestJS | src/profile/profile.controller.ts:19 |  | Promise<ProfileRO> |
| DELETE | /api/profiles/:username/follow | NestJS | src/profile/profile.controller.ts:29 | yes | Promise<ProfileRO> |
| POST | /api/profiles/:username/follow | NestJS | src/profile/profile.controller.ts:24 | yes | Promise<ProfileRO> |
| GET | /api/tags | NestJS | src/tag/tag.controller.ts:18 |  | Promise<TagEntity[]> |
| GET | /api/user | NestJS | src/user/user.controller.ts:22 | yes | Promise<UserRO> |
| PUT | /api/user | NestJS | src/user/user.controller.ts:27 | yes |  |
| POST | /api/users | NestJS | src/user/user.controller.ts:33 |  |  |
| DELETE | /api/users/:slug | NestJS | src/user/user.controller.ts:38 |  |  |
| POST | /api/users/login | NestJS | src/user/user.controller.ts:44 |  | Promise<UserRO> |


## Data models

| Model | ORM | Table | Fields | Defined at |
|---|---|---|---|---|
| ArticleEntity | TypeORM | article | 11 | src/article/article.entity.ts:6 |
| Comment | TypeORM | comment | 3 | src/article/comment.entity.ts:5 |
| FollowsEntity | TypeORM | follows | 3 | src/profile/follows.entity.ts:4 |
| TagEntity | TypeORM | tag | 2 | src/tag/tag.entity.ts:4 |
| UserEntity | TypeORM | user | 8 | src/user/user.entity.ts:7 |


## Tests

1 test files, 1 test cases, 1 fixtures, 0 factories/helpers; levels {'unit': 1}.

| Inferred command (not executed) | cwd | Framework | Confidence |
|---|---|---|---|
| yarn run test | . | npm-script | high |
| yarn run test:coverage | . | npm-script | high |
| yarn run test:watch | . | npm-script | high |

## Architecture (rule-based, inferred)

| Layer | Files |
|---|---|
| api | 5 |
| config | 5 |
| data-model | 12 |
| service | 6 |
| test | 1 |
| unclassified | 6 |
| utility | 1 |

| Subsystem | Files | LOC | Endpoints | Models | Main layers |
|---|---|---|---|---|---|
| js:<root> | 1 | 2 | 0 | 0 | unclassified:1 |
| js:src | 3 | 56 | 1 | 0 | api:1, config:1, unclassified:1 |
| js:src/article | 9 | 447 | 11 | 2 | data-model:5, api:1, unclassified:1 |
| js:src/profile | 5 | 186 | 3 | 1 | data-model:1, api:1, unclassified:1 |
| js:src/shared | 2 | 56 | 0 | 0 | utility:1, service:1 |
| js:src/tag | 4 | 70 | 1 | 1 | api:1, data-model:1, config:1 |
| js:src/user | 11 | 336 | 5 | 1 | data-model:5, service:2, unclassified:2 |
| tests | 1 | 40 | 0 | 0 | test:1 |

Entry points:

- nest-bootstrap: src/main.ts
- npm-main: main -> index.js
- npm-script: start -> node index.js
- npm-script: start:prod -> node dist/main.js
- server-listen: src/main.ts

External integrations:

- auth/crypto: argon2, jsonwebtoken, passport-jwt
- orm/query: typeorm

## Diagnostics

- Files with parse errors: 0
- Adapter failures: 0
- Skipped files by reason: {'binary': 1, 'excluded': 70}
- Languages detected but not structurally analysed: none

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
