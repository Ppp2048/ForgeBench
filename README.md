# ForgeBench

**A CLI for turning supported, pinned software repositories into testable coding tasks.** ForgeBench analyzes a repository, nominates candidate behaviors, generates a task specification, reference patch and tests, then exports tasks to Harbor for controlled validation.

[Quickstart](#quickstart) · [Architecture](#architecture) · [Results and evidence](#results-and-evidence) · [Limitations](#limitations) · [Documentation](#documentation)

> **Release status:** five Click tasks have technical evidence; the judge-facing release is not yet frozen. The dashboard shows captured results, not live benchmark execution. Do not infer judge readiness from a successful local build.

## What ForgeBench does

Given a repository URL or local checkout and an exact commit, the CLI creates a structural analysis and candidate list. A compatible profile can then produce a task package with instructions, a reference implementation, feature tests and regression checks. A quality gate checks the generated work before Harbor export. Unsupported profiles, missing anchors and failed checks are recorded as declines or failures rather than silently counted as accepted tasks.

The organizer workflow exercised here uses [Click 8.5.1](https://github.com/pallets/click) at commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` and Harbor **0.25.0**. Its five distinct behaviors concern parameter provenance, echo terminators, grouped help, ISO date-time parsing and confirmation retries. Analysis supports additional languages and frameworks; that does not mean task generation works for every repository. See [limitations](docs/competition/limitations.md).

## Architecture

![ForgeBench architecture: pinned source through analysis, supported generation, Harbor trials and captured evidence](docs/competition/assets/forgebench-architecture.svg)

1. **Pin and analyze:** resolve a commit and produce a versioned manifest with repository and test evidence.
2. **Nominate and preflight:** rank candidates and check whether an adapter supports their language, layout and source anchors.
3. **Generate and validate:** produce the spec, reference and feature tests; run baseline, reference and regression checks in the supported execution environment. Failed quality checks do not become accepted tasks.
4. **Export and evaluate:** produce Harbor task directories and run the reference, no-op and recorded controls. A regression failure forces a zero reward; infrastructure failures are distinct from a valid zero.
5. **Audit and inspect:** retain task and export provenance and trial evidence. The optional local dashboard renders a captured audit; it does not start a benchmark merely by opening a page.

**Trust boundary:** in the tested Click verifier, submitted application code and pytest share a runtime. These controlled trials do not prove a protected grader against adversarial submissions or broad containment of arbitrary builds. Read the [architecture](docs/competition/architecture.md), [release scope](docs/competition/release-scope.md) and [limitations](docs/competition/limitations.md) before extending the system.

## Results and evidence

| Measure | Captured result | Scope |
|---|---:|---|
| Distinct Click packages technically verified | 5 of 5 | Official pinned input; judge-ready handoff remains open |
| Audited Harbor trials | 21 | 17 reused for byte-identical exports; four fresh on the corrected ISO export |
| Reference / no-op | 5 score 1 / 5 score 0 | Controlled implementations |
| Known-wrong controls | 11 below 1 | Three scored 0.5; the others scored 0 |
| Infrastructure errors | 0 | In the audited trial set |

Each trial reported 2,461 cases, including 25 upstream platform skips. The Echo `ignore-no-newline` control had 1,971 regression passes versus 2,434 for its reference: a decrease of 463, with reward 0. A separate FlashNotes package is private rehearsal evidence, not an official Click sample. Historical project results are retained in [the earlier README](docs/competition/historical-readme-dec4.md); they are not claimed as verification of this release.

The [release preflight](docs/competition/release-preflight.md), [organizer contract](docs/competition/india-kit.md) and [engineering audit](docs/competition/engineering-audit.md) explain provenance, test coverage and open handoff gates. The local source candidate and evidence need a final revision-to-artifact reconciliation before publication or submission.

## Quickstart

The CLI requires Python 3.12 or newer. The reproducibility path below uses Python 3.13, [uv](https://docs.astral.sh/uv/), Git, and a Linux Docker engine. macOS users can run the Linux engine through Docker Desktop. Dependency installation and uncached images require network access. Use a dedicated writable output directory with sufficient disk space; preserve existing runs and do not reuse a live Harbor jobs directory.

For a local development installation on macOS or Linux:

```sh
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/forgebench --help
```

The following handoff runbook pins the known Click input and checks the chosen ForgeBench revision. **It runs generation and Harbor trials and can take significant time and disk space.** Use existing captured reports for a demonstration when a run is already active or the environment is unsuitable. Do not run it against an untrusted repository without reviewing the execution and isolation limitations.

```sh
set -eu
: "${FORGEBENCH_RUN_ROOT:?Set an absolute output directory}"
: "${FORGEBENCH_RELEASE_SHA:?Set the frozen ForgeBench commit}"
case "$FORGEBENCH_RUN_ROOT" in
  /*) ;;
  *) printf '%s\n' 'Use an absolute output directory' >&2; exit 1 ;;
esac
test -z "$(git status --porcelain)"
test "$(git rev-parse HEAD)" = "$FORGEBENCH_RELEASE_SHA"
printf '%s\n' "$FORGEBENCH_RELEASE_SHA"
docker version --format '{{.Server.Os}}/{{.Server.Arch}} {{.Server.Version}}'
test "$(docker version --format '{{.Server.Os}}')" = linux
df -kP / | awk 'NR == 2 { enough = ($4 >= 7340032) } END { exit !enough }'
mkdir -p "$FORGEBENCH_RUN_ROOT"
run=$(mktemp -d "$FORGEBENCH_RUN_ROOT/click-track1.XXXXXX")
mkdir "$run/tmp"
export TMPDIR="$run/tmp" FORGEBENCH_TMP="$run/tmp"
uv venv --python 3.13 "$run/forgebench-venv"
uv pip install --python "$run/forgebench-venv/bin/python" .
uv venv --python 3.13 "$run/harbor-venv"
uv pip install --python "$run/harbor-venv/bin/python" harbor==0.25.0
export FORGEBENCH_HARBOR="$run/harbor-venv/bin/harbor"
test "$("$FORGEBENCH_HARBOR" --version)" = 0.25.0
fb="$run/forgebench-venv/bin/forgebench"
ref=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
repo="$run/click"
git clone --no-checkout https://github.com/pallets/click.git "$repo"
git -C "$repo" checkout --detach "$ref"
test "$(git -C "$repo" rev-parse HEAD)" = "$ref"
test -z "$(git -C "$repo" status --porcelain)"
printf '%s\n' "$run"
"$fb" intel analyze "$repo" --ref "$ref" --out "$run/intel/click" --validate
"$fb" discover run "$run/intel/click" --repo "$repo" --out "$run/discover"
"$fb" discover validate "$run/discover"
"$fb" task generate "$run/intel/click" --features "$run/discover/features.json" \
  --repo "$repo" --out "$run/tasks" --work "$run/gen" --workers 1 \
  --feature F-a9bb2a4447 --feature F-afa48710a2 --feature F-901f00121d \
  --feature F-00beaac1b4 --feature F-19dcac5d9c
set -- "$run"/tasks/*
test "$#" -eq 5
for package do
  "$fb" task validate "$package"
done
"$fb" harbor export "$run/tasks" --repo "$repo" --out "$run/harbor-tasks" --track1
"$fb" harbor validate "$run/harbor-tasks" --packages "$run/tasks" --jobs "$run/harbor-jobs"
```

The output directory contains the analysis, candidate list, generated task packages, Harbor exports and job records. Inspect the validation report and raw trial results; a missing reward, timeout or infrastructure error is not a successful test. The historical clean bootstrap was verified through discovery and re-export on a Mac with a Linux ARM64 engine; an independent judge host has not been tested. The full command above has not been rerun on this README-only revision.

## Captured evidence dashboard

The [local dashboard](web/README.md) uses OpenUI components to inspect a known, hash-checked captured audit. It runs on loopback and labels saved results as captured, not live. The original audit is not bundled here and its default path is specific to the original SSD, so another machine will see an unavailable-evidence message until an authorized audit is made accessible. The local interface is a prototype; full visual and interaction parity remain unverified. The CLI remains the task-generation engine.

## Limitations

- Task generation uses profile-specific recipes and source anchors; arbitrary repositories are not guaranteed to work. Static analysis can report unresolved calls or conditional framework behavior.
- The tested verifier shares a runtime between submitted code and pytest; adversarial verifier integrity and broad untrusted-build isolation have not been established.
- The recorded trials use reference, unchanged and scripted controls. Real-agent difficulty calibration and a judge-host replay remain unverified.
- Hosted Jenkins, GitLab CI and a SonarQube quality gate are not established by local checks. CI results must be reported for their exact revision and runner.
- The captured dashboard is not a live run and does not by itself establish release or judge access.

## Documentation

- [Organizer contract and reproducible Click procedure](docs/competition/india-kit.md)
- [Release scope and preflight](docs/competition/release-scope.md)
- [Evidence, audit and limitations](docs/competition/engineering-audit.md)
- [Repository intelligence](docs/intel/README.md) · [Discovery](docs/discover/README.md) · [Task generation](docs/tasks/README.md) · [Harbor export](docs/harbor/README.md)
- [Recording run-of-show](docs/competition/recording-run-of-show.md) · [Historical project README](docs/competition/historical-readme-dec4.md)

ForgeBench's license and upstream notices are included in the repository and task packages. Confirm the exact distribution scope and retain those notices in any release.
