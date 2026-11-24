# Filter Items by title

You are working in the repository at `/app` (a checkout of https://github.com/fastapi/full-stack-fastapi-template.git at commit `77e550a73bb4`). Implement the feature below in the application code.

## Problem

Finding a specific Item requires scanning the whole list; /api/v1/items/ cannot be narrowed by title. Add an optional `title` query parameter to `GET /api/v1/items/` that narrows the list to items whose title contains the given text.

## Interface

```json
{
  "method": "GET",
  "path": "/api/v1/items/",
  "query": {
    "title": "string, optional"
  },
  "response": "unchanged shape: {\"data\": [...], \"count\": <int>}"
}
```

## Requirements

1. `GET /api/v1/items/` accepts an optional query parameter `title`.
2. When `title` is a non-empty string, only items whose `title` contains it as a substring are returned; the comparison ignores letter case.
3. The characters `%` and `_` in `title` match themselves literally; they are not wildcards.
4. `count` is the number of matching items across all pages; `skip` and `limit` page through the matching items only.
5. When `title` is omitted or empty, the response is exactly what the endpoint returns today.
6. Existing visibility is unchanged: superusers see every Item; other users only see items they own.
7. Ordering is unchanged: newest `created_at` first.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | items whose titles are 'Report <t> alpha', 'REPORT <T> beta' and an unrelated one | GET /api/v1/items/?title=report <t> | exactly the first two are returned and count is 2 |
| AC2 | no item whose title contains the text | GET /api/v1/items/?title=<absent text> | status 200 with data [] and count 0 (not an error) |
| AC3 | the parameter is omitted or empty | GET /api/v1/items/ and GET /api/v1/items/?title= | both responses equal today's unfiltered response |
| AC4 | three matching items | GET /api/v1/items/?title=<t>&limit=2 | two rows (newest first) are returned and count is 3 |
| AC5 | values containing '%' and '_' | the filter text contains '%' or '_' | they match literally |
| AC6 | the existing visibility rule | a non-superuser filters | only their own matching items are returned |

## Non-functional constraints

- Filtering happens in the database query, not by loading all rows into memory.
- No new third-party dependencies and no database schema migration.
- Follow the existing route conventions (FastAPI APIRouter handlers using SessionDep/CurrentUser, HTTPException with a `detail` message for errors).
- Code must pass the repository's ruff lint and ruff format configuration.
- All existing tests must keep passing.

## Edge cases

- `title` with no match returns an empty page, not 404.
- An empty `title` means no filter.
- Mixed letter case on either side still matches.
- `%` and `_` are literal characters.
- A page beyond the last match returns `data: []` while `count` still reports all matches.

## Out of scope

- Filtering on any field other than `title`.
- Full-text or fuzzy search.
- Frontend changes or regenerating the frontend API client.
- Database indexes or migrations.

## Existing behaviour that must be preserved

- Every existing endpoint, including `GET /api/v1/items/` without the parameter, behaves exactly as before.
- The response schema is unchanged.
- All existing tests pass unchanged.

## Product decisions

These rules are part of the task, even where the repository does not show them yet.

- **matching**: case-insensitive substring
- **empty parameter**: no filter
- **wildcards**: `%` and `_` are literal
- **count**: reflects the filter

## Working environment

- All dependencies are already installed; do not add new third-party dependencies.
- Run the existing tests with: `cd /app/backend && bash scripts/prestart.sh && python -m pytest tests/`
- Hidden tests will check the acceptance criteria above and that every existing test still passes. Changes you make to existing test files are discarded before grading.
