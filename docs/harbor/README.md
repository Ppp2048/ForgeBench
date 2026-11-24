# Harbor integration (Phase 5)

ForgeBench exports its validated task packages as [Harbor](https://docs.harborframework.com/) tasks and validates
them with Harbor's own oracle and no-op agents. Target: **harbor 0.27.0** (task `schema_version = "1.4"`,
`HARBOR_API_VERSION = "2026-10-30"`). Everything is local: nothing is published, uploaded, or sent to a model.
Decisions: [research/phase-4.5/decisions-approved.md](../../research/phase-4.5/decisions-approved.md).

## Commands

```bash
# export (one package, several, or a directory of packages = batch); rejected packages are skipped
forgebench harbor export <package-or-dir>... --repo <checkout> [--repo <checkout2>] --out <tasks-dir>

# validate: harbor lint --select ALL, oracle (reward 1), nop (reward 0), negative checks (reward 0)
FORGEBENCH_TMP=D:/sideproject/tool-builds/tmp \
forgebench harbor validate <task-or-dir>... --packages <packages-dir> --jobs <jobs-dir> [--negatives N]
```

`FORGEBENCH_HARBOR` points at the Harbor CLI (default: the Phase 1.5 venv). Harbor is always started with every
credential-like or model-provider variable removed from its environment (`oracle.clean_env`).

## What a generated task looks like

| Path | Content | Source |
|---|---|---|
| `task.toml` | schema 1.4; `[[artifacts]] /app` (build outputs excluded); `[agent] user = "agent"`; `verifier.environment_mode = "separate"`; resources, timeouts, `[metadata]` | exporter |
| `instruction.md` | the validated spec (problem, interface, requirements, acceptance criteria, constraints, product decisions) plus how to run the existing tests; no test names, no grading details | `task.json` spec |
| `environment/Dockerfile` | the package's digest-pinned dependency recipe (`COPY . .` → `COPY deps/ .`), then a non-root `agent` user and the repository at the starting commit in `/app` | environment generator |
| `environment/deps/`, `environment/app/` | dependency build context (identical to ForgeBench's, so Docker reuses the validated layers); `git archive` of the starting commit with LF line endings | `git archive` |
| `environment/docker-compose.yaml` | service sidecars (fastapi: digest-pinned Postgres with a health check; `main` waits for it) | `environment.json` services |
| `solution/solve.sh`, `solution/files/` | oracle: copies the reference version of each changed file into `/app` | `reference.patch` applied with `git apply` |
| `solution/reference.patch` | the same change as a diff | package |
| `tests/Dockerfile` | verifier image: same dependency recipe + the grading files baked into `/tests` | environment generator |
| `tests/docker-compose.yaml` | a fresh Postgres for grading (never the agent's database) | |
| `tests/test.sh` | verifier entry point (below) | template |
| `tests/forgebench/` | `expected.tsv` (required tests), grader (`evaluate.py` or `Evaluate.java`), feature tests, pristine test directories of the starting commit | package + upstream tree |
| `LICENSES/` | upstream licence text + `NOTICE.md` naming the upstream files the solution modifies | Phase 4.5 D4 |
| `forgebench.json` | provenance and reproducibility: repository, commit, feature, engine and exporter versions, package checksums, base-image digests, lockfile hashes, validation summary, governance state, sha256 of every exported file and digests of the copied trees | exporter |

### Verifier

`tests/test.sh` runs in Harbor's **separate verifier environment** after the agent finishes:

1. writes reward `0` first, so any failure (missing `/app`, crash, broken build, grader error) leaves 0, with the
   reason in `/logs/verifier/forgebench/verifier-error.txt`;
2. **restores the repository's test directories** (`backend/tests`, `src/test`) from the starting commit and removes
   stale build output, so edits the agent made to tests or build caches are discarded;
3. installs the task's feature tests;
4. runs the full suite with the exact command ForgeBench validated (paths mapped `/work → /app`);
5. grades from the JUnit XML: **reward 1 only if every required test passed**: all feature tests and every test
   that passed on the reference (regression tests). Missing tests count as failures. Diagnostics go to
   `/logs/verifier/forgebench/{result.json,summary.txt,test-output.txt}`.

The grader is Python for Python stacks and a dependency-free Java source file (`java Evaluate.java`) for JVM stacks,
because the Maven/Temurin image has no Python and installing one would be a new download.

### Protection from the evaluated agent

- The agent image never contains tests, the solution or the grader (`harbor lint`'s `agent-image-test-leak` passes).
- Harbor 0.27 treats a `tests/Dockerfile` as **bundled tests**: `/tests` exists only in the verifier image.
- The verifier sees only the agent's `/app` (an artifact); databases and processes from the agent phase are gone.
- Test directories are restored from the starting commit before grading; build output (`target/`) is deleted.
- The agent runs as the non-root user `agent`.

Not protected (by design or by Harbor's architecture): the agent can change application code in any way, including
build files; a change that breaks or skips tests yields missing tests and reward 0.

## Validation pipeline

`forgebench harbor validate` (module `forgebench.harbor.oracle`) per task:

| Check | Expected |
|---|---|
| `harbor lint <task> --select ALL --json` | `[]` (no findings) |
| `harbor run -p <task> -a oracle` | reward 1 |
| `harbor run -p <task> -a nop` | reward 0, no exception |
| negative checks: each semantic defect the ForgeBench gate killed, applied at its recorded sites to `solution/files/` of a scratch copy (then formatted with the repository's own formatter when the build enforces one), run with `-a oracle` | reward 0 each, **with tests having run** (a build failure is inconclusive, not a pass) |
| `harbor --version` | 0.27.0 |

Results: `<jobs>/<task>/harbor-validation.json` plus Harbor's own job directories. Phase 5 results:
[validation.md](validation.md).

## Network

Tasks use `network_mode = "public"` for the agent and verifier. Harbor 0.27 implements `no-network`/`allowlist`
with an egress-control sidecar (built from `gogost/gost` plus an `alpine` kernel probe). Those images are not on
this machine, and pulling them needs separate approval. Nothing in the task needs the network at run time, because
every dependency is in the image.

## Limitations

- Agent runs are not part of Phase 5 (no model calls); `harbor check` is not used.
- `no-network` mode is untested (see Network).
- Tasks carry `spec_review = "pending"` and are for internal and private use only.
