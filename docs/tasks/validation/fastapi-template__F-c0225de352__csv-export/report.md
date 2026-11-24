# Validation report — fastapi-template__F-c0225de352__csv-export

**Verdict: ACCEPTED**

Feature `F-c0225de352` — Export Users as CSV · repository https://github.com/fastapi/full-stack-fastapi-template.git @ `77e550a73bb4` · adapter `fastapi-sqlmodel` · 211.6 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 77e550a73bb4 tree d307eca14f23 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | all feature tests are collected and pass on the reference implementation | build_error=None; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 6 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | clean |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 1.0 over 16 valid mutants (16 killed, 0 survived, 1 invalid, 0 equivalent); semantic defects killed 4/4 |

## Tests

- Fail-to-pass: 6 — `test_export_has_header_and_one_row_per_user`, `test_export_is_superuser_only`, `test_export_never_contains_password_hashes`, `test_export_quotes_commas_and_quotes`, `test_export_rows_are_newest_first`, `test_export_values_match_the_json_api`
- Pass on the starting code (justified): none
- Unjustified base passes: none
- Base suite: {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: none)
- Reference + tests full suite: {'total': 64, 'passed': 64, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: clean

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | test_export_has_header_and_one_row_per_user | api, feature |
| AC2 | test_export_is_superuser_only | negative |
| AC3 | test_export_quotes_commas_and_quotes | edge |
| AC4 | test_export_values_match_the_json_api | api, feature |
| AC5 | test_export_never_contains_password_hashes | negative |
| AC6 | test_export_rows_are_newest_first | feature |

## Mutation analysis

Score **1.0** = killed 16 / (killed 16 + survived 0). Not counted: 1 invalid, 0 equivalent, 9 over the cap. Semantic defects killed 4/4. Operators with no site in the added lines: AOR, BOOL, INT, LCR, NEG, NOT, ROR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| Sfdb4c1a9 | semantic | semantic:no-authorization | users.py:66 | killed | any logged-in user may export — 1 feature test(s) failed |
| S3cb76356 | semantic | semantic:oldest-first | users.py:71 | killed | rows ordered oldest first — 1 feature test(s) failed |
| S8747b539 | semantic | semantic:no-quoting | users.py:74 | killed | values are joined with commas without CSV quoting — 1 feature test(s) failed |
| S17cd6f56 | semantic | semantic:python-booleans | users.py:82 | killed | booleans written as True/False — 1 feature test(s) failed |
| M615df045 | operator | STR | users.py:57 | killed | string literal altered — 5 feature test(s) failed |
| Mf5d01b54 | operator | STR | users.py:58 | killed | string literal altered — 5 feature test(s) failed |
| M2fdfa2e4 | operator | STR | users.py:59 | killed | string literal altered — 5 feature test(s) failed |
| Mb959d76c | operator | STR | users.py:60 | killed | string literal altered — 5 feature test(s) failed |
| M357a1ad6 | operator | CALL | users.py:71 | killed | desc → asc — 1 feature test(s) failed |
| M572e3837 | operator | STMT | users.py:71 | killed | delete statement — 5 feature test(s) failed |
| M4dbd3776 | operator | STMT | users.py:72 | killed | delete statement — 5 feature test(s) failed |
| M2d76276c | operator | STMT | users.py:73 | killed | delete statement — 5 feature test(s) failed |
| Mfec9274f | operator | STMT | users.py:74 | killed | delete statement — 5 feature test(s) failed |
| M6bc41e79 | operator | STMT | users.py:75 | killed | delete statement — 4 feature test(s) failed |
| Ma0aa13c0 | operator | NONE | users.py:81 | killed | is None → is not None — 4 feature test(s) failed |
| M144cbf96 | operator | CALL | users.py:82 | killed | remove .lower() — 1 feature test(s) failed |
| Mdfa08ffd | operator | RET | users.py:88 | invalid | return value → None — SyntaxError: unexpected indent (line 89) |

## Environment

- Image `forgebench-env-fastapi-template:517ceaca6dc1` (sha256:f6c9498567a8), built from `environment/Dockerfile`
- Base images: `python:3.14-slim` sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f; `ghcr.io/astral-sh/uv:0.9.7` sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142; `pgvector/pgvector:pg16` sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6
- Lockfiles: `uv.lock` b6f25f6aa3090eb1; `pyproject.toml` aa3d765c8786f767; `backend/pyproject.toml` a4fdc75ae9c47e77
- Versions: Python 3.14.10; uv 0.9.7; alembic==1.20.0; annotated-doc==0.0.4
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
