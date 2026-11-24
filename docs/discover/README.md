# Feature Discovery Engine (Phase 3)

`forgebench discover` reads a Phase 2 Repository Intelligence Manifest plus the source checkout at the
manifest's commit. From these it proposes **feature candidates** that fit the repository's existing
architecture. Each candidate comes with:
- evidence-backed components;
- a Change Impact Graph;
- a transparent feasibility score;
- a status: selected, reserve, suppressed or rejected.

The engine is deterministic and rule-based:
- **No LLM** is called.
- **No repository code** is executed.
- **No confidence is model-generated.** Every score is a formula over recorded inputs.

It stops at discovery and impact analysis. It does not implement features, write reference solutions or
produce Harbor tasks.

```powershell
.venv\Scripts\forgebench.exe intel analyze <repo-or-url> --out out\intel
```

```powershell
.venv\Scripts\forgebench.exe discover run out\intel --repo <checkout-at-manifest-commit> --out out\discover --limit 12
```

```powershell
.venv\Scripts\forgebench.exe discover validate out\discover
```

`--repo` must be checked out at the manifest commit; otherwise the run stops with `SourceMismatch`.
`--allow-commit-mismatch` relaxes the commit check, but every file read is still verified against its
snapshot blob id. Files that differ are not read and are listed in `summary.source_files_mismatched`.

## Outputs

| File | Content |
|---|---|
| `features.json` | Envelope `forgebench.feature-candidates` 1.0.0, bound to `commit`, `snapshot_id` and `manifest_sha256`. It holds all candidates (any status), skipped preconditions, extension points and limitations. Schema: [`src/forgebench/discover/schemas/feature-candidates.schema.json`](../../src/forgebench/discover/schemas/feature-candidates.schema.json) |
| `domain.json` | The domain model the candidates were derived from: entities, operations, capabilities, workflows, services, business rules, integrations, notifications, test doubles and test harness |
| `report.md` | Human-readable report: the domain summary; full detail for each selected feature; a table of the other candidates with their reason; patterns skipped because the capability already exists |

Output is byte-identical across runs (checked on the test fixture and on petclinic and nestjs-realworld).

## Pipeline

| Module | Role |
|---|---|
| `intel.py` | Loads and validates the Phase 2 directory, then builds indexes: callers and callees, test reach, references, endpoints by handler, and external imports by file |
| `source.py` | Verified source reader. It checks git HEAD against the manifest commit and each file's blob id against the snapshot. It also extracts facts from source: guard rules (raise/throw/`rejectValue`), field constraints, list-query capabilities (paging, ordering, filtering, query keys), endpoint usage in tests, and generated-file detection |
| `domain.py` | Domain model: <ul><li>entities (ORM models, relationships, representations/DTOs, role components);</li><li>operations (each endpoint mapped to entity × op × scope × style);</li><li>services;</li><li>workflows (handler call chains);</li><li>business rules;</li><li>integrations, notifications, event markers and test doubles;</li><li>test harness</li></ul> |
| `extensions.py` | Extension points (routers and controllers, services, repositories with Spring Data detection, models, representations, abstractions, notification and event hooks, composition roots) plus the schema-change mechanism: an alembic-style migration tool, DDL scripts, ORM synchronize, or none |
| `patterns.py` | Pattern catalog. Each pattern produces raw candidates bound to concrete components |
| `impact.py` | Change Impact Graph for each candidate |
| `scoring.py` | Seven-dimension feasibility score |
| `selection.py` | Rejection rules, near-duplicate suppression, diverse selection |
| `engine.py` / `report.py` | Orchestration, schema validation and output |

## Feature patterns

A pattern fires only when its preconditions are observed in the repository. If the capability already
exists, the skip is recorded under `skipped_preconditions` with evidence.

| Pattern | Category | Precondition (observed) |
|---|---|---|
| `crud-gap` | api | An entity has at least 2 of list/read/create/update/delete, and read, update or delete is missing. Server-rendered views that already show the entity inside a parent page are skipped. |
| `list-pagination` | api | A list operation has no paging markers in its handler or data access, and no paging parameters |
| `list-filter` | api | The list has an unfiltered text field: not already a query key, not already in a `where`/`filter`/`LIKE` |
| `list-sort` | api | The list is paged and has at least 2 sortable fields, but no sort parameter |
| `csv-export` | api | A JSON list operation over an entity with at least 3 exportable columns (sensitive fields excluded) |
| `child-collection` | cross-module | Parent→child relationship with no nested list route, no query key covering it, and the collection not already rendered in a view template |
| `parent-aggregate` | cross-module | An entity with a read operation and a child relationship |
| `timestamps` | data-model | Missing `updated` field on an entity with an update operation, or missing `created` field on an entity with a create operation |
| `ownership-transfer` | workflow | An updatable entity whose parent is user-like or an owner/author |
| `uniqueness-rule` | business-logic | The repository already enforces a uniqueness rule somewhere (the analog), and another entity has an unconstrained identifying field |
| `event-notification` | integration | A user-like entity with an email field and an update/delete operation. The existing sender and test double are attached when found. |
| `soft-archive` | workflow | An entity with item delete and list operations and no archived/active/deleted flag |

Names, paths, fields and components come from the code. Prose (user problem, behaviour, acceptance
criteria) is filled in from the pattern's template.

Components follow the repository's own conventions:
- **New handler:** created on the router or controller that already serves the entity.
- **New query:** added as a new method on the service or repository the entity's handlers already reach.
- **Spring Data:** an inherited CRUD method is reused, not added, but only when the repository manages
  that entity. An entity managed through a parent aggregate (petclinic's Pet under Owner) is changed by
  loading the parent, editing its collection and saving the parent.
- **Schema change:**
  - a new migration after the latest revision;
  - an edit of every dialect's DDL script;
  - or the entity class only, when the ORM synchronizes the schema.
- **Tests:** the related test file is ranked by:
  - static test reach;
  - request paths in tests;
  - entity tokens in the file name.

  A new test file follows the observed layout (colocated `*.spec.ts`, Maven `src/test` mirror, or the
  tests directory).

## Candidate schema (abridged)

```
id                 F-<sha1(pattern, entity, family, precondition)[:10]>  (stable across runs)
status, rank       selected | reserve | suppressed | rejected
pattern, family, category, entity, name
user_problem, behavior{summary, interface, rules}, acceptance_criteria[{given, when, then, check: http|unit|db}]
components[{action: modify|create|reuse, kind, target, file, layer, reason, evidence}]
reused[], new_capabilities[], references[evidence], analogs[{description, evidence}]
dependencies{internal, external_packages, infrastructure[{name, available, detail, evidence}]}
risks[{risk, severity, evidence}], external_service{name, accessible_in_tests, evidence}, schema_change
impact{nodes, edges, summary}, scores{method: rule-based, dimensions, total, verdict}, rejections[{rule, detail, evidence}]
similar_to (when suppressed), precondition (the observed facts that made the pattern fire)
```

Every evidence record uses the Phase 2 shape: `{file, lines, method, confidence, basis: observed|inferred}`.

## Change Impact Graph

The graph has two kinds of nodes:
- **Existing elements:** symbols, files, endpoints, entities, external packages, tests.
- **Planned new elements:** `new:` symbols and files, new endpoints.

Every node has a `role`: direct, reused, indirect or context.

Each edge carries `relation`, `confidence`, `basis`, `depth` and `evidence`:

| Relation | Derived from | Confidence |
|---|---|---|
| `modifies` / `creates` / `reuses` | candidate component | the component's evidence |
| `calls` | Phase 2 call edges into modified symbols, ≤ 2 hops | the edge's own confidence at hop 1, one level lower at hop 2 |
| `references` | Phase 2 references to modified classes/models, ≤ 25 | medium |
| `handled-by` | endpoint → affected handler | the handler's strongest path |
| `persists` / `related-entity` / `maps-to` | ORM model and relationship evidence | high / medium |
| `uses-external` | imports of integration packages in affected files; the candidate's external service | high (import); medium or low (service) |
| `reaches` | Phase 2 static test reach to affected symbols | the reach confidence, lowered for indirect symbols |
| `requests` | a test issues a request to an affected endpoint path (resolved to the enclosing test function) | medium |

`impact.summary` lists:
- directly modified elements and new elements;
- reused elements;
- indirectly affected symbols;
- APIs, DB entities and external services;
- tests likely affected, each with its strongest confidence.

## Feasibility scoring

Each dimension is in [0, 1]. Its formula and inputs are stored next to it, and the total is the weighted
sum.

| Dimension | Weight | Formula |
|---|---|---|
| architectural compatibility | 0.20 | 0.5 + 0.4·(in-repo analog or reused element) + 0.1·(no new directories) |
| implementation scope | 0.15 | 1 − (units − 1)/10, where units = symbol changes + 2·new non-test files + schema files |
| dependency complexity | 0.10 | 1 − 0.3·new packages − 0.05·(modules touched − 1) |
| testability | 0.20 | 0.3·test framework + 0.4·related tests exist + 0.3·harness for the acceptance checks (HTTP client fixture, MockMvc, supertest…) |
| infrastructure availability | 0.10 | available / required runtime infrastructure (email delivery, schema mechanism, auth); 1.0 when none is needed |
| regression risk (higher = safer) | 0.10 | 1 − 0.02·indirect symbols − 0.08·indirect endpoints − 0.2·schema change |
| behaviour clarity | 0.15 | pattern base − 0.15·open choices |

Verdicts:
- **feasible:** ≥ 0.65
- **feasible-with-risks:** ≥ 0.50
- **weak:** below that

The score is a ranking heuristic. It is not a calibrated probability, and it does not use model
confidence.

## Rejection and diversity

| Rule | Rejects when |
|---|---|
| R1 unavailable infrastructure | required email delivery, schema-change mechanism or auth is missing |
| R2 architectural contradiction | write operations proposed for an entity exposed read-only everywhere (reference data); or a change to generated code |
| R3 too vague | clarity < 0.5, or no concrete code component |
| R4 scope too large | > 8 directly changed code components, or > 4 layers |
| R5 inaccessible external service | the external service has no test double or local substitute in the repository's tests |
| R6 no reliable acceptance criteria | no test framework, or fewer than 2 acceptance criteria |

A missing HTTP test harness alone never rejects a candidate; it lowers testability.

Diversity is handled in three steps:

1. **Near-duplicate suppression.** Similarity = 0.35·same entity + 0.15·same category + 0.35·Jaccard of
   directly changed components + 0.15·same family. At similarity ≥ 0.75, the lower-scored candidate is
   `suppressed`, with `similar_to`. Example: filter, sort and paginate on the same list operation
   change the same handler, so only one survives.
2. **Category coverage.** The best candidate of every category is selected first.
3. **Round-robin fill.** Remaining slots are filled round-robin across categories:
   - at most 2 per family;
   - at most max(3, ⌈limit / entities⌉) per entity.

   Everything else becomes `reserve`.

## Limitations

- **Fixed catalog.** The catalog has 12 patterns. Features outside it (search engines, reporting,
  domain-specific workflows) are never proposed.
- **Template prose.** Text comes from templates. A suggested rule (e.g. telephone uniqueness) can be a
  debatable product decision even when the code facts are right.
- **Static analysis only.** Impact comes from static analysis, so dynamic dispatch, DI-container wiring
  and runtime registration are invisible. Indirect impact stops at 2 call hops and 25 references.
- **Views are barely read.** Only server-side templates are consulted, and only to skip already-rendered
  collections. Frontend apps are not analysed for UI impact.
- **Test discovery is partial.** Related tests are found by static reach, request paths and file names.
  Tests that exercise code by other means are missed.
- **Generic acceptance criteria.** Expected status codes in acceptance criteria are generic (404/403/400)
  and may need adapting to the framework's conventions. Spring MVC view apps, for example, often
  redirect or render an error page.
- **Language coverage.** Python, TypeScript/JavaScript and Java are supported, matching Phase 2.
