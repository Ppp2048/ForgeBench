# Specification governance

Date: 2026-11-24. Source: the `decisions` recorded in each package's `task.json` / `spec.md`, the upstream checkouts,
and the Phase 3 candidates. **[O]** = observed, **[I]** = inferred.

## 1. Key point

**All 8 features are new features proposed by ForgeBench** (Phase 3 pattern templates). None exists upstream [O].
So the *feature itself* is always an invented requirement. The specs present it as "add …", not as existing
behaviour [O]. What needs governing is each *rule inside* a spec.

## 2. Origin of the important rules

Origin codes: **U** = upstream behaviour that is preserved or reused; **I** = inferred from an upstream convention;
**T** = invented by a ForgeBench template or adapter.

| Task | Rule | Origin | Changes existing behaviour? |
|---|---|---|---|
| fastapi item title filter | case-insensitive substring | T (Phase 3 rule) | No (opt-in parameter) |
| | empty parameter = no filter | I (keeps today's response) | No |
| | `%` and `_` are literal | T (adapter) | No |
| | `count` reflects the filter | T (adapter), consistent with the list contract | No |
| fastapi email filter | same four rules; superuser-only list unchanged | T / I / U | No |
| fastapi child-collection | same visibility and messages as `GET /users/{id}` | U/I | No |
| | skip/limit + count, newest first | I (existing list convention) | No |
| fastapi item uniqueness | duplicate title per owner → 400 "An item with this title already exists." | T (the rule), I (400 style from `users.py`), T (exact message) | **Yes**: rejects writes accepted today |
| | case-insensitive, whitespace-trimmed comparison | T (Phase 3) | **Yes** (widens what counts as a duplicate) |
| fastapi users CSV | columns, CRLF, `true/false`, empty for null | T (adapter/Phase 3) | No (new endpoint) |
| | superuser-only | I (list endpoint rule) | No |
| petclinic owner delete | deleting cascades to Pets and Visits | U (JPA `cascade = ALL` already present) | **Yes**: destructive new operation |
| | unknown owner fails like other owner pages | U (`OwnerController.findOwner`); Phase 3 had suggested 404, which the repository never uses | No |
| | redirect `/owners` + flash "Owner Deleted" | I (mirrors create/update) | No |
| petclinic telephone uniqueness | a telephone may belong to only one owner | **T** (Phase 3). Upstream allows shared numbers [O] | **Yes**: rejects creates/updates accepted today; an owner already sharing a number could no longer be saved without changing it [I]. Seed data has no duplicates [O] |
| | exact match on the 10-digit number | I (`@Pattern \d{10}`) | — |
| petclinic vets CSV | columns, id order, RFC 4180 quoting | T | No |
| | no access control | U (the app has no authentication) | No |

## 3. Problems with the current process

1. Origins are recorded as free text (`basis: "phase3 rule"`, `"adapter: …"`), not as a normalised field [O].
2. There is no approval state: a spec is "published" by the gate, which checks clarity, not product sense [O].
3. Behaviour-changing rules (the two uniqueness rules, owner delete) are not flagged as such in the spec [O].

## 4. Recommended process

1. Every decision gets `origin: upstream | inferred | invented`, a `rationale`, and `changes_existing_behaviour: bool`.
   The engine derives these where it can, and the adapter states them otherwise.
2. The spec text shows invented rules under "New rules introduced by this task", never as existing behaviour.
3. A package gains `spec_review: {status: pending|approved|rejected, reviewer, date, notes}`. The quality gate is
   unchanged. **"Publishable" = gate accepted + spec_review approved + licensing checklist complete.**
4. Rules with `changes_existing_behaviour = true` need a one-line justification of why a product owner would want
   them (for example "duplicate titles confuse users" for item uniqueness).
5. Internal Harbor exports may carry `spec_review: pending`. Nothing public may.

## 5. Default recommendation evaluated

"Require explicit review of invented rules before a task is publishable; record origin and rationale; never present
an invented rule as existing behaviour" is **supported**. The current specs already avoid presenting features as
existing [O]. What is missing is the normalised origin field and the approval state.

**Needs your input:** whether the petclinic telephone-uniqueness rule (invented, behaviour-changing, debatable for a
clinic where family members share a phone) should stay in the task set. Technically it is valid and accepted.
