# Feature discovery report

Commit `c1c2cc4e448b279ff083272df1ac50d20c3304fa` · snapshot `4187dd6459652c5d` · manifest sha256 `93458bfd2880c0b0` · engine forgebench-discover 0.1.0 (rule-based (no LLM))

Scores are deterministic formulas over repository facts. They rank candidates; they are not probabilities and contain no model-generated confidence.

## Domain

- Entities: Article, Comment, Follows, Tag, User
- Operations: 21 (4 not mapped to an entity)
- Services/data access: 6; business rules: 11; notifications: 0; event markers: 0
- Schema change mechanism: orm-synchronize
- Extension points: api-router 5, composition 5, model 5, representation 11, service 6

## Summary

- Candidates generated: 17 — selected 9, reserve 4, suppressed 3, rejected 1
- Selected by category: api 3, data-model 2, workflow 2, cross-module 2
- Rejections by rule: R1-unavailable-infrastructure 1, R5-inaccessible-external-service 1

## Selected features

### 1. Paginate the Tag list (GET /api/tags)  `F-de988b49f6`

*api · pattern `list-pagination` · entity `Tag` · score **0.91** (feasible) · status **selected**

**User problem.** GET /api/tags returns every Tag in one response; clients cannot page through large result sets.

**Proposed behaviour.** Accept optional `limit` and `offset` parameters on /api/tags and return one page plus the total count; omitting them keeps today's response contract.

- rule: page size has an upper bound (reject or clamp larger values)
- rule: negative values are rejected (400)

**Acceptance criteria**

- AC1 (http): given more Tags than one page, when GET /api/tags?limit=…&offset=…, then exactly one page of results is returned, in a stable order
- AC2 (http): given no paging parameters, when GET /api/tags, then the response is backward compatible with today's
- AC3 (http): given an invalid (negative) paging value, when GET /api/tags, then a client error (400) is returned

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/tag/tag.controller.ts#TagController.findAll` | api | accept and validate paging parameters | `src/tag/tag.controller.ts:18-20` (component, high/observed) |
| modify | `src/tag/tag.service.ts#TagService.findAll` | service | apply offset/limit in the query | `src/tag/tag.service.ts:13-15` (component, medium/inferred) |
| modify | `src/tag/tag.controller.spec.ts` | test | pagination tests | `src/tag/tag.controller.spec.ts` (related-test-file, medium/inferred) |

**Reuses**

- existing list operation — `src/tag/tag.controller.ts:17-20` (decorator:@Get, high/observed)

**New capabilities:** paged query, total count in response

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** pagination already implemented on another list operation `src/article/article.service.ts:54` (source-pattern, medium/observed)

**Change impact:** 3 directly modified, 0 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/tags`; entities `Tag`; external `typeorm`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 0.7, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.9

### 2. Transfer an Article to another User  `F-3cd9460ce8`

*workflow · pattern `ownership-transfer` · entity `Article` · score **0.815** (feasible) · status **selected**

**User problem.** A Article is permanently tied to the User that created it (`author`); re-assigning it today requires deleting and re-creating it.

**Proposed behaviour.** Add POST /api/articles/:slug/transfer with body {newUserId} that re-assigns the Article to another existing User, allowed only for its current owner or an administrator.

- rule: target User must exist (404 otherwise)
- rule: transfer to the current User is rejected (400)
- rule: only the current owner or an administrator may transfer (403 otherwise)

**Acceptance criteria**

- AC1 (http): given a Article owned by A and another User B, when POST /api/articles/:slug/transfer {newUserId: B}, then the Article now belongs to B and appears in B's Articles
- AC2 (http): given an unknown target User, when POST /api/articles/:slug/transfer, then not found (404) and no change
- AC3 (http): given the target is already the owner, when POST /api/articles/:slug/transfer, then client error (400)
- AC4 (http): given a caller who is neither the owner nor an administrator, when POST /api/articles/:slug/transfer, then forbidden (403)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/article/article.controller.ts#ArticleController.transferArticle` | api | transfer handler | `src/article/article.controller.ts:18-106` (router-or-controller, high/observed) |
| create | `new:src/article/article.service.ts#ArticleService.transferArticle` | service | persist the new owner | `src/article/article.service.ts:14-204` (container, high/observed) |
| create | `new:src/article/article.controller.spec.ts` | test | transfer tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- relationship Article.author → User — `src/article/article.entity.ts:37-38` (orm-rule:TypeORM-@ManyToOne, high/observed)

**New capabilities:** ownership re-assignment operation

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found); authentication = available (auth on existing operations)

**Risks**

- (low) cached or denormalised ownership (e.g. counts on User) must stay consistent 

**Change impact:** 0 directly modified, 4 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `POST /api/articles/:slug/transfer`; entities `Article`; external `typeorm`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.8

### 3. Record when each Comment was created  `F-90de88ab05`

*data-model · pattern `timestamps` · entity `Comment` · score **0.798** (feasible) · status **selected**

**User problem.** Comment records do not show when they were created; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `created` timestamp to Comment, set automatically on creation, persisted via the repository's schema mechanism (orm-synchronize) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing Comment, when it is created through the API, then `created` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `created` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/article/comment.entity.ts#Comment` | data-model | add `created` column | `src/article/comment.entity.ts:5-15` (component, high/observed) |
| modify | `src/article/article.controller.ts#ArticleController.createComment` | api | set `created` on create | `src/article/article.controller.ts:77-79` (component, high/observed) |
| create | `new:src/article/article.controller.spec.ts` | test | timestamp tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- existing timestamp convention — `src/article/article.entity.ts:23-24` (orm-field, high/observed)

**New capabilities:** created column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (schema is synchronised from entity classes at start-up; no migration files); api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** the same timestamp convention exists on this or another entity `src/article/article.entity.ts:23-24` (orm-field, high/observed)

**Risks**

- (medium) schema is synchronised from entity classes at start-up; no migration files `ormconfig.json.example:9` (config:synchronize, high/observed)

**Change impact:** 2 directly modified, 1 new, 2 indirectly affected symbols, 0 tests likely affected; APIs `POST /api/articles/:slug/comments`; entities `Article`, `Comment`; external `typeorm`

Indirectly affected (with strongest edge confidence): `src/article/article.service.ts#ArticleService.addComment`, `src/article/article.service.ts#ArticleService.constructor`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 0.76, behavior clarity 0.85

### 4. Show the number of Comments on each Article  `F-24342ab9a5`

*cross-module · pattern `parent-aggregate` · entity `Article` · score **0.795** (feasible) · status **selected**

**User problem.** Clients must fetch and count Comments themselves to know how many a Article has.

**Proposed behaviour.** Add a read-only `commentsCount` to the Article representation returned by GET /api/articles/:slug, computed from the Article→Comment relationship.

- rule: value equals the number of related rows visible to the caller
- rule: not writable by clients

**Acceptance criteria**

- AC1 (http): given a Article with three Comments, when GET /api/articles/:slug, then `commentsCount` is 3
- AC2 (http): given a Article with none, when GET /api/articles/:slug, then `commentsCount` is 0
- AC3 (http): given a Comment is added, when GET /api/articles/:slug again, then `commentsCount` increases by one

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/article/article.interface.ts#ArticleRO` | unclassified | add the computed field | `src/article/article.interface.ts:24-26` (component, medium/inferred) |
| modify | `src/article/article.controller.ts#ArticleController.findOne` | api | populate the count | `src/article/article.controller.ts:39-41` (component, high/observed) |
| create | `new:src/article/article.service.ts#ArticleService.countCommentsByArticle` | service | count Comments per Article | `src/article/article.service.ts:14-204` (container, high/observed) |
| create | `new:src/article/article.controller.spec.ts` | test | aggregate tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- relationship Article → Comment — `src/article/article.entity.ts:40-42` (orm-rule:TypeORM-@OneToMany, high/observed)

**New capabilities:** aggregate count query, computed response field

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** a stored or computed count field already exists `src/article/article.entity.ts:44-45` (orm-field, high/observed)

**Risks**

- (low) N+1 queries if the count is computed per row in list responses 

**Change impact:** 2 directly modified, 2 new, 6 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/articles/:slug`; entities `Article`; external `typeorm`

Indirectly affected (with strongest edge confidence): `src/article/article.service.ts#ArticleService.addComment`, `src/article/article.service.ts#ArticleService.deleteComment`, `src/article/article.service.ts#ArticleService.favorite`, `src/article/article.service.ts#ArticleService.findOne`, `src/article/article.service.ts#ArticleService.unFavorite`, `src/article/article.service.ts#ArticleService.update`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.8, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 0.88, behavior clarity 0.85

### 5. Update Comment via the API  `F-5f2bb331e5`

*api · pattern `crud-gap` · entity `Comment` · score **0.83** (feasible) · status **selected**

**User problem.** Users can list, create, delete Comments but cannot update one; the capability is missing from an otherwise managed entity.

**Proposed behaviour.** Add a update operation for Comment at PUT /api/articles/:slug/comments/:id, following the conventions of the existing Comment operations.

**Acceptance criteria**

- AC1 (http): given an existing Comment, when PUT /api/articles/:slug/comments/:id, then the change is persisted and visible on the next read
- AC2 (http): given a non-existent Comment id, when PUT /api/articles/:slug/comments/:id, then a not-found response (404) is returned and nothing changes
- AC3 (http): given a caller without the permissions required by sibling operations, when PUT /api/articles/:slug/comments/:id, then the request is rejected exactly like the existing operations on this entity (401/403)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/article/article.controller.ts#ArticleController.updateComment` | api | update handler for Comment | `src/article/article.controller.ts:18-106` (router-or-controller, high/observed) |
| create | `new:src/article/article.service.ts#ArticleService.updateComment` | service | persist the change | `src/article/article.service.ts:14-204` (container, high/observed) |
| create | `new:src/article/article.controller.spec.ts` | test | tests for the new update operation | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- existing list operation GET /api/articles/:slug/comments — `src/article/article.controller.ts:43-46` (decorator:@Get, high/observed)
- existing create operation POST /api/articles/:slug/comments — `src/article/article.controller.ts:76-79` (decorator:@Post, high/observed)
- existing delete operation DELETE /api/articles/:slug/comments/:id — `src/article/article.controller.ts:84-88` (decorator:@Delete, high/observed)

**New capabilities:** update handler for Comment, tests for update Comment

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found); authentication = available (existing auth on sibling operations)

**In-repo analogs:** Comment already supports list, create, delete `src/article/article.controller.ts:43-46` (decorator:@Get, high/observed), `src/article/article.controller.ts:76-79` (decorator:@Post, high/observed)

**Risks**

- (medium) Comment has no own repository/service; it is managed through its parent aggregate (Article) `src/article/article.service.ts:14-204` (aggregate-data-access, medium/inferred)

**Change impact:** 0 directly modified, 4 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `PUT /api/articles/:slug/comments/:id`; entities `Comment`; external `typeorm`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.9

### 6. Show the number of Articles on each User  `F-e07b6d1e45`

*cross-module · pattern `parent-aggregate` · entity `User` · score **0.786** (feasible) · status **selected**

**User problem.** Clients must fetch and count Articles themselves to know how many a User has.

**Proposed behaviour.** Add a read-only `articlesCount` to the User representation returned by GET /api/user, computed from the User→Article relationship.

- rule: value equals the number of related rows visible to the caller
- rule: not writable by clients

**Acceptance criteria**

- AC1 (http): given a User with three Articles, when GET /api/user, then `articlesCount` is 3
- AC2 (http): given a User with none, when GET /api/user, then `articlesCount` is 0
- AC3 (http): given a Article is added, when GET /api/user again, then `articlesCount` increases by one

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/user/user.interface.ts#UserRO` | unclassified | add the computed field | `src/user/user.interface.ts:9-11` (component, medium/inferred) |
| modify | `src/user/user.controller.ts#UserController.findMe` | api | populate the count | `src/user/user.controller.ts:22-24` (component, high/observed) |
| create | `new:src/article/article.service.ts#ArticleService.countArticlesByUser` | service | count Articles per User | `src/article/article.service.ts:14-204` (container, high/observed) |
| create | `new:src/user/user.controller.spec.ts` | test | aggregate tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- relationship User → Article — `src/article/article.entity.ts:37-38` (orm-rule:TypeORM-@ManyToOne, high/observed)

**New capabilities:** aggregate count query, computed response field

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** a stored or computed count field already exists `src/article/article.entity.ts:44-45` (orm-field, high/observed)

**Risks**

- (low) N+1 queries if the count is computed per row in list responses 

**Change impact:** 2 directly modified, 2 new, 4 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/user`, `POST /api/users/login`; entities `User`; external `argon2`, `jsonwebtoken`, `typeorm`

Indirectly affected (with strongest edge confidence): `src/user/user.controller.ts#UserController.login`, `src/user/user.service.ts#UserService.create`, `src/user/user.service.ts#UserService.findByEmail`, `src/user/user.service.ts#UserService.findById`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.8, dependency complexity 0.95, testability 0.3, infrastructure availability 1.0, regression risk 0.84, behavior clarity 0.85

### 7. Record when each User was created  `F-8831147542`

*data-model · pattern `timestamps` · entity `User` · score **0.744** (feasible) · status **selected**

**User problem.** User records do not show when they were created; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `created` timestamp to User, set automatically on creation, persisted via the repository's schema mechanism (orm-synchronize) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing User, when it is created through the API, then `created` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `created` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/user/user.entity.ts#UserEntity` | data-model | add `created` column | `src/user/user.entity.ts:7-39` (component, high/observed) |
| modify | `src/user/user.interface.ts#UserRO` | unclassified | expose `created` read-only | `src/user/user.interface.ts:9-11` (component, medium/inferred) |
| modify | `src/user/user.controller.ts#UserController.create` | api | set `created` on create | `src/user/user.controller.ts:33-35` (component, high/observed) |
| create | `new:src/user/user.controller.spec.ts` | test | timestamp tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- existing timestamp convention — `src/article/article.entity.ts:23-24` (orm-field, high/observed)

**New capabilities:** created column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (schema is synchronised from entity classes at start-up; no migration files); api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** the same timestamp convention exists on this or another entity `src/article/article.entity.ts:23-24` (orm-field, high/observed)

**Risks**

- (medium) schema is synchronised from entity classes at start-up; no migration files `ormconfig.json.example:9` (config:synchronize, high/observed)

**Change impact:** 3 directly modified, 1 new, 14 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/user`, `POST /api/users`, `POST /api/users/login`; entities `Article`, `User`; external `argon2`, `jsonwebtoken`, `typeorm`

Indirectly affected (with strongest edge confidence): `src/article/article.service.ts#ArticleService.constructor`, `src/profile/profile.service.ts#ProfileService.constructor`, `src/profile/profile.service.ts#ProfileService.findAll`, `src/profile/profile.service.ts#ProfileService.findOne`, `src/user/user.controller.ts#UserController.findMe`, `src/user/user.controller.ts#UserController.login`, `src/user/user.service.ts#UserService.buildUserRO`, `src/user/user.service.ts#UserService.constructor`, `src/user/user.service.ts#UserService.create`, `src/user/user.service.ts#UserService.findAll` …

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.8, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 0.36, behavior clarity 0.85

### 8. Archive and restore Comments  `F-f746e86b77`

*workflow · pattern `soft-archive` · entity `Comment` · score **0.729** (feasible) · status **selected**

**User problem.** Removing a Comment today is permanent (DELETE /api/articles/:slug/comments/:id); users cannot hide a Comment temporarily and bring it back.

**Proposed behaviour.** Add an `archived` flag to Comment, POST /api/articles/:slug/comments/:id/archive and POST /api/articles/:slug/comments/:id/restore operations, and exclude archived Comments from /api/articles/:slug/comments unless `include_archived=true`.

- rule: archive/restore use the same permissions as delete
- rule: archiving twice is idempotent
- rule: the existing hard delete keeps working

**Acceptance criteria**

- AC1 (http): given an active Comment, when POST /api/articles/:slug/comments/:id/archive, then it disappears from /api/articles/:slug/comments
- AC2 (http): given an archived Comment, when GET /api/articles/:slug/comments?include_archived=true, then it is listed
- AC3 (http): given an archived Comment, when POST /api/articles/:slug/comments/:id/restore, then it is listed again by default
- AC4 (http): given a caller not allowed to delete it, when POST /api/articles/:slug/comments/:id/archive, then rejected like delete (401/403)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/article/comment.entity.ts#Comment` | data-model | add `archived` column | `src/article/comment.entity.ts:5-15` (component, high/observed) |
| create | `new:src/article/article.controller.ts#ArticleController.archiveComment` | api | archive handler | `src/article/article.controller.ts:18-106` (router-or-controller, high/observed) |
| create | `new:src/article/article.controller.ts#ArticleController.restoreComment` | api | restore handler | `src/article/article.controller.ts:18-106` (router-or-controller, high/observed) |
| modify | `src/article/article.controller.ts#ArticleController.findComments` | api | exclude archived by default | `src/article/article.controller.ts:44-46` (component, high/observed) |
| modify | `src/article/article.service.ts#ArticleService.findComments` | service | archived filter in queries | `src/article/article.service.ts:165-168` (component, medium/inferred) |
| create | `new:src/article/article.controller.spec.ts` | test | archive tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- delete permissions — `src/article/article.controller.ts:84-88` (decorator:@Delete, high/observed)
- list query — `src/article/article.controller.ts:43-46` (decorator:@Get, high/observed)

**New capabilities:** archived state, archive/restore operations, list visibility rule

**Infrastructure:** schema-change-mechanism = available (schema is synchronised from entity classes at start-up; no migration files); api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**Risks**

- (medium) every query that lists or reads the entity must decide whether archived rows are visible `src/article/article.controller.ts:43-46` (decorator:@Get, high/observed)
- (medium) schema is synchronised from entity classes at start-up; no migration files `ormconfig.json.example:9` (config:synchronize, high/observed)

**Change impact:** 3 directly modified, 5 new, 3 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/articles/:slug/comments`, `POST /api/articles/:slug/comments`, `POST /api/articles/:slug/comments/:id/archive`, `POST /api/articles/:slug/comments/:id/restore`; entities `Article`, `Comment`; external `typeorm`

Indirectly affected (with strongest edge confidence): `src/article/article.controller.ts#ArticleController.createComment`, `src/article/article.service.ts#ArticleService.addComment`, `src/article/article.service.ts#ArticleService.constructor`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.6, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 0.66, behavior clarity 0.75

### 9. Filter Articles by title  `F-3f4c114994`

*api · pattern `list-filter` · entity `Article` · score **0.823** (feasible) · status **selected**

**User problem.** Finding a specific Article requires scanning the whole list; /api/articles cannot be narrowed by title.

**Proposed behaviour.** Add an optional `title` query parameter to GET /api/articles that returns only Articles whose title contains the given text (case-insensitive). Existing scoping, paging and ordering rules still apply.

- rule: empty or absent parameter = no filter
- rule: match is case-insensitive substring

**Acceptance criteria**

- AC1 (http): given Articles with and without the text in title, when GET /api/articles?title=<text>, then only matching rows are returned
- AC2 (http): given no matches, when GET /api/articles?title=<absent>, then an empty result (not an error) is returned
- AC3 (http): given the parameter is omitted, when GET /api/articles, then the result equals today's response

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/article/article.controller.ts#ArticleController.findAll` | api | accept the filter parameter | `src/article/article.controller.ts:25-27` (component, high/observed) |
| modify | `src/article/article.service.ts#ArticleService.findAll` | service | apply the filter in the query | `src/article/article.service.ts:26-64` (component, medium/inferred) |
| create | `new:src/article/article.controller.spec.ts` | test | filter tests | `src/tag/tag.controller.spec.ts` (colocated-test-convention, low/inferred) |

**Reuses**

- existing list operation — `src/article/article.controller.ts:24-27` (decorator:@Get, high/observed)
- field Article.title — `src/article/article.entity.ts:14-15` (orm-field, high/observed)

**New capabilities:** title filter on list query

**Infrastructure:** api-test-harness = MISSING (no HTTP test client fixture or MockMvc/supertest usage found)

**In-repo analogs:** an existing list operation already filters `src/article/article.service.ts:32` (source-pattern, medium/observed)

**Change impact:** 2 directly modified, 1 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/articles`; entities `Article`; external `typeorm`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 0.3, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.85

## Other candidates

| id | status | score | name | reason |
|---|---|---|---|---|
| `F-d61d49eddd` | reserve | 0.83 | Paginate the Comment list (GET /api/articles/:slug/comments) | family or entity cap reached (diversity) |
| `F-f1d3e99fab` | reserve | 0.83 | Read Comment via the API | family or entity cap reached (diversity) |
| `F-78616ef056` | reserve | 0.823 | Export Articles as CSV | family or entity cap reached (diversity) |
| `F-475be9d0e2` | reserve | 0.727 | Archive and restore Articles | family or entity cap reached (diversity) |
| `F-b6c53efc53` | suppressed | 0.903 | Filter Tags by tag | near-duplicate of F-de988b49f6 |
| `F-33627897a0` | suppressed | 0.823 | Filter Comments by body | near-duplicate of F-d61d49eddd |
| `F-b50f261958` | suppressed | 0.815 | Client-selectable sorting for Articles | near-duplicate of F-3f4c114994 |
| `F-193feb1180` | rejected | 0.672 | Email the User when an administrator deletes their account | R1-unavailable-infrastructure; R5-inaccessible-external-service |

## Patterns skipped because the capability already exists

- child-collection / Article: Articles are already filterable by their User through a query key `src/article/article.service.ts:34` (source-pattern, medium/observed)

## Limitations

- Candidates come from a fixed catalog of feature patterns; the engine does not invent features outside it.
- Component bindings rely on Phase 2 static facts (call graph, roles, ORM models); dynamic dispatch and runtime registration are invisible, so impact graphs can miss affected code.
- Indirect impact is limited to two call hops and 25 references per modified class.
- Feasibility scores are formulas over counts; they rank candidates and are not calibrated probabilities.
- Related test files are found by static reach, request paths in tests and file names; a test that exercises the code another way is not found.
- Prose (user problem, behaviour, acceptance criteria) is filled from pattern templates with names from the code.
