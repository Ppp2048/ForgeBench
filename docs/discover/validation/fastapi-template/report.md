# Feature discovery report

Commit `77e550a73bb49dd2967622c5ed11bf7a49603c93` · snapshot `28b253c68ca32c13` · manifest sha256 `8020a11faf24b61a` · engine forgebench-discover 0.1.0 (rule-based (no LLM))

Scores are deterministic formulas over repository facts. They rank candidates; they are not probabilities and contain no model-generated confidence.

## Domain

- Entities: Item, User
- Operations: 23 (6 not mapped to an entity)
- Services/data access: 5; business rules: 50; notifications: 5; event markers: 0
- Schema change mechanism: alembic
- Extension points: abstraction 2, api-router 5, composition 6, model 2, notification 5, representation 13, service 5

## Summary

- Candidates generated: 14 — selected 11, reserve 1, suppressed 2, rejected 0
- Selected by category: api 3, business-logic 1, data-model 2, workflow 2, integration 1, cross-module 2
- Rejections by rule: none

## Selected features

### 1. Filter Items by title  `F-3baa275665`

*api · pattern `list-filter` · entity `Item` · score **0.978** (feasible) · status **selected**

**User problem.** Finding a specific Item requires scanning the whole list; /api/v1/items/ cannot be narrowed by title.

**Proposed behaviour.** Add an optional `title` query parameter to GET /api/v1/items/ that returns only Items whose title contains the given text (case-insensitive). Existing scoping, paging and ordering rules still apply.

- rule: empty or absent parameter = no filter
- rule: match is case-insensitive substring

**Acceptance criteria**

- AC1 (http): given Items with and without the text in title, when GET /api/v1/items/?title=<text>, then only matching rows are returned
- AC2 (http): given no matches, when GET /api/v1/items/?title=<absent>, then an empty result (not an error) is returned
- AC3 (http): given the parameter is omitted, when GET /api/v1/items/, then the result equals today's response

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/api/routes/items.py#read_items` | api | accept the filter parameter | `backend/app/api/routes/items.py:13-45` (component, high/observed) |
| modify | `backend/tests/api/routes/test_items.py` | test | filter tests | `backend/tests/api/routes/test_items.py` (related-test-file, medium/inferred) |

**Reuses**

- existing list operation — `backend/app/api/routes/items.py:13-45` (decorator:router.get, high/observed)
- field Item.title — `backend/app/models.py:71` (orm-field, high/observed)

**New capabilities:** title filter on list query

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** an existing list operation already filters `backend/app/api/routes/items.py:32` (source-pattern, medium/observed)

**Change impact:** 2 directly modified, 0 new, 0 indirectly affected symbols, 1 tests likely affected; APIs `GET /api/v1/items/`; entities `Item`; external `sqlmodel`

Tests likely affected: `backend/tests/api/routes/test_items.py#test_read_items` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.85

### 2. List a User's Items  `F-2deaf64935`

*cross-module · pattern `child-collection` · entity `Item` · score **0.978** (feasible) · status **selected**

**User problem.** There is no way to see the Items that belong to a given User; /api/v1/items/ only lists them without that scope.

**Proposed behaviour.** Add GET /api/v1/users/{user_id}/items returning the Items linked to the User through `owner`, with the same visibility rules as reading the User.

- rule: unknown User → not found
- rule: caller must be allowed to read the User

**Acceptance criteria**

- AC1 (http): given a User with two Items and another User with one, when GET /api/v1/users/{user_id}/items, then exactly the first User's two Items are returned
- AC2 (http): given an unknown User, when GET /api/v1/users/{user_id}/items, then not found (404)
- AC3 (http): given a User without Items, when GET /api/v1/users/{user_id}/items, then an empty collection

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:backend/app/api/routes/users.py#list_user_items` | api | nested collection handler | `backend/app/api/routes/users.py:29` (router-or-controller, high/observed) |
| reuse | `backend/app/api/routes/items.py#read_items` | api | existing handler whose data access this follows (query Items by User) | `backend/app/api/routes/items.py:13-45` (component, medium/inferred) |
| modify | `backend/tests/api/routes/test_users.py` | test | nested collection tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- relationship User.owner → Item — `backend/app/models.py:93` (orm-rule:SQLModel-Relationship, high/observed)
- rule: The user doesn't have enough privileges — `backend/app/api/routes/users.py:172-173` (source-rule:python, high/observed)
- rule: User not found — `backend/app/api/routes/users.py:177-178` (source-rule:python, high/observed)

**New capabilities:** Item query scoped by User, nested route

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/v1/users/{user_id}/items`; entities `Item`; external `sqlmodel`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.85

### 3. Transfer an Item to another User  `F-59b389baab`

*workflow · pattern `ownership-transfer` · entity `Item` · score **0.97** (feasible) · status **selected**

**User problem.** A Item is permanently tied to the User that created it (`owner`); re-assigning it today requires deleting and re-creating it.

**Proposed behaviour.** Add POST /api/v1/items/{id}/transfer with body {new_user_id} that re-assigns the Item to another existing User, allowed only for its current owner or an administrator.

- rule: target User must exist (404 otherwise)
- rule: transfer to the current User is rejected (400)
- rule: only the current owner or an administrator may transfer (403 otherwise)

**Acceptance criteria**

- AC1 (http): given a Item owned by A and another User B, when POST /api/v1/items/{id}/transfer {new_user_id: B}, then the Item now belongs to B and appears in B's Items
- AC2 (http): given an unknown target User, when POST /api/v1/items/{id}/transfer, then not found (404) and no change
- AC3 (http): given the target is already the owner, when POST /api/v1/items/{id}/transfer, then client error (400)
- AC4 (http): given a caller who is neither the owner nor an administrator, when POST /api/v1/items/{id}/transfer, then forbidden (403)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:backend/app/api/routes/items.py#transfer_item` | api | transfer handler | `backend/app/api/routes/items.py:10` (router-or-controller, high/observed) |
| reuse | `backend/app/api/routes/items.py#update_item` | api | existing handler whose data access this follows (persist the new owner) | `backend/app/api/routes/items.py:75-96` (component, medium/inferred) |
| modify | `backend/tests/api/routes/test_items.py` | test | transfer tests | `backend/tests/api/routes/test_items.py` (related-test-file, medium/inferred) |

**Reuses**

- relationship Item.owner → User — `backend/app/models.py:93` (orm-rule:SQLModel-Relationship, high/observed)
- rule: Item not found — `backend/app/api/routes/items.py:87-88` (source-rule:python, high/observed)
- rule: Not enough permissions — `backend/app/api/routes/items.py:89-90` (source-rule:python, high/observed)

**New capabilities:** ownership re-assignment operation

**Infrastructure:** api-test-harness = available (HTTP-level test client available); authentication = available (auth on existing operations)

**In-repo analogs:** existing ownership/permission checks to reuse `backend/app/api/routes/items.py:87-88` (source-rule:python, high/observed), `backend/app/api/routes/items.py:89-90` (source-rule:python, high/observed)

**Risks**

- (low) cached or denormalised ownership (e.g. counts on User) must stay consistent 

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `POST /api/v1/items/{id}/transfer`; entities `Item`; external `sqlmodel`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.8

### 4. Prevent duplicate Item title within the same User  `F-4d9c143867`

*business-logic · pattern `uniqueness-rule` · entity `Item` · score **0.955** (feasible) · status **selected**

**User problem.** Two Items within the same User can share the same title, which makes them indistinguishable to users; the repository already enforces this kind of rule elsewhere.

**Proposed behaviour.** Reject creating or updating a Item whose title (case-insensitive) already exists within the same User, with the same error style as the existing rule 'The user with this email already exists in the system.'.

- rule: comparison is case-insensitive and trims whitespace
- rule: updating a Item without changing title is allowed
- rule: error status/message follow the existing uniqueness rule (backend/app/api/routes/users.py:62)

**Acceptance criteria**

- AC1 (http): given a Item with title 'X' within the same User, when another Item is created with title 'x', then the write is rejected (400)
- AC2 (http): given a Item with title 'X', when it is updated without changing title, then the update succeeds
- AC3 (http): given a Item with title 'X' under a different User, when one is created with 'X', then it succeeds

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/api/routes/items.py#create_item` | api | check title uniqueness before create | `backend/app/api/routes/items.py:61-72` (component, high/observed) |
| modify | `backend/app/api/routes/items.py#update_item` | api | check title uniqueness before update | `backend/app/api/routes/items.py:75-96` (component, high/observed) |
| reuse | `backend/app/api/routes/items.py#read_items` | api | existing handler whose data access this follows (lookup by title) | `backend/app/api/routes/items.py:13-45` (component, medium/inferred) |
| modify | `backend/tests/api/routes/test_items.py` | test | uniqueness tests | `backend/tests/api/routes/test_items.py` (related-test-file, medium/inferred) |

**Reuses**

- existing uniqueness rule: The user with this email already exists in the system. — `backend/app/api/routes/users.py:62-63` (source-rule:python, high/observed)

**New capabilities:** title lookup, duplicate check

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** an equivalent uniqueness rule exists `backend/app/api/routes/users.py:62-63` (source-rule:python, high/observed), `backend/app/api/routes/users.py:91-92` (source-rule:python, high/observed)

**Risks**

- (medium) existing data may already contain duplicate title values; a DB constraint would need a data clean-up 
- (low) check-then-insert is racy without a database constraint 

**Change impact:** 3 directly modified, 0 new, 0 indirectly affected symbols, 4 tests likely affected; APIs `POST /api/v1/items/`, `PUT /api/v1/items/{id}`; entities `Item`; external `sqlmodel`

Tests likely affected: `backend/tests/api/routes/test_items.py#test_create_item` (medium), `backend/tests/api/routes/test_items.py#test_update_item` (medium), `backend/tests/api/routes/test_items.py#test_update_item_not_enough_permissions` (medium), `backend/tests/api/routes/test_items.py#test_update_item_not_found` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.8

### 5. Email the User when an administrator changes their account  `F-03b6a7e369`

*integration · pattern `event-notification` · entity `User` · score **0.913** (feasible) · status **selected**

**User problem.** When their account is changed through PATCH /api/v1/users/{user_id}, the affected User is not told; unexpected changes go unnoticed.

**Proposed behaviour.** After a successful PATCH /api/v1/users/{user_id}, send an email to the affected User's address describing the change, using the existing email pipeline (generate_new_account_email → send_email).

- rule: no email when the operation fails
- rule: email failures do not fail the request (logged)
- rule: no email when email delivery is disabled by configuration

**Acceptance criteria**

- AC1 (unit): given an existing User and email delivery enabled, when PATCH /api/v1/users/{user_id} succeeds, then exactly one email is sent to that address (asserted via the email sender test double)
- AC2 (unit): given the operation fails (e.g. unknown id), when PATCH /api/v1/users/{user_id}, then no email is sent
- AC3 (unit): given the email sender raises, when PATCH /api/v1/users/{user_id}, then the API response is still successful

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/api/routes/users.py#update_user` | api | trigger the notification after success | `backend/app/api/routes/users.py:182-211` (component, high/observed) |
| create | `new:backend/app/utils.py#generate_account_changed_email` | utility | email content generator next to the existing ones | `backend/app/utils.py:87-102` (name-pattern:notification, medium/inferred) |
| reuse | `backend/app/utils.py#send_email` | utility | existing email sender | `backend/app/utils.py:34-57` (component, high/observed) |
| modify | `backend/tests/api/routes/test_users.py` | test | notification tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- email generate_new_account_email — `backend/app/utils.py:87-102` (name-pattern:notification, medium/inferred)
- email generate_reset_password_email — `backend/app/utils.py:70-84` (name-pattern:notification, medium/inferred)
- email generate_test_email — `backend/app/utils.py:60-67` (name-pattern:notification, medium/inferred)

**New capabilities:** account-change email template, notification trigger

**Infrastructure:** email-delivery = available (existing email sender function); api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** existing transactional emails are generated and sent `backend/app/utils.py:34-57` (name-pattern:notification, medium/inferred), `backend/app/utils.py:87-102` (name-pattern:notification, medium/inferred)

**Risks**

- (low) emails must not leak sensitive data (e.g. passwords) 

**Change impact:** 2 directly modified, 1 new, 0 indirectly affected symbols, 5 tests likely affected; APIs `PATCH /api/v1/users/{user_id}`; entities `User`; external `email (SMTP)`, `emails`, `jinja2`, `jwt`, `sqlmodel`

Tests likely affected: `backend/tests/api/routes/test_users.py#test_update_user` (medium), `backend/tests/api/routes/test_users.py#test_update_user_email_exists` (medium), `backend/tests/api/routes/test_users.py#test_update_user_me` (medium), `backend/tests/api/routes/test_users.py#test_update_user_me_email_exists` (medium), `backend/tests/api/routes/test_users.py#test_update_user_not_exists` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 0.95, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.55

### 6. Record when each Item was last modified  `F-c1c543af1b`

*data-model · pattern `timestamps` · entity `Item` · score **0.817** (feasible) · status **selected**

**User problem.** Item records do not show when they were last changed; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `updated_at` timestamp to Item, set automatically on every update, persisted via the repository's schema mechanism (alembic) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing Item, when it is updated through the API, then `updated_at` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `updated_at` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/models.py#Item` | data-model | add `updated_at` column | `backend/app/models.py:87-93` (component, high/observed) |
| modify | `backend/app/models.py#ItemPublic` | data-model | expose `updated_at` read-only | `backend/app/models.py:97-100` (component, medium/inferred) |
| modify | `backend/app/api/routes/items.py#update_item` | api | set `updated_at` on update | `backend/app/api/routes/items.py:75-96` (component, high/observed) |
| create | `new:backend/app/alembic/versions/<revision>_add_updated_to_item.py` | migration | schema migration for table 'item' (after fe56fa70289e) | `backend/app/alembic/versions/fe56fa70289e_add_created_at_to_user_and_item.py` (migration:alembic, high/observed) |
| modify | `backend/tests/api/routes/test_items.py` | test | timestamp tests | `backend/tests/api/routes/test_items.py` (related-test-file, medium/inferred) |

**Reuses**

- existing timestamp convention — `backend/app/models.py:89` (orm-field, high/observed)

**New capabilities:** updated_at column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (alembic at backend/app/alembic/versions); api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** the same timestamp convention exists on this or another entity `backend/app/models.py:89` (orm-field, high/observed)

**Risks**

- (medium) schema change on an existing table `backend/app/alembic/versions/1a31ce608336_add_cascade_delete_relationships.py` (migration:alembic, high/observed), `backend/app/alembic/versions/fe56fa70289e_add_created_at_to_user_and_item.py` (migration:alembic, high/observed)

**Change impact:** 4 directly modified, 1 new, 8 indirectly affected symbols, 22 tests likely affected; APIs `GET /api/v1/items/`, `POST /api/v1/items/`, `DELETE /api/v1/items/{id}`, `GET /api/v1/items/{id}`, `PUT /api/v1/items/{id}`, `DELETE /api/v1/users/{user_id}`; entities `Item`, `User`; external `sqlmodel`

Indirectly affected (with strongest edge confidence): `backend/app/api/routes/items.py#create_item`, `backend/app/api/routes/items.py#delete_item`, `backend/app/api/routes/items.py#read_item`, `backend/app/api/routes/items.py#read_items`, `backend/app/api/routes/users.py#delete_user`, `backend/app/crud.py#create_item`, `backend/app/models.py#ItemsPublic`, `backend/app/models.py#User`

Tests likely affected: `backend/tests/api/routes/test_items.py#test_create_item` (medium), `backend/tests/api/routes/test_items.py#test_delete_item` (medium), `backend/tests/api/routes/test_items.py#test_delete_item_not_enough_permissions` (medium), `backend/tests/api/routes/test_items.py#test_delete_item_not_found` (medium), `backend/tests/api/routes/test_items.py#test_read_item` (medium), `backend/tests/api/routes/test_items.py#test_read_item_not_enough_permissions` (medium), `backend/tests/api/routes/test_items.py#test_read_item_not_found` (medium), `backend/tests/api/routes/test_items.py#test_read_items` (medium) …

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.5, dependency complexity 0.9, testability 1.0, infrastructure availability 1.0, regression risk 0.24, behavior clarity 0.85

### 7. Filter Users by email  `F-f6518a8c7d`

*api · pattern `list-filter` · entity `User` · score **0.978** (feasible) · status **selected**

**User problem.** Finding a specific User requires scanning the whole list; /api/v1/users/ cannot be narrowed by email.

**Proposed behaviour.** Add an optional `email` query parameter to GET /api/v1/users/ that returns only Users whose email contains the given text (case-insensitive). Existing scoping, paging and ordering rules still apply.

- rule: empty or absent parameter = no filter
- rule: match is case-insensitive substring

**Acceptance criteria**

- AC1 (http): given Users with and without the text in email, when GET /api/v1/users/?email=<text>, then only matching rows are returned
- AC2 (http): given no matches, when GET /api/v1/users/?email=<absent>, then an empty result (not an error) is returned
- AC3 (http): given the parameter is omitted, when GET /api/v1/users/, then the result equals today's response

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/api/routes/users.py#read_users` | api | accept the filter parameter | `backend/app/api/routes/users.py:32-51` (component, high/observed) |
| modify | `backend/tests/api/routes/test_users.py` | test | filter tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- existing list operation — `backend/app/api/routes/users.py:32-51` (decorator:router.get, high/observed)
- field User.email — `backend/app/models.py:14` (orm-field, high/observed)

**New capabilities:** email filter on list query

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** an existing list operation already filters `backend/app/api/routes/items.py:32` (source-pattern, medium/observed)

**Change impact:** 2 directly modified, 0 new, 0 indirectly affected symbols, 1 tests likely affected; APIs `GET /api/v1/users/`; entities `User`; external `sqlmodel`

Tests likely affected: `backend/tests/api/routes/test_users.py#test_retrieve_users` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.85

### 8. Show the number of Items on each User  `F-61e0c83254`

*cross-module · pattern `parent-aggregate` · entity `User` · score **0.946** (feasible) · status **selected**

**User problem.** Clients must fetch and count Items themselves to know how many a User has.

**Proposed behaviour.** Add a read-only `items_count` to the User representation returned by GET /api/v1/users/{user_id}, computed from the User→Item relationship.

- rule: value equals the number of related rows visible to the caller
- rule: not writable by clients

**Acceptance criteria**

- AC1 (http): given a User with three Items, when GET /api/v1/users/{user_id}, then `items_count` is 3
- AC2 (http): given a User with none, when GET /api/v1/users/{user_id}, then `items_count` is 0
- AC3 (http): given a Item is added, when GET /api/v1/users/{user_id} again, then `items_count` increases by one

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/models.py#UserPublic` | data-model | add the computed field | `backend/app/models.py:59-61` (component, medium/inferred) |
| modify | `backend/app/api/routes/users.py#read_user_by_id` | api | populate the count | `backend/app/api/routes/users.py:162-179` (component, high/observed) |
| reuse | `backend/app/api/routes/items.py#read_items` | api | existing handler whose data access this follows (count Items per User) | `backend/app/api/routes/items.py:13-45` (component, medium/inferred) |
| modify | `backend/tests/api/routes/test_users.py` | test | aggregate tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- relationship User → Item — `backend/app/models.py:93` (orm-rule:SQLModel-Relationship, high/observed)

**New capabilities:** aggregate count query, computed response field

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Risks**

- (low) N+1 queries if the count is computed per row in list responses 

**Change impact:** 3 directly modified, 0 new, 2 indirectly affected symbols, 8 tests likely affected; APIs `GET /api/v1/users/`, `GET /api/v1/users/{user_id}`; entities `User`; external `sqlmodel`

Indirectly affected (with strongest edge confidence): `backend/app/api/routes/users.py#read_users`, `backend/app/models.py#UsersPublic`

Tests likely affected: `backend/tests/api/routes/test_users.py#test_get_existing_user_as_superuser` (medium), `backend/tests/api/routes/test_users.py#test_get_existing_user_current_user` (medium), `backend/tests/api/routes/test_users.py#test_get_existing_user_permissions_error` (medium), `backend/tests/api/routes/test_users.py#test_get_non_existing_user_as_superuser` (medium), `backend/tests/api/routes/test_users.py#test_get_non_existing_user_permissions_error` (medium), `backend/tests/api/routes/test_users.py#test_get_users_normal_user_me` (medium), `backend/tests/api/routes/test_users.py#test_get_users_superuser_me` (medium), `backend/tests/api/routes/test_users.py#test_retrieve_users` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 0.95, testability 1.0, infrastructure availability 1.0, regression risk 0.88, behavior clarity 0.85

### 9. Record when each User was last modified  `F-23f4236f67`

*data-model · pattern `timestamps` · entity `User` · score **0.81** (feasible) · status **selected**

**User problem.** User records do not show when they were last changed; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `updated_at` timestamp to User, set automatically on every update, persisted via the repository's schema mechanism (alembic) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing User, when it is updated through the API, then `updated_at` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `updated_at` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/models.py#User` | data-model | add `updated_at` column | `backend/app/models.py:51-55` (component, high/observed) |
| modify | `backend/app/models.py#UserPublic` | data-model | expose `updated_at` read-only | `backend/app/models.py:59-61` (component, medium/inferred) |
| modify | `backend/app/api/routes/users.py#update_user_me` | api | set `updated_at` on update | `backend/app/api/routes/users.py:81-100` (component, high/observed) |
| create | `new:backend/app/alembic/versions/<revision>_add_updated_to_user.py` | migration | schema migration for table 'user' (after fe56fa70289e) | `backend/app/alembic/versions/fe56fa70289e_add_created_at_to_user_and_item.py` (migration:alembic, high/observed) |
| modify | `backend/tests/api/routes/test_users.py` | test | timestamp tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- existing timestamp convention — `backend/app/models.py:54` (orm-field, high/observed)

**New capabilities:** updated_at column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (alembic at backend/app/alembic/versions); api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** the same timestamp convention exists on this or another entity `backend/app/models.py:54` (orm-field, high/observed)

**Risks**

- (medium) schema change on an existing table `backend/app/alembic/versions/1a31ce608336_add_cascade_delete_relationships.py` (migration:alembic, high/observed), `backend/app/alembic/versions/fe56fa70289e_add_created_at_to_user_and_item.py` (migration:alembic, high/observed)

**Change impact:** 4 directly modified, 1 new, 11 indirectly affected symbols, 39 tests likely affected; APIs `POST /api/v1/private/users/`, `GET /api/v1/users/`, `PATCH /api/v1/users/me`, `DELETE /api/v1/users/{user_id}`, `GET /api/v1/users/{user_id}`, `PATCH /api/v1/users/{user_id}`; entities `Item`, `User`; external `jwt`, `sqlmodel`

Indirectly affected (with strongest edge confidence): `backend/app/api/deps.py#get_current_user`, `backend/app/api/routes/private.py#create_user`, `backend/app/api/routes/users.py#delete_user`, `backend/app/api/routes/users.py#read_user_by_id`, `backend/app/api/routes/users.py#read_users`, `backend/app/api/routes/users.py#update_user`, `backend/app/core/db.py#init_db`, `backend/app/crud.py#create_user`, `backend/app/crud.py#get_user_by_email`, `backend/app/models.py#Item` …

Tests likely affected: `backend/tests/api/routes/test_login.py#test_login_with_argon2_password_keeps_hash` (high), `backend/tests/api/routes/test_login.py#test_login_with_bcrypt_password_upgrades_to_argon2` (high), `backend/tests/crud/test_user.py#test_authenticate_user_with_bcrypt_upgrades_to_argon2` (high), `backend/tests/api/routes/test_private.py#test_create_user` (medium), `backend/tests/api/routes/test_users.py#test_delete_user_current_super_user_error` (medium), `backend/tests/api/routes/test_users.py#test_delete_user_me` (medium), `backend/tests/api/routes/test_users.py#test_delete_user_me_as_superuser` (medium), `backend/tests/api/routes/test_users.py#test_delete_user_not_found` (medium) …

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.5, dependency complexity 0.9, testability 1.0, infrastructure availability 1.0, regression risk 0.18, behavior clarity 0.85

### 10. Archive and restore Items  `F-b52a77c0c7`

*workflow · pattern `soft-archive` · entity `Item` · score **0.788** (feasible) · status **selected**

**User problem.** Removing a Item today is permanent (DELETE /api/v1/items/{id}); users cannot hide a Item temporarily and bring it back.

**Proposed behaviour.** Add an `is_archived` flag to Item, POST /api/v1/items/{id}/archive and POST /api/v1/items/{id}/restore operations, and exclude archived Items from /api/v1/items/ unless `include_archived=true`.

- rule: archive/restore use the same permissions as delete
- rule: archiving twice is idempotent
- rule: the existing hard delete keeps working

**Acceptance criteria**

- AC1 (http): given an active Item, when POST /api/v1/items/{id}/archive, then it disappears from /api/v1/items/
- AC2 (http): given an archived Item, when GET /api/v1/items/?include_archived=true, then it is listed
- AC3 (http): given an archived Item, when POST /api/v1/items/{id}/restore, then it is listed again by default
- AC4 (http): given a caller not allowed to delete it, when POST /api/v1/items/{id}/archive, then rejected like delete (401/403)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `backend/app/models.py#Item` | data-model | add `is_archived` column | `backend/app/models.py:87-93` (component, high/observed) |
| create | `new:backend/app/api/routes/items.py#archive_item` | api | archive handler | `backend/app/api/routes/items.py:10` (router-or-controller, high/observed) |
| create | `new:backend/app/api/routes/items.py#restore_item` | api | restore handler | `backend/app/api/routes/items.py:10` (router-or-controller, high/observed) |
| modify | `backend/app/api/routes/items.py#read_items` | api | exclude archived by default | `backend/app/api/routes/items.py:13-45` (component, high/observed) |
| reuse | `backend/app/api/routes/items.py#read_items` | api | existing handler whose data access this follows (archived filter in queries) | `backend/app/api/routes/items.py:13-45` (component, medium/inferred) |
| create | `new:backend/app/alembic/versions/<revision>_add_archived_to_item.py` | migration | schema migration for table 'item' (after fe56fa70289e) | `backend/app/alembic/versions/fe56fa70289e_add_created_at_to_user_and_item.py` (migration:alembic, high/observed) |
| modify | `backend/tests/api/routes/test_items.py` | test | archive tests | `backend/tests/api/routes/test_items.py` (related-test-file, medium/inferred) |

**Reuses**

- delete permissions — `backend/app/api/routes/items.py:99-113` (decorator:router.delete, high/observed)
- list query — `backend/app/api/routes/items.py:13-45` (decorator:router.get, high/observed)

**New capabilities:** archived state, archive/restore operations, list visibility rule

**Infrastructure:** schema-change-mechanism = available (alembic at backend/app/alembic/versions); api-test-harness = available (HTTP-level test client available)

**Risks**

- (medium) every query that lists or reads the entity must decide whether archived rows are visible `backend/app/api/routes/items.py:13-45` (decorator:router.get, high/observed), `backend/app/api/routes/items.py:48-58` (decorator:router.get, high/observed)
- (medium) schema change on an existing table `backend/app/alembic/versions/1a31ce608336_add_cascade_delete_relationships.py` (migration:alembic, high/observed)

**Change impact:** 3 directly modified, 5 new, 7 indirectly affected symbols, 22 tests likely affected; APIs `GET /api/v1/items/`, `POST /api/v1/items/`, `DELETE /api/v1/items/{id}`, `GET /api/v1/items/{id}`, `PUT /api/v1/items/{id}`, `DELETE /api/v1/users/{user_id}`, `POST /api/v1/items/{id}/archive`, `POST /api/v1/items/{id}/restore`; entities `Item`, `User`; external `sqlmodel`

Indirectly affected (with strongest edge confidence): `backend/app/api/routes/items.py#create_item`, `backend/app/api/routes/items.py#delete_item`, `backend/app/api/routes/items.py#read_item`, `backend/app/api/routes/items.py#update_item`, `backend/app/api/routes/users.py#delete_user`, `backend/app/crud.py#create_item`, `backend/app/models.py#User`

Tests likely affected: `backend/tests/api/routes/test_items.py#test_create_item` (medium), `backend/tests/api/routes/test_items.py#test_delete_item` (medium), `backend/tests/api/routes/test_items.py#test_delete_item_not_enough_permissions` (medium), `backend/tests/api/routes/test_items.py#test_delete_item_not_found` (medium), `backend/tests/api/routes/test_items.py#test_read_item` (medium), `backend/tests/api/routes/test_items.py#test_read_item_not_enough_permissions` (medium), `backend/tests/api/routes/test_items.py#test_read_item_not_found` (medium), `backend/tests/api/routes/test_items.py#test_read_items` (medium) …

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.4, dependency complexity 0.9, testability 1.0, infrastructure availability 1.0, regression risk 0.26, behavior clarity 0.75

### 11. Export Users as CSV  `F-c0225de352`

*api · pattern `csv-export` · entity `User` · score **0.963** (feasible) · status **selected**

**User problem.** Users who need Users in a spreadsheet have to copy them out of the JSON API by hand.

**Proposed behaviour.** Add GET /api/v1/users/export returning text/csv with a header row and one row per User the caller may see through /api/v1/users/ (same scoping and authorization).

- rule: same visibility rules as the list endpoint
- rule: sensitive fields are never exported (hashed_password)
- rule: values containing commas/quotes are quoted per RFC 4180

**Acceptance criteria**

- AC1 (http): given two visible Users, when GET /api/v1/users/export, then status 200, content-type text/csv, a header row and two data rows
- AC2 (http): given Users the caller cannot see in the list, when GET /api/v1/users/export, then those rows are absent
- AC3 (http): given a value containing a comma, when GET /api/v1/users/export, then the value is quoted and the CSV parses back to the original

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:backend/app/api/routes/users.py#export_users` | api | CSV export handler | `backend/app/api/routes/users.py:29` (router-or-controller, high/observed) |
| reuse | `backend/app/api/routes/users.py#read_users` | api | same query/scoping as the list operation | `backend/app/api/routes/users.py:32-51` (component, high/observed) |
| reuse | `backend/app/models.py#UserPublic` | data-model | column set follows the public representation | `backend/app/models.py:59-61` (component, medium/inferred) |
| modify | `backend/tests/api/routes/test_users.py` | test | CSV export tests | `backend/tests/api/routes/test_users.py` (related-test-file, medium/inferred) |

**Reuses**

- list query and scoping — `backend/app/api/routes/users.py:32-51` (decorator:router.get, high/observed)

**New capabilities:** CSV serialisation of a list, export route

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Risks**

- (medium) the export must not bypass the list endpoint's row-level scoping `backend/app/api/routes/users.py:32` (dependencies-argument, medium/inferred)

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `GET /api/v1/users/export`; entities `User`; external `sqlmodel`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.75

## Other candidates

| id | status | score | name | reason |
|---|---|---|---|---|
| `F-04be317ddd` | reserve | 0.963 | Export Items as CSV | family or entity cap reached (diversity) |
| `F-65aa73ad45` | suppressed | 0.97 | Client-selectable sorting for Users | near-duplicate of F-f6518a8c7d |
| `F-74125ab2a5` | suppressed | 0.97 | Client-selectable sorting for Items | near-duplicate of F-3baa275665 |

## Limitations

- Candidates come from a fixed catalog of feature patterns; the engine does not invent features outside it.
- Component bindings rely on Phase 2 static facts (call graph, roles, ORM models); dynamic dispatch and runtime registration are invisible, so impact graphs can miss affected code.
- Indirect impact is limited to two call hops and 25 references per modified class.
- Feasibility scores are formulas over counts; they rank candidates and are not calibrated probabilities.
- Related test files are found by static reach, request paths in tests and file names; a test that exercises the code another way is not found.
- Prose (user problem, behaviour, acceptance criteria) is filled from pattern templates with names from the code.
