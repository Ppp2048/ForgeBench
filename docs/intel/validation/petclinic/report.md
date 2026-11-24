# Repository intelligence report

- Source: `https://github.com/spring-projects/spring-petclinic.git` (remote)
- Commit: `500158f732419217507c7656904b8e6aa1bcc0d6` (2026-09-29T16:37:54+01:00)
- Shallow clone: False; dirty working tree: False
- Engine: forgebench-intel 0.1.0, manifest schema 1.0.0

Generated deterministically from `manifest.json` and `artifacts/`. Every number below is a count of extracted facts; see the artifacts for evidence (file, lines, method, confidence, basis).

## Languages

| Language | Files | Bytes | Share | Support |
|---|---|---|---|---|
| CSS | 1 | 278931 | 59.9% | detected |
| Java | 50 | 141217 | 30.3% | full |
| HTML | 12 | 19176 | 4.1% | detected |
| SQL | 7 | 18435 | 4.0% | detected |
| SCSS | 4 | 7939 | 1.7% | detected |

## Summary

| Metric | Value |
|---|---|
| files_in_snapshot | 132 |
| files_analysable | 121 |
| files_parsed | 50 |
| files_with_parse_errors | 0 |
| adapter_failures | 0 |
| files_skipped | 11 |
| symbols | 323 |
| imports | 475 |
| call_edges | 293 |
| endpoints | 17 |
| orm_models | 9 |
| test_cases | 81 |
| frameworks | Bean Validation, Spring Boot, Spring Data JPA, Spring Web MVC, Thymeleaf |
| test_frameworks | Spring Boot Test, Testcontainers |
| package_managers | Gradle, Maven |

## Frameworks (from declared dependencies)

| Framework | Category | Versions | Evidence |
|---|---|---|---|
| Bean Validation | validation |  | build.gradle |
| Spring Boot | web | 4.1.0 | build.gradle |
| Spring Data JPA | orm |  | build.gradle |
| Spring Web MVC | web |  | build.gradle |
| Thymeleaf | templating |  | build.gradle |

## Call graph

1464 call sites: 352 resolved inside the repo (293 unique edges), 876 to external packages, 236 unresolved.

| Resolution rule | Edges |
|---|---|
| constructor | 40 |
| declared-type | 205 |
| same-class | 31 |
| same-class-overload | 2 |
| self-method | 5 |
| static-call | 5 |
| unique-name | 5 |

| Unresolved reason | Call sites |
|---|---|
| ambiguous-method | 2 |
| member-not-found-on-type | 2 |
| not-found | 6 |
| unknown-receiver | 178 |
| unknown-type | 4 |

## Dependencies

81 file edges, 8 module edges, 32 external packages, 6 stdlib modules; cycles: 0 file-level, 0 module-level.


## API endpoints

| Methods | Path | Framework | Handler | Auth evidence | Response |
|---|---|---|---|---|---|
| GET | / | Spring | src/main/java/org/springframework/samples/petclinic/system/WelcomeController.java:25 |  | String |
| GET | /oups | Spring | src/main/java/org/springframework/samples/petclinic/system/CrashController.java:31 |  | String |
| GET | /owners | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:94 |  | String |
| GET | /owners/find | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:89 |  | String |
| GET | /owners/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:72 |  | String |
| POST | /owners/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:77 |  | String |
| GET | /owners/{ownerId} | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:178 |  | ModelAndView |
| GET | /owners/{ownerId}/edit | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:148 |  | String |
| POST | /owners/{ownerId}/edit | Spring | src/main/java/org/springframework/samples/petclinic/owner/OwnerController.java:153 |  | String |
| GET | /owners/{ownerId}/pets/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/PetController.java:100 |  | String |
| POST | /owners/{ownerId}/pets/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/PetController.java:107 |  | String |
| GET | /owners/{ownerId}/pets/{petId}/edit | Spring | src/main/java/org/springframework/samples/petclinic/owner/PetController.java:139 |  | String |
| POST | /owners/{ownerId}/pets/{petId}/edit | Spring | src/main/java/org/springframework/samples/petclinic/owner/PetController.java:144 |  | String |
| GET | /owners/{ownerId}/pets/{petId}/visits/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/VisitController.java:90 |  | String |
| POST | /owners/{ownerId}/pets/{petId}/visits/new | Spring | src/main/java/org/springframework/samples/petclinic/owner/VisitController.java:97 |  | String |
| GET | /vets | Spring | src/main/java/org/springframework/samples/petclinic/vet/VetController.java:72 |  | Vets |
| GET | /vets.html | Spring | src/main/java/org/springframework/samples/petclinic/vet/VetController.java:45 |  | String |


## Data models

| Model | ORM | Table | Fields | Defined at |
|---|---|---|---|---|
| BaseEntity | JPA (MappedSuperclass) |  | 1 | src/main/java/org/springframework/samples/petclinic/model/BaseEntity.java:32 |
| NamedEntity | JPA (MappedSuperclass) |  | 2 | src/main/java/org/springframework/samples/petclinic/model/NamedEntity.java:30 |
| Person | JPA (MappedSuperclass) |  | 3 | src/main/java/org/springframework/samples/petclinic/model/Person.java:28 |
| Owner | JPA | owners | 7 | src/main/java/org/springframework/samples/petclinic/owner/Owner.java:48 |
| Pet | JPA | pets | 5 | src/main/java/org/springframework/samples/petclinic/owner/Pet.java:44 |
| PetType | JPA | types | 2 | src/main/java/org/springframework/samples/petclinic/owner/PetType.java:26 |
| Visit | JPA | visits | 3 | src/main/java/org/springframework/samples/petclinic/owner/Visit.java:35 |
| Specialty | JPA | specialties | 2 | src/main/java/org/springframework/samples/petclinic/vet/Specialty.java:28 |
| Vet | JPA | vets | 4 | src/main/java/org/springframework/samples/petclinic/vet/Vet.java:43 |


## Tests

18 test files, 81 test cases, 7 fixtures, 0 factories/helpers; levels {'integration': 56, 'unit': 25}.

| Inferred command (not executed) | cwd | Framework | Confidence |
|---|---|---|---|
| ./gradlew test | . | gradle | medium |
| ./mvnw test | . | maven-surefire | medium |

## Architecture (rule-based, inferred)

| Layer | Files |
|---|---|
| api | 6 |
| config | 2 |
| data-access | 3 |
| data-model | 10 |
| entrypoint | 1 |
| service | 1 |
| test | 20 |
| unclassified | 7 |

| Subsystem | Files | LOC | Endpoints | Models | Main layers |
|---|---|---|---|---|---|
| java:org.springframework.samples.petclinic | 3 | 90 | 0 | 0 | unclassified:2, entrypoint:1 |
| java:org.springframework.samples.petclinic.model | 4 | 179 | 0 | 3 | data-model:4 |
| java:org.springframework.samples.petclinic.owner | 12 | 1130 | 13 | 4 | data-model:4, api:3, data-access:2 |
| java:org.springframework.samples.petclinic.system | 5 | 196 | 2 | 0 | config:2, api:2, unclassified:1 |
| java:org.springframework.samples.petclinic.vet | 6 | 304 | 2 | 2 | data-model:2, unclassified:2, api:1 |
| tests | 20 | 2398 | 0 | 0 | test:20 |

Entry points:

- java-main: src/main/java/org/springframework/samples/petclinic/PetClinicApplication.java
- java-main: src/test/java/org/springframework/samples/petclinic/MysqlTestApplication.java
- java-main: src/test/java/org/springframework/samples/petclinic/PetClinicIntegrationTests.java
- java-main: src/test/java/org/springframework/samples/petclinic/PostgresIntegrationTests.java
- spring-boot-application: src/main/java/org/springframework/samples/petclinic/PetClinicApplication.java
- spring-boot-application: src/test/java/org/springframework/samples/petclinic/system/CrashControllerIntegrationTests.java

External integrations:

- database: com.h2database:h2, com.mysql:mysql-connector-j, org.postgresql:postgresql
- orm/query: jakarta.persistence, org.springframework.data

## Diagnostics

- Files with parse errors: 0
- Adapter failures: 0
- Skipped files by reason: {'binary': 11}
- Languages detected but not structurally analysed: CSS, HTML, SQL, SCSS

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
