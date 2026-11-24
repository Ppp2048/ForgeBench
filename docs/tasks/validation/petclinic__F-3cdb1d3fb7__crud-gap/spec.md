# Delete Owner via a page

Task `petclinic__F-3cdb1d3fb7__crud-gap`

## Problem

Users can list, read, create, update Owners but cannot delete one; the capability is missing from an otherwise managed entity. Add a form-POST endpoint that deletes an Owner together with their Pets and Visits.

## Interface

```json
{
  "method": "POST",
  "path": "/owners/{ownerId}/delete",
  "success": "302 redirect to /owners with flash message \"Owner Deleted\""
}
```

## Requirements

1. `POST /owners/{ownerId}/delete` deletes the Owner with that id.
2. The Owner's Pets and those Pets' Visits are deleted with it.
3. On success the response redirects to `/owners` and sets the flash attribute `message` to `Owner Deleted` (like the existing `New Owner Created` / `Owner Values Updated` messages).
4. For an id that does not exist, the request fails the same way every other `/owners/{ownerId}/...` page does today (the IllegalArgumentException "Owner not found with id: ..." raised while loading the owner) and nothing is deleted.
5. Other Owners are unaffected.

## Acceptance criteria

| ID | Given | When | Then |
|---|---|---|---|
| AC1 | seeded Owner 6 (Jean Coleman) with Pets 7, 8 and their Visits | POST /owners/6/delete | redirect to /owners with flash message 'Owner Deleted'; the Owner, Pets and Visits are gone and GET /owners/6 now fails with 'Owner not found' |
| AC2 | a non-existent Owner id 9999 | POST /owners/9999/delete | the request fails with the existing 'Owner not found' error and the number of Owners is unchanged |
| AC3 | several Owners | one is deleted | exactly one fewer Owner exists and the others remain |

## Non-functional constraints

- Use the inherited Spring Data `delete` of OwnerRepository; no new repository method is needed.
- No new dependencies and no schema or seed-data changes.
- Follow the existing controller conventions (Spring MVC @Controller methods returning view names or redirects, Spring Data repositories, RedirectAttributes flash messages).
- Code must pass the build's spring-javaformat and checkstyle checks.
- All existing tests must keep passing.

## Edge cases

- Owner with Pets that have Visits: everything is removed (JPA cascade).
- Unknown id: error, no change.
- GET on the delete path is not supported (POST only).

## Out of scope

- Adding a delete button or confirmation dialog to the HTML pages (and new i18n messages).
- Soft delete or undo.
- Deleting Pets or Visits on their own.

## Existing behaviour that must be preserved

- Every existing owner page and endpoint behaves exactly as before.
- All existing tests pass unchanged.

## Decisions taken while specifying

| Topic | Decision | Basis |
|---|---|---|
| unknown owner | same failure as the other owner pages (IllegalArgumentException 'Owner not found') | repository convention (OwnerController.findOwner); Phase 3 suggested 404, which the repository uses nowhere |
| dependents | cascade delete of Pets and Visits | phase3 risk: 'deletion must cascade or be refused'; the JPA mappings already cascade ALL |
| after delete | redirect to /owners with flash 'Owner Deleted' | adapter: mirrors create/update |
