# Prevent duplicate Owner telephone

Task `petclinic__F-d148210fc1__uniqueness-rule`

## Problem

Two Owners can share the same telephone, which makes them indistinguishable to users; the repository already enforces this kind of rule elsewhere. Reject owner forms that use a telephone number another Owner already has.

## Interface

```json
{
  "forms": [
    "POST /owners/new",
    "POST /owners/{ownerId}/edit"
  ],
  "error": "field error on `telephone` with code `duplicate` (default message \"already exists\"), form re-displayed"
}
```

## Requirements

1. Creating an Owner whose telephone equals another Owner's telephone is rejected: the create form is shown again (view `owners/createOrUpdateOwnerForm`, HTTP 200) with a field error on `telephone` with code `duplicate` and default message `already exists`, and no Owner is saved.
2. Updating an Owner to a telephone that belongs to a different Owner is rejected the same way and nothing is saved.
3. Saving an Owner with its own current telephone is allowed.
4. The error uses the same code and default message as the existing duplicate pet-name rule in PetController, so the page shows the existing `duplicate` message ("is already in use").

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | Owner 1 has telephone 6085551023 | a new Owner is submitted with telephone 6085551023 | the form is re-displayed with the telephone `duplicate` error and the Owner count is unchanged |
| AC2 | Owner 1 has telephone 6085551023 | Owner 1 is saved with the same telephone | redirect to /owners/1 |
| AC3 | Owner 2 has telephone 6085551749 | Owner 1 is saved with telephone 6085551749 | the form is re-displayed with the telephone `duplicate` error |
| AC4 | no Owner has telephone 6085550100 | a new Owner is submitted with it | it is created (redirect) and the Owner count grows by one |

## Non-functional constraints

- The lookup is a database query (a Spring Data derived query), not a scan of all owners.
- No new dependencies and no schema or seed-data changes.
- Follow the existing controller conventions (Spring MVC @Controller methods returning view names or redirects, Spring Data repositories, RedirectAttributes flash messages).
- Code must pass the build's spring-javaformat and checkstyle checks.
- All existing tests must keep passing.

## Edge cases

- Telephones are validated as exactly 10 digits, so comparison is exact; values that fail that validation keep today's validation error.
- An Owner never clashes with itself.
- Existing duplicate data is left untouched.

## Out of scope

- A database unique constraint or data clean-up.
- Concurrent-request races.
- Uniqueness of other fields.

## Existing behaviour that must be preserved

- Valid creates and updates behave exactly as before, including redirects and flash messages.
- Existing validation errors are unchanged.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| comparison | exact match on the stored 10-digit number (surrounding whitespace stripped) | phase3 asked for case-insensitive/trimmed comparison; telephones are digits-only (@Pattern \d{10}), so case cannot differ |
| error style | rejectValue("telephone", "duplicate", "already exists") | phase3: follow PetController's duplicate rule |
