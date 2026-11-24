# Filter Users by email

Task `fastapi-template__F-f6518a8c7d__list-filter`

## Problem

Finding a specific User requires scanning the whole list; /api/v1/users/ cannot be narrowed by email. Add an optional `email` query parameter to `GET /api/v1/users/` that narrows the list to users whose email contains the given text.

## Interface

```json
{
  "method": "GET",
  "path": "/api/v1/users/",
  "query": {
    "email": "string, optional"
  },
  "response": "unchanged shape: {\"data\": [...], \"count\": <int>}"
}
```

## Requirements

1. `GET /api/v1/users/` accepts an optional query parameter `email`.
2. When `email` is a non-empty string, only users whose `email` contains it as a substring are returned; the comparison ignores letter case.
3. The characters `%` and `_` in `email` match themselves literally; they are not wildcards.
4. `count` is the number of matching users across all pages; `skip` and `limit` page through the matching users only.
5. When `email` is omitted or empty, the response is exactly what the endpoint returns today.
6. The endpoint stays restricted to superusers (others get 403 "The user doesn't have enough privileges").
7. Ordering is unchanged: newest `created_at` first.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | users whose emails are 'Report <t> alpha', 'REPORT <T> beta' and an unrelated one | GET /api/v1/users/?email=report <t> | exactly the first two are returned and count is 2 |
| AC2 | no user whose email contains the text | GET /api/v1/users/?email=<absent text> | status 200 with data [] and count 0 (not an error) |
| AC3 | the parameter is omitted or empty | GET /api/v1/users/ and GET /api/v1/users/?email= | both responses equal today's unfiltered response |
| AC4 | three matching users | GET /api/v1/users/?email=<t>&limit=2 | two rows (newest first) are returned and count is 3 |
| AC5 | values containing '%' and '_' | the filter text contains '%' or '_' | they match literally |
| AC6 | the existing visibility rule | a non-superuser filters | the request is refused with 403 as today |

## Non-functional constraints

- Filtering happens in the database query, not by loading all rows into memory.
- No new third-party dependencies and no database schema migration.
- Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, HTTPException with a `detail` message for errors).
- Code must pass the repository's ruff lint and ruff format configuration.
- All existing tests must keep passing.

## Edge cases

- `email` with no match returns an empty page, not 404.
- An empty `email` means no filter.
- Mixed letter case on either side still matches.
- `%` and `_` are literal characters.
- A page beyond the last match returns `data: []` while `count` still reports all matches.

## Out of scope

- Filtering on any field other than `email`.
- Full-text or fuzzy search.
- Frontend changes or regenerating the frontend API client.
- Database indexes or migrations.

## Existing behaviour that must be preserved

- Every existing endpoint, including `GET /api/v1/users/` without the parameter, behaves exactly as before.
- The response schema is unchanged.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| matching | case-insensitive substring | phase3 rule |
| empty parameter | no filter | phase3 rule |
| wildcards | `%` and `_` are literal | adapter: user-entered text must not be a SQL pattern |
| count | reflects the filter | adapter: `count` describes the same rows the pages walk through |
