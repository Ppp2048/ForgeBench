# Prevent duplicate Item title within the same User

Task `fastapi-template__F-4d9c143867__uniqueness-rule`

## Problem

Two Items within the same User can share the same title, which makes them indistinguishable to users; the repository already enforces this kind of rule elsewhere. Reject creating or renaming an Item to a title its owner already uses.

## Interface

```json
{
  "endpoints": [
    "POST /api/v1/items/",
    "PUT /api/v1/items/{id}"
  ],
  "error": {
    "status": 400,
    "body": {
      "detail": "An item with this title already exists."
    }
  }
}
```

## Requirements

1. Item titles are unique per owner: two Items of the same owner may not have the same title.
2. Titles are compared ignoring letter case and leading/trailing whitespace.
3. `POST /api/v1/items/` with a title the current user already uses returns 400 with detail "An item with this title already exists." and creates nothing.
4. `PUT /api/v1/items/{id}` that sets a title already used by another Item of the same owner returns 400 with the same detail and changes nothing.
5. Updating an Item without changing its title, or changing only the letter case of its own title, is allowed.
6. The rule is per owner: different owners may use the same title. When a superuser updates someone else's Item, the Item owner's titles are checked.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | an Item titled 'Quarterly report X' of the current user | the same user creates '  QUARTERLY REPORT X ' | 400 with detail "An item with this title already exists."; still one such Item |
| AC2 | an Item titled 'X' | it is updated with the same title and a new description | 200 and the description changes |
| AC3 | an Item titled 'X' of another User | the current user creates 'X' | 200 |
| AC4 | two Items of the same owner | one is renamed to the other's title (any case) | 400 with detail "An item with this title already exists." |
| AC5 | an Item titled 'x' | it is renamed to 'X' | 200 |
| AC6 | a superuser editing another User's Item | the new title clashes with that User's Items | 400; the superuser may still create that title for themselves |

## Non-functional constraints

- The check runs in a database query, not by loading the owner's Items into memory.
- No database constraint or migration is added (existing data may already contain duplicates).
- No new third-party dependencies and no database schema migration.
- Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, HTTPException with a `detail` message for errors).
- Code must pass the repository's ruff lint and ruff format configuration.
- All existing tests must keep passing.

## Edge cases

- Whitespace or case variants of an existing title are duplicates.
- Renaming an Item to its own title in another case is allowed.
- A PUT without a `title` field never triggers the check.
- Existing duplicate rows are left untouched; only new writes are checked.

## Out of scope

- A database unique constraint or data clean-up.
- Concurrent-request races (check-then-write).
- Uniqueness of any other field.
- Frontend changes.

## Existing behaviour that must be preserved

- Creating and updating Items with unused titles behaves as before.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| status code | 400 for both create and update | phase3: follow the existing uniqueness rule in users.py (400 on create) |
| message | An item with this title already exists. | adapter: exact text so tests and implementers agree |
| comparison | case-insensitive, whitespace-trimmed | phase3 rule |
| scope | per owner of the Item being written | phase3: 'within the same User' |
