# Harbor version and integration scope

Date: 2026-11-24. **[O]** = observed (a command, file or page was read). **[I]** = inferred.
Nothing was published, pulled or installed for this review.

## 1. Version status

| Fact | Evidence |
|---|---|
| Installed: `harbor 0.27.0` (+ `harbor_framework_client 0.3.0`) in `D:\sideproject\tool-builds\phase15\venv` | `site-packages/harbor-0.27.0.dist-info` [O] |
| Latest stable on PyPI: **0.27.0**, uploaded 2026-11-21T04:35. After it only dev builds: `0.27.1.dev202611210629`, `0.27.1.dev202611220625`, `0.27.1.dev202611230951` | https://pypi.org/pypi/harbor/json [O] |
| `requires_python >=3.12`, licence Apache-2.0 | same [O] |
| `HARBOR_API_VERSION = "2026-10-30"`, task `schema_version = "1.4"` | `harbor/constants.py`, `harbor task schema` (Phase 1.5) [O] |
| Official changelog stops at v0.26.0 (2026-11-13); no entry for 0.27.0 | https://docs.harborframework.com/changelog.md [O] |
| Configuration reference default `schema_version = "1.4"` | https://docs.harborframework.com/tasks/configuration.md [O] |

**0.27.0 is still the right target.** It is the newest stable release, it is what Phase 1.5 validated (lint clean,
oracle 1.0, nop 0.0), and nothing newer is stable. [O]

## 2. Differences that affect the exporter

| Topic | What we found | Exporter consequence |
|---|---|---|
| Documentation drift | The tutorial (`tutorials/create-a-task.md`) shows `version = "1.0"` and `[metadata] author_name`, while the configuration reference and the installed `harbor task schema` use `schema_version = "1.4"` [O] | Generate `task.toml` from the installed schema (`harbor task schema`), not from tutorials. Validate every generated file against it. |
| Verifier mode default | Docs: `shared` when both `environment_mode` and `[verifier.environment]` are omitted. Since v0.25.0, `harbor init` scaffolds `separate` [O] | Always set `verifier.environment_mode` explicitly; never rely on the default. |
| Network setting | `environment.allow_internet` is deprecated in favour of `network_mode` (`public` / `no-network` / `allowlist`) [O] | Emit `network_mode` only. |
| Multi-service tasks | `environment/docker-compose.yaml`; the service `main` is reserved for the agent, other services are sidecars reached by service name (`docs/tasks/multi-container.md`; `environments/docker/docker.py:399-523`) [O] | FastAPI tasks can declare Postgres as a sidecar. See section 4. |
| `no-network` with compose | Services without explicit `network_mode`/`networks` are routed through an egress-control sidecar (`docker.py:487-523`) [O]. Whether `main` → `db` traffic still works under `no-network` was **not tested** | Phase 5 spike (section 4). |
| Separate verifier + compose | The separate verifier environment is created with the same factory from the `tests/` directory (`trial/trial.py:1105-1130`), so a `tests/docker-compose.yaml` is probably honoured [I]. Not run | Phase 5 spike. |
| Windows host | `harbor init` crashes printing `✓` on cp1252 unless `PYTHONUTF8=1`; a harmless `SyntaxWarning` from `cli/tasks.py:111` on every command [O, Phase 1.5] | Run Harbor with `PYTHONUTF8=1`; write task files with LF. |
| Credentials collected automatically | For recognized agents, Harbor reads host variables (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `LLM_API_KEY`, …) (`docs/agents/agent-auth-resolution.md`) [O] | Run ForgeBench's Harbor commands with those variables removed from the environment (see the LLM policy). |

## 3. Recommendations

| Item | Recommendation | Approval needed? |
|---|---|---|
| Pinned version | `harbor==0.27.0` exactly, in a dedicated venv. Record `harbor --version` and `HARBOR_API_VERSION` in every exported task's metadata. Ignore `0.27.1.dev*` builds. | Yes: confirms the target |
| Scope | **Local only**: export, lint, oracle and no-op runs on this machine. **No `harbor publish`, no Harbor Hub upload, no registry login** until local tasks are reliable and the licensing review is resolved. | Yes |
| Acceptance checks per exported task | 1. `harbor lint <task> --select ALL --json` → no findings (any ignored rule is listed with a reason in `[metadata.harbor.lint]`). 2. `harbor run -p <task> -a oracle` → reward 1.0. 3. `harbor run -p <task> -a nop` → reward 0.0. 4. ForgeBench negative check: the same verifier run against each killed semantic defect, used as the "solution", → reward 0.0. 5. ForgeBench regression check: the verifier's regression stage passes on the reference. | Technical (part of Phase 5) |
| Commands not used | `harbor check` (needs an LLM agent and credentials), `harbor publish`, `upload`, `hub`, `auth` | Yes (see the LLM policy) |
| Postgres for FastAPI tasks | See section 4 | Technical; confirmed by spike |

## 4. FastAPI's Postgres dependency in Harbor

The FastAPI tests need a Postgres (`pgvector/pgvector:pg16`) reachable as `db`. ForgeBench currently runs it on a
per-run `--internal` network. Options:

| Option | Agent environment | Verifier | Pros | Cons |
|---|---|---|---|---|
| **A (recommended, pending spike)** | `environment/docker-compose.yaml`: `main` (app image) + `db` (pgvector, digest-pinned) | `separate` mode with `tests/docker-compose.yaml`: verifier image + its own fresh `db` | Matches Harbor's documented model; the agent can run tests while working; the verifier gets a clean database and never sees agent state except the artifacts | Two compose definitions; separate-verifier compose support is inferred, not tested |
| B | Same as A | `shared` mode (tests uploaded after the agent finishes) | Simplest; one compose file | The agent could tamper with the environment before tests arrive (for example by editing installed packages or conftest hooks) |
| C | Single image | `separate` mode, Postgres server installed in the verifier image and started by `test.sh` | No compose dependency in the verifier | Larger verifier image; not how the upstream repo runs its tests |

**Recommendation:** start Phase 5 with a one-task spike that tests option A under both `network_mode = "public"` and
`"no-network"`. Use A if both work. Fall back to C if separate-verifier compose does not work. B only as a last
resort, documented as weaker isolation.

Petclinic needs no service: its tests use in-memory H2.

## 5. Default recommendation evaluated

"Local integration and validation first; defer publishing until local tasks work reliably" is **supported**. Nothing
in 0.27.0 requires publishing for oracle/nop validation [O, Phase 1.5]. Publishing needs Harbor Hub auth that
was never exercised.
