# India organizer contract and Click intake

**Dec 2 artifact audit:** The final local Click set passed Harbor for **5 / 5 packages** on the organizer input. The audit matched 21 raw trials to the exact exports and found zero infrastructure exceptions. Teammate integration, spec sign-off and judge-facing artifacts are pending. [Final audit](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)

Verified on Dec 2, 2026 (IST) from the signed-in Hack2skill Resources page in Dia and the organizer document linked there. The page supplies the eligible repositories and Harbor version. The detailed guide supplies the selection rules, package count and grading contract. [Hack2skill Resources](https://hack2skill.com/event/innodata/dashboard/resources) · [Participant Guide & Technical Specifications](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit?tab=t.0#heading=h.alwe40qrso5m)

The plain-text source export is stored on the SSD in `/Volumes/ForgeBenchRuns/organizer-kit-20261202/`. SHA-256 `f3a16e7b6faadd308ba2da48ca697d88ada0807cf1e3726680fb92e758bc7fe9`.

| Organizer requirement | ForgeBench release evidence needed |
|---|---|
| Choose exactly one of `pallets/click`, `colinhacks/zod` or `open-source-parsers/jsoncpp`. Teams choose a recent stable commit that builds and passes its original tests. | Capture the clean original checkout and its full 40-character commit SHA. Record the SHA under `base_commit` in each `task.toml` along with repository and license metadata. |
| The pipeline automatically produces **five substantively different tasks** from that one repository. Tasks add features or change behavior, and the proposed feature must be absent from upstream. | Show automation from the unchanged baseline, a novelty check, five different public behavior contracts and their requirement-to-test maps. |
| Host uses Git and Docker. Evaluator uses **Harbor 0.25.x** and the repository's native test runner. | Pin an exact 0.25.x release for reproduction. Use pytest for Click and verify each task in the required Docker environment. |
| Each task has `instruction.md`, reference patch under `solution/`, verifier/test assets under `tests/`, a starting-state Dockerfile under `environment/` and `task.toml`. | Inspect each export and emit the required `tests/fail_to_pass.json` and `tests/pass_to_pass.json` lists. Verify that the agent phase exposes the instruction and starting code, with reference and grading assets withheld. |
| No-op reward 0 with unchanged regressions, oracle reward 1 with full passes. A failed regression forces 0. With green regressions, the reward is the fraction of passing feature checks. Environment crashes have null reward. | Verify both controls and inspect native test collection and infrastructure outcomes. Exercise a partially correct implementation to prove fractional grading. Preserve known-wrong cases and mutation evidence. |
| Deliver runnable source, inspectable samples, validation evidence, a design explanation, and an end-to-end demo. | Reproduce from a clean workspace, identify tooling and run metrics, preserve failure evidence and manual fixes, and review distribution rights before handoff. |

## Selected candidate baseline

**Click 8.5.1**, `https://github.com/pallets/click.git` at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Chosen because its Python/pytest/uv workflow can reuse ForgeBench's existing runtime and test evidence code. The Git release tag is annotated. The peeled commit SHA matches the clean SSD checkout. The upstream license is BSD-3-Clause. [Click 8.5.1 release](https://github.com/pallets/click/releases/tag/8.5.1)

- **Local baseline:** Installed with the upstream lock using `uv sync --frozen --no-default-groups --group tests --python /opt/homebrew/bin/python3.13`. Python 3.13.13, uv 0.13.9, pytest 9.0.2 on Mac ARM. Standard pytest reported **2,433 passed, 25 platform skips, one upstream xfail and 31,000 upstream stress cases deselected**. The checkout stayed clean. The log and JUnit are `click-baseline.log` and `click-baseline.xml` in the SSD intake directory.
- **Pipeline baseline and nomination:** `intel analyze` parsed 91 files with zero parse failures and wrote a valid manifest. The original discovery found zero tasks. The Click adapter now uses verified source symbols to nominate five recipes and produces anchored edits, test mappings and semantic controls for each. The regenerated FlashNotes discovery output was byte-identical to its baseline.
- **Click runtime preparation:** The source-layout profile imports from the mounted `src/` tree, formats only generated Python files, and preloads a pinned Flit backend for an offline editable install. The dependency-only host check exposed missing distribution metadata in test collection. After the offline install using uv 0.9.7 and Flit 3.12.0, the standard host suite again passed all 2,433 executed passing cases with the same skips and xfail. The profile maps `/work/src` to `/app/src` in the export. See `click-profile-check.LXkQL5/` under the SSD intake for the collection failure, install log and rerun XML.
- **Harbor contract implementation:** `forgebench harbor export --track1` writes Click provenance and SPDX metadata, a full `base_commit`, and the organizer's two test lists. It requires observed baseline failures for the feature list and checks the regression list against the original passing suite. The grader records the feature pass fraction with green regressions, forces 0 for regression failures, and leaves the reward file absent on infrastructure failure. Validation requires Harbor 0.25.0, a fresh jobs directory, reference 1, no-op 0 with preserved regressions, and all recorded semantic controls below 1 with complete tests. The agent and verifier request no network and run in separate environments.
- **Harbor preflight:** Harbor 0.25.0 emitted zero lint findings on a synthetic Track 1 export. The host tests covered partial grading (0.5), regression failure (0), missing reports/timeouts (null), and rejection of a reused job directory. ForgeBench tests reported 173 passed and one existing missing-fixture skip. These checks are in `/Volumes/ForgeBenchRuns/runs/forgebench-track1-suite.e60MgM/`. The legacy FlashNotes re-export matched its saved 0.27.0 input byte for byte.
- **First Click Harbor run:** Five of five packages passed Harbor 0.25.0. The 21 trial results were checked against their JUnit records. [First-build trial audit](</Volumes/ForgeBenchRuns/runs/click-track1.ZTXJj7/trial-audit.json>)
- **Revised task checks:** After specification review, strengthened cases and clarified contracts passed host checks, Docker generation and all 21 Harbor trials. A later ISO diagnostic fix changed one export. The clean-source replay regenerated all five packages and reproduced the four unchanged exports byte for byte. The changed ISO export has its own Harbor run. [Revised trial audit](</Volumes/ForgeBenchRuns/runs/click-hardened-docker.UgbuwD/trial-audit.json>) · [Clean-source replay](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/reproduce.log>)
- **Docker generation recovery:** The first Click Docker run ended after a missing pager caused 24 baseline test failures and the task ID schema rejected `iso8601`. The successful retry pins `less=668-1` and accepts digits in the task pattern suffix. The first attempt is preserved at `/Volumes/ForgeBenchRuns/runs/click-track1.Xu9RzE/`. The retry launch log is `/Volumes/ForgeBenchRuns/runs/click-track1-launch.JrvcSa/console.log`. [Debian pager package](https://packages.debian.org/trixie/less)

The host check establishes that Click builds and its standard suite runs from the locked release. The separate upstream stress run also passed all **31,000** cases in 1,190.49 seconds. The log and XML are `click-stress.log` and `click-stress.xml` on the intake SSD. Harbor uses the standard suite and its separately recorded Docker baseline.

## Click host behavior evidence

Each reference ran in a separate checkout of the pinned release. For each row, the two feature cases failed on base, passed on the reference and passed both reruns. Each full reference suite recorded 2,435 passes with the upstream skips and xfail. The host replay applied the same source plans and mutation selection as the generator. It did not use the Docker gate or produce official packages. Its script, patches, test XML and per-candidate results are in `/Volumes/ForgeBenchRuns/runs/click-feature-recheck.een8BV/`.

| Feature | Different behavior | Detected mutants | Semantic controls detected |
|---|---|---:|---:|
| `F-a9bb2a4447` | Opt-in ISO 8601 date parsing with timezone offsets | 10/13 | 2/2 |
| `F-afa48710a2` | Confirmation retry budget for invalid answers | 13/16 | 2/2 |
| `F-901f00121d` | Group help commands by name prefix while preserving dispatch | 12/14 | 2/2 |
| `F-00beaac1b4` | Parameter provenance snapshot and source filter | 7/7 | 3/3 |
| `F-19dcac5d9c` | Configurable text and binary echo terminators | 6/7 | 2/2 |

The five new interfaces were absent at the pinned source anchors and in a static check of the upstream tip `08b803cf32ceb2ae6a772c62d5da42757a897d44`. Human review of the generated specs remains open.

The serial Linux Docker retry passed **2,434 upstream tests** with 25 skips and zero failures. Each of the five references passed **2,436 tests** with both new features checks green, and the Docker mutation results matched the rows above. The five exports use the same pinned input. Harbor 0.25.0 reported zero findings in their combined `preflight-lint.json`.

An isolated copy of the ForgeBench source reproduced the official run's manifest and candidate list byte for byte. Its source tree is `440739293bada346d43772abfc4a28703acc8e15`. The source archive, complete patch and reproduction outputs are in `/Volumes/ForgeBenchRuns/runs/forgebench-clean-source.8Ei2OR/`. A separate Docker reproduction at `/Volumes/ForgeBenchRuns/runs/click-clean-reproduction.PyqQeK/` completed with exit 0. All five packages were accepted and their exported Harbor directories matched the first run byte for byte.

The final clean-source replay used Git tree `ce6f9c10db8ae6a3a81cf05af503f34e5327748a` derived from teammate base `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b`. A Git tree identifies the exact captured source contents. The final branch commit will come from the teammates' integration. ForgeBench's checkout suite passed 173 tests with one existing skip for an unavailable pinned fixture. The Docker references each passed 2,436 cases with the expected 25 upstream platform skips, and both feature reruns agreed. Docker 28.5.1 ran on Linux ARM64. Generation used Python 3.14.10, uv 0.11.3 and pytest 9.0.2 in `forgebench-env-click:5383cb5757d1` (image SHA-256 `e17720b8b8eed34e79531b55b04447e250bf18af3ff2c64e1f3d468044bacfe7`). [Source receipt](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/source.json>) · [ForgeBench JUnit](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/pytest.xml>)

| Final local package | Reference | No-op | Known-wrong controls |
|---|---:|---:|---|
| Parameter provenance | 1 | 0 | 0.5, 0.5, 0 |
| Echo terminator | 1 | 0 | 0, 0 |
| Grouped help | 1 | 0 | 0, 0 |
| ISO date-time | 1 | 0 | 0, 0 |
| Confirmation budget | 1 | 0 | 0.5, 0 |

The existing revised run completed 21 trials. The clean-source replay then regenerated all five exports and matched four byte for byte. A fresh run exercised four trials on the corrected ISO export only. The final audit uses those four ISO trials and 17 prior trials backed by byte-identical exports. Each trial reported 2,461 cases, including the same 25 upstream platform skips. The audit rechecked JUnit IDs, rewards, staging paths, zero errors and hashes. [Final audit and per-package hashes](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)

## Docker verification command

Run from the ForgeBench root once internal storage meets the build threshold. The Harbor step checks internal space before each trial, uses a fresh SSD jobs directory and retains the trial containers in line with the organizer example.

```zsh
(
set -eu
ssd=/Volumes/ForgeBenchRuns
intake="$ssd/organizer-kit-20261202"
source_repo="$intake/click"
ref=cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
test "$(git -C "$source_repo" rev-parse HEAD)" = "$ref"
test -z "$(git -C "$source_repo" status --porcelain)"
df -kP / | awk 'NR == 2 { enough = ($4 >= 7340032) } END { exit !enough }'
export TMPDIR="$ssd/tmp" FORGEBENCH_TMP="$ssd/tmp"
export FORGEBENCH_HARBOR="$intake/harbor-025/bin/harbor"
test "$("$FORGEBENCH_HARBOR" --version)" = 0.25.0
fb=.venv/bin/forgebench
run=$(mktemp -d "$ssd/runs/click-track1.XXXXXX")
print -r -- "$run"
"$fb" intel analyze "$source_repo" --ref "$ref" --out "$run/intel/click" --validate
"$fb" discover run "$run/intel/click" --repo "$source_repo" --out "$run/discover"
"$fb" discover validate "$run/discover"
"$fb" task generate "$run/intel/click" --features "$run/discover/features.json" \
  --repo "$source_repo" --out "$run/tasks" --work "$run/gen" --workers 1 \
  --feature F-a9bb2a4447 --feature F-afa48710a2 --feature F-901f00121d \
  --feature F-00beaac1b4 --feature F-19dcac5d9c
for package in "$run"/tasks/*; do
  "$fb" task validate "$package"
done
"$fb" harbor export "$run/tasks" --repo "$source_repo" --out "$run/harbor-tasks" --track1
"$fb" harbor validate "$run/harbor-tasks" --packages "$run/tasks" --jobs "$run/harbor-jobs"
)
```

## Clean-checkout runbook for the handoff

Use the ForgeBench checkout at the revision recorded by the teammates in the release handoff. The command targets the known Click repository and installs Harbor 0.25.0. It assumes Git, uv, a Linux Docker engine and space for Docker images. Dependency installation and uncached image builds need network access, including the Debian repository for the pinned pager package. Set `FORGEBENCH_RUN_ROOT` to an absolute writable directory and `FORGEBENCH_RELEASE_SHA` to the full handoff commit.

The bootstrap ran through discovery from a fresh local checkout with newly installed environments and a full clone of the pinned Click commit. The manifest records the checkout path and whether the history is shallow. Those fields and their dependent hashes changed. Analysis and candidate contents matched. The newly installed CLI validated all five captured packages and re-exported identical Harbor directories, which passed per-task lint with zero findings. Generation and Harbor trial evidence still comes from the audited Docker runs on macOS with a Linux ARM64 engine. A separate judge host remains untested. [Bootstrap log](</Volumes/ForgeBenchRuns/runs/forgebench-team-handoff.pBoldM/portable-bootstrap.log>) · [Provenance and package readback](</Volumes/ForgeBenchRuns/runs/forgebench-team-handoff.pBoldM/portable-provenance.log>)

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

Check each generated package and raw trial result before counting it. Preserve the complete jobs directory on failure so build, staging, collection and grading errors are diagnosable. Use the new run's own manifest and trial evidence when the checkout provenance changes. For the recording, open existing outputs from the evidence record.

[Release scorecard](forgebench-goal.md) · [Release scope](release-scope.md)
