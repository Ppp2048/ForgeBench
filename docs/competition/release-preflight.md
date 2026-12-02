# Coding Task Factory release preflight

**Current disposition:** Soumyajit confirmed that the team approved the specifications and identified the final branch as main. On Dec 2, `git ls-remote --heads origin main master` returned only `master` at `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b`. The current checkout contains uncommitted changes beyond that base, including the Click implementation. The available remote branch therefore has not been verified as the audited build. The local Click candidate passed all five package gates. [Final local evidence matrix](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)

## Judge-ready acceptance gates

| Gate | Evidence to show | Status |
|---|---|---|
| Organizer contract | Track 1 confirmed; supplied repo/ref, generation interface, minimum package count and any required tool versions checked against the India participant kit. | Verified from signed-in Resources and the linked guide. Click 8.5.1 selected at a verified full SHA. Harbor 0.25.x and five distinct tasks required. See [India kit](india-kit.md). |
| Reproducibility | One clean documented command on the pinned source. Preserve the input and ForgeBench SHAs, runtime versions, task IDs, file checksums and run artifacts. | The final clean source generated five packages. Four exports matched the revised Harbor run byte for byte. The changed ISO package has its own Harbor trials. A fresh local bootstrap reproduced analysis and candidates and re-exported the five captured packages byte for byte. A separate judge host remains untested. [Run history](india-kit.md) |
| Validity | Correct reference passes; unchanged base fails the intended feature checks; no-op and realistic wrong solutions are rejected; prior behavior stays green. | Click: five references scored 1, five no-ops scored 0, and all eleven known-wrong controls scored below 1. Each reference passed 2,434 regression and two feature cases. FlashNotes: six feature checks and 133 regressions passed on the reference. |
| Task diversity | Multiple packages with materially different requirements and evidence. | Five distinct Click behaviors passed host replay and Docker generation, with separate first-run and revised Harbor records. |
| Test independence | Feature and regression behavior reviewed separately; supported grading boundary verified and limitations stated. | Both profiles configure a separate Harbor verifier. The Click export also sets both phases to `no-network`. Application code still executes with pytest inside the verifier. The evidence supports controlled functional grading. |
| Publication | Public source and demo can be opened signed out. Retain applicable upstream notices and keep private artifacts out of the judge-facing copy. | Soumyajit reports the branch is final. The branch identity and public links have not been checked in this checkout. Current captured exports are private. |
| Submission | Select Track 1, supply prototype brief, stack, public repository link, demo video link, and official-template solution PDF at most 5 MB. Save portal receipt. | Open. Internal target Dec 6, 8 PM IST. |

- [India rubric](https://hack2skill.com/event/innodata/?sectionid=6aee18049be15aea6703ac81)
- [Participant roadmap](https://hack2skill.com/event/innodata/dashboard/roadmap)
- [Submission portal](https://hack2skill.com/event/innodata/dashboard/submissions)
- [Official deck template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit)

## FlashNotes requirement review (original pinned run)

| Contract | Existing coverage | Improvement before claiming full coverage |
|---|---|---|
| Owner deletes an existing session | HTTP 204 and follow-up GET 404 | Assert body is empty; exercise a second DELETE separately. |
| Unknown ID matches existing read behavior | Asserts DELETE returns 404 | Compare with GET's actual error payload instead of hardcoding copy. The known detail-text survivor is relevant because the spec explicitly promises the same 404 response. |
| Anonymous and cross-user behavior stay consistent | Anonymous status is compared to GET and the owner's session is rechecked. The cross-user check uses the superuser fixture and compares status to GET. Upstream lookup itself scopes by caller user ID. | Keep an explicit second regular-user scenario for roles where policy differs; compare response payload where the contract requires it. |
| Deleted session disappears from the list | Checks the ID in response text before, not after | Prefer parsed response status and exact ID membership for known response schemas. Keep an unrelated item as a preservation control if fixtures can do so without introducing clutter. |
| PracticeCard cascade | Queries related rows after deletion | Assert there were related rows before deletion, so the test cannot pass on an empty initial fixture. |
| Existing behavior | The original 133 base checks all passed in the reference run | Preserve the suite. Rerun on the exact generated revision whenever task tests or grading change. |

Do not rewrite the historical artifacts to reflect new assertions. Keep the Mac baseline, test-hardening revision and future official-input run separate in the evidence.

## Team handoff

Soumyajit confirmed that the teammates finalized the branch and reviewed the specifications. He will handle the remaining steps. Keep contributor history and Click's included BSD-3-Clause notice. The portable runbook lists the Track 1 commands. Keep the organizer-kit copies, machine-specific evidence and private FlashNotes package in the local workspace. [Clean-checkout runbook](india-kit.md#clean-checkout-runbook-for-the-handoff)

The source patch contains the reviewed implementation and additive tests relative to `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b`. I applied it with `git apply --index` to a clean, detached local checkout and confirmed the resulting Git tree was `ce6f9c10db8ae6a3a81cf05af503f34e5327748a`, the tree in the Harbor evidence. The team's integration commit will have its own SHA. If its package-generating source changes, verify the affected exports again. [Reviewed source patch](</Volumes/ForgeBenchRuns/runs/forgebench-team-handoff.pBoldM/forgebench-reviewed-source.patch>) · [Exact source receipt](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/source.json>)

The patch covers source and additive tests. The competition documents are separate working-tree files and should be reviewed alongside it. Before using the recorded trial results for an integrated revision, compare that revision's generator, adapter, exporter, verifier and test inputs with the verified tree. If any affect a package, regenerate and validate that package and update its evidence. The existing scorecard describes the local candidate until this comparison is complete.

The captured exports carry `publishable: false`, `spec_review.status: pending` and `internal and private use only`. They are private judge-preparation evidence. The team should review the specifications and final source revision before preparing the judge-facing exports and revalidating their checksums. Keep the captured artifacts as the audit trail.

The India kit requires a declaration of tools and models used. This handoff used Codex for engineering review, implementation and verification. The local run used ForgeBench 0.1.0, Git, uv, Python, Docker 28.5.1, pytest and Harbor 0.25.0 for Click. Harbor 0.27.0 ran the private FlashNotes rehearsal. Benchmark evidence comes from scripted reference, no-op and known-wrong controls, with zero paid model benchmark calls. The teammates can complete the declaration with the development tools and models they used.
