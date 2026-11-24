# Demonstration: an unfamiliar repository in, an evaluated Harbor task out

`scripts/demo.py` runs the whole pipeline on one repository at one pinned commit. Every step is a real
`forgebench` command. Each command is printed, timed and logged, and the run stops at the first step that fails.
No model is called.

```powershell
$env:PYTHONUTF8 = "1"; $env:FORGEBENCH_TMP = "D:\tmp"
```

```powershell
.venv\Scripts\python.exe scripts\demo.py --repo https://github.com/0010aor/FlashNotes.git --ref 4f0b0de337a6026e6a3f69a673909f07fd4c141d --work out\demo-flashnotes
```

Any public repository and commit can be given. The demo only produces a task where an environment profile
(Maven wrapper or uv) and a generator adapter apply. Otherwise it records why each candidate was declined and
exits with code 2, having exported nothing.

FlashNotes was chosen because the pipeline had never seen it. It is a FastAPI + SQLModel + Postgres app with a
different layout from the template the first adapter was built on. See [results.md](results.md#flashnotes) for
what it took to support it.

## Steps

| # | Command | What it does | What to expect on FlashNotes |
|---|---|---|---|
| 1 | `intel analyze --ref <sha> --validate` | Clones at the commit and writes the Repository Intelligence Manifest | valid manifest: 19 endpoints, 6 ORM models, 130 tests |
| 2 | `discover run`, `discover validate` | Ranks feature candidates that fit the architecture | 25 candidates, 12 selected |
| 3 | `task generate` | Tries the selected candidates in rank order (at most `--max-candidates`, default 6) until the quality gate accepts one. Each decline or rejection is written to `candidates-tried.json` with its reason. | rank 1 `F-0c48c077fe` (delete a practice session) accepted |
| 4 | `task validate` | Package integrity: schema, checksums, patches | OK |
| 5 | `harbor export --overwrite` | Writes the Harbor 0.27 task | 6 feature + 133 regression tests |
| 6 | `harbor validate` | `harbor lint`; oracle reward 1; nop reward 0; every recorded semantic defect reward 0 | VALID |
| 7 | `eval run` | Free agents only (generated `experiment.toml`): oracle ×2, nop, two killed mutants, a half implementation | oracle passes, the rest fail |
| 8 | `bench report` | Funnel and quality metrics for this run | `bench-report/report.md` |

## Output

```
<work>/
  demo.log               every command's full output
  demo-summary.md/.json  per-step exit codes and timings
  candidates-tried.json  every candidate attempted and its verdict
  intel/ discover/       stage outputs
  tasks/<task_id>/       the task package (spec, patches, tests, validation evidence)
  harbor-tasks/<task_id> the Harbor task
  harbor-jobs/           Harbor validation trials
  results.sqlite         evaluation trials; eval-report/ renders them
  bench-report/          report.md, report.json
```

## Measured runs

The demonstration was run on FlashNotes from an empty directory on 2026-11-25. Outcome: **evaluated Harbor task
produced**, all 9 steps exit 0. The rank-1 candidate was accepted on its first try.

| Step | Seconds |
|---|---|
| 1. intel analyze (clone + manifest) | 6.4 |
| 2. discover run + validate | 1.2 |
| 3. task generate (sandboxed suites, 13 mutants, 4 semantic defects) | 443.8 |
| 4. task validate | 0.4 |
| 5. harbor export | 3.0 |
| 6. harbor validate (lint, oracle, nop, 4 negatives) | 1018.5 |
| 7. eval run (6 trials) | 603.5 |
| 8. bench report | 0.5 |
| **Total** | **about 35 minutes** |

Every pipeline output matched the first FlashNotes run byte for byte: manifest, features, spec, both patches
and all 47 Harbor task files. See [results.md](results.md#reproducibility).

## Failure handling, demonstrated

`scripts/fault_injection.py` runs the same engine with one deliberately broken input. The plan is altered in memory,
and the sandbox and gate run unchanged:

```powershell
.venv\Scripts\python.exe scripts\fault_injection.py out\intel\flashnotes --features out\discover\flashnotes\features.json --repo out\intel\flashnotes\_work\checkout --feature F-0c48c077fe --fault broken-reference --out out\rejected --work out\work-fault
```

- `broken-reference` drops the reference's `session.commit()`.
- `weak-tests` keeps one feature test.

Both must end `rejected`, and `harbor export` must then refuse them. The measured outcomes are in
[results.md](results.md#failure-handling).
