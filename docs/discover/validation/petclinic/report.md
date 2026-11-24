# Feature discovery report

Commit `500158f732419217507c7656904b8e6aa1bcc0d6` · snapshot `d6680ecbe33c64b6` · manifest sha256 `0c1915a66a7cd8c2` · engine forgebench-discover 0.1.0 (rule-based (no LLM))

Scores are deterministic formulas over repository facts. They rank candidates; they are not probabilities and contain no model-generated confidence.

## Domain

- Entities: Owner, Pet, PetType, Specialty, Vet, Visit
- Operations: 17 (2 not mapped to an entity)
- Services/data access: 4; business rules: 18; notifications: 0; event markers: 0
- Schema change mechanism: ddl-scripts
- Extension points: abstraction 3, api-router 6, model 6, repository 3, representation 1, service 1

## Summary

- Candidates generated: 13 — selected 9, reserve 2, suppressed 2, rejected 0
- Selected by category: api 4, business-logic 1, data-model 2, workflow 1, cross-module 1
- Rejections by rule: none

## Selected features

### 1. Delete Owner via a page  `F-3cdb1d3fb7`

*api · pattern `crud-gap` · entity `Owner` · score **0.985** (feasible) · status **selected**

**User problem.** Users can list, read, create, update Owners but cannot delete one; the capability is missing from an otherwise managed entity.

**Proposed behaviour.** Add a delete operation for Owner at POST /owners/{ownerId}/delete, following the conventions of the existing Owner operations.

**Acceptance criteria**

- AC1 (http): given an existing Owner, when POST /owners/{ownerId}/delete, then the Owner is removed and a subsequent read reports it as not found
- AC2 (http): given a non-existent Owner id, when POST /owners/{ownerId}/delete, then a not-found response (404) is returned and nothing changes

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.deleteOwner` | api | delete handler for Owner | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:48-188` (router-or-controller, high/observed) |
| reuse | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository` | data-access | Spring Data repository: the needed CRUD method is inherited, no new method | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (component, medium/inferred) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` | test | tests for the new delete operation | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- existing list operation GET /owners — `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:94-130` (annotation:@GetMapping, high/observed)
- existing create operation POST /owners/new — `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:77-87` (annotation:@PostMapping, high/observed)
- existing read operation GET /owners/{ownerId} — `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:178-186` (annotation:@GetMapping, high/observed)

**New capabilities:** delete handler for Owner, tests for delete Owner

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** Owner already supports list, read, create, update `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:94-130` (annotation:@GetMapping, high/observed), `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:77-87` (annotation:@PostMapping, high/observed)

**Risks**

- (medium) Owner has dependent Pet; deletion must cascade or be refused `src/main/java/org/springframework/samples/petclinic/owner/Owner.java:67-70` (orm-rule:JPA-@OneToMany, high/observed)

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `POST /owners/{ownerId}/delete`; entities `Owner`; external `org.springframework.data`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.9

### 2. Transfer a Pet to another Owner  `F-fc6906f3ac`

*workflow · pattern `ownership-transfer` · entity `Pet` · score **0.97** (feasible) · status **selected**

**User problem.** A Pet is permanently tied to the Owner that created it (`pets`); re-assigning it today requires deleting and re-creating it.

**Proposed behaviour.** Add POST /owners/{ownerId}/pets/{petId}/transfer with body {newOwnerId} that re-assigns the Pet to another existing Owner.

- rule: target Owner must exist (404 otherwise)
- rule: transfer to the current Owner is rejected (400)

**Acceptance criteria**

- AC1 (http): given a Pet owned by A and another Owner B, when POST /owners/{ownerId}/pets/{petId}/transfer {newOwnerId: B}, then the Pet now belongs to B and appears in B's Pets
- AC2 (http): given an unknown target Owner, when POST /owners/{ownerId}/pets/{petId}/transfer, then not found (404) and no change
- AC3 (http): given the target is already the owner, when POST /owners/{ownerId}/pets/{petId}/transfer, then client error (400)

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.transferPet` | api | transfer handler | `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:47-207` (router-or-controller, high/observed) |
| reuse | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository` | data-access | Pet has no repository of its own: load the Owner aggregate, change its pets collection, and persist with the repository's inherited save | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (component, medium/inferred) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` | test | transfer tests | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- relationship Pet.pets → Owner — `src/main/java/org/springframework/samples/petclinic/owner/Owner.java:67-70` (orm-rule:JPA-@OneToMany, high/observed)

**New capabilities:** ownership re-assignment operation

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Risks**

- (low) cached or denormalised ownership (e.g. counts on Owner) must stay consistent 

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `POST /owners/{ownerId}/pets/{petId}/transfer`; entities `Pet`; external —

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.8

### 3. Prevent duplicate Owner telephone  `F-d148210fc1`

*business-logic · pattern `uniqueness-rule` · entity `Owner` · score **0.94** (feasible) · status **selected**

**User problem.** Two Owners can share the same telephone, which makes them indistinguishable to users; the repository already enforces this kind of rule elsewhere.

**Proposed behaviour.** Reject creating or updating a Owner whose telephone (case-insensitive) already exists, with the same error style as the existing rule 'already exists'.

- rule: comparison is case-insensitive and trims whitespace
- rule: updating a Owner without changing telephone is allowed
- rule: error status/message follow the existing uniqueness rule (src/main/java/org/springframework/samples/petclinic/owner/PetController.java:111)

**Acceptance criteria**

- AC1 (http): given a Owner with telephone 'X', when another Owner is created with telephone 'x', then the write is rejected with a field error
- AC2 (http): given a Owner with telephone 'X', when it is updated without changing telephone, then the update succeeds

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.processCreationForm` | api | check telephone uniqueness before create | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:77-87` (component, high/observed) |
| modify | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.processUpdateOwnerForm` | api | check telephone uniqueness before update | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:153-171` (component, high/observed) |
| create | `new:src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository.findOwnerByTelephone` | data-access | lookup by telephone | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (container, high/observed) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` | test | uniqueness tests | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- existing uniqueness rule: already exists — `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:111-112` (source-rule:java, high/observed)

**New capabilities:** telephone lookup, duplicate check

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** an equivalent uniqueness rule exists `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:111-112` (source-rule:java, high/observed), `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:129-132` (source-rule:java, high/observed)

**Risks**

- (medium) existing data may already contain duplicate telephone values; a DB constraint would need a data clean-up 
- (low) check-then-insert is racy without a database constraint 

**Change impact:** 3 directly modified, 1 new, 0 indirectly affected symbols, 8 tests likely affected; APIs `POST /owners/new`, `POST /owners/{ownerId}/edit`; entities `Owner`; external `org.springframework.data`

Tests likely affected: `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processCreationFormHasErrors` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processCreationFormRejectsAddressLongerThanColumn` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processCreationFormRejectsCityLongerThanColumn` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processCreationFormSuccess` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processUpdateOwnerFormHasErrors` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processUpdateOwnerFormSuccess` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processUpdateOwnerFormUnchangedSuccess` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processUpdateOwnerFormWithIdMismatch` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.8, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.8

### 4. Show the number of Pets on each Owner  `F-8c524a291e`

*cross-module · pattern `parent-aggregate` · entity `Owner` · score **0.86** (feasible) · status **selected**

**User problem.** Clients must fetch and count Pets themselves to know how many a Owner has.

**Proposed behaviour.** Add a read-only `petsCount` to the Owner representation returned by GET /owners/{ownerId}, computed from the Owner→Pet relationship.

- rule: value equals the number of related rows visible to the caller
- rule: not writable by clients

**Acceptance criteria**

- AC1 (http): given a Owner with three Pets, when GET /owners/{ownerId}, then `petsCount` is 3
- AC2 (http): given a Owner with none, when GET /owners/{ownerId}, then `petsCount` is 0
- AC3 (http): given a Pet is added, when GET /owners/{ownerId} again, then `petsCount` increases by one

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner` | data-model | add the computed field | `src/main/java/org/springframework/samples/petclinic/owner/Owner.java:48-188` (component, medium/inferred) |
| modify | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.showOwner` | api | populate the count | `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:178-186` (component, high/observed) |
| create | `new:src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository.countPetsByOwner` | data-access | count Pets per Owner | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (container, high/observed) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` | test | aggregate tests | `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- relationship Owner → Pet — `src/main/java/org/springframework/samples/petclinic/owner/Owner.java:67-70` (orm-rule:JPA-@OneToMany, high/observed)

**New capabilities:** aggregate count query, computed response field

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Risks**

- (low) N+1 queries if the count is computed per row in list responses 

**Change impact:** 3 directly modified, 1 new, 16 indirectly affected symbols, 55 tests likely affected; APIs `GET /owners`, `POST /owners/new`, `GET /owners/{ownerId}`, `POST /owners/{ownerId}/edit`, `GET /owners/{ownerId}/pets/new`, `POST /owners/{ownerId}/pets/new`, `POST /owners/{ownerId}/pets/{petId}/edit`, `POST /owners/{ownerId}/pets/{petId}/visits/new`; entities `Owner`; external `jakarta.persistence`, `org.springframework.data`

Indirectly affected (with strongest edge confidence): `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.addPaginationModel`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.findOwner`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.findPaginatedForOwnersLastName`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.processCreationForm`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.processFindForm`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java#OwnerController.processUpdateOwnerForm`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository.findById`, `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository.findByLastNameStartingWith`, `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.findOwner`, `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.findPet` …

Tests likely affected: `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.george` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processFindFormSuccess` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processFindFormWithWhitespaceOnlyLastNameReturnsAllOwners` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.processUpdateOwnerFormWithIdMismatch` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetAddsPersistedPet` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetDoesNotAddDuplicatePet` (high), `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java#PetControllerTests.setup` (high), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.init` (high) …

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.8, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 0.12, behavior clarity 0.85

### 5. Record when each Visit was created  `F-b0210c2198`

*data-model · pattern `timestamps` · entity `Visit` · score **0.792** (feasible) · status **selected**

**User problem.** Visit records do not show when they were created; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `createdAt` timestamp to Visit, set automatically on creation, persisted via the repository's schema mechanism (ddl-scripts) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing Visit, when it is created through the API, then `createdAt` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `createdAt` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/main/java/org/springframework/samples/petclinic/owner/Visit.java#Visit` | data-model | add `createdAt` column | `src/main/java/org/springframework/samples/petclinic/owner/Visit.java:35-70` (component, high/observed) |
| modify | `src/main/java/org/springframework/samples/petclinic/owner/VisitController.java#VisitController.processNewVisitForm` | api | set `createdAt` on create | `src/main/java/org/springframework/samples/petclinic/owner/VisitController.java:97-112` (component, high/observed) |
| modify | `src/main/resources/db/h2/schema.sql` | migration | add column to table 'visits' in this dialect's schema script | `src/main/resources/db/h2/schema.sql:58` (ddl-script, high/observed) |
| modify | `src/main/resources/db/mysql/schema.sql` | migration | add column to table 'visits' in this dialect's schema script | `src/main/resources/db/mysql/schema.sql:50` (ddl-script, high/observed) |
| modify | `src/main/resources/db/postgres/schema.sql` | migration | add column to table 'visits' in this dialect's schema script | `src/main/resources/db/postgres/schema.sql:47` (ddl-script, high/observed) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java` | test | timestamp tests | `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java` (related-test-file, medium/inferred) |

**New capabilities:** createdAt column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (schema is defined in 3 SQL script(s); a column change must be applied to each); api-test-harness = available (HTTP-level test client available)

**Risks**

- (medium) schema is defined in 3 SQL script(s); a column change must be applied to each `src/main/resources/db/h2/schema.sql:10` (ddl-script, high/observed), `src/main/resources/db/mysql/schema.sql:1` (ddl-script, high/observed)

**Change impact:** 6 directly modified, 0 new, 5 indirectly affected symbols, 16 tests likely affected; APIs `POST /owners/{ownerId}/pets/{petId}/visits/new`; entities `Pet`, `Visit`; external `jakarta.persistence`, `org.springframework.data`

Indirectly affected (with strongest edge confidence): `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.addVisit`, `src/main/java/org/springframework/samples/petclinic/owner/Pet.java#Pet`, `src/main/java/org/springframework/samples/petclinic/owner/Pet.java#Pet.addVisit`, `src/main/java/org/springframework/samples/petclinic/owner/Pet.java#Pet.getVisits`, `src/main/java/org/springframework/samples/petclinic/owner/VisitController.java#VisitController.loadPetWithVisit`

Tests likely affected: `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.setup` (medium), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.processNewVisitFormHasErrors` (medium), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.processNewVisitFormHasErrorsWhenDescriptionIsTooLong` (medium), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.processNewVisitFormHasErrorsWhenVisitDateIsNotInFuture` (medium), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.processNewVisitFormSuccess` (medium), `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.george` (low), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetAddsPersistedPet` (low), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetDoesNotAddDuplicatePet` (low) …

**Scores** (rule-based): architectural compatibility 0.6, implementation scope 0.6, dependency complexity 0.85, testability 1.0, infrastructure availability 1.0, regression risk 0.7, behavior clarity 0.85

### 6. Delete Pet via a page  `F-c23b85aea8`

*api · pattern `crud-gap` · entity `Pet` · score **0.985** (feasible) · status **selected**

**User problem.** Users can create, update Pets but cannot delete one; the capability is missing from an otherwise managed entity.

**Proposed behaviour.** Add a delete operation for Pet at POST /owners/{ownerId}/pets/{petId}/delete, following the conventions of the existing Pet operations.

**Acceptance criteria**

- AC1 (http): given an existing Pet, when POST /owners/{ownerId}/pets/{petId}/delete, then the Pet is removed and a subsequent read reports it as not found
- AC2 (http): given a non-existent Pet id, when POST /owners/{ownerId}/pets/{petId}/delete, then a not-found response (404) is returned and nothing changes

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.deletePet` | api | delete handler for Pet | `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:47-207` (router-or-controller, high/observed) |
| reuse | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java#OwnerRepository` | data-access | Pet has no repository of its own: load the Owner aggregate, change its pets collection, and persist with the repository's inherited save | `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (component, medium/inferred) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` | test | tests for the new delete operation | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- existing create operation POST /owners/{ownerId}/pets/new — `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:107-137` (annotation:@PostMapping, high/observed)
- existing update operation POST /owners/{ownerId}/pets/{petId}/edit — `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:144-179` (annotation:@PostMapping, high/observed)

**New capabilities:** delete handler for Pet, tests for delete Pet

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** Pet already supports create, update `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:107-137` (annotation:@PostMapping, high/observed), `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:144-179` (annotation:@PostMapping, high/observed)

**Risks**

- (medium) Pet has dependent Visit; deletion must cascade or be refused `src/main/java/org/springframework/samples/petclinic/owner/Pet.java:56-59` (orm-rule:JPA-@OneToMany, high/observed)
- (medium) Pet has no own repository/service; it is managed through its parent aggregate (Owner) `src/main/java/org/springframework/samples/petclinic/owner/OwnerRepository.java:36-62` (aggregate-data-access, medium/inferred)

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `POST /owners/{ownerId}/pets/{petId}/delete`; entities `Pet`; external —

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.9

### 7. Record when each Pet was created  `F-acb7e4dd8a`

*data-model · pattern `timestamps` · entity `Pet` · score **0.759** (feasible) · status **selected**

**User problem.** Pet records do not show when they were created; users and support cannot tell stale data from fresh.

**Proposed behaviour.** Add a server-managed `createdAt` timestamp to Pet, set automatically on creation, persisted via the repository's schema mechanism (ddl-scripts) and returned read-only.

- rule: clients cannot set the value
- rule: existing rows get a defined value (NULL or backfill) in the schema change

**Acceptance criteria**

- AC1 (http): given an existing Pet, when it is created through the API, then `createdAt` is set to the time of the operation (UTC)
- AC2 (http): given a client sends `createdAt` in the body, when the write is processed, then the client value is ignored
- AC3 (db): given the schema change is applied to an existing database, when the application starts, then existing rows remain readable

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/main/java/org/springframework/samples/petclinic/owner/Pet.java#Pet` | data-model | add `createdAt` column | `src/main/java/org/springframework/samples/petclinic/owner/Pet.java:44-85` (component, high/observed) |
| modify | `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.processCreationForm` | api | set `createdAt` on create | `src/main/java/org/springframework/samples/petclinic/owner/PetController.java:107-137` (component, high/observed) |
| modify | `src/main/resources/db/h2/schema.sql` | migration | add column to table 'pets' in this dialect's schema script | `src/main/resources/db/h2/schema.sql:46` (ddl-script, high/observed) |
| modify | `src/main/resources/db/mysql/schema.sql` | migration | add column to table 'pets' in this dialect's schema script | `src/main/resources/db/mysql/schema.sql:38` (ddl-script, high/observed) |
| modify | `src/main/resources/db/postgres/schema.sql` | migration | add column to table 'pets' in this dialect's schema script | `src/main/resources/db/postgres/schema.sql:36` (ddl-script, high/observed) |
| modify | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` | test | timestamp tests | `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java` (related-test-file, medium/inferred) |

**New capabilities:** createdAt column, automatic timestamping

**Infrastructure:** schema-change-mechanism = available (schema is defined in 3 SQL script(s); a column change must be applied to each); api-test-harness = available (HTTP-level test client available)

**Risks**

- (medium) schema is defined in 3 SQL script(s); a column change must be applied to each `src/main/resources/db/h2/schema.sql:10` (ddl-script, high/observed), `src/main/resources/db/mysql/schema.sql:1` (ddl-script, high/observed)

**Change impact:** 6 directly modified, 0 new, 14 indirectly affected symbols, 40 tests likely affected; APIs `GET /owners/{ownerId}/pets/new`, `POST /owners/{ownerId}/pets/new`, `POST /owners/{ownerId}/pets/{petId}/edit`; entities `Owner`, `Pet`, `PetType`, `Visit`; external `jakarta.persistence`, `org.springframework.data`

Indirectly affected (with strongest edge confidence): `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.addPet`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.addVisit`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.getPet`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.getPets`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.getPet~2`, `src/main/java/org/springframework/samples/petclinic/owner/Owner.java#Owner.getPet~3`, `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.findPet`, `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.initCreationForm`, `src/main/java/org/springframework/samples/petclinic/owner/PetController.java#PetController.processUpdateForm` …

Tests likely affected: `src/test/java/org/springframework/samples/petclinic/owner/OwnerControllerTests.java#OwnerControllerTests.george` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetAddsPersistedPet` (high), `src/test/java/org/springframework/samples/petclinic/owner/OwnerTests.java#OwnerTests.addPetDoesNotAddDuplicatePet` (high), `src/test/java/org/springframework/samples/petclinic/owner/PetControllerTests.java#PetControllerTests.setup` (high), `src/test/java/org/springframework/samples/petclinic/owner/PetValidatorTests.java#PetValidatorTests.setUp` (high), `src/test/java/org/springframework/samples/petclinic/owner/VisitControllerTests.java#VisitControllerTests.init` (high), `src/test/java/org/springframework/samples/petclinic/service/ClinicServiceTests.java#ClinicServiceTests.shouldAllowSamePetNameForDifferentOwners` (high), `src/test/java/org/springframework/samples/petclinic/service/ClinicServiceTests.java#ClinicServiceTests.shouldFailToInsertDuplicatePetNameForSameOwner` (high) …

**Scores** (rule-based): architectural compatibility 0.6, implementation scope 0.6, dependency complexity 0.85, testability 1.0, infrastructure availability 1.0, regression risk 0.36, behavior clarity 0.85

### 8. Export Vets as CSV  `F-919c01ccc4`

*api · pattern `csv-export` · entity `Vet` · score **0.963** (feasible) · status **selected**

**User problem.** Users who need Vets in a spreadsheet have to copy them out of the JSON API by hand.

**Proposed behaviour.** Add GET /vets/export returning text/csv with a header row and one row per Vet the caller may see through /vets (same scoping and authorization).

- rule: same visibility rules as the list endpoint
- rule: sensitive fields are never exported
- rule: values containing commas/quotes are quoted per RFC 4180

**Acceptance criteria**

- AC1 (http): given two visible Vets, when GET /vets/export, then status 200, content-type text/csv, a header row and two data rows
- AC2 (http): given Vets the caller cannot see in the list, when GET /vets/export, then those rows are absent
- AC3 (http): given a value containing a comma, when GET /vets/export, then the value is quoted and the CSV parses back to the original

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| create | `new:src/main/java/org/springframework/samples/petclinic/vet/VetController.java#VetController.exportVets` | api | CSV export handler | `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:36-81` (router-or-controller, high/observed) |
| reuse | `src/main/java/org/springframework/samples/petclinic/vet/VetController.java#VetController.showResourcesVetList` | api | same query/scoping as the list operation | `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:72-79` (component, high/observed) |
| reuse | `src/main/java/org/springframework/samples/petclinic/vet/Vet.java#Vet` | data-model | column set follows the public representation | `src/main/java/org/springframework/samples/petclinic/vet/Vet.java:43-74` (component, medium/inferred) |
| modify | `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java` | test | CSV export tests | `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- list query and scoping — `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:72-79` (annotation:@GetMapping, high/observed)

**New capabilities:** CSV serialisation of a list, export route

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**Change impact:** 1 directly modified, 2 new, 0 indirectly affected symbols, 0 tests likely affected; APIs `GET /vets/export`; entities `Vet`; external `org.springframework.data`

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 1.0, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 1.0, behavior clarity 0.75

### 9. Paginate the Vet list (GET /vets)  `F-01d0bbf3cf`

*api · pattern `list-pagination` · entity `Vet` · score **0.958** (feasible) · status **selected**

**User problem.** GET /vets returns every Vet in one response; clients cannot page through large result sets.

**Proposed behaviour.** Accept optional `page` and `size` parameters on /vets and return one page plus the total count; omitting them keeps today's response contract.

- rule: page size has an upper bound (reject or clamp larger values)
- rule: negative values are rejected (400)

**Acceptance criteria**

- AC1 (http): given more Vets than one page, when GET /vets?page=…&size=…, then exactly one page of results is returned, in a stable order
- AC2 (http): given no paging parameters, when GET /vets, then the response is backward compatible with today's
- AC3 (http): given an invalid (negative) paging value, when GET /vets, then a client error (400) is returned

**Components**

| action | target | layer | reason | evidence |
|---|---|---|---|---|
| modify | `src/main/java/org/springframework/samples/petclinic/vet/VetController.java#VetController.showResourcesVetList` | api | accept and validate paging parameters | `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:72-79` (component, high/observed) |
| modify | `src/main/java/org/springframework/samples/petclinic/vet/VetRepository.java#VetRepository.findAll` | data-access | apply offset/limit in the query | `src/main/java/org/springframework/samples/petclinic/vet/VetRepository.java:44-46` (component, medium/inferred) |
| modify | `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java` | test | pagination tests | `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java` (related-test-file, medium/inferred) |

**Reuses**

- existing list operation — `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:72-79` (annotation:@GetMapping, high/observed)

**New capabilities:** paged query, total count in response

**Infrastructure:** api-test-harness = available (HTTP-level test client available)

**In-repo analogs:** pagination already implemented on another list operation `src/main/java/org/springframework/samples/petclinic/vet/VetController.java:68` (source-pattern, medium/observed)

**Change impact:** 3 directly modified, 0 new, 2 indirectly affected symbols, 8 tests likely affected; APIs `GET /vets`, `GET /vets.html`; entities `Vet`; external `org.springframework.data`

Indirectly affected (with strongest edge confidence): `src/main/java/org/springframework/samples/petclinic/vet/VetController.java#VetController.findPaginated`, `src/main/java/org/springframework/samples/petclinic/vet/VetController.java#VetController.showVetList`

Tests likely affected: `src/test/java/org/springframework/samples/petclinic/MySqlIntegrationTests.java#MySqlIntegrationTests.findAll` (medium), `src/test/java/org/springframework/samples/petclinic/PetClinicIntegrationTests.java#PetClinicIntegrationTests.findAll` (medium), `src/test/java/org/springframework/samples/petclinic/PostgresIntegrationTests.java#PostgresIntegrationTests.findAll` (medium), `src/test/java/org/springframework/samples/petclinic/service/ClinicServiceTests.java#ClinicServiceTests.shouldFindVets` (medium), `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java#VetControllerTests.setup` (medium), `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java#VetControllerTests.showResourcesVetList` (medium), `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java#VetControllerTests.showVetListHtml` (medium), `src/test/java/org/springframework/samples/petclinic/vet/VetControllerTests.java#VetControllerTests.showVetListRedirectsOutOfBoundsPageToFirstPage` (medium)

**Scores** (rule-based): architectural compatibility 1.0, implementation scope 0.9, dependency complexity 1.0, testability 1.0, infrastructure availability 1.0, regression risk 0.88, behavior clarity 0.9

## Other candidates

| id | status | score | name | reason |
|---|---|---|---|---|
| `F-e9476e9389` | reserve | 0.961 | Filter Owners by city | family or entity cap reached (diversity) |
| `F-6fd19efeab` | reserve | 0.723 | Record when each Owner was created | family or entity cap reached (diversity) |
| `F-cfbfc12fdb` | suppressed | 0.953 | Client-selectable sorting for Owners | near-duplicate of F-e9476e9389 |
| `F-d745c14241` | suppressed | 0.951 | Filter Vets by lastName | near-duplicate of F-01d0bbf3cf |

## Patterns skipped because the capability already exists

- crud-gap / Pet: Pets are already displayed inside a parent page (server-side view) `src/main/resources/templates/owners/ownerDetails.html:48` (view-template-renders, medium/observed)
- child-collection / Pet: Pets are already rendered on the Owner page (server-side view) `src/main/resources/templates/owners/ownerDetails.html:48` (view-template-renders, medium/observed)
- child-collection / Visit: Visits are already rendered on the Pet page (server-side view) `src/main/resources/templates/owners/ownerDetails.html:67` (view-template-renders, medium/observed)

## Limitations

- Candidates come from a fixed catalog of feature patterns; the engine does not invent features outside it.
- Component bindings rely on Phase 2 static facts (call graph, roles, ORM models); dynamic dispatch and runtime registration are invisible, so impact graphs can miss affected code.
- Indirect impact is limited to two call hops and 25 references per modified class.
- Feasibility scores are formulas over counts; they rank candidates and are not calibrated probabilities.
- Related test files are found by static reach, request paths in tests and file names; a test that exercises the code another way is not found.
- Prose (user problem, behaviour, acceptance criteria) is filled from pattern templates with names from the code.
