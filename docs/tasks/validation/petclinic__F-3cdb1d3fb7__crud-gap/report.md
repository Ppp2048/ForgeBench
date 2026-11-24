# Validation report — petclinic__F-3cdb1d3fb7__crud-gap

**Verdict: ACCEPTED**

Feature `F-3cdb1d3fb7` — Delete Owner via a page · repository https://github.com/spring-projects/spring-petclinic.git @ `500158f73241` · adapter `spring-mvc-jpa` · 839.9 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 500158f73241 tree 37586ef83808 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | the reference build finishes within its time limit and all feature tests are collected and pass | build_error=None; timed_out=False; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 5 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs, and every run finishes within its time limit | 2 extra run(s); flaky: []; timed out: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | the reference build ran the repository's format and checkstyle validation and passed |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected, counting mutants killed only by a timeout as survivors | score 1.0 over 11 valid mutants (11 killed, 0 survived, 0 invalid, 0 equivalent; 0 killed only by timeout, gate score 1.0); semantic defects killed 5/5 without timeouts |

## Tests

- Fail-to-pass: 5 — `deletedOwnerCanNoLongerBeViewed`, `deletesOwnerAndRedirectsToOwnerList`, `deletingOneOwnerKeepsTheOthers`, `deletingOwnerRemovesTheirPetsAndVisits`, `deletingUnknownOwnerFailsAndChangesNothing`
- Pass on the starting code (justified): none
- Unjustified base passes: none
- Base suite: {'total': 77, 'passed': 77, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: ['MySqlIntegrationTests', 'PostgresIntegrationTests'])
- Reference + tests full suite: {'total': 82, 'passed': 82, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: the reference build ran the repository's format and checkstyle validation and passed

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | deletesOwnerAndRedirectsToOwnerList, deletingOwnerRemovesTheirPetsAndVisits, deletedOwnerCanNoLongerBeViewed | feature, integration, regression |
| AC2 | deletingUnknownOwnerFailsAndChangesNothing | negative |
| AC3 | deletingOneOwnerKeepsTheOthers | edge, regression |

## Mutation analysis

Score **1.0** = killed 11 / (killed 11 + survived 0). Not counted: 0 invalid, 0 equivalent, 0 over the cap. Semantic defects killed 5/5. Operators with no site in the added lines: AOR, BOOL, CALL, INT, LCR, NEG, NOT, ROR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| Sb2c62875 | semantic | semantic:get-not-post | OwnerController.java:188 | killed | the endpoint answers GET instead of POST — 5 feature test(s) failed |
| S515e6f36 | semantic | semantic:not-deleted | OwnerController.java:190 | killed | redirects without deleting — 4 feature test(s) failed |
| S5acd91cf | semantic | semantic:wrong-owner | OwnerController.java:190 | killed | deletes the owner with the next id — 3 feature test(s) failed |
| Sb0bfdfe3 | semantic | semantic:orphaned-pets | OwnerController.java:190 | killed | detaches the pets before deleting, leaving pets and visits behind — 1 feature test(s) failed |
| Sa1641c4c | semantic | semantic:wrong-redirect | OwnerController.java:191 | killed | redirects to the deleted owner's page — 1 feature test(s) failed |
| M6cd54336 | operator | STR | OwnerController.java:188 | killed | string literal altered — 5 feature test(s) failed |
| M0047d1f8 | operator | STMT | OwnerController.java:190 | killed | delete statement — 4 feature test(s) failed |
| M6e8dbeab | operator | STR | OwnerController.java:191 | killed | string literal altered — 1 feature test(s) failed |
| Mfc8456f5 | operator | STR | OwnerController.java:191 | killed | string literal altered — 1 feature test(s) failed |
| Maa50e9c1 | operator | STMT | OwnerController.java:191 | killed | delete statement — 1 feature test(s) failed |
| M29dc51ef | operator | STR | OwnerController.java:192 | killed | string literal altered — 1 feature test(s) failed |

## Environment

- Image `forgebench-env-petclinic:a3b7b46f25f9` (sha256:47c759add1e0), built from `environment/Dockerfile`
- Base images: `maven:3.9-eclipse-temurin-17` digest not recorded
- Lockfiles: `pom.xml` 7e61df0a43d538a5; `.mvn/wrapper/maven-wrapper.properties` 488e1b3f2e641779
- Versions: openjdk version "17.0.20.1" 2026-08-18; Apache Maven 3.9.16 (2bdd9fddda4b155ebf8000e807eb73fd829a51d5); /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/bin; /root/.m2/wrapper/dists/apache-maven-3.9.16/56ba1f9f/boot
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
