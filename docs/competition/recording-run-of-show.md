# ForgeBench recording run-of-show

**Dec 5, IST:** 4 PM build freeze · 5 PM rehearsal · 7–10 PM recording by Soumyajit. Dec 6 is for upload and contingency, with 8 PM as the internal handoff target. The organizer's Dec 2 reminder says Dec 6 at 11:59 PM IST. Its Nov 25 submission email says 11:55 PM IST. Confirm the live portal cutoff before upload and keep the 8 PM target.

**Recording decision:** The official-input version requires a GO at the freeze. The verified FlashNotes sequence below is ready for private rehearsal. If the official Click gates remain open at freeze, use this sequence for a clearly labeled controlled demo and report the verified official count separately. A GO requires the frozen build ID, a clean reproduction, the required count of distinct validated packages, the release-scope decision and cleared recording material.

## Around three minutes on screen

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Terminal with the ForgeBench base and working-tree status, plus the pinned FlashNotes commit | “ForgeBench turns a pinned codebase into a coding exercise with a starting state, a behavior specification and tests that distinguish a correct solution from plausible wrong ones.” |
| 0:20–0:45 | Run analysis and discovery. Show the selected candidate and its path to the task. | “ForgeBench reads the repository structure and ranks changes that fit its conventions. On FlashNotes it found 25 candidates, selected 12 for consideration and generated one verified rehearsal package. This package adds deletion of a practice session to the existing API.” |
| 0:45–1:25 | Start generation and cut to its recorded result. By 1:05, switch to the labeled Dec 2 replay if the live result is still pending. Open the spec and its acceptance map for the run shown. | “The spec requires an empty 204 for the owner, existing read and authentication behavior for disallowed requests, and removal of the session and dependent cards. The unchanged code fails six feature checks. The reference passes all six and all 133 existing tests.” |
| 1:25–2:20 | Show the exported task and the saved Harbor result with the same task ID. Show the assertion excerpt for the success-without-deletion control. | “This Harbor run was captured earlier. The reference scores 1. The no-op and four known wrong implementations each score 0. Every trial reports all 139 tests. Here an implementation answers success but leaves the session in the database, and the feature checks catch it.” |
| 2:20–3:00 | Show the release scorecard and supported profiles. | “These runs measure whether the grader distinguishes the tested implementations. FlashNotes is our private rehearsal. The Click run has its own evidence and release decision.” |

## Official Click recording path

The [ForgeBench Judge Console](demo-viewer.html) shows the first audited Click build. For that build, open **Parameter provenance** for the 0.5 controls and **Echo terminator** for the regression guard. For a revised build, keep the camera on its audited terminal results. The first build's Parameter provenance controls scored 0.5, 0.5 and 0.5. The revised build's controls scored 0.5, 0.5 and 0.

Use this sequence after the freeze decision admits the Click packages. Keep the FlashNotes sequence as the privately recorded fallback if official release gates remain open.

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Frozen ForgeBench revision and Click 8.5.1 full commit SHA | “The organizer requires five different tasks from one stable starting commit. This is our pinned Click input.” |
| 0:20–0:45 | The analysis and discovery stages in the documented Click command, then the five candidates | “A static map of Click gives us five concrete behaviors in date parsing, confirmation, help, parameter provenance and text output.” |
| 0:45–1:25 | Generation starting and its captured results. Open the parameter-provenance task's instruction and test map. | “The same generator and quality gate from the team's baseline produce a patch and behavior tests, then check both against the untouched upstream suite and the reference. The five Docker references each passed 2,436 tests.” |
| 1:25–2:20 | Saved Harbor verdicts and one Parameter provenance control that earned 0.5 | “On this task the reference gets 1. The unmodified code gets 0 with its regressions passing. This control gets 0.5 because it passes one of two feature checks while preserving the 2,434 regression passes. The full suite reported 2,461 cases, including 25 upstream skips.” |
| 2:20–3:00 | Freeze evidence matrix with the cleared package count and scope | “The evidence records the pinned source, assertions, regression outcomes and trial failures. The verifier uses a separate environment with no-network configuration. These controlled trials establish behavior for the recorded inputs.” |

Show the [Click CLI sequence](india-kit.md#docker-verification-command) and its captured generation output from the frozen source. For a live segment, run analysis and discovery against the known local Click checkout. By 0:45, switch to the matching captured generation output and spec if the live segment is still running. Show Harbor from the completed SSD results and label the capture date. Use one row per completed package.

```zsh
audit=/Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json
printf '%s\n' 'Captured Dec 2 · final local Click run'
jq -er 'select(.technical_packages_verified == 5 and .trials_verified == 21 and .infrastructure_errors == 0)
  | .packages[] | [(.task | split("__")[-1]), .trials[0].reward, .trials[1].reward,
      ([.trials[2:][].reward] | map(tostring) | join(", "))] | @tsv' "$audit"
```

The table shows the final local evidence. Columns show feature, reference, no-op and known-wrong rewards. Each row links back to the trial report in the audit JSON. If the final branch changes the exports, rerun the affected gates before showing the new results. [Final local trial audit](</Volumes/ForgeBenchRuns/runs/click-final-source.7jrx5jus/handoff-audit.json>)

## Mac rehearsal commands

Use the ForgeBench repository root and the existing Mac virtual environments. Start with at least 7 GiB available on the internal disk for Docker. If a build or trial is already running, use the captured fallback. The sequence puts run files and temporary files on the SSD and stops at Harbor export. Preserve the terminal pane with the generation command and its result so the edit can show elapsed time accurately. The saved Harbor report is for the previously generated revised task. The export comparison checks that the recorded score goes with the package shown.

The Dec 2 rehearsal replay took 272.8 seconds to generate with one worker. The full export matched the saved Harbor input byte for byte. Capture generation start and finish in separate clips. Allow 20 seconds of screen time for the start. If it takes longer, cut to the saved output below and label it “Dec 2 rehearsal replay.” Use the same fallback for low disk space, an error, or a file mismatch. Leave a still-running job alone and keep its evidence in its own SSD directory.

```zsh
(
set -eu
ssd=/Volumes/ForgeBenchRuns
test -d "$ssd/runs" && test -d "$ssd/tmp" || exit 1
if ! df -kP / | awk 'NR == 2 { enough = ($4 >= 7340032) } END { exit !enough }'; then
  print -u2 'Less than 7 GiB of internal space available. Use the saved run below.'
  exit 1
fi
export TMPDIR="$ssd/tmp" FORGEBENCH_TMP="$ssd/tmp"
fb=.venv/bin/forgebench
run=$(mktemp -d "$ssd/runs/flashnotes-rehearsal.XXXXXX")
intel="$run/intel/flashnotes"
features="$run/discover/flashnotes"
checkout="$intel/_work/checkout"
id=flashnotes__F-0c48c077fe__crud-gap

print "ForgeBench base: $(git rev-parse HEAD)"
if [[ -n $(git status --porcelain) ]]; then
  print 'ForgeBench has local changes.'
fi
"$fb" intel analyze https://github.com/0010aor/FlashNotes.git \
  --ref 4f0b0de337a6026e6a3f69a673909f07fd4c141d --out "$intel" --validate
"$fb" discover run "$intel" --repo "$checkout" --out "$features" --limit 12
"$fb" discover validate "$features"
"$fb" task generate "$intel" --features "$features/features.json" \
  --repo "$checkout" --feature F-0c48c077fe --out "$run/tasks" --work "$run/gen" --workers 1
"$fb" task validate "$run/tasks/$id"
"$fb" harbor export "$run/tasks/$id" --repo "$checkout" --out "$run/harbor-tasks"
gate="$ssd/runs/flashnotes-release-restart-20261202T130030"
diff -qr "$gate/harbor-tasks/$id" "$run/harbor-tasks/$id"
print 'Harbor export matches the captured validation input.'
)
```

## Saved results and recording fallback

These commands read fixed local artifacts from the completed Dec 2 runs. Use the first block for the generation fallback and the second for the Harbor shot in either recording path.

```zsh
(
set -eu
id=flashnotes__F-0c48c077fe__crud-gap
saved=/Volumes/ForgeBenchRuns/runs/flashnotes-rehearsal.RDP0cc
print 'Captured Dec 2 rehearsal replay'
jq -er '.data.candidates as $c |
  "Nominated \($c | length), selected \($c | map(select(.status == "selected")) | length)",
  ($c[] | select(.id == "F-0c48c077fe") | "Rank \(.rank) · \(.id) · \(.pattern)")' \
  "$saved/discover/flashnotes/features.json"
jq -er '.evidence as $e |
  "Task \(.task_id) · \(.verdict.verdict) · \(.seconds) s",
  "Base \($e.base.summary.passed)/\($e.base.summary.total) · Reference \($e.reference.summary.passed)/\($e.reference.summary.total)",
  "Fail-to-pass \($e.fail_to_pass.fail_to_pass | length) · Feature reruns \($e.flakiness.reruns)"' \
  "$saved/tasks/$id/validation/report.json"
)
```

```zsh
id=flashnotes__F-0c48c077fe__crud-gap
gate=/Volumes/ForgeBenchRuns/runs/flashnotes-release-restart-20261202T130030
verdict="$gate/harbor-jobs/$id/harbor-validation.json"
print 'Captured Dec 2 Harbor validation'
jq -r '
  "Harbor \(.harbor_version) · lint \(.lint.passed) · valid \(.valid)",
  ([.oracle, .nop, .negatives[]][] |
    "\(.defect // .agent)  \(.verifier_summary | split("\n")[0])")
' "$verdict"
jq -r '.negatives[] | select(.defect == "semantic:not-deleted") |
  "Success without deletion · assertion " +
  (.verifier_summary | split("\n")[1] | split("  assert ")[1])' "$verdict"
```

The generated specification and validation report cover the task and test map. The terminal summary shows every Harbor verdict on one screen, including the failed follow-up read for the selected control. Keep raw logs and SSD paths off screen and inspect the final audio, screen text and result captions before the Dec 6 handoff. [Saved specification](</Volumes/ForgeBenchRuns/runs/flashnotes-rehearsal.RDP0cc/tasks/flashnotes__F-0c48c077fe__crud-gap/spec.md>) · [Saved generation report](</Volumes/ForgeBenchRuns/runs/flashnotes-rehearsal.RDP0cc/tasks/flashnotes__F-0c48c077fe__crud-gap/validation/report.json>) · [Captured Harbor verdict](</Volumes/ForgeBenchRuns/runs/flashnotes-release-restart-20261202T130030/harbor-jobs/flashnotes__F-0c48c077fe__crud-gap/harbor-validation.json>)

The Dec 2 recording check exercised the low-storage branch and both saved-output blocks. The live wrapper exited before creating a rehearsal directory. The fallback printed the 133/133 base result, 139/139 reference result, all six Harbor verdicts and the expected 200-versus-404 assertion for the control. The check logs are in `/Volumes/ForgeBenchRuns/runs/recording-guard.zEpVpd/`.

[Release scope and evidence](release-scope.md) · [Go/no-go gates](forgebench-goal.md)
