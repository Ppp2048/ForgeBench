# Harbor format and integration

Target version: **harbor 0.27.0** (PyPI, Apache-2.0, `Requires-Python >=3.12`), installed
2026-11-23 into `D:\sideproject\tool-builds\phase15\venv` on Python 3.13.14.
Source of truth: the installed package source (`site-packages/harbor/`), whose URLs point to
github.com/laude-institute/harbor and harborframework.com. Every statement below cites a file in
that package or a command run here. No tutorials were relied on.

`HARBOR_API_VERSION = "2026-10-30"` (`harbor/constants.py`).

## 1. Task directory structure

From `harbor/models/task/paths.py` and `harbor init --task` output:

```
<task>/
├── task.toml              # config (TaskPaths.CONFIG_FILENAME)
├── instruction.md         # what the agent is asked to do
├── README.md              # optional, for humans
├── environment/
│   └── Dockerfile         # agent environment (or docker_image in task.toml)
├── solution/
│   └── solve.sh           # reference solution (solve.bat on Windows tasks); discovered by name
├── tests/
│   ├── test.sh            # verifier entry point (test.bat for Windows); writes the reward
│   ├── Dockerfile         # verifier image when environment_mode = "separate"
│   └── test_*.py          # anything else the verifier needs
└── steps/<name>/…         # only for multi-step tasks (instruction.md, tests/, solution/ per step)
```

Command tested:
```bash
harbor init forgebench/sample-hello --task --no-package
```
It created exactly: `.gitignore, README.md, environment/Dockerfile, instruction.md,
solution/solve.sh, task.toml, tests/Dockerfile, tests/test.sh, tests/test_outputs.py`.

## 2. task.toml schema (`schema_version = "1.4"`)

Model: `harbor/models/task/config.py` (`TaskConfig`, line 853). Full JSON Schema saved with
`harbor task schema` (25 KB, top-level keys: `agent, artifacts, environment, metadata,
multi_step_reward_strategy, schema_version, solution, source, steps, task, verifier`).

| Section | Fields (with defaults, from source) |
|---|---|
| top level | `schema_version="1.4"`, `task` (package info: `name`, `version`, `description`, `authors`, `keywords`), `metadata` (free dict), `source`, `artifacts` (paths to collect from the agent env), `steps`, `multi_step_reward_strategy` |
| `[agent]` | `timeout_sec`, `user`, `network_mode`, `allowed_hosts` |
| `[environment]` | `build_timeout_sec=600`, `docker_image`, `os` (`linux`/windows), `cpus`, `memory_mb`, `storage_mb`, `gpus`, `gpu_types`, `tpu`, `mcp_servers`, `env`, `skills_dir`, `healthcheck`, `workdir`, `allow_internet`, `network_mode="public"`, `allowed_hosts` |
| `[verifier]` | `timeout_sec=600`, `env`, `user`, `environment_mode` (`shared`/`separate`), `environment` (same schema as `[environment]`), `collect` (commands run in compose services before artifact collection), network policy |
| `[solution]` | `env` |

## 3. Agent environment vs verifier environment

`VerifierEnvironmentMode` (`config.py:573`):
- **shared**: the verifier runs in the agent's container after the agent finishes.
- **separate**: the verifier runs in its own container built from `tests/Dockerfile`.
  Default is `separate` when a verifier `environment` is set; `harbor init` scaffolds
  `environment_mode = "separate"`.

In separate mode the agent's work reaches the verifier only through **`artifacts`**: listed paths
are collected from the agent container and "re-materialize at their original source path" in the
verifier (`harbor/trial/artifact_handler.py`, class docstring). Our sample sets
`artifacts = ["/app"]`.

## 4. How hidden tests are isolated

- `/tests` is "Copied over by the Verifier after the agent runs" (`models/trial/paths.py:34`);
  `Verifier.verify()` uploads the tests dir with `environment.upload_dir(..., target_dir=/tests)`
  (`verifier/verifier.py:209-222`).
- In **separate** mode the agent container never receives the tests at all; in **shared** mode
  they arrive only after the agent phase (the agent could still tamper with the environment
  beforehand, e.g. by editing installed packages).
- `harbor lint` rule `agent-image-test-leak` flags `COPY/ADD` of grading or solution files into
  the agent image (`lint/task.py:604-607`).

## 5. Reference solution execution

`OracleAgent` (`harbor/agents/oracle.py`) finds `solution/solve.sh` (OS-aware discovery),
uploads `/solution` into the agent container and runs it; `/solution` is "Copied over by the
OracleAgent only" (`models/trial/paths.py:31`). Oracle logs go to `/logs/agent/oracle.txt`.

## 6. Reward contract

The verifier script writes either:
- `/logs/verifier/reward.txt`: a single number (`_parse_reward_text`, must be finite), or
- `/logs/verifier/reward.json`: a JSON object of numeric, finite values (`_parse_reward_json`).

Stale reward files are deleted before verification (`_remove_reward_files`). Paths:
`models/trial/paths.py:47-48`. The scaffold's `test.sh` writes `1`/`0` from the pytest exit code
and a CTRF report to `/logs/verifier/ctrf.json`.

## 7. Commands (all run here)

| Purpose | Command | Result |
|---|---|---|
| Scaffold | `harbor init <org>/<name> --task` | Works; crashes after writing files when printing `✓` on a cp1252 console. Fix: `PYTHONUTF8=1` |
| Print schema | `harbor task schema` | JSON Schema written |
| Static validation | `harbor lint <task>` | exit 0 with default rules |
| Strict validation | `harbor lint <task> --select ALL --json` | Initially 3 findings: `unpinned-image` ×2, `root-agent`. After pinning image digests and `agent.user = "agent"`: exit 0 |
| Reference run | `harbor run -p <task> -a oracle -o <jobs> -q` | **Mean 1.000**, 1 trial, 0 exceptions, 34 s trial (1 m 54 s including first image builds) |
| Null-agent run | `harbor run -p <task> -a nop -o <jobs> -q` | **Mean 0.000**, 30 s |
| LLM quality check | `harbor check <task>` | **Not run**: uses an agent (default `claude-code`, model `claude-sonnet-4-6`) and needs model credentials |

Trial output layout (observed in `harbor-jobs/oracle-1/<trial>/`): `agent/oracle.txt`,
`artifacts/app/calc.py`, `artifacts/manifest.json`, `config.json`, `lock.json`, `result.json`,
`trial.log`, `verifier/ctrf.json`, `verifier/reward.txt` (= `1`), `verifier/test-stdout.txt`
(2 passed).

## 8. The sample task (validated)

Kept at `phase-1.5/sample-harbor-task/`. The agent must add `multiply(a, b)` to `/app/calc.py`;
hidden tests check `multiply` and that `add` is unchanged. Separate verifier, pinned images:
- agent image `python:3.12-slim@sha256:5e2bdb1b…4fa5b`, non-root user `agent`
- verifier image same base + `uv:0.9.7@sha256:ba4857bf…e142`, `pytest==8.4.1`, `pytest-json-ctrf==0.3.5`

Oracle 1.0, nop 0.0, `harbor lint --select ALL` clean.

## 9. Version-specific notes and limitations

- Requires Python ≥3.12; we used 3.13 (3.14 not tried for Harbor).
- Windows host: `harbor init` needs `PYTHONUTF8=1`; a `SyntaxWarning` from `cli/tasks.py:111`
  appears on every command (harmless). Line endings in task files must be LF for bash scripts;
  `git` here has `core.autocrlf=true`, so ForgeBench must write/checkout with LF explicitly.
- The default `harbor check` rubric (`cli/quality_checker/default-rubric.toml`) says test
  dependencies "should be installed in the test.sh script", while the lint rules
  `verifier-runtime-install` / `verifier-network-download` and the separate-mode scaffold install
  them in `tests/Dockerfile`. The rubric appears older than the separate-verifier design. Follow
  the lint rules.
- Network: default `network_mode = "public"`; ForgeBench tasks should restrict the agent network
  where possible (not tested here).

## Unresolved

1. Exact Harbor dataset/registry packaging for publishing many tasks (`harbor publish`,
   `[task]` package section) was not exercised.
2. `harbor check` output on a ForgeBench task (needs credentials).
3. Behaviour with large repo environments (image size, build time) is unmeasured.
