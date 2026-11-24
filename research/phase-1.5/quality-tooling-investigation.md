# Quality tooling investigation

## Mutation testing

### Tested: mutmut (Python)

- Version 3.8.1, BSD-3-Clause. Run **inside Docker** (mutmut does not support native Windows;
  we did not try it on the host).
- Target: `subfactorial` at `504b087`, source exported with `git archive` into
  `tool-builds/phase15/mutate/` (not a worktree).
- Config in `setup.cfg`: `[mutmut] source_paths = more_itertools/`.
- Command: `mutmut run "more_itertools.more.x_subfactorial*"` then `mutmut results --all true`.
- Result: **12 mutants generated, 12 killed**, 205 s including `pip install` and mutmut's
  per-test stats collection.
- Problems hit: (1) `paths_to_mutate` / `tests_dir` are deprecated in 3.x
  (warnings name `source_paths`); (2) pointing `source_paths` at the single file `more.py` made
  mutmut copy only that file, so the package failed to import ("failed to collect stats"); the
  whole package must be the source path, with the run limited by a mutant-name glob.

Meaning for ForgeBench: a feature's F2P tests should kill most mutants **inside the feature's
changed functions**. This catches tests that only fail on a missing name and assert little.

### Researched, not tested

| Tool | Language | Notes |
|---|---|---|
| Cosmic Ray | Python | Alternative to mutmut; not tested |
| StrykerJS | JS/TS | Standard JS mutation tool; not tested |
| PIT (pitest) | Java | Standard JVM mutation tool; not tested |

## Flaky-test detection

### Tested: pytest-flakefinder

- Version 1.1.0, Apache. In Docker against the feature checkout (read-only mount).
- `pytest --flake-finder --flake-runs=50 tests/test_more.py -k TestSubfactorial`:
  **150 passed** (3 tests × 50), 7.5 s. No flakiness.

### Built into the prototype

`validate_feature.py --runs N` reruns base and feature and marks any test whose outcome changes
as unstable (Run 1: 3 runs, 0 unstable).

### Researched, not tested

pytest-rerunfailures (retries; hides flakiness rather than detecting it), pytest-randomly /
pytest-random-order (order dependence), iDFlakies-style order-shuffling studies (Java).

## Harbor's own checks

| Check | Type | Tested | What it covers |
|---|---|---|---|
| `harbor lint` (18 rules) | Static, deterministic | **Yes**: default and `--select ALL` on the sample task | Config validity, unknown fields, root agent, pinned images, unpinned Python deps, verifier runtime installs/downloads, test/solution files copied into the agent image, compose privileges and bind mounts |
| `harbor check` | LLM rubric via an agent (default `claude-code`, `claude-sonnet-4-6`) | **No** (needs credentials) | 11 criteria in `cli/quality_checker/default-rubric.toml`: behaviour in instruction vs tests (both directions), informative tests, anti-cheating, structured-data schema, pinned deps, typos, tests/solution in image, test deps in image, hard-coded solution, file references mentioned |
| Oracle / nop runs | Execution | **Yes**: 1.0 / 0.0 | Solution solves the task; doing nothing fails |

## Answer leakage and anti-cheating (ForgeBench-specific)

Found or reasoned from this phase's experiments:

| Leak path | Why it matters here | Check |
|---|---|---|
| **Git history in the environment** | The base checkout's `.git` can contain the feature commit (e.g. a full clone), letting the agent `git log`/`git show` the answer | Build the environment from `git archive` of the base commit, or a fresh repo with one commit; assert the feature SHA is unreachable |
| **Upstream package installed** | `pip install more-itertools` (latest) in the image would already contain `subfactorial` | Install the project from the base source only; scan site-packages for the feature's symbols |
| Tests or solution in agent image | Direct answer | `harbor lint` `agent-image-test-leak` (reuse) |
| Network access during the agent phase | Agent could fetch the upstream repo | Restrict `network_mode`/`allowed_hosts` (Harbor fields exist; not tested) |
| Docs/changelog at base already describing the feature | Partial answer | Diff check on docs files |
| Tests that only check presence of a name | Weak task, easy to game with stubs | Mutation score on the feature's functions; reject AttributeError-only F2P sets |
| Canary strings | Detect training contamination later | `harbor init --include-canary-strings` (exists; not tested) |

## What to delegate vs build

| Capability | Decision |
|---|---|
| Static task linting | **REUSE** `harbor lint --select ALL` |
| Oracle/nop sanity runs | **REUSE** `harbor run -a oracle` / `-a nop` |
| LLM task-quality review | **DEFER** `harbor check` until credentials and budget exist |
| Mutation testing (Python) | **ADAPT** mutmut in Docker, limited to the feature's functions |
| Flakiness | **BUILD** (trivial) repeated runs in the validator; optional REUSE pytest-flakefinder |
| Leakage checks (git history, upstream package, docs) | **BUILD**: ForgeBench-specific |
| JS/TS and Java mutation | **DEFER** until those languages are in scope |
