# Validation report — petclinic__F-d148210fc1__uniqueness-rule

**Verdict: ACCEPTED**

Feature `F-d148210fc1` — Prevent duplicate Owner telephone · repository https://github.com/spring-projects/spring-petclinic.git @ `500158f73241` · adapter `spring-mvc-jpa` · 1547.5 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 500158f73241 tree 37586ef83808 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | all feature tests are collected and pass on the reference implementation | build_error=None; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 2 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | the reference build ran the repository's format and checkstyle validation |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 0.8125 over 16 valid mutants (13 killed, 3 survived, 0 invalid, 0 equivalent); semantic defects killed 3/3 |

## Tests

- Fail-to-pass: 2 — `creatingOwnerWithTakenTelephoneIsRejected`, `updatingOwnerToAnotherOwnersTelephoneIsRejected`
- Pass on the starting code (justified): `creatingOwnerWithUnusedTelephoneSucceeds` — AC4 guards that unused telephones are still accepted; passes before and after, `updatingOwnerWithOwnTelephoneSucceeds` — AC2 guards that an Owner never clashes with itself; passes before and after
- Unjustified base passes: none
- Base suite: {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: ['MySqlIntegrationTests', 'PostgresIntegrationTests'])
- Reference + tests full suite: {'total': 81, 'passed': 81, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: the reference build ran the repository's format and checkstyle validation

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | creatingOwnerWithTakenTelephoneIsRejected | feature, negative |
| AC2 | updatingOwnerWithOwnTelephoneSucceeds | edge, regression |
| AC3 | updatingOwnerToAnotherOwnersTelephoneIsRejected | feature, negative |
| AC4 | creatingOwnerWithUnusedTelephoneSucceeds | regression |

## Mutation analysis

Score **0.8125** = killed 13 / (killed 13 + survived 3). Not counted: 0 invalid, 0 equivalent, 2 over the cap. Semantic defects killed 3/3. Operators with no site in the added lines: AOR, INT, LCR, ROR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S6d146697 | semantic | semantic:create-not-checked | OwnerController.java:80 | killed | only updates are checked — 1 feature test(s) failed |
| S20c162e1 | semantic | semantic:update-not-checked | OwnerController.java:161 | killed | only creation is checked — 1 feature test(s) failed |
| S87b5f523 | semantic | semantic:self-clash | OwnerController.java:203 | killed | an Owner clashes with its own telephone — 1 feature test(s) failed |
| M683e7db1 | operator | NEG | OwnerController.java:80 | killed | negate if condition — 2 feature test(s) failed |
| Mb44f7959 | operator | STR | OwnerController.java:81 | killed | string literal altered — 1 feature test(s) failed |
| M15b6cc33 | operator | STR | OwnerController.java:81 | killed | string literal altered — 1 feature test(s) failed |
| M0f695546 | operator | STMT | OwnerController.java:81 | killed | delete statement — 1 feature test(s) failed |
| M44f668ef | operator | NEG | OwnerController.java:161 | killed | negate if condition — 2 feature test(s) failed |
| Me080ed3f | operator | STR | OwnerController.java:162 | killed | string literal altered — 1 feature test(s) failed |
| Mfec5e066 | operator | STMT | OwnerController.java:162 | killed | delete statement — 1 feature test(s) failed |
| Mcc13cc25 | operator | NEG | OwnerController.java:198 | killed | negate if condition — 2 feature test(s) failed |
| Mdd905ab0 | operator | NOT | OwnerController.java:198 | killed | remove `!` — 2 feature test(s) failed |
| Me7cd1963 | operator | NOT | OwnerController.java:203 | killed | remove `!` — 2 feature test(s) failed |
| M346ef8e7 | operator | STR | OwnerController.java:81 | survived | string literal altered — all 4 feature tests passed |
| M02c67d5f | operator | BOOL | OwnerController.java:199 | survived | false → true — all 4 feature tests passed |
| Mc73f9f05 | operator | CALL | OwnerController.java:201 | survived | remove .strip() — all 4 feature tests passed |

## Environment

- Image `forgebench-env-petclinic:a3b7b46f25f9` (sha256:47c759add1e0), built from `environment/Dockerfile`
- Base images: `maven:3.9-eclipse-temurin-17` digest not recorded
- Lockfiles: `pom.xml` 7e61df0a43d538a5; `.mvn/wrapper/maven-wrapper.properties` 488e1b3f2e641779
- Versions: openjdk version "17.0.20.1" 2026-08-18; Apache Maven 3.9.16 (2bdd9fddda4b155ebf8000e807eb73fd829a51d5); /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/bin; /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/boot
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
