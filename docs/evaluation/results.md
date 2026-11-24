# Phase 6 results: control experiment

**What this run shows:** the evaluation pipeline runs a repeatable experiment that compares several agents across
the 8 validated Harbor tasks. Every number below comes from **free, scripted control agents** whose outcomes are
known in advance. The results check the pipeline: execution, ingest, metrics, calibration, failure analysis and
feedback. They do **not** measure how hard these tasks are for real coding agents. No model was called, nothing
was downloaded, and no paid run was made.

## Experiment

| | |
|---|---|
| Experiment file | [configs/experiments/phase6-controls.toml](../../configs/experiments/phase6-controls.toml) (sha256 `d0f3748b…`) |
| Experiment id | `phase6-controls@2026-11-24T21-08-27` (finished 22-14-18, 66 min) |
| Tasks | the 8 Phase 5 Harbor tasks: 5 FastAPI (Python), 3 Petclinic (Java) |
| Harbor | 0.27.0, 5 jobs, 80 trials, 2 concurrent, exit 0 for all jobs |
| ForgeBench | commit `3a35830` + uncommitted Phase 4.5–6 work (dirty), source sha256 `6642d778…`, engine 0.2.0, evaluation 0.1.0 |
| Environment | Docker 29.5.3 (desktop-linux), Windows 11, Python 3.13 |
| Infrastructure failures | **0** of 80 |

### Agents and expected outcomes

| agent | what it does | attempts × tasks | expected | observed | verdict |
|---|---|---|---|---|---|
| `oracle` (baseline) | Harbor's reference solution | 2 × 8 | pass | 16/16 | ✔ |
| `nop` (baseline) | does nothing | 1 × 8 | fail | 0/8, all missing-requirements | ✔ |
| `partial-half` | first half of the reference's changed blocks | 1 × 8 | fail | 0/8: 7 missing-requirements, 1 implementation (half the Petclinic uniqueness change does not compile: `cannot find symbol`) | ✔ |
| `mutant-killed` | reference + one mutant the mutation gate recorded as killed | 2 × 8 | fail | 0/16: 12 edge-cases, 4 missing-requirements | ✔ |
| `mutant-survived` | reference + one mutant recorded as surviving | 2 × 2 | pass (= weak tests) | 4/4 → flagged needs-stronger-tests | ✔ |
| `coin-flip-50` | reference if a per-trial hash draw < 0.5, else nothing | 3 × 8 | ≈ 50% | 8/24 = 33% (Wilson 18–53%); every trial with draw < 0.5 passed, every other one failed | ✔ |
| `crash` | raises `RuntimeError` | 1 × 2 | agent failure | 2 tool-use, reward valid | ✔ |
| `stall` | sleeps past a 20 s agent timeout | 1 × 2 | timeout | 2 `AgentTimeoutError`, reward valid | ✔ |

The coin-flip rate is below 50% only by chance: 8 of the 24 hash draws were below 0.5. The draws are logged in
each trial's `agent/control.json`.

## Leaderboard (excerpt)

| agent | success (k/n; 95% CI) | pass@1 | pass@k | regression rate | agent s (median) | trial s (median) |
|---|---|---|---|---|---|---|
| `oracle` | 100% (16/16; 81–100) | 1.00 | pass@2 1.00 | 0.00 | 2.7 | 74.5 |
| `mutant-survived` | 100% (4/4; 51–100) | 1.00 | pass@2 1.00 | 0.00 | 4.3 | 100.4 |
| `coin-flip-50` | 33% (8/24; 18–53) | 0.33 | pass@3 0.62 | 0.00 | 0.0 | 88.4 |
| `mutant-killed` | 0% (0/16; 0–19) | 0.00 | pass@2 0.00 | 0.06 | 2.6 | 74.8 |
| `nop`, `partial-half` | 0% (0/8; 0–32) | 0.00 | – | 0.00 | ≤ 2.3 | ~70 |

Repeated-trial variance:
- Deterministic agents (oracle, both mutant pools) were consistent on every task.
- coin-flip-50 had mixed outcomes on 5 of its 8 tasks. Its round scores were 0.25, 0.25 and 0.50, an SD of 0.14. That is how far a single-run leaderboard score can move for an agent with that much noise.

By language and category, the reports show the same pattern. These slices only become informative once real agents run.

## Difficulty calibration

The calibration population was `partial-half`, `mutant-killed` and `coin-flip-50`, with 6 trials per task.
- 5 tasks fall in **hard** and 3 in **very-hard**.
- Every task is marked **provisional**, because with n = 6 each interval spans 2–4 bands.
- The report gives the trial count needed for ±0.10: 19 to 86 per task.

This is the expected result for a control population and **is not a difficulty estimate**. The bands mostly reflect
which tasks the coin happened to solve. The pipeline correctly declines to call any band confident. Real difficulty
needs candidate agents (see the README, "Adding a real agent later").

## Failure analysis

| category | trials | from |
|---|---|---|
| missing-requirements | 35 | nop 8, partial 7, coin-flip 16, mutant-killed 4 |
| edge-cases | 12 | mutant-killed |
| implementation | 1 | partial-half (compile error) |
| tool-use | 2 | crash |
| timeout | 2 | stall |
| environment (infrastructure) | 0 | – |

"Missing-requirements" counts only progress beyond the starting code. Feature tests that already pass before any
change (`validation.fail_to_pass` < total) do not count as progress. For example, nop shows 3/6 on the FastAPI
uniqueness rule but is still classified correctly. The most-failed required tests (outside baselines) are the
FastAPI list-filter's literal `%`/`_` handling and the child-collection 404 for unknown users.

## Feedback produced

| task | flag | meaning |
|---|---|---|
| `fastapi-template__F-2deaf64935__child-collection` | needs-stronger-tests | surviving mutant `INT n → n+1` at `users.py:190` passed twice |
| `petclinic__F-d148210fc1__uniqueness-rule` | needs-stronger-tests | surviving mutant `STR` at `OwnerController.java:81` passed twice |
| child-collection, petclinic crud-gap, petclinic uniqueness-rule | non-distinguishing | no population agent solved them, so the spread is 0 |

The needs-stronger-tests flags confirm two survivors that the Phase 4 mutation gate had already recorded. Both tasks
passed the gate's score threshold, and these flags are the inputs for strengthening them. The non-distinguishing
flags are artefacts of the control population. They should be re-read after a real-agent run.

## Bugs found by this run (fixed before the results above)

- The control agents' staging cleanup ran as the agent user against a directory uploaded by root. It now runs as root.
- `not_passed` entries are `{test, outcome, message}` dicts. They are now stored with their outcome and message.
- nop was classified as edge-cases because some feature tests already pass on the starting code. Progress is now
  measured against `fail_to_pass`.
- needs-stronger-tests appeared once per trial. It now appears once per (agent, mutant) and lists the trials.

## Reproduce

```bash
export FORGEBENCH_TMP=D:/sideproject/tool-builds/tmp PYTHONUTF8=1
forgebench eval run configs/experiments/phase6-controls.toml --report <out-dir>   # ~66 min, 2 workers
forgebench eval report <db> --out <out-dir> --experiment <experiment_id>
```

Results database, Harbor job directories and generated reports: `D:/sideproject/tool-builds/phase6/`
(`results.sqlite`, `experiments/`, `report/`). These stay local and are not part of the repository.

## Next step (needs approval)

Add one or more real candidate agents (`role = "candidate"`), opening the model policy gate. Then start with a
capped run of 2–3 tasks × 3 attempts before the full 8 tasks × 5 attempts. The calibration population then becomes
those candidates, and the control agents remain as baselines and pipeline checks.
