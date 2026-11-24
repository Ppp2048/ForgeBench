# List a User's Items

Task `fastapi-template__F-2deaf64935__child-collection`

## Problem

There is no way to see the Items that belong to a given User; /api/v1/items/ only lists them without that scope. Add `GET /api/v1/users/{user_id}/items` returning the Items owned by one User.

## Interface

```json
{
  "method": "GET",
  "path": "/api/v1/users/{user_id}/items",
  "query": {
    "skip": "int, default 0",
    "limit": "int, default 100"
  },
  "response": "{\"data\": [Item], \"count\": <int>} — the same shape as GET /api/v1/items/"
}
```

## Requirements

1. `GET /api/v1/users/{user_id}/items` returns the Items whose owner is the User `user_id`, newest `created_at` first.
2. `count` is the total number of that User's Items; `skip` and `limit` page through them (defaults 0 and 100).
3. A user may always list their own Items.
4. A non-superuser asking for another User's Items gets 403 with detail "The user doesn't have enough privileges" (the same rule and message as GET /api/v1/users/{user_id}).
5. A superuser asking for a User id that does not exist gets 404 with detail "User not found".

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | a User with two Items and another User with one | a superuser calls GET /api/v1/users/{user_id}/items | exactly the first User's two Items are returned, newest first, count 2 |
| AC2 | an unknown User id | a superuser calls GET /api/v1/users/{user_id}/items | 404 with detail "User not found" |
| AC3 | a User without Items | GET /api/v1/users/{user_id}/items | 200 with data [] and count 0 |
| AC4 | a regular user | they list their own Items | 200 with their Items |
| AC5 | a regular user | they list another User's Items | 403 with detail "The user doesn't have enough privileges" |
| AC6 | a User with three Items | skip=0&limit=2 then skip=2&limit=2 | pages hold 2 and 1 Items in newest-first order and count is 3 on both |

## Non-functional constraints

- Items are selected by owner in the database query.
- No new third-party dependencies and no database schema migration.
- Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, HTTPException with a `detail` message for errors).
- Code must pass the repository's ruff lint and ruff format configuration.
- All existing tests must keep passing.

## Edge cases

- Unknown user id (superuser) → 404; unknown id (regular user) → 403, matching GET /users/{user_id}.
- A User with no Items → empty page, not 404.
- A malformed id → 422 from FastAPI's UUID validation.

## Out of scope

- Creating, updating or deleting Items through this path.
- Filtering or sorting options.
- Frontend changes.

## Existing behaviour that must be preserved

- GET /api/v1/users/{user_id} and every other users/items endpoint behave exactly as before.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| visibility | same rule and messages as GET /api/v1/users/{user_id} | phase3 rule |
| paging | skip/limit with count, newest first, like GET /api/v1/items/ | adapter: reuse the existing list convention |
