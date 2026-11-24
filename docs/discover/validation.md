# Feature discovery: validation on real repositories

Validation date: 2026-11-23. Engine: forgebench-discover 0.1.0. Inputs are the Phase 2 manifests from
[docs/intel/validation.md](../intel/validation.md), and each checkout is at its manifest commit.
Every run used `--limit 12`. Outputs are in `validation/<repo>/` (`features.json`, `report.md`) and all
validate against the schema.

## Repositories

| Repository | Stack | Candidates | Selected | Reserve | Suppressed | Rejected | Categories selected | Skipped (capability exists) |
|---|---|---|---|---|---|---|---|---|
| fastapi-template | Python, FastAPI, SQLModel, alembic | 14 | 11 | 1 | 2 | 0 | 6 of 6 | 0 |
| spring-petclinic | Java, Spring MVC (views), JPA, DDL scripts | 13 | 9 | 2 | 2 | 0 | 5 of 6 | 3 |
| nestjs-realworld | TypeScript, NestJS, TypeORM synchronize | 17 | 9 | 4 | 3 | 1 | 4 of 6 | 1 |
| more-itertools (negative control) | Python library | 0 | 0 | 0 | 0 | 0 | — | — |

Missing categories are explained by repository facts, not engine failures:
- **petclinic, integration:** no entity has an email field, and there is no notification
  infrastructure.
- **nestjs, business-logic:** no uniqueness rule is recognisable as an analog. The only duplicate check
  throws a generic "Input data validation failed".
- **nestjs, integration:** the email candidate was correctly rejected under R1 (no email-sending code)
  and R5 (no test double).

Run time is about 1 s per repository on top of Phase 2. A second run produces byte-identical
`features.json` and `report.md` (checked on petclinic and nestjs-realworld).

## Manual assessment

Method. For each selected candidate I opened the cited source lines in the checkout and checked four
things:
1. **Grounding:** is the gap or precondition real in the code?
2. **Components:** are the directly modified or created components the ones a developer would touch?
3. **Achievable:** is it implementable within the repository's current architecture?
4. **Distinct:** is it different from the other selected features?

Marks: ✓ yes, ~ partly (explained), ✗ no.

### fastapi-template

| # | Feature | Grounded | Components | Achievable | Note |
|---|---|---|---|---|---|
| 1 | Filter Items by title | ✓ `read_items` has only owner scoping, skip/limit, order_by | ✓ `read_items` (+ test_items.py) | ✓ | |
| 2 | List a User's Items | ✓ no nested route | ✓ new handler in users.py; follows `read_items` query | ✓ | |
| 3 | Transfer an Item to another User | ✓ owner is fixed at creation | ✓ new handler in items.py | ✓ | |
| 4 | Prevent duplicate Item title within the same User | ✓ no title check; analog: email uniqueness, users.py | ✓ create_item / update_item | ✓ | Product value is debatable |
| 5 | Email the User when an administrator changes their account | ✓ `update_user` (PATCH /users/{user_id}) sends nothing | ✓ update_user, new generator in utils.py, reuses `send_email` | ✓ | The `patch("app.utils.send_email")` test double exists (test_users.py:41) |
| 6 | Record when each Item was last modified | ✓ only `created_at` exists | ✓ model, ItemPublic, update_item, alembic revision after the latest | ✓ | Impact: 8 indirect symbols, 22 tests. Every Item reference is listed. |
| 7 | Filter Users by email | ✓ `read_users` has only skip/limit | ✓ | ✓ | |
| 8 | Show the number of Items on each User | ✓ | ✓ UserPublic, `read_user_by_id` | ✓ | |
| 9 | Record when each User was last modified | ✓ | ✓ | ✓ | Same family as #6, on a different entity (cap 2) |
| 10 | Archive and restore Items | ✓ no archive flag | ✓ model, 2 new handlers, list filter, migration | ✓ | Largest scope (score 0.788) |
| 11 | Export Users as CSV | ✓ | ✓ new handler; columns exclude `hashed_password` | ✓ | Includes `is_superuser`, which is acceptable for a superuser-only list |

### spring-petclinic

| # | Feature | Grounded | Components | Achievable | Note |
|---|---|---|---|---|---|
| 1 | Delete Owner via a page | ✓ no delete mapping anywhere | ✓ new `OwnerController.deleteOwner`; `OwnerRepository` reused (Spring Data inherits delete) | ✓ | Cascade risk flagged correctly: `@OneToMany(cascade = ALL)` would delete pets and visits |
| 2 | Transfer a Pet to another Owner | ✓ | ✓ new `PetController.transferPet` | ✓ | |
| 3 | Prevent duplicate Owner telephone | ✓ no check; analog: Pet "already exists" (`rejectValue`, PetController.java:111) | ✓ both owner form handlers; new `OwnerRepository.findOwnerByTelephone` | ✓ | Debatable product rule (households share phones) |
| 4 | Show the number of Pets on each Owner | ✓ | ~ | ✓ | `Owner.pets` is EAGER-loaded, so `owner.getPets().size()` is enough. The proposed new `countPetsByOwner` is unnecessary. |
| 5 | Record when each Visit was created | ✓ only the user-entered `visit_date` exists | ✓ Visit, VisitController, all 3 dialect `schema.sql` files | ✓ | Audit value next to the existing visit date |
| 6 | Delete Pet via a page | ✓ | ✓ | ✓ | Pet has no repository. The component says: load the Owner aggregate, change its pets collection, save with the inherited `save` (fixed, see below) |
| 7 | Record when each Pet was created | ✓ | ✓ | ✓ | |
| 8 | Export Vets as CSV | ✓ `/vets` returns JSON | ✓ | ✓ | |
| 9 | Paginate the Vet list (GET /vets) | ✓ JSON `/vets` returns all; only `/vets.html` pages | ✓ handler + `VetRepository.findAll` | ✓ | Analog: the paginated `/vets.html` |

Before the view-template check was added, three more candidates were selected: "List an Owner's
Pets", "List a Pet's Visits" and "Read Pet via a page". They were grounded in the controllers but
redundant, because `ownerDetails.html` already renders pets and their visits. They are now skipped with
evidence (`ownerDetails.html:48` and `:67`).

### nestjs-realworld

| # | Feature | Grounded | Components | Achievable | Note |
|---|---|---|---|---|---|
| 1 | Paginate the Tag list | ✓ `TagService.findAll` returns `find()` | ✓ | ✓ | |
| 2 | Transfer an Article to another User | ✓ | ✓ new controller + service methods | ✓ | |
| 3 | Record when each Comment was created | ✓ Comment has only id and body | ✓ entity only (TypeORM `synchronize`, no migrations) | ✓ | |
| 4 | Show the number of Comments on each Article | ✓ ArticleRO has `favoritesCount` but no comment count | ✓ | ✓ | Impact: 6 service methods that return ArticleRO |
| 5 | Update Comment via the API | ✓ only POST/DELETE comment routes exist | ✓ | ✓ | |
| 6 | Show the number of Articles on each User | ✓ | ✓ UserRO, `findMe` | ✓ | `articlesCount` exists only on the list response, not per user |
| 7 | Record when each User was created | ✓ UserEntity has no timestamp; analog: Article `created` | ✓ | ✓ | |
| 8 | Archive and restore Comments | ✓ | ✓ | ✓ | |
| 9 | Filter Articles by title | ✓ query keys are tag, author and favorited only | ✓ | ✓ | |

On nestjs, testability is 0.3–0.7 for every candidate. The repository has a single spec file and no
HTTP test harness, so related tests are usually absent and the score reports that honestly.

## Totals

| | Selected | Gap or precondition real | Components right | Partly right | Achievable |
|---|---|---|---|---|---|
| All 3 repositories | 29 | 29 | 28 | 1 (petclinic #4) | 29 |

Diversity:
- **Suppressed near-duplicates:** filter/sort/paginate variants on the same list.
- **Within each repository:** no two selected candidates share entity, family and components.

Rejections: 1 rejection (nestjs email notification: R1 + R5), and it was correct.

## Problems found during validation and fixed

| Problem | Fix |
|---|---|
| A crash in crud-gap (a `NameError` while assembling auth evidence) | Fixed |
| Data access chosen as "the first function in crud.py" (`create_item` proposed as "query items by user") | `site()` follows the handlers of the relevant operation. New queries become new methods. Spring Data inherited methods are reused. |
| Related test file chosen alphabetically (`test_login.py` for Users) | Ranked by static reach, request paths and file-name tokens |
| `INT GENERATED BY DEFAULT AS IDENTITY` in `schema.sql` treated as a generated-file header, which rejected all petclinic timestamp candidates | Generated-file markers count only inside comments |
| Python references with `kind: import` (uses resolved through an import binding) dropped from impact | Kept: model changes now reach every user of the model |
| Rule messages cut at apostrophes ("The user doesn") | Quote-aware message regex |
| Rules from unrelated operations attached ("delete themselves" on a read feature) | Rules filtered to the operations the feature touches |
| Same entity plus same category alone counted as a near-duplicate (CSV export suppressed by filter) | Similarity is weighted by component overlap |
| An infrastructure dimension that double-counted the HTTP harness | The harness is scored only under testability |
| Redundant view features in petclinic | View-template check |
| Spring Data "inherited CRUD" reuse claimed for an entity without its own repository (petclinic Delete Pet and Transfer Pet were attributed to `OwnerRepository`'s inherited methods) | Inherited reuse now requires the repository to manage the same entity. Otherwise the component describes the aggregate route: load the parent, change its collection, save |

## Not verified

- Whether the selected features can actually be implemented and tested end to end. No implementation
  was attempted; that belongs to later phases.
- Product value is judged informally. The "debatable" marks above are reviewer judgement, not engine
  output.

## Phase 7: an unfamiliar repository

0010aor/FlashNotes at `4f0b0de337a6` (FastAPI + SQLModel + Postgres, a `backend/src/<domain>/` layout) was
analysed with no code changes to this stage. Its manifest and features were byte-identical across two independent
runs: 19 endpoints, 6 ORM models, 130 tests; 25 candidates, 12 selected. See
[docs/competition/results.md](../competition/results.md#flashnotes).
