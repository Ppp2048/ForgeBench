# Evaluation results

Every number on this page was measured on 2026-11-24/25 on one Windows 11 laptop (Docker Desktop, at most 2
parallel workers). Each section names the command and the artefact it came from. Copies of the main artefacts
are in [evidence/](evidence/). Nothing here is an illustrative or projected figure.

**What these results are, and are not.** They measure the *task-generation pipeline*: whether it produces valid,
reproducible, well-tested tasks, and whether it rejects bad ones. No AI agent has been evaluated (no paid model
calls were approved). Agent rows come from Harbor's oracle and nop baselines and from scripted control agents,
whose expected outcome is known in advance. See [limitations.md](limitations.md).

## Dataset

Source: `forgebench bench report` over all packages, Harbor validations and evaluation databases →
[evidence/dataset-report.md](evidence/dataset-report.md) (`.json` alongside).

| Repository | Commit | Language | Candidates discovered | Attempted | Accepted | Declined | Harbor-valid |
|---|---|---|---|---|---|---|---|
| fastapi/full-stack-fastapi-template | `77e550a73bb4` | Python | 14 | 5 | 5 | 0 | 5 |
| spring-projects/spring-petclinic | `500158f73241` | Java | 13 | 3 | 3 | 0 | 3 |
| 0010aor/FlashNotes (new in Phase 7) | `4f0b0de337a6` | Python | 25 | 3 | 1 | 2 | 1 |
| lujakob/nestjs-realworld-example-app | `c1c2cc4e448b` | TypeScript | 17 | 1 | 0 | 1 | 0 |
| **Total** | | | **69** | **12** | **9** | **3** | **9** |

<a id="tasks"></a>
### Tasks

| Task | Pattern | Fail-to-pass tests | Regression suite kept green | Mutation score | Semantic defects killed | Generation s |
|---|---|---|---|---|---|---|
| `fastapi-template__F-2deaf64935__child-collection` | child-collection | 6 | yes | 0.9375 | all | 243.0 |
| `fastapi-template__F-3baa275665__list-filter` | list-filter | 5 | yes | 1.0 | all | 222.2 |
| `fastapi-template__F-4d9c143867__uniqueness-rule` | uniqueness-rule | 3 | yes | 1.0 | all | 220.9 |
| `fastapi-template__F-c0225de352__csv-export` | csv-export | 6 | yes | 1.0 | all | 251.7 |
| `fastapi-template__F-f6518a8c7d__list-filter` | list-filter | 4 | yes | 1.0 | all | 184.4 |
| `petclinic__F-3cdb1d3fb7__crud-gap` | crud-gap (delete) | 5 | yes | 1.0 | all | 1362.0 |
| `petclinic__F-919c01ccc4__csv-export` | csv-export | 3 | yes | 1.0 | all | 1260.0 |
| `petclinic__F-d148210fc1__uniqueness-rule` | uniqueness-rule | 2 | yes | 0.8125 | all | 1520.6 |
| `flashnotes__F-0c48c077fe__crud-gap` | crud-gap (delete) | 6 | yes (139/139) | 0.9231 | 4/4 | 642.5 |

The feature ids are the `--feature` values used to generate each task.

## Quality metrics

| Metric | Value | Definition |
|---|---|---|
| Task validity rate | **100% (9/9)** | accepted ÷ packages that reached the quality gate |
| Generation yield | 75% (9/12) | accepted ÷ candidates attempted (the 3 declines never reached the gate) |
| Reference implementation success rate | 100% (9/9) | the reference builds and every feature test passes |
| Regression pass rate | 100% (654/654) | tests passing at the starting commit that still pass with the reference |
| Mutation score (accepted tasks) | mean 0.9637, min 0.8125, max 1.0 | killed ÷ valid operator mutants; gate ≥ 0.75 |
| Semantic defects detected | 37/37 | hand-written wrong implementations caught by the feature tests |
| Harbor validity | 100% (9/9) | `harbor lint` clean, oracle reward 1, nop reward 0, every negative reward 0 |
| Reproducible start | 100% (9/9) | pinned commit, identical trees on two clean clones, both patches apply |
| Flaky feature tests | 0 | reference run plus 2 reruns per task agree |
| Generation time per gated task | median 251.7 s, mean 656.4 s, total 5907.3 s | wall clock, including all sandboxed suite and mutant runs |
| Generation cost | $0.00 | no model calls anywhere; local compute only |

### Diversity

- 3 repositories with accepted tasks; 2 languages (Python 6, Java 3).
- 5 patterns: child-collection 1, crud-gap 2, csv-export 2, list-filter 2, uniqueness-rule 2. Normalised Shannon
  evenness 0.98.
- 5 feature families; 5 distinct entities.

### Surviving mutants (weak spots recorded, not hidden)

| Task | Surviving mutant |
|---|---|
| fastapi child-collection | `INT n → n+1` at `users.py:190` |
| petclinic uniqueness-rule | string literal at `OwnerController.java:81` |
| flashnotes crud-gap | 404 detail text `"Practice session not found"` altered; the tests check the status code, not the message |

<a id="flashnotes"></a>
## Generalisation to an unfamiliar repository (FlashNotes)

FlashNotes was not used to build ForgeBench. Before Phase 7, its first attempt failed with "no environment
profile". This is what each stage needed:

| Stage | Change needed | Measured result |
|---|---|---|
| Repository intelligence | none | valid manifest in 10 s: 19 endpoints, 6 ORM models, 130 tests |
| Feature discovery | none | 25 candidates (12 selected, 11 reserve, 2 suppressed); validation OK |
| Environment profile | generalised: uv project in a subdirectory, Python version from the repository's Dockerfile (3.12, digest-pinned), Postgres settings as separate variables, `.env.example` copied as the repository's CI does | base suite 133/133 green in the sandbox |
| Generator adapter | new `fastapi_layered` (any APIRouter layout; derives the delete handler from the existing read handler) | rank-1 candidate accepted |
| Harbor export and validation | none | VALID: lint clean, oracle 1, nop 0, negatives [0, 0, 0, 0] |

The 2 other FlashNotes candidates that were tried were declined with recorded reasons: "only the delete
operation of crud-gap is implemented by this adapter" (update) and "no generator for pattern
'uniqueness-rule'".

<a id="reproducibility"></a>
## Reproducibility

Source: `forgebench bench repro` → [evidence/repro-audit.md](evidence/repro-audit.md).

**9/9 accepted tasks pass all 10 audit checks**, each recomputed from a fresh clone of the pinned commit:
commit-pinned, lockfiles, recipe-pinned, image-tag, image-present, package-integrity, reference-reapplies,
outcomes-consistent, harbor-provenance, harbor-reruns.

Harbor reruns: every recorded oracle trial got reward 1 and every nop trial reward 0.
- 8 Phase 5 tasks: oracle [1, 1, 1], nop [0, 0] each (Harbor validation, then the Phase 6 experiment).
- FlashNotes: oracle [1, 1, 1, 1], nop [0, 0, 0] (two Harbor validations and the demonstration's experiment).

**End-to-end determinism.** The demonstration regenerated FlashNotes from an empty directory, in a new clone.
Compared with the first run:

| Artefact | First run vs demonstration |
|---|---|
| `manifest.json` (intelligence) | byte-identical (sha256 `a1a315515b97…`) |
| `features.json` (discovery) | byte-identical (`04d98396fd4c…`) |
| `spec.md`, `reference.patch`, `tests.patch` | byte-identical |
| Mutation result | identical: 13 generated, 12 killed, 1 survived, score 0.9231, semantic 4/4 |
| Reference full suite | identical: 139/139 |
| Harbor task (47 files listed in `forgebench.json`) | identical sha256 for every file |
| Harbor validation | identical: VALID, oracle 1, nop 0, negatives [0, 0, 0, 0] |
| Generation time | 642.5 s vs 442.5 s (machine load; not a recorded output) |

Phase 3 had already shown byte-identical manifests and features on petclinic and nestjs.

<a id="failure-handling"></a>
## Failure handling

Invalid generation is rejected or declined with a reason, and is never exported. The artefacts are in
`tool-builds/phase7/failure-demo/` (local outputs, not part of the repository).

| Case | How it was produced | Result | Export |
|---|---|---|---|
| Unsupported stack | nestjs-realworld (TypeScript; no Node profile) | `declined`: "no environment profile matches this repository" | skipped; "nothing exported", exit 2 |
| Unsupported pattern | FlashNotes uniqueness-rule | `declined`: "no generator for pattern 'uniqueness-rule'" | skipped, exit 2 |
| Unsupported variant | FlashNotes crud-gap (update) | `declined`: "only the delete operation … is implemented" | skipped, exit 2 |
| Broken reference (**injected**) | `fault_injection.py --fault broken-reference` drops `session.commit()` | `rejected`: failed `reference-passes` (434 s) | skipped (rejected), exit 2 |
| Weak tests (**injected**) | `fault_injection.py --fault weak-tests` keeps 1 of 6 feature tests | `rejected`: failed `fail-to-pass` (1 < 2) and `detects-defects` (score 0.4615, semantic defects 1/4) (368 s) | skipped (rejected), exit 2 |
| Tampered package | a copy of an accepted package with an edited `reference.patch` | `task validate`: checksum mismatch, exit 1 | FAILED, exit 1 |

The injected faults were deliberate. The plan was changed in memory, and the real sandbox and gate ran unchanged.
They are not counted in the dataset metrics above, and each package is labelled by a `.fault-injection.json` file.

## Agent evaluation (baselines and controls only)

Sources: the Phase 6 experiment `phase6-controls` ([docs/evaluation/results.md](../evaluation/results.md)) and
the demonstration's experiment ([evidence/demo-leaderboard.md](evidence/demo-leaderboard.md)).

| Experiment | Agent | Role | Success (valid trials) | Expected |
|---|---|---|---|---|
| phase6-controls (8 tasks) | oracle | baseline | 100% (16/16) | pass |
| | nop | baseline | 0% (0/8) | fail |
| | mutant-killed | control | 0% (0/16) | fail |
| | mutant-survived | control | 100% (4/4) | pass: the tests do not catch it, so the task is flagged *needs-stronger-tests* |
| | partial-half | control | 0% (0/8) | fail |
| | coin-flip-50 | control | 33.3% (8/24) | random |
| | crash, stall | control | 0% (0/2 each) | fail, no infrastructure error |
| demo-flashnotes (1 task) | oracle | baseline | 100% (2/2) | pass |
| | nop | baseline | 0% (0/1) | fail |
| | mutant-killed | control | 0% (0/2) | fail |
| | partial-half | control | 0% (0/1) | fail |

Every agent matched its expected outcome, with 0 infrastructure failures. The feedback loop flagged the FlashNotes
task *non-distinguishing*: both control agents scored 0, a spread below 0.2. This is expected with controls built
to fail, and it is the signal that real agents are needed to place the task in a difficulty band.
