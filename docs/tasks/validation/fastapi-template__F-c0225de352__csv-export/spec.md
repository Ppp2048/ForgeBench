# Export Users as CSV

Task `fastapi-template__F-c0225de352__csv-export`

## Problem

Users who need Users in a spreadsheet have to copy them out of the JSON API by hand. Add a CSV download of the users list for superusers.

## Interface

```json
{
  "method": "GET",
  "path": "/api/v1/users/export",
  "response": "200 text/csv with Content-Disposition: attachment; filename=\"users.csv\""
}
```

## Requirements

1. `GET /api/v1/users/export` returns `text/csv` with header `Content-Disposition: attachment; filename="users.csv"`.
2. The first line is exactly `id,email,full_name,is_active,is_superuser,created_at`; lines end with CRLF (RFC 4180).
3. There is one data row per User, the same Users as GET /api/v1/users/ (all of them, not one page), newest `created_at` first.
4. Each value is the same text the JSON API returns for that field (GET /api/v1/users/{user_id}); booleans are `true`/`false`; a missing full name is an empty field.
5. Values containing commas, quotes or line breaks are quoted per RFC 4180 (quotes doubled).
6. Only superusers may export; others get 403 with detail "The user doesn't have enough privileges", as for GET /api/v1/users/.
7. Password hashes and other fields outside the public User representation are never exported.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | two Users | a superuser calls GET /api/v1/users/export | 200, content type text/csv, the header row, and one row per User including both |
| AC2 | a regular user | they call GET /api/v1/users/export | 403 with detail "The user doesn't have enough privileges" (Users they cannot list are never exposed) |
| AC3 | a User whose full name is `Doe, Jane "JD"` | it is exported | the field is written as `"Doe, Jane ""JD"""` and parses back to the original |
| AC4 | a User | it is exported | id, email, full_name and created_at equal the JSON API values; is_active/is_superuser are true/false |
| AC5 | any User | exported | the password hash appears nowhere |
| AC6 | two Users created one after the other | exported | the newer one comes first |

## Non-functional constraints

- Use the standard library csv module; no new dependencies.
- No new third-party dependencies and no database schema migration.
- Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, HTTPException with a `detail` message for errors).
- Code must pass the repository's ruff lint and ruff format configuration.
- All existing tests must keep passing.

## Edge cases

- A missing full name is an empty field.
- Commas, quotes and line breaks in values are quoted.
- The route must not be captured by GET /api/v1/users/{user_id} ('export' is not a UUID).

## Out of scope

- Streaming very large exports.
- Column selection or other formats.
- Frontend changes.

## Existing behaviour that must be preserved

- GET /api/v1/users/ and GET /api/v1/users/{user_id} behave exactly as before.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| columns | id,email,full_name,is_active,is_superuser,created_at | phase3 column set (public User fields), ordered as listed |
| visibility | superusers only, all Users | phase3: same rule as the list endpoint |
| booleans and nulls | true/false and empty field | adapter: exact text so tests and implementers agree |
