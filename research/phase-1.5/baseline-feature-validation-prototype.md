# Baseline-versus-feature validation prototype

Code: `phase-1.5/prototype/validate_feature.py` + `Dockerfile`.
Raw results: `prototype/result-subfactorial.json`, `prototype/result-move-refactor.json`.
Working data: `D:\sideproject\tool-builds\phase15\runs\`.

## Design

1. Two **separate git worktrees** of a local clone, one at the base commit (the PR merge's first
   parent) and one at the feature commit, created with `core.autocrlf=false` so files are LF.
2. The feature's **test changes only** (`git diff base feature -- <test paths>`) are applied to the
   base checkout, so both runs use identical tests.
3. Both run the same command in a **pinned Docker image**
   (`python:3.12-slim@sha256:5e2bdb1b…` + `pytest==9.2.0`, image id `sha256:c0cffcab…`), repo
   mounted **read-only**, `--network none`, `PYTHONDONTWRITEBYTECODE=1`, `-p no:cacheprovider`.
4. JUnit XML is parsed per test: **FAIL_TO_PASS** (fails at base, passes at feature),
   **PASS_TO_PASS** (passes in both), anything else = invalid.
5. Repeated `--runs N`; any test whose outcome changes between runs is "unstable" → invalid.
6. Result JSON records both SHAs, image id, exact docker commands, exit codes, timings, outcomes.

Alternatives considered: plain `git checkout` in one directory (rejected: state leaks between
runs), native host test runner (rejected: Windows host ≠ Linux task environment), CI services
(unnecessary for local validation; Harbor's own runner is the final check).

## Run 1: real feature (PR #1166, `subfactorial`)

```bash
python -I validate_feature.py --repo repos/more-itertools \
  --base 0c48044a70bae53fed919526bb1229d459a3e496 --feature 504b087 \
  --tests tests/test_more.py --image forgebench-proto-py312:1 --out runs/subfactorial --runs 3
```

| | Base `0c48044` | Feature `504b087` |
|---|---|---|
| Exit codes (3 runs) | 1, 1, 1 | 0, 0, 0 |
| Seconds (3 runs) | 50.7, 73.6, 71.7 | 65.1, 61.2, 64.6 |

- **FAIL_TO_PASS (3):** `TestSubfactorial::test_error_cases`, `test_oeis_baseline`,
  `test_vs_derangements`; base failure message:
  `AttributeError: module 'more_itertools' has no attribute 'subfactorial'`.
- **PASS_TO_PASS:** 582. **Other:** 0. **Unstable across runs:** 0.
- **Verdict: VALID.** This is a genuine fail-before/pass-after result.

## Run 2: negative control (PR #1151, "Move running statistics to recipes")

```bash
python -I validate_feature.py --repo repos/more-itertools --base ca21d8b --feature 619eaed \
  --tests tests/test_more.py tests/test_recipes.py --image forgebench-proto-py312:1 --out runs/move-refactor
```

- The PR changed no tests (test patch: 0 lines). Base and feature both exit 0.
- FAIL_TO_PASS 0, PASS_TO_PASS 715. **Verdict: INVALID**, correctly rejecting a refactor.
- First attempt crashed on `git apply` of the empty patch; fixed by skipping empty patches
  (recorded as a lesson: no test changes is itself a rejection signal).

## Observations

- **Failure type matters.** All three base failures are `AttributeError` (the API is missing).
  That proves the tests need the feature, but a task whose tests only fail on a missing name is
  weaker than one that also fails on wrong behaviour. ForgeBench should record failure types and
  prefer tasks whose F2P tests also check values (mutation testing covers this, see quality doc).
- **Cost:** ~1 minute per full test-file run in Docker on this machine, 3–4 minutes per
  candidate with 3 repeats. Running only the F2P tests plus a sampled P2P set would cut this.
- **Windows pitfalls hit:** `core.autocrlf=true` would have produced CRLF checkouts; Git Bash
  rewrites `/repo`-style args unless `MSYS_NO_PATHCONV=1`.

## Mapping to Harbor

Base checkout + feature tests withheld = agent environment; feature's non-test diff = reference
`solution/solve.sh` (as a patch); F2P + P2P tests = `tests/` run by the verifier; the prototype's
own run = the Oracle check (`harbor run -a oracle` must give 1.0, `-a nop` 0.0).

## Not yet covered

Dependency installation per commit (more-itertools has no runtime deps), compiled languages,
services (databases), and repos whose tests need network.
