# ForgeBench system design and release scope

**Decision as of Dec 2, 2026 (IST): GO for private FlashNotes rehearsal and handoff to the teammates. NO-GO for official submission.** The signed-in India kit requires five distinct tasks from one eligible repository and Harbor 0.25.x. The final local Click source produced five technically verified exports. The team still needs to review the final release revision and judge-facing artifacts. [India organizer contract and Click evidence](india-kit.md)

## Design and scope

The CLI owns the workflow. The organizer input selected from the signed-in India kit is `https://github.com/pallets/click.git` at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (Click 8.5.1). The private rehearsal uses `https://github.com/0010aor/FlashNotes.git` at `4f0b0de337a6026e6a3f69a673909f07fd4c141d`.

```mermaid
flowchart LR
    A["Git URL + full commit SHA"] --> B["Static analysis and candidate nomination"]
    B --> P["Environment and adapter preflight"]
    P --> C["Spec, reference, feature tests and original regression suite"]
    C --> D["Run original, reference and wrong implementations"]
    D -->|"accepted and integrity checked"| E["Export Harbor task"]
    P -->|"unsupported"| F["Record decline"]
    D -->|"gate failure"| R["Record failed checks"]
    E --> G["Agent environment produces /app artifact"]
    G --> H["Separate verifier restores tests and runs suite"]
    H --> I["Audit Harbor verdict, trials, JUnit and hashes"]
```

| Stage | Interface and evidence | Failure path |
|---|---|---|
| Pin and analyze | `intel analyze URL --ref SHA --validate` resolves the Git input and statically extracts repository structure, endpoints, data models and tests into `manifest.json`. | Unavailable ref, failed analysis or invalid manifest stops the recording sequence. |
| Nominate candidates | `discover run` uses the manifest and matching checkout to write ranked candidates to `features.json`. `discover validate` checks the result. FlashNotes yielded 25 candidates, with 12 selected, 11 reserves and 2 suppressed. The rehearsal selects rank 1, `F-0c48c077fe` (`crud-gap`). | A missing or invalid candidate stops the single-candidate run. The batch demo records attempted candidates and stops with exit 2 when none are accepted. |
| Preflight support | `task generate` checks for Linux Docker, takes the manifest, candidate file, checkout and feature ID, and prepares two clean snapshots at the recorded commit. Inside the command, environment detection and adapter planning happen before the dependency-image build. The FlashNotes profile uses a uv subproject lockfile, Python and PostgreSQL with pgvector, plus the layered FastAPI adapter. | Unsupported profile or a missing adapter anchor produces a recorded decline. Missing Docker, dependency image failures and other execution errors are infrastructure problems. |
| Build the task | The adapter derives `spec.md`, a requirement-to-test map, `reference.patch` and `tests.patch`. Generation measures original behavior on the pinned upstream suite and measures feature behavior with the added tests. Its regression evidence tracks the tests that passed on the base. | Follow the generated checks for invalid patches, dependencies changed by the feature or missing behavior coverage. Human review of the spec remains a separate gate. |
| Apply quality and integrity gates | Generate evaluates the original, base plus feature tests, full reference, repeat runs and wrong implementations. The default gate requires at least two fail-to-pass tests, two agreeing feature reruns, at least six valid mutants with a timeout-adjusted score of at least 0.75, and detection of every valid semantic defect without timeout credit. `task validate` checks the accepted package before export. | Failed checks produce a rejection and evidence. A declined, rejected or invalid package does not advance to export. |
| Export and verify in Harbor | `harbor export` writes the task, solve path, locked recipes and verifier files. The saved `harbor validate` run links the package directory so the verifier covers lint, reference, no-op and the four semantic controls. | Missing, skipped or inconclusive expected trials block release evidence. A reward of 0 can also result from execution failure. Audit the expected control count, test collection and infrastructure fields explicitly, even when aggregate `valid` is true. |
| Audit | Match the pinned source and package hashes to the export, then cross-check verdicts with the trial results and JUnit. Record tests actually collected, passed, failed or skipped, and any trial exceptions. | Treat interrupted runs as incomplete, and report infrastructure errors separately from the tested application behavior. |

Generation is rule-based and profile-specific. Click uses a locked uv src layout, an offline pinned build backend and pytest. The Click discovery rules nominate features at known source symbols. Its adapter builds anchored edits and declines when the expected source patterns are missing. Track 1 export pins Harbor 0.25.0 and materializes the two organizer test lists from observed outcomes. A covered regression failure forces 0, otherwise the reward is the proportion of passing feature tests. Infrastructure failures leave the reward absent. Other generation profiles cover selected FastAPI/SQLModel and Spring MVC/JPA patterns. JavaScript/TypeScript support covers analysis and discovery. [Architecture](architecture.md) · [Limitations](limitations.md)

The Click export configures separate agent and verifier environments with `no-network` for both. The agent image includes the upstream public test sources. The generated feature tests, grading files and reference are provisioned outside the agent phase. The script restores the recorded regression and feature tests inside the verifier and runs pytest with the transferred application. Trial evidence covers the configured boundary and controlled reference, no-op and known-wrong implementations. The application and test runner share the verifier during execution. Use the release only for this controlled scope.

The FlashNotes export sets Harbor verifier mode to `separate`. Harbor transfers the application artifact into the verifier environment, where the task script restores the upstream test tree from the export and adds the generated feature tests. It checks expected test IDs against JUnit and records reward and diagnostics. This separates the agent phase from file provisioning for grading. The restored tests, pytest and application startup still execute with submitted application code in the verifier environment. The exported configuration uses public network mode. Functional Harbor runs establish behavior for these controls and this profile. They leave grader integrity during application execution and egress containment unverified. Keep this release scope to controlled inputs and reviewed implementations. An official requirement for arbitrary submissions would need an independently trusted runner and new evidence before GO.

## Revised FlashNotes evidence

- **Provenance:** ForgeBench base `6f7fac8d66d127d4ea5e1d019ca0a9b9c79c178b` plus local reviewed changes, including the layered FastAPI adapter update. There is no immutable release revision for that working-tree state yet. Upstream checkout verified at `4f0b0de337a6026e6a3f69a673909f07fd4c141d`. Task `flashnotes__F-0c48c077fe__crud-gap`.
- **Generation:** `/Volumes/ForgeBenchRuns/runs/flashnotes-contract-20261202T123701/tasks/flashnotes__F-0c48c077fe__crud-gap/`. The package report recorded 231.9 s, 133/133 original tests, six expected feature failures against base, 139/139 reference passes, two agreeing feature reruns and 13/13 detected mutants (four semantic), with zero timeout credit. The original wrapper hit a zsh status-file error after validation. Standalone package validation returned success again.
- **Export and evaluation:** `/Volumes/ForgeBenchRuns/runs/flashnotes-release-restart-20261202T130030/harbor-jobs/flashnotes__F-0c48c077fe__crud-gap/harbor-validation.json`. The recorded interval was 13:00:31–13:09:15 IST (8 min 44 s). Harbor 0.27.0 lint passed with zero findings. All six trials reported 139 tests and 133/133 regression passes, with zero skips and no Harbor exceptions. The export manifest's package digests match the descriptor and both patches listed below. The preceding attempt ended with an interruption during the controls.
- **Runtime:** The recorded local validation image is `forgebench-env-flashnotes:651ba231c285` (`sha256:d0f534e1813c6a9b0a0858f79f5763dcd9744e0c20ccb04f28f114d166ae54f2`), Python 3.12.16 and uv 0.9.7. The Harbor recipes pin Python and pgvector image digests. The current Docker server reports 28.5.1, Linux/arm64.
- **Distinct evidence:** Two fixed staging trials on the original package had intended feature rejections and zero infrastructure errors. The two file staging errors from the earlier experiment remain infrastructure failures in that run. Neither is part of the revised Harbor verdict. No real-agent calibration was run.
- **Independent readback:** The six raw JUnit files record 139 cases each, 0 skips and 0 test errors. Their failures total 0 for the reference, 6 for no-op and 3 for each semantic control. The verifier result JSON and terminal Harbor summary agree on rewards. The verification extract is `/Volumes/ForgeBenchRuns/runs/recording-preflight.HgKlbM/revised-harbor-verification.json`.
- **Recording rehearsal replay:** A fresh upstream checkout in `/Volumes/ForgeBenchRuns/runs/flashnotes-rehearsal.RDP0cc/` completed the documented CLI sequence with exit 0. Analysis and discovery matched the baseline byte for byte. The accepted descriptor, spec, reference patch, tests patch and exported Harbor directory matched the revised run byte for byte. Generation took 272.8 s with one worker and passed all 139 reference tests, both reruns and all 13 mutant checks. This replay ended at export. The earlier six Harbor trials remain the runtime evidence for the identical export. The replay's CLI log and ForgeBench source diff are in `/Volumes/ForgeBenchRuns/runs/recording-preflight.HgKlbM/`.

| Harbor trial | Reward | Feature checks passed | Diagnostic |
|---|---:|---:|---|
| Reference | 1 | 6/6 | Full suite green |
| No-op | 0 | 0/6 | DELETE is unavailable |
| Deletion never committed | 0 | 3/6 | Session and dependent rows remain |
| Success without deletion | 0 | 3/6 | Session and dependent rows remain |
| Missing existence check | 0 | 3/6 | Application raises on absent rows |
| Incorrect success status | 0 | 3/6 | Returns 200 instead of 204 |

**SHA-256:** task descriptor `9b7a1685fc04554302f5a772e1c32fc78db063ee8cef0c7a0e339cf05b51778b`, spec `2593d7a9ff6244e42faf94b756102d255fadab4c7667dcfe2d794a0f67cafecf`, feature patch `8d62760dbca74b0de804c307100b5d6e0c0d2694200d9e3c0b0ab403bdf656f2`, reference patch `f5dfc49636e0f27892429a92df104458b0e89e7b531bb60c718a8b40424abab5`, generation report `1a4b658704aa78fb935daac4d212db47dbb90250e283eec2e6b50ef679c88cac`, Harbor verdict `65b08507935e2ac7ff5274eb821007d77e5d5a0f149a119dca1088c975f9cbf6`.

### Behavior review of the revised package

| Requirement | Executed evidence | Remaining review |
|---|---|---|
| Owner deletion, empty 204 and repeat request | DELETE checks status and body, then checks GET 404 and matching repeat DELETE status/body. | None identified for the tested case. |
| Missing ID | DELETE matches the observed GET 404 status and body. | Case checks response parity. |
| Anonymous and another caller | Compares status to GET and checks the owner can still read the record after refusal. | The other caller is the superuser fixture. A separate regular-user comparison was not run. |
| List entry and related rows | Tests find the ID in the list response before deletion and verify its absence afterward. The database is queried for dependent rows after deletion. | The list assertion uses response text. The cascade assertion relies on fixture setup for preexisting dependent rows. |
| Original behavior | All 133 existing tests passed in every Harbor trial. The package also passed repository lint/format. | Human spec approval remains pending in package metadata. |

## Freeze handoff

The signed-in India kit establishes the repo selection, interface, required count and runtime. The teammate handoff includes one row per distinct Click package and links to its spec, reference, requirement-to-test map, execution, controls and hashes. Soumyajit confirmed the teammates will review, consolidate and push the final branch. The existing fork, evidence exports and FlashNotes package remain private. Carry Click's upstream notice and contributor history into the team-reviewed handoff. [India kit and evidence](india-kit.md) · [Team handoff](release-preflight.md#team-handoff)

At freeze, record the immutable ForgeBench revision, decision time, confirmed kit source, official verified/required count and any unmet gate. For every counted package, record the upstream SHA and behavior family, test mapping, baseline/reference/rerun totals, controlled negative results with infrastructure and skip counts, runtime identity, grading scope, artifact checksums and human review outcome.

The Nov 25 organizer email confirms the submission fields: challenge, brief, stack, public repository, demo link, and official-template PDF up to 5 MB. The deck needs the problem and differentiation, features, process flow, architecture, stack and hackathon deliverables. The India kit establishes the official input choices and count. Draft content can use the system design above. Official sample rows and claims depend on reproduced Click runs.

**Draft prototype brief.** ForgeBench generates feature-development exercises from a pinned codebase. It analyzes the repository, proposes changes that fit existing patterns and packages each accepted change with a behavior specification, reference patch and tests. Each package records how the original code, reference and deliberately wrong implementations behave, alongside the original regression suite. The Harbor export lets reviewers reproduce those distinctions and inspect the resulting test and grading records.

**Technology stack.** Python CLI, Git for pinned source and patch provenance, Docker for repeatable execution, pytest and JUnit for grade inputs. The official Click path uses uv and Harbor 0.25.0. The FlashNotes rehearsal uses FastAPI, SQLModel, uv, PostgreSQL with pgvector and Harbor 0.27.0. Existing Spring MVC/JPA generation uses Maven and H2 for its supported patterns.

[Release preflight](release-preflight.md) · [Recording run-of-show](recording-run-of-show.md)
