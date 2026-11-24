# Repository intelligence report

- Source: `D:/sideproject/tool-builds/phase15/repos/more-itertools` (local-git)
- Commit: `e3f79f4fde5f7c107f70a20730b17240a05ba99b` (2026-11-19T09:27:32-06:00)
- Shallow clone: False; dirty working tree: False
- Engine: forgebench-intel 0.1.0, manifest schema 1.0.0

Generated deterministically from `manifest.json` and `artifacts/`. Every number below is a count of extracted facts; see the artifacts for evidence (file, lines, method, confidence, basis).

## Languages

| Language | Files | Bytes | Share | Support |
|---|---|---|---|---|
| Python | 10 | 601954 | 99.9% | full |
| CSS | 1 | 451 | 0.1% | detected |

## Summary

| Metric | Value |
|---|---|
| files_in_snapshot | 39 |
| files_analysable | 39 |
| files_parsed | 10 |
| files_with_parse_errors | 0 |
| adapter_failures | 0 |
| files_skipped | 0 |
| symbols | 1738 |
| imports | 231 |
| call_edges | 975 |
| endpoints | 0 |
| orm_models | 0 |
| test_cases | 772 |
| frameworks |  |
| test_frameworks | coverage.py, tox |
| package_managers | pip |

## Call graph

5977 call sites: 1265 resolved inside the repo (975 unique edges), 2164 to external packages, 2548 unresolved.

| Resolution rule | Edges |
|---|---|
| class-attribute | 2 |
| import-binding | 15 |
| lexical-scope | 43 |
| module-attribute | 795 |
| same-file | 75 |
| self-method | 42 |
| unique-name | 3 |

| Unresolved reason | Call sites |
|---|---|
| ambiguous-method | 55 |
| ambiguous-name | 11 |
| builtin | 1617 |
| call-of-parameter | 49 |
| dynamic-callee | 7 |
| member-not-found-on-self | 13 |
| not-found | 21 |
| unknown-receiver | 156 |

## Dependencies

8 file edges, 2 module edges, 1 external packages, 32 stdlib modules; cycles: 0 file-level, 0 module-level.


## Tests

2 test files, 772 test cases, 0 fixtures, 0 factories/helpers; levels {'unit': 772}.

| Inferred command (not executed) | cwd | Framework | Confidence |
|---|---|---|---|
| make test | . | make | medium |
| pytest | . | pytest | medium |
| tox | . | tox | medium |

## Architecture (rule-based, inferred)

| Layer | Files |
|---|---|
| config | 1 |
| test | 3 |
| unclassified | 6 |

| Subsystem | Files | LOC | Endpoints | Models | Main layers |
|---|---|---|---|---|---|
| python:docs | 1 | 286 | 0 | 0 | config:1 |
| python:more_itertools | 6 | 8546 | 0 | 0 | unclassified:6 |
| tests | 3 | 9258 | 0 | 0 | test:3 |


## Diagnostics

- Files with parse errors: 0
- Adapter failures: 0
- Skipped files by reason: {}
- Languages detected but not structurally analysed: CSS

## Limitations

- All call-graph edges are inferred from syntax (evidence_type 'static-syntactic'); none is compiler- or type-checker-confirmed.
- Python and JavaScript receivers of unknown type are resolved only by unique name (confidence 'low') or left unresolved.
- Java overload selection by argument types is not performed; overloads resolve to the first declaration with confidence 'medium'.
- TypeScript path aliases are read from tsconfig/jsconfig 'paths' and 'baseUrl' only; project references and 'extends' chains are not followed.
- Dynamic imports with non-literal specifiers, reflection, dependency injection wiring and metaprogramming are not resolved.
- Conditional registration (e.g. a router mounted only inside an 'if settings.ENV == ...' block) is reported as unconditional; the condition is not recorded.
- Framework detection for APIs and ORMs is rule-based for the frameworks listed in the documentation; other frameworks are not detected.
- Layer, role and subsystem assignments are heuristic (basis 'inferred') and are meant for interpretation, not as verified architecture.
- pnpm-lock.yaml and Gradle lockfiles are detected but locked versions are not parsed.
- Test commands are inferred from configuration and never executed during discovery.
- Submodule contents are never mixed into the parent analysis; they are listed with their pinned commit.
