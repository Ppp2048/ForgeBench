# Validation report — fastapi-template__F-3baa275665__list-filter

**Verdict: ACCEPTED**

Feature `F-3baa275665` — Filter Items by title · repository https://github.com/fastapi/full-stack-fastapi-template.git @ `77e550a73bb4` · adapter `fastapi-sqlmodel` · 189.1 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 77e550a73bb4 tree d307eca14f23 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | all feature tests are collected and pass on the reference implementation | build_error=None; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 5 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | clean |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 0.9375 over 16 valid mutants (15 killed, 1 survived, 0 invalid, 0 equivalent); semantic defects killed 5/5 |

## Tests

- Fail-to-pass: 5 — `test_filter_keeps_owner_scoping`, `test_title_filter_applies_to_count_and_paging`, `test_title_filter_is_case_insensitive_substring`, `test_title_filter_treats_percent_and_underscore_literally`, `test_title_filter_without_match_returns_empty_page`
- Pass on the starting code (justified): `test_empty_or_missing_title_returns_unfiltered_list` — AC3 guards preserved behaviour: with the parameter omitted or empty the response must equal today's, so it passes before and after the change
- Unjustified base passes: none
- Base suite: {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: none)
- Reference + tests full suite: {'total': 64, 'passed': 64, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: clean

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | test_title_filter_is_case_insensitive_substring, test_title_filter_treats_percent_and_underscore_literally | api, edge, feature, negative |
| AC2 | test_title_filter_without_match_returns_empty_page | edge, feature |
| AC3 | test_empty_or_missing_title_returns_unfiltered_list | api, regression |
| AC4 | test_title_filter_applies_to_count_and_paging | edge, feature |
| AC5 | test_title_filter_treats_percent_and_underscore_literally | edge, negative |
| AC6 | test_filter_keeps_owner_scoping | negative, regression |

## Mutation analysis

Score **0.9375** = killed 15 / (killed 15 + survived 1). Not counted: 0 invalid, 0 equivalent, 2 over the cap. Semantic defects killed 5/5. Operators with no site in the added lines: AOR, LCR, NONE, NOT, RET, ROR, STMT, STR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S27b5cd27 | semantic | semantic:filter-ignores-count | items.py:28 | killed | rows are filtered but `count` still reports every row (2 sites) — 5 feature test(s) failed |
| S1f4b1f2f | semantic | semantic:case-sensitive-match | items.py:29 | killed | substring match is case-sensitive (4 sites) — 2 feature test(s) failed |
| Sc6818055 | semantic | semantic:wildcards-not-escaped | items.py:29 | killed | `%` and `_` act as SQL wildcards (4 sites) — 2 feature test(s) failed |
| S614ec2e8 | semantic | semantic:prefix-match-only | items.py:29 | killed | matches only values that start with the text (4 sites) — 1 feature test(s) failed |
| S98a67021 | semantic | semantic:filter-only-for-superusers | items.py:58 | killed | the filter is applied only in the superuser branch — 1 feature test(s) failed |
| M8de94fd7 | operator | NEG | items.py:27 | killed | negate if condition — 5 feature test(s) failed |
| Maa41e5b7 | operator | BOOL | items.py:29 | killed | True → False — 1 feature test(s) failed |
| Mdb17690c | operator | CALL | items.py:29 | killed | icontains → contains — 1 feature test(s) failed |
| M21224062 | operator | NEG | items.py:35 | killed | negate if condition — 5 feature test(s) failed |
| Mebbe1125 | operator | BOOL | items.py:37 | killed | True → False — 1 feature test(s) failed |
| M6ca788d0 | operator | CALL | items.py:37 | killed | icontains → contains — 1 feature test(s) failed |
| Me87766a8 | operator | NEG | items.py:46 | killed | negate if condition — 1 feature test(s) failed |
| Mcb66763e | operator | BOOL | items.py:48 | killed | True → False — 1 feature test(s) failed |
| M0e462061 | operator | CALL | items.py:48 | killed | icontains → contains — 1 feature test(s) failed |
| M3e3a1dd4 | operator | BOOL | items.py:60 | killed | True → False — 1 feature test(s) failed |
| Mb679fbcb | operator | INT | items.py:18 | survived | integer literal n → n+1 — all 6 feature tests passed |

## Environment

- Image `forgebench-env-fastapi-template:517ceaca6dc1` (sha256:f6c9498567a8), built from `environment/Dockerfile`
- Base images: `python:3.14-slim` sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f; `ghcr.io/astral-sh/uv:0.9.7` sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142; `pgvector/pgvector:pg16` sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6
- Lockfiles: `uv.lock` b6f25f6aa3090eb1; `pyproject.toml` aa3d765c8786f767; `backend/pyproject.toml` a4fdc75ae9c47e77
- Versions: Python 3.14.10; uv 0.9.7; alembic==1.20.0; annotated-doc==0.0.4
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
