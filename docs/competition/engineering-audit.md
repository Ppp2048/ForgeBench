# ForgeBench engineering audit: Mac handoff

**Baseline:** `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b`. Both the fork and parent advertised only `master` at this commit on Dec 2. The pasted later verifier session is historical evidence, not source code in either advertised branch. It is not appropriate to credit its reported changes as implemented here.

## What to trust

| Area | Finding | Decision |
|---|---|---|
| Repo intelligence and feature selection | Implemented in `src/forgebench/intel` and `src/forgebench/discover`. Two fresh Mac runs against FlashNotes `4f0b0de337a6026e6a3f69a673909f07fd4c141d` reproduced the old manifest and feature checksums byte for byte. Both found 25 candidates (12 selected). | Cite as fresh cross-platform evidence for analysis and discovery only. |
| Generation and validation | Concrete adapters, source/test patches, baseline and reference suites, quality gates and negative controls exist. Historical evidence records 9 accepted from 12 attempts and 37/37 semantic defects caught. The gates check regression outcomes and do not let timeouts inflate the qualifying mutation score. | Real prototype. Do not equate 9/9 gated packages with 100% yield or real AI-agent performance. |
| Verifier boundary | Baseline packages bundle grading files separately, but the task-owned application and grade-contributing tests do not have an independently verified execution boundary. The later verifier branch was not recovered. | Development fixture use only; do not publish this as suitable for arbitrary untrusted submissions. Grade feature and regression behavior from a separate trusted test runner for each release profile before making stronger claims. |
| Regression and task-spec fidelity | In baseline, the PetClinic deletion adapter asserts “Owner Deleted.” The pasted later migration reports dropping that check; that migration is not in this checkout. Human review is pending. Three operator mutants survived in historical results. | Keep the assertion or make an explicit product decision; do not enforce undocumented behavior just to improve mutation score. Review spec, reference and test map independently for each submitted task. |
| Portability | Fresh macOS/ARM Python 3.13 baseline: **151 passed, 1 skipped**; the three Docker fixture tests ran. Added a self-contained exporter integration test on the local review branch: **152 passed, 1 skipped**. The older full exporter/Harbor test still needs an external task package and checkout and has Windows-only defaults. No CI workflow is checked in. | Do not report an all-green end-to-end suite. The new fixture checks the export contract, not Harbor execution. Obtain a clean CI run and separate evidence from the actual judge demo. |
| Publishability | Private fork, missing root LICENSE, two checked-in Harbor export snapshots omit runnable payloads, and their notices do not clear public distribution. | Keep the fork private. Build a rights-reviewed public submission with contributor attribution and approved example artifacts only. |
| Scope | Python/Java generation is profile-specific; JavaScript/TypeScript analysis is not generation. Support is rule- and pattern-based, not arbitrary feature generation or history mining. | Match the official supplied repo and minimum artifact count before adding adapters. |

Fresh FlashNotes artifact SHA-256:
- Manifest: `a1a315515b9705d55d04eae313e2fe623679c62c7e63bed62e7fe8152e64c604`
- Feature output: `04d98396fd4c4e106412daa715bfe88963a2f467aa4756f068d8c2e588a363cb`

## Release gate

1. Confirm the India participant kit's repository/ref, output contract and required sample count.
2. Complete a documented clean run for the selected profile. Keep infrastructure failures and unrun cases distinct from task failures.
3. Require reference pass; no-op fail; at least one realistic near-miss fail; existing behavior preserved; every public requirement mapped to a behavior check.
4. Record source and ForgeBench commit, dependency image digest/architecture, tool versions, outcome, duration and artifact checksums. Keep baseline evidence separate from any later code revision.
5. Audit public materials for rights and secrets. Explain limitations clearly and do not call the verifier tamper-proof or claim model evaluation from scripted controls.

## Earlier system-test evidence: preservation and reuse

- Byte-compared all **69 tracked baseline files** in the original test tree and selected historical evidence paths against `6f7fac8`: no file changed. The new portable exporter test is additive.
- Rechecked the GitHub fork during the Click run. Its `master` still pointed to `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b`. An expanded byte comparison matched **109 original tracked files** across `tests/`, the archived competition evidence, `research/` and the historical results and reproducibility reports. The per-file SHA-256 receipt is `/Volumes/ForgeBenchRuns/runs/click-track1.ZTXJj7/teammate-baseline-integrity.json`. [ForgeBench GitHub baseline](https://github.com/somuai/ForgeBench/tree/6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b)
- The Click extension reuses the original repository manifest, candidate selection, patch generator, Docker quality gate, mutation runner and Harbor export path. Click adds the organizer-specific profile and grading behavior and uses Click's own upstream regression suite for its package verdicts. Later test additions live in separate files.
- Reconciled the committed task report, per-task reproducibility report and eight available task snapshots. All **40 listed acceptance criteria** in those eight snapshots have a test mapping. Mapping checks traceability; it does not prove the linked assertions cover every boundary case.
- The historical **654** is a sum of per-task baseline pass instances, including suites repeated across features, not 654 unique test cases. The reported **37/37** is the semantic-control result, not a perfect score over all mutants. Several operator variants survived in three tasks.
- Phase 5 reports that the 33 original Harbor negative results predate a change to agent-directory ownership. It records matching grader/solution checksums and new positive/no-op results. Preserve that evidence as documented; don't present those 33 negatives as independently re-executed on the final ownership revision.
- Git contains summaries, eight task snapshots and two partial Harbor package snapshots, not the teammate's complete logs and local run directories. If raw artifacts arrive, archive them unchanged with their original code SHA, platform and tool versions; compare artifact hashes before reusing outcomes. Never overwrite historical results with a Mac result.
- Reuse the original tests as release gates. For docs-only or isolated fixture additions, run the relevant automated suite. For a changed task, recipe, grader or execution boundary, rerun the affected behavior and integration cases on that exact revision. A historical pass is not a pass on new grading behavior.

## Fresh FlashNotes Mac baseline run

The original FlashNotes path ran unchanged on ARM macOS with Docker 28.5.1. The run is on the Samsung T7 SSD in the `ForgeBenchRuns` APFS image. It reproduced **133/133 baseline passes, six expected feature failures on base, 139/139 full reference passes, and 6/6 feature passes in each of two reference reruns**. The package was accepted and its checksums passed. Mutation evidence: **12/13** detected, including **4/4** semantic controls; one operator change survived. Harbor lint passed, reference reward **1**, no-op **0**, all 4 semantic negative rewards **0**, none skipped. The separate scripted experiment produced two normal oracle passes, a normal no-op rejection, and a normal partial-implementation rejection. Two additional scripted mutant trials failed at file staging with a permissions error and are **infrastructure failures, not valid negative results**. No model calls were made. Keep this result separate from the archived Windows runs. The active run path is recorded in `out/qa/current-demo-path.txt`.

## Dec 2 follow-up: stronger FlashNotes contract and scripted control staging

Both SSD follow-ups completed at the application/test level. Nothing in the teammate's tracked tests or archived evidence changed.

- **Updated FlashNotes package:** accepted, no failed gates, package integrity verified again in a standalone command. All six feature checks failed as intended on the original code; the reference passed 139/139 (133 regression checks and six feature checks); both feature reruns passed 6/6. The new 404 parity, empty 204 and repeated-delete assertions improved mutation detection from 12/13 to 13/13, including 4/4 semantic controls with no timeout credit. The first shell wrapper could not write the status file because `status` is a reserved zsh name after the pipeline; the standalone package validation and saved structured results establish the outcome. See the release gate below for the revised Harbor result.
- **Staging smoke on the original Harbor package:** ForgeBench control 0.1.1 staged two distinct known wrong implementations. Both trials produced reward 0 without exceptions, each reported 139 tests, and both kept 133/133 regression checks green. Their feature checks failed for the intended change (3/6 and 4/6 passed). This is direct runtime evidence that the Mac staging failure is resolved for this profile, not evidence for arbitrary packages or real model performance.
- **Reporting:** two failed fixture uploads from the original experiment remain unchanged on disk and are accounted for as infrastructure, not valid test outcomes, in the separately parsed evidence.

## Dec 2 release gate: restarted revised FlashNotes Harbor validation

Fresh SSD restart exited 0. Verified lint, reference (1 with 6/6 feature and 133/133 regression), no-op (0 with 0/6 feature and 133/133 regression), and four semantic negative trials (each 0 with 3/6 feature and 133/133 regression). All six reported all 139 tests, with no infrastructure exceptions and no skips. This clears G1 for the rehearsal package. The signed-in kit and subsequent Click validation have their own records. [India kit and Click evidence](india-kit.md)

## Final local Click readback

The final source archive reproduced all five accepted Click packages and their candidate list. Four Harbor exports matched the revised validated bytes. The ISO date-time diagnostic fix changed the fifth export, whose separate lint and four trials passed. The final matrix independently ties all five exports to 21 raw trials with zero infrastructure errors and the same 25 upstream platform skips per trial. The clean ForgeBench test suite reported 173 passes and one existing pinned-fixture skip. A fresh comparison matched 109 original tracked test, research and report files against the teammate base byte for byte. [Final package and trial audit](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>) · [Clean ForgeBench tests](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/pytest.xml>)
