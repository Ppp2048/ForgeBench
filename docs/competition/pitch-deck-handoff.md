# ForgeBench pitch-deck handoff

Working copy for the deck owner. The sections below follow the official organizer template as read on Dec 2. Fill the registered team details and freeze-specific submission fields when available. [Organizer template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit)

## Copy for the organizer template

| Template slide | ForgeBench content |
|---|---|
| 1. Team and problem statement | **Track 1 · Coding Task Factory.** Use the registered team name and leader name from the portal. ForgeBench is the product name. |
| 2. Brief about the idea | ForgeBench takes a clean checkout of a pinned repository and produces feature-development tasks. Each accepted task includes requirements, a reference patch, new feature tests and upstream regression checks. |
| 3. Opportunity and differentiation | A task should earn a benchmark score only when its implementation meets the requested behavior and preserves existing behavior. ForgeBench automatically checks a correct reference, unchanged code and intentionally wrong implementations before a task is accepted. The same evidence can be audited and reproduced from the source pin. |
| 4. Features | Pinned-source analysis and candidate selection. Profile-aware generation of specs, patches and tests. Acceptance gates for regression, repeatability and mutation coverage. Harbor export and audit. Five Click behaviors cover parameter provenance, echo terminators, grouped help, ISO date-time parsing and confirmation retry budgets. |
| 5. Process flow | Pinned Click checkout → static analysis → match and rank feature recipes → generate tasks → run pytest and mutation checks → export to Harbor → audit rewards, logs and hashes. Unsupported inputs stop during preflight. Failed candidates remain in the report with their diagnostics. |
| 6. Optional wireframe | Show the final recorded CLI command and the audited terminal result. Use the parameter provenance example in the run-of-show. |
| 7. Architecture | **ForgeBench CLI** runs static analysis and the Click adapter. **Docker generation** checks the starting commit and reference with pytest. **Harbor 0.25.0** stages task and grading inputs and runs the verifier in a separate environment. **Audit** links the exports to trial logs, JUnit and checksums. |
| 8. Technology | Python, Git, tree-sitter, uv, Docker, pytest, JUnit XML and Harbor 0.25.0. The Click generator uses deterministic recipes. Codex assisted engineering review, implementation and verification. Add teammates' tool and model disclosures at freeze. |
| 9. Optional cost | Zero paid model benchmark calls in the recorded trials. Local compute cost was not measured. |
| 10. Hackathon deliverables | Runnable repository and runbook, five Click packages, audited validation and failure logs, technical explanation and a walkthrough video. At freeze, insert the team's final commit and approved repository and video links. Lead with five verified packages, 21 audited Harbor trials and zero infrastructure errors. |
| 11. Closing slide | Retain the organizer's closing layout. |

## Slide-ready story

1. **Problem: a coding task is only as good as its grader.** A believable-looking answer should not pass just because it compiles or changes the right file.
2. **What ForgeBench does.** It starts from a pinned real repository, selects a behavior to test, and produces the task spec, reference change, and feature and regression tests. Harbor then runs those tests against correct, unchanged, and deliberately wrong implementations.
3. **Repeatable evidence.** Five distinct Click packages validated in 21 Harbor trials, with zero infrastructure exceptions. All five references scored 1, all five no-ops scored 0, and all eleven wrong implementations scored below 1. The final clean-source replay matched four exports byte for byte and verified the corrected ISO export in four fresh trials. [Final audit](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)
4. **What the middle score means.** In the revised parameter-provenance export, two wrong implementations passed one of two feature checks and all 2,434 required regressions, earning 0.5. The third scored 0. A revised echo control that ignored `nl=False` scored 0 after breaking existing tests. Use one matching build for the on-screen data and narration.
5. **Scope and scoring.** The pipeline records unsupported inputs, checks a pinned starting commit, and reports infrastructure failures separately from valid zero scores. The CLI generates and validates tasks. The read-only Judge Console displays the earlier audited run. The evidence covers controlled executions of these supported profiles.
6. **How to reproduce.** Input: Click 8.5.1, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Show the actual CLI generation and validation, then switch to the captured results from the same build. [Recording plan](recording-run-of-show.md) · [technical evidence](india-kit.md).

## At freeze

- [ ] Add the exact ForgeBench release **commit**; do not use Click's input SHA or the reproduced source-tree hash as a substitute.
- [ ] Add one shot of the final audited Parameter provenance result. Keep private paths and unrelated desktop content off screen.
- [ ] Insert rights-cleared repo and demo links. Check them signed out. The judge-facing README should lead with Click, the tested commands, and the same evidence shown in the demo.
- [ ] Export the official-template PDF at 5 MB or less; verify the live portal cutoff and field requirements.

**Rubric emphasis:** Give repeatability and validation the most space; use the five genuinely distinct behaviors to show variation, and the supported scope and scoring rules to show engineering judgment. Keep the deck in the owner's hands; nothing here has been sent to them or submitted.
