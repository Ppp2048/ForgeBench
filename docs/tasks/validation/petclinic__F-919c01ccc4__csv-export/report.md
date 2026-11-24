# Validation report — petclinic__F-919c01ccc4__csv-export

**Verdict: ACCEPTED**

Feature `F-919c01ccc4` — Export Vets as CSV · repository https://github.com/spring-projects/spring-petclinic.git @ `500158f73241` · adapter `spring-mvc-jpa` · 987.9 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 500158f73241 tree 37586ef83808 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | the reference build finishes within its time limit and all feature tests are collected and pass | build_error=None; timed_out=False; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 3 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | the reference build ran the repository's format and checkstyle validation and passed |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 1.0 over 15 valid mutants (15 killed, 0 survived, 1 invalid, 0 equivalent); semantic defects killed 4/4 |

## Tests

- Fail-to-pass: 3 — `exportIncludesNewlyAddedVets`, `exportsHeaderAndOneRowPerVetInIdOrder`, `quotesCommasQuotesAndLineBreaks`
- Pass on the starting code (justified): none
- Unjustified base passes: none
- Base suite: {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: ['MySqlIntegrationTests', 'PostgresIntegrationTests'])
- Reference + tests full suite: {'total': 80, 'passed': 80, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: the reference build ran the repository's format and checkstyle validation and passed

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | exportsHeaderAndOneRowPerVetInIdOrder | api, feature, integration |
| AC2 | quotesCommasQuotesAndLineBreaks | edge, negative |
| AC3 | exportIncludesNewlyAddedVets | edge, integration |

## Mutation analysis

Score **1.0** = killed 15 / (killed 15 + survived 0). Not counted: 1 invalid, 0 equivalent, 6 over the cap. Semantic defects killed 4/4. Operators with no site in the added lines: BOOL, CALL, INT, NOT, STMT.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S2ee13290 | semantic | semantic:comma-not-quoted | VetController.java:109 | killed | values whose only special character is a comma are not quoted — 1 feature test(s) failed |
| S2620617d | semantic | semantic:newline-not-quoted | VetController.java:109 | killed | line breaks are not quoted — 1 feature test(s) failed |
| S8747b539 | semantic | semantic:no-quoting | VetController.java:110 | killed | values are never quoted (special characters are written as-is) — 1 feature test(s) failed |
| S3f516588 | semantic | semantic:quotes-not-doubled | VetController.java:110 | killed | inner quotes are not doubled — 1 feature test(s) failed |
| M36d0d867 | operator | STR | VetController.java:86 | killed | string literal altered — 3 feature test(s) failed |
| M6528dd88 | operator | STR | VetController.java:90 | killed | string literal altered — 1 feature test(s) failed |
| M4938de46 | operator | STR | VetController.java:97 | killed | string literal altered — 3 feature test(s) failed |
| M01964573 | operator | STR | VetController.java:100 | killed | string literal altered — 3 feature test(s) failed |
| M069977d5 | operator | STR | VetController.java:101 | killed | string literal altered — 3 feature test(s) failed |
| M848a4353 | operator | ROR | VetController.java:106 | killed | == → != — 3 feature test(s) failed |
| M352de4a9 | operator | NEG | VetController.java:106 | killed | negate if condition — 3 feature test(s) failed |
| Mc149dcd5 | operator | STR | VetController.java:109 | killed | string literal altered — 3 feature test(s) failed |
| M23aa565e | operator | STR | VetController.java:109 | killed | string literal altered — 1 feature test(s) failed |
| M404f51fa | operator | LCR | VetController.java:109 | killed | \|\| → && — 1 feature test(s) failed |
| M1cf634b4 | operator | NEG | VetController.java:109 | killed | negate if condition — 3 feature test(s) failed |
| M02cc96ab | operator | AOR | VetController.java:110 | invalid | + → - — does not compile: /work/src/main/java/org/springframework/samples/petclinic/vet/VetController.java:[110,67] bad operand types for binary operator '-' |

## Environment

- Image `forgebench-env-petclinic:a3b7b46f25f9` (sha256:47c759add1e0), built from `environment/Dockerfile`
- Base images: `maven:3.9-eclipse-temurin-17` digest not recorded
- Lockfiles: `pom.xml` 7e61df0a43d538a5; `.mvn/wrapper/maven-wrapper.properties` 488e1b3f2e641779
- Versions: openjdk version "17.0.20.1" 2026-08-18; Apache Maven 3.9.16 (2bdd9fddda4b155ebf8000e807eb73fd829a51d5); /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/bin; /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/boot
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
