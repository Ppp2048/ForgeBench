# Agent evaluation and difficulty calibration (Phase 6)

ForgeBench evaluates agents on its validated Harbor tasks through **Harbor 0.27.0**. Harbor executes everything:
jobs, trials, attempts, concurrency, retries, timeouts, Docker environments, the separate verifier, job and trial
result files, and pass@k. ForgeBench adds what Harbor does not keep across runs:

| Deliverable | Module | Built on Harbor's |
|---|---|---|
| Evaluation orchestrator | `forgebench.evaluation.orchestrator` | `harbor run -c <JobConfig>`, `harbor job resume` |
| Results database (SQLite) | `store` | trial `result.json`, `config.json`, job `result.json` |
| Metrics engine | `metrics` | rewards, timings, token/cost fields |
| Calibration engine | `calibration` | (none in Harbor) |
| Failure analysis | `failures` | `reward_valid` + Harbor's error policy; ForgeBench verifier `result.json` |
| Reports and feedback loop | `reports`, `feedback` | (none in Harbor) |
| Free control agents | `control_agents` | `BaseAgent` custom agents (`import_path`) |

Nothing here calls a model, publishes, or uploads. Decisions: Phase 4.5 D2 (LLM-free), D9 (≤ 2 parallel workers),
Phase 6 approvals (no real agents yet, no paid runs, no downloads).

## Commands

```bash
forgebench eval run <experiment.toml> [--report <dir>] [--plan] [--resume <experiment_id>]
forgebench eval report <results.sqlite> --out <dir> [--experiment <id>]... [--settings <overrides.toml>]
forgebench eval ingest <experiment.toml> <harbor-job-dir> [--id <experiment_id>]   # jobs run by hand
forgebench eval list <results.sqlite>
forgebench eval annotate <results.sqlite> <trial_id> architecture --note "..."     # manual labels
```

Set `FORGEBENCH_TMP` to a directory on a drive with space (Harbor's temporary files).

## Experiment file

See [configs/experiments/phase6-controls.toml](../../configs/experiments/phase6-controls.toml).

- `[experiment]`: `tasks_dir` (a directory of exported Harbor tasks), optional `tasks` subset, `packages_dir`
  (ForgeBench packages, for mutant controls), `jobs_dir`, `db`, `n_concurrent`, `timeout_multiplier`.
- `[[agents]]`: `id` (used in reports), Harbor `name` **or** `import_path`, optional `model`, `kwargs`, `env`,
  `attempts` (Harbor `n_attempts`), `tasks` subset, `agent_timeout_sec`, `role` (`baseline` / `control` /
  `candidate`), `expect` (`pass` / `fail`, a known outcome), `deterministic`.
- `[calibration]`: population `agents` (default: every candidate), `confidence`, `min_samples`, `bands`
  (must cover [0, 1] with no gaps).
- `[feedback]`: `too_easy`, `too_hard`, `min_spread`, `ambiguous_min_agents`.
- `[policy]`: `allow_model_calls` and `pass_env`. An agent that could call a model (anything except `oracle`,
  `nop` and the ForgeBench control agents, or any agent with a `model`) is refused unless the config sets
  `allow_model_calls = true` **and** the environment has `FORGEBENCH_ALLOW_MODEL_CALLS=1`. Harbor always runs
  with credential-like variables removed. Only the variables named in `pass_env` are passed back, and only
  when both gates are open.

### Adding a real agent later

```toml
[[agents]]
id = "claude-code-x"
name = "claude-code"         # any Harbor agent, or import_path = "pkg.module:Class"
model = "<model id>"
role = "candidate"
attempts = 5

[policy]
allow_model_calls = true
pass_env = ["ANTHROPIC_API_KEY"]
```

This needs approval first, under the Phase 4.5 policy: start with a capped `harbor check`-style run on 2–3 tasks.

## How a run works

1. Policy check, task set, provenance: ForgeBench commit, dirty flag and a sha256 of the source tree; engine and
   evaluation versions; Harbor version and path; Docker server version and context; host; sha256 of the
   experiment file. Written to the database and to `provenance.json`.
2. Agents that share `attempts` and a task subset become one Harbor `JobConfig`
   (`<exp>/harbor-jobs/<job>.json`), so a Harbor job is the cross product Harbor schedules itself.
3. `harbor run -c <job>.json -y` with a credential-free environment. `PYTHONPATH` includes ForgeBench's
   `src/`, so Harbor can import the control agents. A job directory that already exists is resumed with
   `harbor job resume`; a finished one is only re-ingested.
4. Every trial directory is parsed and stored, keyed by Harbor's trial id, so ingesting twice changes nothing.
   Each trial's agent config is matched back to the experiment's agent id. Each row keeps:
   - Harbor's task checksum (the task version);
   - job and trial ids and names;
   - agent version and model;
   - reward and `reward_valid`;
   - the exception;
   - the ForgeBench verifier's feature and regression counts and failing test names;
   - timings for environment setup, agent setup, agent execution and verifier;
   - tokens and cost;
   - the trial directory and trajectory path.
   Attempts are numbered per (agent, task) in start order.

## Metrics and calibration

- Success rate is k/n over trials with a valid reward, with a Wilson interval. Infrastructure failures are counted
  next to it and never as agent failures. Slices: overall, by calibrated difficulty, by language, by category
  (feature pattern), and by task.
- **pass@k** uses the unbiased estimator per (agent, task), averaged over tasks.
- **Regression-failure rate** is the share of graded trials (tests ran) in which at least one regression test failed.
- **Time** is the median and mean of agent-execution seconds and whole-trial seconds, for all trials and for
  successful ones.
- **Tokens and cost** are taken from Harbor's `agent_result`, when the agent reports them.
- **Repeated-trial variance**, per agent:
  - the Bernoulli variance per task;
  - the number of tasks with mixed outcomes;
  - the score of each attempt round and its standard deviation (how much a single-run leaderboard score would move).
- **Calibration**: the population's k/n per task gives a Wilson interval, and the point estimate picks the band.
  - The status is `confident` (the interval lies inside the band), `provisional` (it crosses a band boundary) or
    `insufficient` (n < `min_samples`).
  - The report also shows the trials needed for ±0.10.

## Failure analysis

Infrastructure versus agent failures follow Harbor's own error policy (`reward_valid`). Environment, verifier and
model-provider errors are infrastructure. Agent timeouts, non-zero exits, context overflows and agent crashes are
agent failures. The ForgeBench verifier's own faults (grader crash) also count as infrastructure.

For agent failures, the category comes from the verifier result:

| Category | Rule |
|---|---|
| implementation | no test reported (the build or the test run broke) |
| missing-requirements | 0 feature tests passed |
| edge-cases | some feature tests passed |
| regression | all feature tests passed, a regression test failed |
| timeout | `AgentTimeoutError` |
| tool-use | any other agent exception |
| architecture | manual annotation only (`forgebench eval annotate`) |

`regression_failed` is recorded for every trial with a failing regression test, whatever its primary category.

## Feedback loop

| Flag | Rule | Action |
|---|---|---|
| invalid | a baseline contradicted its known outcome | quarantine, re-validate |
| needs-stronger-tests | an agent expected to fail passed (e.g. a recorded surviving mutant) | add killing tests, re-run the mutation gate |
| too-easy / too-hard | calibration interval beyond the thresholds with enough samples | adjust or move split |
| non-distinguishing | best − worst population agent < `min_spread` | replace unless it anchors a band |
| ambiguous | the same single feature test is the only failure for several agents | review that requirement in the instruction |
| flaky | a deterministic agent both passed and failed | find the nondeterminism first |
| infrastructure | trials lost to infrastructure | stabilise the environment |

## Control agents (free, for pipeline validation)

`forgebench.evaluation.control_agents` provides custom Harbor agents that run on the host like Harbor's oracle.
Most of them are scripted from the reference solution. They exist to test the pipeline with known outcomes,
**not** to measure difficulty.

| Agent | Behaviour | Expected |
|---|---|---|
| `PartialAgent(fraction)` | applies the first `fraction` of the reference's changed blocks | usually fails |
| `MutantAgent(pool)` | reference + one recorded mutant from the package (`killed` or `survived`) | killed: fail; survived: pass = weak tests |
| `CoinFlipAgent(p, seed)` | reference with probability p, decided per trial | success ≈ p |
| `CrashAgent` | raises | tool-use failure |
| `StallAgent` | sleeps past `agent_timeout_sec` | timeout |

Each writes `agent/control.json` (what it did, e.g. which mutant), which is stored with the trial.

Results of the Phase 6 experiment: [results.md](results.md).
