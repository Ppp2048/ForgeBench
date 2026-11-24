# Methodology

This document has four parts: the technical method, repository intelligence, task generation, and validation.
Each part summarises the method and links to the detailed phase documentation, which holds the schemas,
algorithms and validation runs.

---

## 1. Technical methodology

**Goal.** Produce feature-development tasks that are:
- *realistic*: they extend a real repository the way its own code is written;
- *verifiable*: hidden native tests decide success, and those tests are themselves validated;
- *reproducible*: pinned commit, lockfile-built environment, digest-pinned images.

Each task is then exported to Harbor and run there.

**Approach: deterministic program analysis plus validation by execution.** There is no LLM anywhere in task
creation. That makes runs repeatable and auditable and keeps them free; this was Phase 4.5 decision D2, an explicit
trade-off. Coverage is limited to the patterns and stacks for which a generator exists. Instead of covering
everything, the system declines what it cannot do well, and says why.

| Principle | How it is enforced |
|---|---|
| Every claim has evidence | Every fact records `file:lines`, extraction method, confidence and `observed`/`inferred` basis (Phase 2). Candidates cite the facts they rely on (Phase 3). |
| Nothing is trusted until it runs | Reference, tests and mutants are executed in a sandbox before acceptance (Phase 4). Harbor oracle/nop/negatives are executed again in Harbor (Phase 5). |
| Failure is a result | Declines and rejections are written as records with reasons. They are never exported or silently dropped. |
| Reproducible by construction | Pinned commit and clean-clone check; lockfile-only dependency image; base images pinned by digest; content hashes in every package. |
| Separation of agent and infrastructure failures | Harbor's own `reward_valid` error policy (Phase 6). |

---

## 2. Repository intelligence methodology

Details: [docs/intel/README.md](../intel/README.md), [manifest.md](../intel/manifest.md),
[language-support.md](../intel/language-support.md), [validation.md](../intel/validation.md),
[ADR 0001](../adr/0001-tree-sitter-primary-extractor.md).

1. **Ingest.**
   - Clone the repository at the requested ref, record the commit and the dirty and shallow state, and snapshot
     every file with its git blob id.
   - Default excludes (`node_modules/`, `dist/`, vendored code) and size limits are recorded too.
2. **Parse.**
   - Tree-sitter grammars for Python, JavaScript/TypeScript and Java (pinned grammar versions), using a
     content-addressed parse cache.
   - About 40 more languages are detected and counted only, and are labelled as such.
3. **Extract**, per language adapter:
   - symbols, imports and call sites;
   - framework facts: HTTP endpoints from decorators and annotations, ORM models and relationships, migrations;
   - test cases and test-to-code relatedness;
   - frameworks, from declared dependencies.
4. **Resolve.**
   - Call edges are resolved by explicit rules: import binding, module attribute, class attribute, lexical scope.
   - The rule is recorded on each edge, and unresolved calls are counted, not guessed.
5. **Emit.**
   - The output is `manifest.json` plus JSONL artefacts, each with a sha256, bound to commit and snapshot.
   - `intel validate` re-checks the schema, the hashes and the commit binding.
6. **Safety.** Repository code is never imported or executed. Parsing is purely syntactic.

Measured on 5 repositories, 3 languages (FastAPI template, Spring Petclinic, NestJS RealWorld, more-itertools, and
FlashNotes in Phase 7): all manifests validate, with 0 adapter failures. See [results.md](results.md).

---

## 3. Task-generation methodology

Details: [docs/discover/README.md](../discover/README.md), [docs/tasks/README.md](../tasks/README.md).

**Feature discovery (Phase 3).**
- A domain model is built from the manifest: entities, operations per entity, services, business rules, test
  harness and doubles, and extension points.
- Pattern rules then propose **missing capabilities that fit the existing architecture**. Examples:
  - a delete operation for an entity that already has list, read and create (`crud-gap`);
  - a filter on a list endpoint (`list-filter`);
  - a per-owner uniqueness rule (`uniqueness-rule`);
  - a CSV export (`csv-export`);
  - a child-collection endpoint.
- Each candidate has:
  - components with evidence;
  - a Change Impact Graph;
  - acceptance criteria;
  - risks (for example, dependents that must cascade);
  - a transparent feasibility score;
  - a status: selected, reserve, suppressed or rejected, with a rule id for each rejection.

**Task generation (Phase 4)**, per candidate:

1. **Reproducible start.**
   - Two clean clones of the pinned commit must give identical trees.
   - An environment **profile** is detected from the repository's own files: the Maven wrapper, a uv workspace,
     or a uv sub-project (Phase 7).
   - The dependency image is built from lockfiles only. This is the only networked step.
2. **Module A: specification.**
   - Contents: problem, interface, requirements, acceptance criteria, non-functional constraints, edge cases,
     out of scope, preserved behaviour, and decisions with their basis.
   - It is checked for vague wording, unresolved placeholders, untested acceptance criteria, unresolved Phase 3
     open choices, and *implementation leakage*: the spec must not name internal symbols the reference adds.
3. **Module B: reference implementation.** An **adapter** turns the candidate into anchored text edits. Each edit
   must match its anchor exactly the expected number of times, or the adapter declines. The repository's own
   formatter then runs in a container.
4. **Module C: tests.** These are black-box tests in the repository's own framework and style (pytest +
   TestClient, or JUnit 5 + MockMvc). They reuse the repository's fixtures and helpers. Every acceptance
   criterion maps to named tests.
5. **Module D: semantic defects.** The adapter also writes plausible wrong implementations (for example "never
   committed", "ownership check removed", "wrong status code"). These are added to the operator mutants.

**Adapters do not assume more than they can check.**
- *Layout-specific adapters* encode one project family:
  - `fastapi_sqlmodel`, the FastAPI full-stack template;
  - `spring_mvc`, Spring Boot 4 MVC + JPA with H2 seed data.
- `fastapi_layered` (Phase 7) is *layout-independent*. It derives the new delete handler from the entity's
  existing read handler, found through Phase 3 evidence. It keeps the same lookup, the same ownership rule and
  the same 404, and follows the router's existing status-code convention. Its tests reuse the related test
  file's own fixture that creates the entity.
- Every precondition an adapter needs is checked first. It declines with a reason when a precondition fails, for
  example a dependent with no declared cascade, or delete endpoints that disagree on the status code.

---

## 4. Validation methodology

Details: [docs/tasks/README.md](../tasks/README.md#validation-pipeline-module-d),
[quality gate](../tasks/README.md#quality-gate-module-e), [docs/harbor/README.md](../harbor/README.md#validation-pipeline),
[docs/evaluation/README.md](../evaluation/README.md).

**In the ForgeBench sandbox (Phase 4, Module D).** Every run is a fresh container with no network, or an internal
network that holds only Postgres.

| Run | Purpose |
|---|---|
| Base suite on the starting commit (cached per commit and image) | The starting point is green. Its passing tests become the pass-to-pass set. |
| Feature tests on the starting code | Every new test must fail (fail-to-pass). A base pass is allowed only with a written justification, e.g. "guards preserved behaviour". |
| Full suite on reference + tests | The reference passes every feature test, and **no** pass-to-pass test regresses. |
| Two reruns of the feature tests | Determinism (flakiness check). |
| Lint with the repository's own tools | Conventions: ruff, or spring-javaformat + checkstyle. |
| Mutants: operator mutants on the added lines + semantic defects, in parallel (≤ 2 workers) | The tests must detect wrong implementations. |

**Quality gate (Module E).** Thresholds were fixed in Phase 4 and left unchanged since (Phase 4.5 decision D6).
A package is `accepted` only if every check passes:
- the spec is unambiguous;
- the start is reproducible;
- the base suite is green;
- the reference passes;
- there are no regressions;
- fail-to-pass holds: at least 2 feature tests fail on the starting code and pass on the reference;
- the tests are deterministic;
- conventions are followed;
- the patch scope is correct (the reference touches source only and the tests touch tests only, with no
  dependency changes);
- the tests detect defects: mutation score ≥ 0.75 over at least 6 valid mutants (mutants killed only by a
  timeout count as survivors), and every valid semantic defect killed.

Otherwise the package is `rejected`, and the failed checks are listed.

**In Harbor (Phase 5).** The exported task is validated *by Harbor itself*:
- `harbor lint` (all rules);
- the oracle agent must score reward 1;
- the nop agent must score reward 0;
- each recorded killed mutant, packaged as a negative solution, must score reward 0.

The tests are hidden from the agent and live in a separate verifier image. Any changes the agent makes to existing
tests are discarded before grading.

**In evaluation (Phase 6).**
- Each agent and each task is run in repeated trials.
- Success is reported as Wilson intervals and pass@k.
- Infrastructure failures are separated from agent failures with Harbor's `reward_valid`.
- Difficulty is calibrated with confidence intervals and a minimum sample size.
- A feedback loop flags tasks as invalid, needs-stronger-tests, too-easy or too-hard, non-distinguishing,
  ambiguous, flaky or infrastructure.
