# Export Vets as CSV

Task `petclinic__F-919c01ccc4__csv-export`

## Problem

Users who need Vets in a spreadsheet have to copy them out of the JSON API by hand. Add a CSV download of the vet list.

## Interface

```json
{
  "method": "GET",
  "path": "/vets/export",
  "response": "200 text/csv with Content-Disposition: attachment; filename=\"vets.csv\""
}
```

## Requirements

1. `GET /vets/export` returns content type `text/csv` and header `Content-Disposition: attachment; filename="vets.csv"`.
2. The first line is exactly `id,firstName,lastName`; every line ends with CRLF.
3. There is one row per Vet returned by the existing vet list (GET /vets), ordered by id ascending.
4. Values containing commas, double quotes, CR or LF are enclosed in double quotes with inner quotes doubled (RFC 4180); other values are written as-is.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | the 6 seeded Vets | GET /vets/export | 200, text/csv, the header row and one row per Vet in id order |
| AC2 | Vets whose names contain only a comma, only a double quote, both, only a line feed, or only a carriage return | GET /vets/export | each such field is enclosed in double quotes with inner quotes doubled |
| AC3 | a Vet added after the list was last read | GET /vets/export | it appears as the last row |

## Non-functional constraints

- Reuse the existing VetRepository; no new dependencies.
- No new dependencies and no schema or seed-data changes.
- Follow the existing controller conventions (Spring MVC @Controller methods returning view names or redirects, Spring Data repositories, RedirectAttributes flash messages).
- Code must pass the build's spring-javaformat and checkstyle checks.
- All existing tests must keep passing.

## Edge cases

- Commas, quotes and line breaks in names are quoted.
- Vets without specialties are exported like any other.
- The export reads through the same repository method (and cache) as GET /vets.

## Out of scope

- Specialties or other columns.
- Paging the export.
- A download link in the HTML pages.
- Access control (the application has none; Phase 3's AC2 about hidden rows does not apply).

## Existing behaviour that must be preserved

- GET /vets and GET /vets.html behave exactly as before.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| columns | id,firstName,lastName | phase3 column set |
| row order | id ascending | adapter: the repository's findAll has no defined order |
| visibility | all Vets | the application has no authentication; phase3 AC2 is not applicable |
