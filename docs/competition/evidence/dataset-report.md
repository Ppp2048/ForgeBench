# ForgeBench dataset and benchmark report

Computed by `forgebench bench report` from the pipeline's own artefacts (features.json, task packages, Harbor validation summaries, the evaluation database). Definitions are in the module docstring of `forgebench.benchmark.report`.

## Funnel

| discovered candidates | attempted | declined | rejected by the gate | accepted | exported to Harbor | Harbor-valid |
|---|---|---|---|---|---|---|
| 69 | 12 | 3 | 0 | 9 | 9 | 9 |

## Quality

| metric | value |
|---|---|
| task validity rate (accepted / gated) | 100.0% (9/9) |
| generation yield (accepted / attempted) | 75.0% (9/12) |
| reference implementation success rate | 100.0% (9/9) |
| regression pass rate (existing tests kept green) | 100.0% (654/654) |
| mutation score (accepted tasks) | mean 0.9637, min 0.8125, max 1.0; semantic defects killed 37/37 |
| Harbor validity (oracle 1, nop 0, negatives 0) | 100.0% (9/9) |
| reproducible start (pinned commit, clean clone, patches apply) | 100.0% (9/9) |
| flaky feature tests (reruns) | 0 |
| generation time per gated task | median 251.7 s, mean 656.4 s, total 5907.3 s |
| generation cost | $0.00 (no model calls anywhere in the pipeline (rule-based generation, scripted agents); compute only, on a laptop) |

## Diversity

- repositories with accepted tasks: 3; languages: java 3, python 6
- patterns: child-collection 1, crud-gap 2, csv-export 2, list-filter 2, uniqueness-rule 2; pattern evenness 0.9824
- feature families: 5; distinct entities: 5

## Per repository

| repository | discovered | attempted | accepted | rejected | declined | Harbor-valid | languages |
|---|---|---|---|---|---|---|---|
| fastapi-template | 14 | 5 | 5 | 0 | 0 | 5 | python |
| flashnotes | 25 | 3 | 1 | 0 | 2 | 1 | python |
| nestjs-realworld | 17 | 1 | 0 | 0 | 1 | 0 | – |
| petclinic | 13 | 3 | 3 | 0 | 0 | 3 | java |

## Tasks

| task | verdict | F2P | reference | regressions | mutation score | Harbor | generation s |
|---|---|---|---|---|---|---|---|
| `fastapi-template__F-2deaf64935__child-collection` | accepted | 6 | pass | 0 | 0.9375 | valid | 243.0 |
| `fastapi-template__F-3baa275665__list-filter` | accepted | 5 | pass | 0 | 1.0 | valid | 222.2 |
| `fastapi-template__F-4d9c143867__uniqueness-rule` | accepted | 3 | pass | 0 | 1.0 | valid | 220.9 |
| `fastapi-template__F-c0225de352__csv-export` | accepted | 6 | pass | 0 | 1.0 | valid | 251.7 |
| `fastapi-template__F-f6518a8c7d__list-filter` | accepted | 4 | pass | 0 | 1.0 | valid | 184.4 |
| `petclinic__F-3cdb1d3fb7__crud-gap` | accepted | 5 | pass | 0 | 1.0 | valid | 1362.0 |
| `petclinic__F-919c01ccc4__csv-export` | accepted | 3 | pass | 0 | 1.0 | valid | 1260.0 |
| `petclinic__F-d148210fc1__uniqueness-rule` | accepted | 2 | pass | 0 | 0.8125 | valid | 1520.6 |
| `flashnotes__F-0c48c077fe__crud-gap` | accepted | 6 | pass | 0 | 0.9231 | valid | 642.5 |
| `flashnotes__F-5afaf736ea__crud-gap` | declined: only the delete operation of crud-gap is implemented by this adapter | – | – | – | – | – | – |
| `flashnotes__F-ec448f37e1__uniqueness-rule` | declined: no generator for pattern 'uniqueness-rule' | – | – | – | – | – | – |
| `nestjs-realworld__F-5f2bb331e5__crud-gap` | declined: no environment profile matches this repository (supported: Maven wrapper, uv) | – | – | – | – | – | – |

## Agent success (valid-reward trials)

| experiment | agent | role | success | infrastructure |
|---|---|---|---|---|
| phase6-controls@2026-11-24T21-08-27 | `coin-flip-50` | control | 33.3% (8/24) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `crash` | control | 0.0% (0/2) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `mutant-killed` | control | 0.0% (0/16) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `mutant-survived` | control | 100.0% (4/4) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `nop` | baseline | 0.0% (0/8) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `oracle` | baseline | 100.0% (16/16) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `partial-half` | control | 0.0% (0/8) | 0 |
| phase6-controls@2026-11-24T21-08-27 | `stall` | control | 0.0% (0/2) | 0 |
| demo-flashnotes@2026-11-25T01-23-55 | `mutant-killed` | control | 0.0% (0/2) | 0 |
| demo-flashnotes@2026-11-25T01-23-55 | `nop` | baseline | 0.0% (0/1) | 0 |
| demo-flashnotes@2026-11-25T01-23-55 | `oracle` | baseline | 100.0% (2/2) | 0 |
| demo-flashnotes@2026-11-25T01-23-55 | `partial-half` | control | 0.0% (0/1) | 0 |

Agents with role `baseline` or `control` are scripted (oracle, nop, mutants, coin flip, crash, stall): their rates check the pipeline and are not measurements of AI agents.
