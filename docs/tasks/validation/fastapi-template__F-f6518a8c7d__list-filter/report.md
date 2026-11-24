# Validation report — fastapi-template__F-f6518a8c7d__list-filter

**Verdict: ACCEPTED**

Feature `F-f6518a8c7d` — Filter Users by email · repository https://github.com/fastapi/full-stack-fastapi-template.git @ `77e550a73bb4` · adapter `fastapi-sqlmodel` · 166.9 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 77e550a73bb4 tree d307eca14f23 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | all feature tests are collected and pass on the reference implementation | build_error=None; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 4 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | clean |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 0.9167 over 12 valid mutants (11 killed, 1 survived, 0 invalid, 0 equivalent); semantic defects killed 4/4 |

## Tests

- Fail-to-pass: 4 — `test_email_filter_applies_to_count_and_paging`, `test_email_filter_is_case_insensitive_substring`, `test_email_filter_treats_percent_and_underscore_literally`, `test_email_filter_without_match_returns_empty_page`
- Pass on the starting code (justified): `test_empty_or_missing_email_returns_unfiltered_list` — AC3 guards preserved behaviour: with the parameter omitted or empty the response must equal today's, so it passes before and after the change, `test_filter_stays_superuser_only` — AC6 guards the existing superuser-only rule, which already holds
- Unjustified base passes: none
- Base suite: {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: none)
- Reference + tests full suite: {'total': 64, 'passed': 64, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: clean

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | test_email_filter_is_case_insensitive_substring, test_email_filter_treats_percent_and_underscore_literally | api, edge, feature, negative |
| AC2 | test_email_filter_without_match_returns_empty_page | edge, feature |
| AC3 | test_empty_or_missing_email_returns_unfiltered_list | api, regression |
| AC4 | test_email_filter_applies_to_count_and_paging | edge, feature |
| AC5 | test_email_filter_treats_percent_and_underscore_literally | edge, negative |
| AC6 | test_filter_stays_superuser_only | negative, regression |

## Mutation analysis

Score **0.9167** = killed 11 / (killed 11 + survived 1). Not counted: 0 invalid, 0 equivalent, 0 over the cap. Semantic defects killed 4/4. Operators with no site in the added lines: AOR, LCR, NONE, NOT, RET, ROR, STR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S27b5cd27 | semantic | semantic:filter-ignores-count | users.py:46 | killed | rows are filtered but `count` still reports every row — 4 feature test(s) failed |
| S1f4b1f2f | semantic | semantic:case-sensitive-match | users.py:47 | killed | substring match is case-sensitive (2 sites) — 1 feature test(s) failed |
| Sc6818055 | semantic | semantic:wildcards-not-escaped | users.py:47 | killed | `%` and `_` act as SQL wildcards (2 sites) — 1 feature test(s) failed |
| S614ec2e8 | semantic | semantic:prefix-match-only | users.py:47 | killed | matches only values that start with the text (2 sites) — 1 feature test(s) failed |
| Mad3064f2 | operator | NEG | users.py:45 | killed | negate if condition — 5 feature test(s) failed |
| M9383b212 | operator | BOOL | users.py:47 | killed | True → False — 1 feature test(s) failed |
| M2021878b | operator | CALL | users.py:47 | killed | icontains → contains — 1 feature test(s) failed |
| Mbfba0314 | operator | NEG | users.py:54 | killed | negate if condition — 5 feature test(s) failed |
| M03ba35ac | operator | BOOL | users.py:55 | killed | True → False — 1 feature test(s) failed |
| Mbf0f047f | operator | CALL | users.py:55 | killed | icontains → contains — 1 feature test(s) failed |
| M4f7c9b99 | operator | STMT | users.py:55 | killed | delete statement — 4 feature test(s) failed |
| Mc0f66d7e | operator | INT | users.py:38 | survived | integer literal n → n+1 — all 6 feature tests passed |

## Environment

- Image `forgebench-env-fastapi-template:517ceaca6dc1` (sha256:f6c9498567a8), built from `environment/Dockerfile`
- Base images: `python:3.14-slim` sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f; `ghcr.io/astral-sh/uv:0.9.7` sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142; `pgvector/pgvector:pg16` sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6
- Lockfiles: `uv.lock` b6f25f6aa3090eb1; `pyproject.toml` aa3d765c8786f767; `backend/pyproject.toml` a4fdc75ae9c47e77
- Versions: Python 3.14.10; uv 0.9.7; alembic==1.20.0; annotated-doc==0.0.4
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
