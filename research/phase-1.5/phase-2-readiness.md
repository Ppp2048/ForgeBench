# Phase 2 readiness

## Recommendation: **READY FOR PHASE 2**

Every core capability now has either a tested tool or a working prototype, and the Harbor target
format is confirmed against Harbor 0.27.0's source with a validated sample task.

## Evidence checklist

| Required before Phase 2 | Status | Evidence |
|---|---|---|
| Find feature-introducing changes in a real repo | ✅ Prototype | `feature-history-investigation.md`: 12/15 recall, PR-level unit |
| Map a feature to its tests | ✅ Tools work | `test-mapping-investigation.md`: Coverage.py and testmon both gave exactly the 3 tests |
| Genuine fail-before/pass-after | ✅ Demonstrated | `baseline-feature-validation-prototype.md`: VALID on PR #1166 (3 F2P, 582 P2P, 3 stable runs), INVALID on a refactor |
| Quality checks identified | ✅ | `quality-tooling-investigation.md`: lint + oracle/nop reused, mutmut works, leakage checks listed |
| Harbor format confirmed | ✅ | `harbor-format-and-integration.md`: sample task lint-clean (`--select ALL`), oracle 1.0, nop 0.0 |
| Reuse/build decisions made | ✅ | `architecture-decisions.md` |

## Risks carried into Phase 2

1. **Single test repository.** All mining and validation evidence comes from more-itertools
   (pure Python, no dependencies, merge-commit workflow). Phase 2 should start by running the
   pipeline on 2–3 more repos, including one with dependencies and one squash-merge workflow.
2. **Environment construction** (installing dependencies at an old commit) is untested and is
   likely the hardest part for real repos.
3. **AttributeError-only F2P sets** produce weak tasks; mutation checks mitigate but cost minutes
   per candidate.
4. **Leakage** via git history or upstream packages must be designed in from the start.
5. **Windows host quirks:** CRLF conversion, `MSYS_NO_PATHCONV`, `PYTHONUTF8=1` for Harbor.

## Unresolved questions (do not block Phase 2)

- Harbor dataset packaging and publishing (`harbor publish`, `[task]` section) not exercised.
- `harbor check` (LLM rubric) not run; needs model credentials and budget.
- Non-Python languages deferred.
- Licences of candidate source repositories for redistribution inside task images.
- GitHub API token for PR metadata at volume.

## Scope note for Phase 2

The Phase 2 prompt calls the next step the "Repository Intelligence Engine". Based on this
phase, its minimum scope is: repo intake at a pinned commit → PR-level feature candidates →
symbol and test mapping (codegraph + coverage) → candidate records with provenance. Validation and
Harbor export already have working prototypes to build from.

## What was created in Phase 1.5

- Documents: the 8 files in this folder.
- `sample-harbor-task/`: the validated Harbor task.
- `prototype/`: `mine_features.py`, `tests_for_function.py`, `validate_feature.py`, `Dockerfile`,
  and the two result JSON files.
- Scratch data (safe to delete): `D:\sideproject\tool-builds\phase15\` (venv with harbor,
  pydriller, coverage, pytest, pytest-testmon; the more-itertools clone and worktrees; Harbor job
  outputs; Docker image `forgebench-proto-py312:1`).
- No external research repository was modified; nothing committed.
