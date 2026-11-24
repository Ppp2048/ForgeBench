# Phase 4 — Feature task generation and verification

`forgebench task generate` turns one Phase 3 feature candidate into a **validated task package**:
- a specification an implementer can act on;
- a reference implementation as a git patch;
- tests in the repository's own framework;
- evidence from sandboxed runs that the tests separate correct from incorrect code.

Every package carries a quality-gate verdict (`accepted` or `rejected`), with the evidence for each check.
Harbor is not integrated yet. The package is self-contained so a later phase can adapt it.

```powershell
.venv\Scripts\forgebench.exe task generate <phase2-out> --features <phase3>\features.json --repo <checkout> --feature F-3baa275665 --out tasks-out --work .forgebench-work
```

```powershell
.venv\Scripts\forgebench.exe task validate tasks-out\<task_id>
```

The second command checks the schema, the patch checksums and that every referenced file is present.

Requirements: Docker with a Linux engine. The host runs only `git` and `docker`; no repository code and no generated code runs on the host.

## Pipeline

| Step | Module | What happens | Where it runs |
|---|---|---|---|
| 1 | `workspace` | Two clean clones of the exact commit from the Phase 2 manifest. The commands are `clone --shared --no-checkout` and `checkout --detach`, with LF line endings forced. HEAD, clean status and tree hash are checked, and the two clones must have identical trees. The source checkout is never written. | host (git) |
| 2 | `profiles`, `sandbox` | A dependency image is built from lockfiles only. Python uses `uv sync --frozen` on `uv.lock` and the `pyproject.toml` files. Maven uses the wrapper, runs the build once with network, then once offline to prove it works without network. **This is the only networked step.** | Docker build |
| 3 | `adapters` → Module A/B/C | An adapter is chosen for the (framework, Phase 3 pattern) pair. It reads the starting tree and returns: the spec content, anchored edits, black-box tests, and hand-written semantic defects. If an anchor is not found exactly as expected, the adapter **declines**; it never guesses. | host (reads files only) |
| 4 | `engine._format` | The repository's own formatter runs on the edited files: `ruff check --fix` + `ruff format`, or `spring-javaformat:apply`. Then `reference.patch` (source files) and `tests.patch` (test files) are taken as `git diff`. | container, `--network none` |
| 5 | `validate`, `mutation` → Module D | The runs are: the base suite (cached per commit and image); the feature tests on the starting code; the full suite on reference + tests; two reruns of the feature tests; lint; then the mutants and semantic defects, in parallel. | containers, `--network none` or an internal network holding only Postgres |
| 6 | `gate` → Module E | Eleven checks; the task is accepted only if all pass. | host |
| 7 | `package` | The package is written whatever the verdict. A rejected package says which checks failed and why. | host |

### Isolation (enforced in `sandbox.py`, not by callers)

Every run is a fresh container, started with:
- `docker run --rm`;
- `--network none`, or a per-run `docker network create --internal` network that holds only the declared service containers (Postgres for fastapi-template), so it has no route out;
- `--security-opt no-new-privileges`;
- `--memory`, `--cpus` and `--pids-limit 2048`;
- a wall-clock timeout, after which the container is removed.

The container mounts exactly two host directories: a disposable copy of the tree at `/work`, and an output directory at `/out`. The tree copy has no `.git`.

Services get their own resource limits and are removed together with the network.

## Modules

| Module | File | Notes |
|---|---|---|
| A — specification | `spec.py` | See [Module A — specification](#module-a--specification). |
| B — reference implementation | `edits.py`, `adapters/*.py` | See [Module B — reference implementation](#module-b--reference-implementation). |
| C — tests | `adapters/*.py` | See [Module C — tests](#module-c--tests). |
| D — test-quality validation | `validate.py`, `mutation.py` | See [Module D — test-quality validation](#module-d--test-quality-validation). |
| E — quality gate | `gate.py` | Thresholds: mutation score ≥ 0.75 over ≥ 6 valid mutants, every valid semantic defect killed, ≥ 2 fail-to-pass tests, 2 reruns. |
| Package | `package.py`, `schemas/task.schema.json` | Format below; `task.json` is validated against the schema before it is written. |
| Engine / CLI | `engine.py`, `cli.py` | `forgebench task generate`, `forgebench task validate`. |

### Module A — specification

A spec has these sections: title, problem, interface, requirements, acceptance criteria (given/when/then), non-functional constraints, edge cases, out of scope, preserved behaviour, and decisions.

Each acceptance criterion names its source, either `phase3:ACn` or `adapter`. Every refinement of the Phase 3 behaviour is recorded as a decision with its basis.

`spec.check` rejects a spec in any of these cases:
- a section is empty;
- the wording is vague ("etc", "appropriate", "as needed", and similar);
- a placeholder such as `<text>` is unresolved;
- an acceptance criterion has no test, or its test does not exist;
- a Phase 3 open choice is not resolved;
- the spec names a function or method that only the reference patch defines (implementation leakage).

### Module B — reference implementation

Edits are anchored to exact text in the starting tree. Each edit operation (`insert_before`, `insert_after`, `replace`, `append_before_last_brace`, `create`) has an expected anchor count and an optional region.

Adapters reuse the repository's own abstractions:
- `SessionDep`, `CurrentUser`, `HTTPException` and `col()`;
- inherited Spring Data methods and derived queries;
- `@ModelAttribute findOwner`;
- `RedirectAttributes` flash messages;
- `rejectValue(..., "duplicate", "already exists")`.

The formatter runs in a container before the diff is taken.

### Module C — tests

Tests are black-box tests in the repository's native framework:
- **pytest:** uses the repository's `client`, `db` and token fixtures and its `crud` helpers, and calls the API over HTTP through `TestClient`.
- **JUnit 5 + MockMvc:** uses `@SpringBootTest` on the seeded H2 database, inside a rolled-back `@Transactional`.

Tests never mock a method the reference introduces, so any correct implementation can pass. Each test is mapped to acceptance criteria and tagged with kinds: feature, api, integration, regression, negative, edge.

A test may pass on the starting code only with a written justification, for example "AC3 guards preserved behaviour".

### Module D — test-quality validation

See [Validation pipeline](#validation-pipeline-module-d) below.

## Validation pipeline (Module D)

1. **Base suite** at the starting commit, in the sandbox.
   - Tests that need a Docker daemon inside the sandbox are excluded and listed in the package (Testcontainers / `DockerClientFactory`).
   - The result is cached per commit and image, because regressions are measured against it.
2. **Feature tests on the starting code** (`tests.patch` only). Expected result: they fail.
   - A test that passes must have a written justification; otherwise the gate rejects the task.
3. **Full suite on reference + tests.**
   - All feature tests must be collected and pass.
   - Every test that passed in step 1 must still pass (pass-to-pass).
4. **Two reruns** of the feature tests. Any change in outcome marks the task flaky.
5. **Lint / format.**
   - Python: `ruff check` and `ruff format --check` on the changed files, with the repository's configuration.
   - Java: the Maven build already runs `spring-javaformat:validate` and checkstyle in the `validate` phase.
6. **Mutation analysis**, restricted to the feature:
   - **Operator mutants** are generated only on lines the reference patch adds to non-test files. Operators: ROR, AOR, LCR, NEG, BOOL, NONE, NOT, INT, STR, CALL, STMT, RET.
   - **Semantic defects** are written by the adapter. They are named, realistic wrong implementations, for example "filter applied to rows but not to `count`", "regular users can read anyone's Items", or "inner quotes not doubled". Their anchors match the formatter-normalised reference with whitespace-tolerant matching.
   - **Static classification before running:**
     - Python: `ast.parse` fails → `invalid`; identical AST → `equivalent`.
     - Java: identical token stream → `equivalent`; unbalanced brackets → `invalid`.
   - **Selection:** all semantic defects, then operator mutants round-robin by operator, up to 16. The rest are recorded as `not_selected`.
   - **Run:** each mutant runs the feature tests in its own container. Java runs skip only the style plugins, so that formatting cannot mask the verdict.
   - **Outcome:**
     - `killed`: a feature test failed. A timeout is also reported as killed and is flagged. The gate scores such mutants as survivors, because a timeout can also mean a paused host.
     - `survived`: all feature tests passed.
     - `invalid`: a compile error, or the program failed before any test ran.
   - **Score:** `killed / (killed + survived)`. Invalid, equivalent and unselected mutants appear in neither numerator nor denominator. A unit test (`test_invalid_mutants_cannot_lift_a_low_score`) pins this down.

## Quality gate (Module E)

| Check | Rejects when |
|---|---|
| `spec-unambiguous` | `spec.check` reports anything |
| `start-reproducible` | HEAD ≠ manifest commit, the tree is dirty, the two clones' trees differ, or a patch does not apply to a fresh clone |
| `base-suite-green` | the starting commit's own (non-excluded) suite fails in the sandbox |
| `reference-passes` | the build fails or times out, or a feature test is not collected or fails on the reference |
| `no-regressions` | a test that passed at the base fails with the reference |
| `fail-to-pass` | a feature test passes on the starting code without justification, or fewer than 2 tests are fail-to-pass |
| `deterministic` | a feature test changes outcome across reruns, or a rerun or the tests-on-base run times out |
| `conventions` | ruff, spring-javaformat or checkstyle rejects the patch |
| `patch-scope` | the reference touches test files, the tests touch source, files change unexpectedly, or a dependency manifest or lockfile changes |
| `detects-defects` | mutation score < 0.75 (counting timeout-only kills as survivors), fewer than 6 valid mutants, or any valid semantic defect survives (or is killed only by a timeout) |

## Package format

```
<task_id>/                         task_id = <repo>__<feature id>__<pattern>
  task.json                        schema forgebench.task 1.0.0 (src/forgebench/tasks/schemas/task.schema.json)
  spec.md                          the task as an implementer sees it
  reference.patch                  sha256 recorded in task.json
  tests.patch                      sha256 recorded in task.json
  tests/<path>                     the generated test files
  environment/Dockerfile           dependency image recipe
  environment/environment.json     profile; image tag and id; base image digests; services; test env;
                                   lockfile sha256; installed versions; isolation policy; excluded tests
  validation/report.json           all evidence and every gate check
  validation/report.md             human-readable report
  validation/mutants.json          every mutant: operator, location, before/after, status, reason, failing tests
  validation/pass_to_pass.json     tests that must keep passing
  validation/runs/<run>/           JUnit XML, stdout/stderr and parsed results of each sandboxed run
```

`task.json` records the following:
- **Repository:** URL, commit, Phase 2 snapshot id, and the sha256 of the Phase 2 manifest and the Phase 3 `features.json`.
- **Commands:** setup, apply-reference, apply-tests, feature tests, full suite, lint, and the container invocation.
- **Reference:** files, edit anchors and assumptions.
- **Tests:** files, framework, runner selection, acceptance map, kinds, fail-to-pass list, justified base passes, and the pass-to-pass count.
- **Mutation summary and gate checks.**

When no adapter can produce a task, a package is still written. It has verdict `declined` and each adapter's reason.

## Adapters

| Adapter | Patterns | Stack assumptions (each one checked, else the adapter declines) |
|---|---|---|
| `fastapi-sqlmodel` | `list-filter` (any entity with a list handler that is owner-scoped or superuser-only), `child-collection` (User → Items), `uniqueness-rule` (Item title per owner), `csv-export` (Users) | `app/api/routes/*.py` with `APIRouter(prefix=...)`; `app/models.py` (SQLModel); `app/crud.py` with `create_user`/`create_item`/`get_user_by_email`; pytest fixtures `client`, `db`, `superuser_token_headers`, `normal_user_token_headers` |
| `spring-mvc-jpa` | `crud-gap` (Owner delete), `uniqueness-rule` (Owner telephone), `csv-export` (Vets) | Maven, `spring-boot-starter-webmvc` and `-data-jpa`, a webmvc test starter, a single `@SpringBootApplication`, H2 seed data in `db/h2/data.sql` (seed ids are read from it) |

Adapters are deliberately narrow. They prefer declining to producing a task they cannot defend.

## Limitations

- Adapters cover 8 of the 20 candidates Phase 3 selected for the two repositories that were run. Other patterns decline with a reason.
- Mutation analysis covers only the lines the reference adds. Defects in how the feature interacts with untouched code are covered only by the semantic defects the adapter writes.
- The spec leak check catches identifiers the reference defines. It cannot judge whether prose over-explains a design.
- Docker-dependent tests (Testcontainers / docker compose) are excluded from the sandboxed suites and listed in each package.
- The Maven dependency image is built from the full starting tree, so its tag changes with the commit. The Python image depends only on lockfiles.

Validation results on real repositories: [validation.md](validation.md).
