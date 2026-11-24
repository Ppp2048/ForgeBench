# ForgeBench Repository Intelligence Engine (`forgebench-intel` 0.1.0)

The engine turns a git URL or a local path into a **versioned, machine-readable Repository
Intelligence Manifest**, pinned to one commit. Every important fact in it carries evidence:
file, line range, extraction method, confidence, and whether it was **observed** in the source
or **inferred** by a rule.

The engine is fully deterministic:
- It makes no LLM calls.
- It never executes repository code.
- The same input commit always produces byte-identical output.

AI interpretation, such as the architecture skills, is meant to run on top of the manifest. It
is not part of extraction.

| Document | Contents |
|---|---|
| this file | Quick start, CLI, pipeline design, safety, incremental indexing, determinism |
| [manifest.md](manifest.md) | Manifest and artifact schemas, evidence model, what each artifact holds |
| [language-support.md](language-support.md) | Support matrix, framework coverage, call resolution rules and confidence |
| [validation.md](validation.md) | Validation on 4 real repositories: what was checked and the results |
| [../adr/0001-tree-sitter-primary-extractor.md](../adr/0001-tree-sitter-primary-extractor.md) | Why Tree-sitter adapters replaced codegraph as the primary extractor (deviation from PAD-1) |

Reports for the validated repositories are in [validation/](validation/). Each has a
`manifest.json`, a `report.md` and a `spot_check.json`.

## Quick start

```powershell
cd D:\sideproject\ForgeBench
uv venv --python 3.13 .venv; uv pip install -e ".[dev]" --python .venv\Scripts\python.exe
.venv\Scripts\forgebench.exe intel analyze https://github.com/spring-projects/spring-petclinic.git --ref 500158f732419217507c7656904b8e6aa1bcc0d6 --out out\petclinic --cache-dir cache --validate
```

## CLI

```
forgebench intel analyze <git-url | local-path>
        [--ref BRANCH|TAG|SHA]     analyse this ref (local repos are then cloned into the workdir)
        [--out DIR]                output directory (default: ./intel-out)
        [--shallow]                depth-1 clone (migration git dates are then not reported)
        [--submodules]             fetch submodules to record their state (never analysed with the parent)
        [--exclude PATTERN]...     extra gitignore-style excludes (repeatable)
        [--no-default-excludes]    drop the built-in excludes (node_modules/, dist/, build/, vendor/, ...)
        [--max-file-bytes N]       skip larger files (default 1 MB)
        [--cache-dir DIR]          content-addressed parse cache shared across runs and repositories
        [--workdir DIR]            where clones go (default: <out>/_work)
        [--validate]               validate the written output against the schemas
        [--quiet]

forgebench intel validate <out>     schema, sha256, commit/snapshot binding, evidence records
forgebench intel query <out> symbol|callers|callees|endpoints|tests-for <text>
```

`query` is a convenience reader over the artifacts. Example from the fastapi template:

```
> forgebench intel query out/fastapi-template tests-for crud.py
high   backend/tests/api/routes/test_login.py#test_reset_password
high   backend/tests/api/routes/test_users.py#test_create_user_existing_username
...
```

### Output layout

```
<out>/manifest.json        entry point: repository, commit, languages, summary, artifact index (sha256 each)
<out>/artifacts/*.json     11 artifacts, each an envelope {schema, schema_version, commit, snapshot_id, data}
<out>/report.md            deterministic human-readable summary rendered from the manifest + artifacts
<out>/run.json             timings and cache statistics (NOT deterministic, deliberately outside the manifest)
```

## Pipeline

```
ingest ──► parse (adapters, cached per file) ──► detect (manifests/lockfiles/configs)
                │
                ▼
          RepoIndex (cross-file name resolution: modules, exports, re-exports, tsconfig paths, Java packages)
                │
                ▼
          callgraph ──► dependencies ──► api ──► database ──► tests ──► architecture
                                                                         │
                                       manifest + artifacts + report ◄───┘
```

| Layer | Module | Responsibility |
|---|---|---|
| Ingestion | `intel/ingest.py` | Clone or open; pin the SHA; list files; apply excludes; detect binaries; compute snapshot id |
| Adapters | `intel/adapters/{python,javascript,java}.py` | Per-file **pure** facts: symbols, imports, exports, calls, refs, annotations. No cross-file knowledge, so results can be cached by content hash |
| Detection | `intel/detect.py` | Languages, manifests (pyproject, setup.cfg, setup.py via `ast`, requirements, Pipfile, package.json, pom.xml, build.gradle), lockfiles, frameworks, build tools, test frameworks, config files |
| Index | `intel/index.py` | Module naming, import resolution, export lookup (star imports, `__all__`, `export … from`), tsconfig `paths`, workspace packages, Java packages and wildcard imports |
| Call graph | `intel/callgraph.py` | Caller → callee edges with a resolution rule and confidence; external calls; unresolved calls with a reason; inheritance and overrides |
| Dependencies | `intel/deps.py` | File, module and package graphs; external inventory matched to declared dependencies; cycles (Tarjan SCC) with an example path |
| API | `intel/apis.py` | FastAPI, Flask, Django, Express-style routers, NestJS, Next.js, Spring MVC, JAX-RS; mounts and prefixes; request and response models; auth evidence; gRPC, GraphQL and OpenAPI files; outbound HTTP clients |
| Database | `intel/database.py` | SQLModel, SQLAlchemy, Django ORM, JPA, TypeORM, Mongoose, Prisma, SQL DDL; relationships; migrations (alembic, Django, Flyway, Liquibase, Prisma, timestamped) with git add dates |
| Tests | `intel/testing.py` | Test files, cases (including inherited unittest methods), suites, fixtures, factories, levels, inferred commands, coverage files, static test reach |
| Architecture | `intel/architecture.py` | Layer per file, layer dependency matrix, subsystems, entry points, component roles, external integrations, infrastructure |
| Output | `intel/pipeline.py`, `report.py`, `validate.py`, `schemas/` | Envelopes, manifest, report, schema validation |

Parsers and interpretation are kept separate. Adapters only report what the syntax tree contains.
Every rule that turns syntax into meaning lives in the analysis layers, and that includes
"this decorator is a route" and "this file is the service layer". All such rules mark their
output with `basis: inferred` unless the fact is literally present, such as a route path string
or a `@Table(name=…)` value.

## Safety: no repository code is executed

- Git runs with hooks disabled (`core.hooksPath` set to the null device), `core.fsmonitor=false`,
  `protocol.ext.allow=never`, no terminal prompts, and `GIT_LFS_SKIP_SMUDGE=1`.
- `setup.py` is read with Python's `ast` and never imported. `package.json` scripts, Makefiles,
  tox, nox, gradle and maven files are parsed as text.
- Test commands are **inferred** and recorded; they are never run.
- Environment templates (`.env.example` and similar) are listed by path only; their contents
  are not read.
- Submodules are recorded as path, URL and pinned gitlink, and are never analysed as part of the
  parent. Symlinks and gitlinks are skipped.
- Credentials in remote URLs are redacted before anything is written.
- `manifest.analysis_options.executes_repository_code` is always `false`, and an integration test
  asserts it.

## Incremental indexing

`parse_files` keys each file's facts by `sha256(engine version | adapter name | adapter version |
language | file bytes)` and stores them in `--cache-dir`. The cache is content-addressed:
- A rerun on a new commit re-parses only the files whose bytes changed.
- The same cache can be shared across repositories.
- Bumping an adapter's `version` invalidates only that adapter's entries.

Cross-file stages (index, call graph, analyses) are recomputed every run. They are cheap next to
parsing: about 1–3 s on the validated repositories.

Measured: a re-run of the fastapi template got 152/152 files from cache, and its manifest and
all 11 artifacts were byte-identical to the uncached run.

## Determinism

- JSON is written with sorted keys and fixed indentation.
- Every list is sorted by a stable key.
- Symbol ids are `path#qualname`, with `~N` added for redefinitions.
- No timestamps, absolute paths or timings go into `manifest.json` or the artifacts; those are
  in `run.json`.
- `snapshot_id` is `sha256` over the sorted `(path, blob-id)` pairs of the analysed files. A
  dirty or non-git tree therefore still gets a content-derived id.

Verified on more-itertools (uncached) and the fastapi template (cached): two runs produced
byte-identical manifests and artifacts. The unit suite also checks this on a synthetic repository.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```

39 tests:
- adapter unit tests for Python, TypeScript, JavaScript, TSX and Java, including malformed files;
- graph, path and package utilities;
- end-to-end runs on a generated polyglot git repository (Python + TypeScript + Java). These
  assert specific symbols, edges and confidences, endpoints with prefixes and auth, ORM tables,
  migrations, tests and fixtures, entry points, layers, excludes, `--ref`, plain directories,
  schema validation, tamper detection, determinism and cache hits.

The real-repository checks are in `scripts/spot_check.py` and are documented in
[validation.md](validation.md).

## Known limitations

These are also written into every manifest's `limitations` field.

- All call edges are inferred from syntax (`evidence_type: static-syntactic`). None is compiler-
  or type-checker-confirmed.
- Python and JS/TS receivers of unknown type resolve only by unique name (`low`) or stay
  unresolved with a reason. Most unresolved calls are in UI code (React) and on objects returned
  from calls.
- Java overloads are not selected by argument types; they resolve with `medium` confidence.
- For TypeScript, tsconfig `paths`/`baseUrl` are read, but `extends` chains and project
  references are not followed.
- Dynamic imports with non-literal specifiers, reflection, DI container wiring and metaprogramming
  are not resolved.
- Conditional registration is reported as unconditional; the condition is not recorded. Example:
  a router mounted only under `if settings.ENV == "development"`.
- API and ORM detection covers only the frameworks listed in
  [language-support.md](language-support.md).
- Layers, roles and subsystems are heuristic (`inferred`). They are input for interpretation, not
  verified architecture.
- Locked versions from `pnpm-lock.yaml` and Gradle lockfiles are not parsed.
- Test-framework detection in the `tech` artifact comes from **declared** dependencies. Frameworks
  that arrive only transitively appear in `tests.frameworks_in_use` (observed in code), not in
  `tech.test_frameworks`. Example: JUnit 5 through `spring-boot-starter-test`.
- Parametrised and dynamic tests (`test.each`, `@ParameterizedTest`, `subTest`) count as one case
  per definition, not one per generated instance.
