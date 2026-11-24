# Repository Intelligence Manifest: schema `forgebench.repo-intel.manifest` 1.0.0

Machine-readable schemas, both JSON Schema draft 2020-12, are packaged with the engine:
- `src/forgebench/intel/schemas/manifest.schema.json` (strict, with `additionalProperties: false` at
  the top level);
- `src/forgebench/intel/schemas/artifact.schema.json`, which covers the envelope, the evidence
  record and the required `data` keys for each artifact.

`forgebench intel validate <out>` checks all of the following:
- the manifest against its schema;
- for each artifact listed: the file exists, its sha256 and byte count match the manifest, the
  envelope is valid, `commit` and `snapshot_id` equal the manifest's, and the required data keys
  are present;
- **every** evidence record in every artifact against the evidence schema.

## Versioning

| Field | Meaning |
|---|---|
| `schema_version` (manifest and each envelope) | SemVer of the output format. Breaking: a field is removed or renamed, or its meaning changes (major). Additive: new fields or artifacts (minor). |
| `engine.version`, `engine.adapters[].version`, `engine.adapters[].grammar`, `engine.runtime` | Which extractor, Tree-sitter grammar and Tree-sitter runtime versions produced the facts. Adapter versions also take part in the parse cache key. |
| `repository.commit`, `repository.snapshot_id` | The exact input. `snapshot_id` = sha256 over the sorted `(path, blob)` pairs of analysed files. For a dirty tree or a non-git directory, the blob is replaced by a `sha256:` content hash. |

## Manifest fields

| Field | Contents |
|---|---|
| `engine` | name, version, `runtime` (Tree-sitter runtime version), `adapters[]` (name, version, extensions, grammar versions) |
| `repository` | `source` (credentials redacted), `source_kind` (`remote`, `local-git`, `local-dir`), `remote_url`, `ref_requested`, `branch`, `commit`, `commit_meta` (author, dates, subject), `is_shallow`, `working_tree_dirty`, `dirty_files`, `submodules[]` (path, url, pinned commit), `snapshot_id` |
| `analysis_options` | excludes, `max_file_bytes`, shallow and submodules flags, `executes_repository_code: false` |
| `languages[]` | name, files, bytes, share, `support` (`full` = an adapter extracts structure; `detected` = counted only), adapter |
| `summary` | headline counts: files, symbols, imports, call edges, endpoints, ORM models, test cases, frameworks, test frameworks, package managers |
| `artifacts[]` | name, path, schema, schema_version, sha256, bytes, records |
| `evidence_model` | definition of the evidence record (below) |
| `limitations[]` | known limitations of this engine version, written into every manifest |

## Artifact envelope

```json
{"schema": "forgebench.repo-intel.<name>", "schema_version": "1.0.0",
 "commit": "<40-hex or null>", "snapshot_id": "<64-hex>", "data": { ... }}
```

The envelope's `commit` binds every evidence record inside it to that commit. Evidence records
therefore do not repeat the commit.

## Evidence record

```json
{"file": "backend/app/api/routes/items.py", "lines": [17, 41], "method": "decorator:router.get",
 "confidence": "high", "basis": "observed", "note": "optional free text"}
```

| Field | Meaning |
|---|---|
| `file`, `lines` | Repo-relative POSIX path, and an inclusive 1-based `[start, end]` range. `lines` is `null` for whole-file facts (e.g. "config file present"). `file` is `null` only for repository-level inferences (e.g. "a unittest TestCase was found, so `python -m unittest discover` is a candidate command"). |
| `method` | How the fact was obtained, e.g. `parse:pyproject.toml`, `decorator:router.get`, `orm-rule:SQLAlchemy`, `middleware:forRoutes`, `inherited-test-method`, `path-rule`, `config-file-present` |
| `confidence` | `high`: direct syntactic match or exact binding. `medium`: depends on a type or structural assumption. `low`: name heuristics only. |
| `basis` | `observed`: the fact is literally in the source (a route string, a declared dependency, a class). `inferred`: a rule interpreted the source (a layer, a call edge, a test level, an auth requirement drawn from a dependency name). |

Call-graph edges additionally carry `evidence_type: "static-syntactic"`, and are always
`basis: inferred`. No edge is presented as compiler-confirmed.

## Artifacts

| Artifact | `data` keys | Contents |
|---|---|---|
| `files` | `files` | Every analysable file: path, bytes, git blob, language, adapter, parsed flag, LOC, content sha256, parse-error count, module, package |
| `tech` | `languages`, `manifests`, `lockfiles`, `package_managers`, `dependencies`, `workspace_packages`, `frameworks`, `build_tools`, `test_frameworks`, `config_files`, `scripts`, `entry_declarations` | Declared dependencies (ecosystem, name, spec, scope, manifest, line); locked versions where parsed; frameworks and versions; build tools; scripts; declared entry points (console scripts, `bin`, `main`) |
| `symbols` | `symbols`, `exports` | Per symbol: `id` (`path#qualname`), kind, name, qualname, lines, visibility, parent, signature, params, return type, decorators or annotations (with literal args), bases and implements, docstring. Kinds: module-level `class`, `interface`, `enum`, `record`, `annotation`, `type_alias`, `function`, `method`, `constructor`, `field`, `attribute`, `variable` |
| `references` | `imports`, `references` | Each import resolved to a file, symbol or external package; identifier references resolved to symbol ids where possible |
| `dependencies` | `file_graph`, `module_graph`, `package_graph`, `external_inventory`, `declared_not_imported`, `unresolved_imports`, `cycles`, `stats` | Graphs with edge line evidence. External packages matched to declared dependencies. File and module cycles (Tarjan SCC) with members and an example cycle path |
| `callgraph` | `edges`, `external`, `unresolved`, `inheritance`, `overrides`, `stats` | Edge = caller, callee, lines, `resolution` rule, confidence, basis, evidence_type. External calls grouped by package. Unresolved calls with a `reason`. Class extends/implements with a resolved target or `null`. Method overrides. |
| `architecture` | `file_layers`, `layers`, `layer_dependencies`, `suspicious_layer_dependencies`, `subsystems`, `entry_points`, `component_roles`, `external_integrations`, `infrastructure` | Heuristic layer per file with the rule that assigned it. Layer-to-layer dependency counts. Entry points (main guards, app objects, `listen`, `@SpringBootApplication`, Nest bootstrap, declared scripts), with `in_test_code` set when they are found in test code. Roles (controller, service, repository, entity, …). Integrations by category. Dockerfiles, compose services, CI, IaC, env templates. |
| `api` | `endpoints`, `mounts`, `rpc_services`, `graphql_operations`, `openapi_documents`, `http_client_calls`, `stats` | Endpoint = methods, full path (with mount and global prefixes), `path_complete`, path params, handler symbol, request models, response model, `auth.required` (true or null) with `auth.evidence`, `auth.documented` (docs-only decorators), evidence |
| `database` | `models`, `relationships`, `tables`, `ddl_tables`, `migrations`, `stats` | ORM models with table name and how it was found, fields (column type, PK, FK, nullable), relationships (kind, target, back-reference), tables, SQL DDL tables, migration sets with order basis and the git commit and date each was added |
| `tests` | `test_files`, `suites`, `test_cases`, `fixtures`, `factories`, `frameworks_in_use`, `commands`, `coverage`, `static_test_reach`, `stats` | Cases with framework, level (unit, integration, e2e) and its basis, markers, `inherited_from` for methods inherited from mixins or base test classes. Fixtures with scope, autouse and shared flags. Inferred run commands with cwd and evidence. Coverage data and config files. Non-test symbols each test calls directly. |
| `diagnostics` | `parse_errors`, `adapter_failures`, `manifest_warnings`, `skipped_files`, `skipped_by_reason`, `unsupported_languages` | Everything that was not, or not fully, analysed, and why |

## Stability notes for consumers

- Symbol ids are stable for a given commit and path. A rename or move changes the id.
- A redefinition in the same scope gets `~2`, `~3`, … appended in source order (e.g. conditional
  definitions).
- `module` uses the language's own naming: Python dotted modules, Java `package.Class`, JS/TS
  extension-less paths.
- Consumers should rely on `confidence` and `basis`, not on the presence of an edge. A missing
  edge is not evidence that no call exists; check `callgraph.unresolved` for the reason.
