# System architecture

## Current Click workflow

![Pinned source, ForgeBench CLI, Harbor trials and captured evidence](assets/forgebench-architecture.svg)

The Click 8.5.1 workflow uses Harbor 0.25.0. Its reference, no-op and scripted-control results are captured evidence; the CLI drives generation and validation, while the local view reads a saved audit. The tested Click verifier runs submitted application code and pytest in the same environment; it is not evidence of an independently protected grader for arbitrary submissions. See the [current README](../../README.md) and [release scope](release-scope.md).

## Historical Phase 7 architecture

The section below preserves the earlier Phase 7 description and its Harbor 0.27 context. It is historical documentation, not a claim that the stronger isolation wording below was independently verified for the current Click release.

ForgeBench turns an existing software repository into **verified feature-development tasks** and evaluates agents
on them through **Harbor 0.27**. It is one Python package (`forgebench`, Python 3.13) with one command-line entry
point. Every stage reads the previous stage's versioned output and writes its own.

```mermaid
flowchart LR
    R[(git repository<br/>URL + commit)] --> I
    subgraph host["Host: git + docker only, no repository code"]
      I["1 Repository intelligence<br/>forgebench intel"] -->|manifest.json + artifacts| D
      D["2 Feature discovery<br/>forgebench discover"] -->|features.json| G
      G["3-6 Task generation<br/>forgebench task generate"] -->|task package| X
      X["7 Harbor export<br/>forgebench harbor export"] -->|Harbor task dir| V
      V["Harbor validation<br/>forgebench harbor validate"] --> E
      E["8 Agent evaluation<br/>forgebench eval run"] -->|results.sqlite| B
      B["Reports<br/>eval report / bench report"]
    end
    G -.->|"sandboxed runs: docker --network none<br/>or --internal + Postgres"| S[(dependency image<br/>from lockfiles)]
    V -.-> H[(Harbor 0.27<br/>agent + verifier images)]
    E -.-> H
```

| Stage | Command | Package | Output (versioned) | Executes repository code? |
|---|---|---|---|---|
| Repository input | `intel analyze <url> --ref <sha>` | `forgebench.intel` | clone at the pinned commit; `manifest.json` (schema 1.0.0) bound to commit + snapshot id | no |
| Repository intelligence | same | `intel` (Tree-sitter adapters for Python, JS/TS, Java) | symbols, imports, call graph, endpoints, ORM models, migrations, tests, frameworks, with evidence per fact | no |
| Feature discovery | `discover run` | `forgebench.discover` | `features.json` (schema 1.0.0): candidates with components, impact graph, acceptance criteria, scores, status | no |
| Task specification | `task generate` | `tasks.spec` (Module A) | `spec.md` + `task.json.spec`, checked for ambiguity, traceability and leakage | no |
| Reference implementation | same | `tasks.adapters.*`, `tasks.edits` (Module B) | `reference.patch`, anchored edits, repository formatter applied in a container | formatter only, in a container |
| Test generation | same | `tasks.adapters.*` (Module C) | `tests.patch` + test files, native framework (pytest / JUnit 5) | no |
| Test quality validation | same | `tasks.validate`, `tasks.mutation`, `tasks.gate` (Modules D, E) | base, fail-to-pass, full-suite, rerun and mutant runs; `validation/report.json`, `mutants.json`; verdict | **yes, sandboxed only** |
| Harbor export | `harbor export` | `forgebench.harbor.exporter`, `environment` | Harbor task: `task.toml`, `instruction.md`, agent/verifier Dockerfiles, compose sidecars, hidden tests, oracle | no |
| Harbor validation | `harbor validate` | `harbor.oracle` | `harbor lint`, oracle reward 1, nop reward 0, negatives reward 0, in Harbor itself | in Harbor containers |
| Agent evaluation | `eval run` | `forgebench.evaluation` | Harbor jobs, SQLite results, metrics, calibration, failure analysis, feedback | in Harbor containers |
| Dataset report | `bench report` | `forgebench.benchmark` | funnel, validity, mutation, Harbor validity, diversity, agent success | no |

## Design principles

1. **Evidence over inference.** Every extracted fact carries `file`, `lines`, `method`, `confidence` and `basis`
   (`observed` or `inferred`). Discovery, generation and the specification cite these facts. A generator that
   cannot anchor an edit to text in the starting tree declines instead of guessing.
2. **Deterministic and LLM-free.** Phases 2–5 are rule-based (Phase 4.5 decision D2). The same inputs give
   byte-identical manifests and feature files, and the same task verdicts. Agents are the only place a model
   could be used, and that requires an explicit two-key policy gate (`[policy] allow_model_calls` **and**
   `FORGEBENCH_ALLOW_MODEL_CALLS=1`).
3. **Never trust, always run.** A task is accepted only after real runs in an isolated container show that:
   - the existing suite is green on the starting commit;
   - the new tests fail there;
   - the reference passes every test;
   - no existing test regresses;
   - the tests kill recorded mutants and hand-written semantic defects.
4. **Isolation by construction.** The host runs only `git` and `docker`. Repository code runs in containers with
   `--network none` (or an `--internal` network that holds only declared services such as Postgres),
   `no-new-privileges`, and memory, CPU and pid limits. The network is used only at image build, from lockfiles.
5. **Reject, don't export.** Each candidate ends in one of three recorded verdicts: `declined` (no generator,
   profile or anchor), `rejected` (the gate failed) or `accepted`. Only `accepted` packages that pass an
   integrity check are exported.
6. **Harbor does the execution.** ForgeBench does not reimplement trials, retries, timeouts or pass@k. It writes
   Harbor `JobConfig`s, reads Harbor's result files, and uses Harbor's own error policy (`reward_valid`) to
   separate infrastructure failures from agent failures.

## Data contracts

| Artefact | Schema | Bound to |
|---|---|---|
| `manifest.json` + `artifacts/*.jsonl` | `forgebench.intel-manifest` 1.0.0 | commit, snapshot id, sha256 of every artefact |
| `features.json` | `forgebench.feature-candidates` 1.0.0 | commit, snapshot id, manifest sha256 |
| `task.json` (package) | `forgebench.task` (see `tasks/schemas/task.schema.json`) | commit, tree hash, manifest + features sha256, image id, base-image digests, file sha256s |
| Harbor task `forgebench.json` | provenance block | package checksum, verdict, mutation score |
| `results.sqlite` | `DB_SCHEMA_VERSION` 1 | Harbor trial ids, task checksum, agent + model, ForgeBench commit + source digest |

## Extension points

- **Language/framework coverage at the intelligence level:** a Tree-sitter adapter (`intel/adapters`).
- **New environments:** a profile in `tasks/profiles.py` (today: Maven wrapper, uv workspace, uv sub-project).
- **New task patterns or frameworks:** an adapter module in `tasks/adapters/` exporting `applies()` and
  `PATTERNS`. Adapters are tried in order, and every decline is recorded with its reason.
  - Today: `fastapi_sqlmodel` (template layout, 4 patterns), `spring_mvc` (3 patterns), and `fastapi_layered`
    (any APIRouter + SQLModel layout, crud-gap delete).
- **New agents:** any Harbor agent by name, or `import_path`. The free control agents are in
  `evaluation/control_agents.py`.

## Code map

```
src/forgebench/
  cli.py                 one entry point: intel | discover | task | harbor | eval | bench
  intel/                 Phase 2: ingest, Tree-sitter adapters, graphs, manifest, validation
  discover/              Phase 3: domain model, patterns, impact graph, scoring, selection
  tasks/                 Phase 4: workspace, profiles, sandbox, adapters, edits, spec, validate, mutation, gate, package
  harbor/                Phase 5: exporter, environment generator, oracle/nop/negative validation
  evaluation/            Phase 6: orchestrator, store, metrics, calibration, failures, feedback, reports, control agents
  benchmark/             Phase 7: dataset and benchmark quality report
scripts/demo.py          end-to-end demonstration driver
```
