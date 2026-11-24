# Feature-to-test mapping investigation

Question: given a feature's changed functions, can tools find the tests that exercise them, and
is execution enough to prove behaviour?

Repo: more-itertools at `504b087` (PR #1166, adds `subfactorial`). Worktree
`tool-builds/phase15/wt/feature`. Python 3.13 venv.

## Coverage.py with per-test dynamic contexts

- Version 7.17.4, Apache-2.0. Config: `dynamic_context = test_function`, `source = more_itertools`.
- Command: `python -m coverage run --rcfile=covrc -m pytest -q -p no:cacheprovider tests`
- Result: 725 passed, 19,930 subtests; **148.98 s** under coverage (vs ~103 s without).
- Query: `prototype/tests_for_function.py` reads `CoverageData.contexts_by_lineno()` for the
  function's body lines (from `ast`).

| Function | Body lines executed | Tests that executed it |
|---|---|---|
| `subfactorial` (the feature) | 7 / 7 | **3**: `TestSubfactorial.test_error_cases`, `test_oeis_baseline`, `test_vs_derangements`: exactly the tests the PR added |
| `derangements` (older) | 5 / 6 | 6, including `TestSubfactorial.test_vs_derangements` and `TestRandomDerangement.test_basics`, which only **use** it as a reference or helper |
| `chunked` | 11 / 14 | 8 |

## pytest-testmon

- Version 2.3.1, MIT. Data file redirected with `TESTMON_DATAFILE`.
- Baseline: `pytest --testmon tests`: 725 passed in 102.8 s (106 s wall).
- Edited one line inside `subfactorial`, then `pytest --testmon --collect-only`:
  **3 of 585 tests selected** (the three `TestSubfactorial` tests), 0.43 s collection, 5 s total.

## Is execution coverage enough for behavioural verification?

**No.** Evidence:
1. **Over-inclusion:** `derangements` is "covered" by `test_vs_derangements`, which uses it as an
   oracle to check `subfactorial`. Breaking `derangements` would fail that test, but the test
   does not specify `derangements`' behaviour.
2. **Coverage ≠ assertion:** a test can execute every line and assert nothing about the result.
   Coverage cannot see assertions.
3. **What does prove behaviour** is the fail-before/pass-after run
   (`baseline-feature-validation-prototype.md`): the test fails without the feature and passes with
   it. Mutation testing (`quality-tooling-investigation.md`) then shows the tests detect
   changes inside the feature (12/12 mutants killed).

So coverage and testmon are good **selectors** (which tests to run), and fail-before/pass-after plus
mutation are the **verification**.

## Other languages (researched, not tested)

| Language | Per-test coverage option | Status |
|---|---|---|
| JavaScript/TypeScript | Jest `--coverage` (istanbul) per test file; c8/V8 coverage; Vitest coverage | Not tested; per-test granularity usually needs one run per test file |
| Java | JaCoCo with per-test sessions; test impact tools in Gradle/Maven ecosystems | Not tested |
| Go | `go test -coverprofile` per package or per test (`-run`) | Not tested |

## Conclusion

- **Python:** reuse Coverage.py dynamic contexts (full map in one run) and/or pytest-testmon
  (fast selection). Both worked first time.
- **Selection is not verification.** ForgeBench decides FAIL_TO_PASS tests by running them, and
  uses coverage only to shortlist and to sanity-check that F2P tests actually touch the feature.
- Simplest useful rule found: **tests added or changed in the feature PR** = the candidate F2P set
  (here identical to the coverage result), then confirm by execution.

## Limitations

One feature, one repo, unittest-style tests run by pytest. Parametrized and slow suites, and
non-Python languages, are untested.
