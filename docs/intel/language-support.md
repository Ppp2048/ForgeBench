# Language and framework support

## Support levels

| Level | Meaning | Languages |
|---|---|---|
| **full** | A Tree-sitter adapter extracts symbols, imports and exports, calls and references, and the analysis layers apply. "Full" does **not** mean type-checked: see the matrix for the parts that are partial. | Python (`.py`, `.pyi`), TypeScript (`.ts`, `.mts`, `.cts`, `.tsx`), JavaScript (`.js`, `.mjs`, `.cjs`, `.jsx`), Java (`.java`) |
| **detected** | Counted in `languages` (files, bytes, share) and listed in `diagnostics.unsupported_languages`. No structure is extracted. | Go, Rust, C, C++, C#, Kotlin, Scala, Ruby, PHP, Swift, Objective-C, Dart, Lua, R, Julia, Elixir, Erlang, Haskell, Clojure, Groovy, Shell, PowerShell, SQL, Vue, Svelte, HTML, CSS/SCSS/Less, Protocol Buffers, GraphQL, HCL, Cython, Jupyter |

A few "detected" formats still feed specific analyses through text rules, not through an adapter:
- `.proto` gives `api.rpc_services`;
- `.graphql`/`.gql` gives `api.graphql_operations`;
- `.sql` `CREATE TABLE` gives `database.ddl_tables`;
- `schema.prisma` gives Prisma models;
- OpenAPI and Swagger files are listed in `api.openapi_documents`.

Every manifest reports the level per language, so a consumer can always tell how far the analysis
of a repository goes.

## Feature matrix

✔ = supported · ◐ = partial (see note) · ✘ = not supported

| Capability | Python | TypeScript / JavaScript | Java |
|---|---|---|---|
| Classes, functions, methods, fields | ✔ | ✔ (arrow functions and function expressions bound to names included) | ✔ (classes, records, enums, annotation types, constructors) |
| Interfaces and types | ✔ `Protocol`/`ABC` bases give `interface`; `TypeAlias` / `type X =` | ✔ interfaces, type aliases, enums | ✔ interfaces, enums, records |
| Visibility | ◐ naming convention (`_x` private, `__x` name-mangled) | ✔ `private`/`protected`/`#x` for members; `exported` for module level | ✔ modifiers, with package-private as default |
| Imports and exports | ✔ absolute, relative, star (honours `__all__`), re-exports | ✔ ESM, CommonJS (`require`, `module.exports`, `exports.x`), dynamic `import()` with literal specifiers, `export … from`, tsconfig `paths`/`baseUrl`, workspace packages | ✔ single-type, wildcard and static imports; same-package types |
| Decorators and annotations | ✔ with literal args and kwargs | ✔ | ✔ |
| Inheritance | ✔ resolved across files | ✔ `extends`/`implements` | ✔ `extends`/`implements` |
| Call graph | ◐ no type inference for local variables; receivers resolved by scope, imports, `self`/`cls`, class attributes | ◐ `this.x` via declared field types and constructor parameter properties; other receivers by imports or unique name | ◐ declared types of params, locals and fields; overloads not chosen by argument types |
| Generics and type parameters | ◐ recorded as text | ◐ recorded as text | ◐ erased to simple names for resolution |
| Parse errors | ✔ reported per file with ranges; the file is still extracted | ✔ | ✔ |

## Call resolution rules and confidence

Every edge carries `resolution`, `confidence`, `basis: "inferred"` and
`evidence_type: "static-syntactic"`.

| Confidence | Resolution rules | Meaning |
|---|---|---|
| high | `lexical-scope`, `same-file`, `import-binding`, `module-attribute`, `class-attribute`, `static-call`, `constructor`, `static-import`, `same-class` | The callee name binds to exactly one definition through scope or import rules |
| medium | `self-method`, `super-method`, `declared-type`, `same-class-overload`, `inherited-method` | Depends on an assumption: no monkey-patching or dynamic subclass dispatch; the declared type is the runtime type; for overloads, the first declaration |
| low | `unique-name` | The receiver type is unknown, but exactly one in-repo method has this name |

Calls not resolved to an in-repo symbol are never dropped silently:
- **external:** the callee is bound to an external package, including methods inherited from an
  external base class such as `self.assertEqual` on `unittest.TestCase`. These go to
  `callgraph.external`, grouped by package.
- **unresolved:** recorded with a `reason`, one of:
  - `builtin`
  - `unknown-receiver`
  - `ambiguous-name`
  - `ambiguous-method`
  - `not-found`
  - `dynamic-callee`
  - `call-of-parameter`
  - `member-not-found-on-self`
  - `module-attribute-not-found`
  - `submodule-object`
  - `imported-name-not-found`
  - `unknown-type`
  - `member-not-found-on-type`

## Framework coverage (rule-based)

| Area | Frameworks |
|---|---|
| HTTP endpoints | FastAPI (routers, `include_router` prefixes, constant prefixes resolved from settings classes), Flask (blueprints), Django (`urls.py`, `include`), Express-style routers (`app.get`, `router.use` mounts), NestJS (controllers, `setGlobalPrefix`), Next.js (app router `route.ts`, `pages/api`), Spring MVC (`@RequestMapping` family), JAX-RS |
| Auth evidence | Dependency or guard names matching auth rules (`Depends(get_current_user)`, `@UseGuards`, `@PreAuthorize`, `@Secured`, `@RolesAllowed`, auth middleware in a route chain), and NestJS `consumer.apply(X).forRoutes(...)` routing. Credential *inputs* (`OAuth2PasswordRequestForm`) are not auth requirements. Swagger decorators (`@ApiBearerAuth`) go to `auth.documented`, not `required`. |
| ORM and models | SQLModel, SQLAlchemy (declarative, `mapped_column`), Django ORM, JPA/Hibernate (`@Entity`, `@MappedSuperclass`, `@Embeddable`), TypeORM, Mongoose, Prisma, SQL DDL |
| Migrations | Alembic (ordered by the `down_revision` chain), Django, Flyway, Liquibase, Prisma, timestamped directories. The commit and date each file was added come from `git log`, and are not available for shallow clones. |
| Tests | pytest (functions, classes, fixtures with scope and autouse, marks, conftest), unittest (including methods inherited from mixins and base test classes), factory_boy; Jest, Vitest, Mocha (`describe`/`it`/`test`, hooks), Playwright, Cypress; JUnit 4/5, TestNG, Spring test annotations |
| Dependency manifests | pyproject (PEP 621, dependency-groups, Poetry), setup.cfg, setup.py (`ast`, not executed), requirements*.txt/.in, Pipfile; package.json (workspaces); pom.xml (properties, parent, dependencyManagement, modules); build.gradle(.kts) by text rules |
| Lockfiles (versions parsed) | uv.lock, poetry.lock, pdm.lock, Pipfile.lock, package-lock.json / npm-shrinkwrap.json, yarn.lock, bun.lock (text). The nearest lockfile in the manifest's directory or an ancestor applies, which covers workspaces. |
| Lockfiles (presence only) | pnpm-lock.yaml, bun.lockb, go.sum, Cargo.lock, Gemfile.lock, composer.lock, gradle.lockfile |

## Adding a language

1. Subclass `intel.adapters.base.Adapter`. Set `name`, `version` and `extensions`, and implement
   `_extract(root, path, facts, ctx)` to fill `symbols`, `imports`, `exports`, `calls`, `refs` and
   `extras`. Use `SymbolTable` for ids.
2. Register it in `intel.adapters.ADAPTERS`, and remove its extensions from `DETECTED_ONLY`.
3. Add module naming and import resolution for the language in `RepoIndex`, and receiver rules in
   `CallGraphBuilder`. Until those exist, its calls resolve only through `same-file` and
   `unique-name`.
4. Add adapter unit tests with a malformed-file case. Bump `version` whenever the output changes,
   which invalidates its cache entries.
