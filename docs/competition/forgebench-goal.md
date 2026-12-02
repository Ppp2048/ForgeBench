# ForgeBench submission goal

**Outcome:** Make the India Innodata Coding Task Factory submission judge-ready by Dec 5 afternoon, with a clean-checkout reproduction on the official supplied input, multiple behaviorally distinct task packages, reviewable evidence and a short demo. Freeze the evidenced build by Dec 5 at 4 PM IST. Rehearse at 5 PM and leave Dec 5 evening (7–10 PM IST) to Soumyajit to record the demo. Dec 6 is upload and contingency only; target 8 PM IST for the submission handoff. This is a go/no-go decision, not a promise to pass every gate.

## North Star and release scorecard

**North Star: count of distinct, judge-ready task packages on the official pinned input.** The final local Click set has **5 / 5 technically verified** across 21 audited trials with zero infrastructure errors. The **judge-ready count is 0 / 5** pending teammate sign-off on the final branch and judge-facing artifacts. FlashNotes is **1 validated private rehearsal package**. [Final local evidence matrix](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)

**Guardrails:** 0 regressions, 0 unaccounted infrastructure failures or skipped release controls, 100% of release acceptance criteria mapped to tests, and no claims beyond the supported profile. Track attempted → declined → validated separately from the North Star so template-heavy or duplicate tasks cannot inflate it.

**Reports in hand:** engineering audit (including teammate baseline preservation and Mac reruns), release preflight, SSD Harbor artifacts for the revised rehearsal package, corrected control-staging evidence, [system design and release scope](release-scope.md), and [recording run-of-show](recording-run-of-show.md). The CLI and Markdown reports are the demo surface.

**Current decision:** GO for private rehearsal. Soumyajit confirms that the team finalized the branch and approved the specifications and will handle the remaining work. The current local checkout does not identify that final branch, so its correspondence to the audited source and its judge-facing links remain unverified. [India kit](india-kit.md) · [Team handoff](release-preflight.md#team-handoff)

**Source of truth:** Local `review/mac-validation` at base `6f7fac8` plus reviewed changes. See [engineering audit](engineering-audit.md) and [release preflight](release-preflight.md). Keep the existing teammate test and evidence set intact, keep new artifacts on the SSD, and separate historical baselines from new results. No publication or submission without appropriate approval.

| Phase | Target (IST) | Deliverable and exit gate | State |
|---|---|---|---|
| G0 · Preserve and baseline | Dec 2 | Original tracked tests/evidence unchanged. Two deterministic FlashNotes analyses; original task passed package validation and Harbor. Mac suite 160 passed, 1 legacy fixture skip with reason. | Done |
| G1 · Close revised demo validation | Dec 2 | Revised package passes integrity, `harbor lint`, reference 1, no-op 0, and all four semantic negatives 0 with tests actually executed. Keep staged-control evidence separate: 2/2 intended rejects and zero infrastructure errors already verified on the original package. | Done: all six Harbor trials passed their expected outcomes, with a byte-identical export from the rehearsal replay. |
| G2 · Lock organizer contract | Dec 2–3 | Verify India kit: supplied repo/ref, interface, expected package count/runtime, publication terms. Record the source. Never extrapolate official compatibility from FlashNotes. | Done. Signed-in Resources and its linked brief verified in Dia. See the [organizer contract](india-kit.md). |
| G3 · Generate and review official samples | Dec 3–4, freeze feature scope Dec 4 at 8 PM | Pin the source and verify the required number of distinct tasks, with reference, feature and regression tests, independent controls and explicit skip/error accounting. | Five distinct Click packages generated, accepted and integrity-checked in Docker. Engineering spec review and supplemental probes are recorded. Teammate sign-off remains open. |
| G4 · Reproduce and review integrity | Dec 4–5, release decision Dec 5 at 4 PM | Reproduce the pinned input, export and behavior evidence from clean source, and audit the supported grading boundary. | Done for the local candidate. Four regenerated exports matched their validated bytes. The changed ISO export passed its own Harbor run. Final audit matches 21 raw trials to the five exports. Team integration and release sign-off follow. |
| G5 · Package and hand off | Dec 5 rehearsal and recording; Dec 6 upload | Public-ready repo and links, a judge-facing demo recorded by Soumyajit, evidence matrix, brief and tech stack, official-template PDF ≤5 MB and checklist. Recheck the live deadline. | Run-of-show, portable commands and slide brief ready. The teammates will consolidate the branch. Soumyajit rehearses at 5 PM IST and records Dec 5 evening. Public links, PDF and portal work follow the team release decision. |

## Acceptance matrix and sequencing

- **Happy path:** baseline builds with existing tests green; feature absent or wrong fails for the intended reason; reference passes feature and regression; two new feature reruns agree.
- **Boundaries:** task-specific negatives derived separately from the reference; FlashNotes covers caller scope, absence, repeat deletion, empty 204, listing and dependent records. Explicitly distinguish tests run from assumptions.
- **Integration:** package provenance and checksums, pinned base SHA, fresh checkout, Harbor lint/version, valid reward records for reference, no-op and all controls. Classify staging/startup/timeouts as infrastructure, not valid task rejections.
- **Release correctness:** separate trusted grading from the application for supported use, keep original test coverage, document limitations and no real-model calibration without evidence. A partial profile or missing organizer input blocks the corresponding release claim.
- **Resource guardrails:** do not move or purge Docker data, overwrite the baseline, add a framework/UI, or pay for model calls to make the deadline. Keep large outputs on SSD, and stop discretionary builds if internal storage falls below 7 GiB.
- **Status updates:** update this plan when a gate changes; privately report a verified milestone or actionable blocker, not routine polling. Stop at verified judge-ready handoff, an unresolved no-go decision, user cancellation, or the deadline. No email to teammates, no push, no visibility changes and no portal submit as part of this goal.

**Evidence expected per run:** project and upstream SHA, relevant working-tree changes, tool versions and image identity, run status and elapsed time, test totals/actual skip reasons, grading and infrastructure verdicts, checksums and artifact path.

**Recording rule:** Use the frozen judge-ready revision and prebuilt artifacts; keep an actual CLI generation and validation path on screen. No feature changes after freeze unless a blocker makes the recording misleading; rerun only the affected checks for any exception.
