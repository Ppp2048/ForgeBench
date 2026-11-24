# Validation report — fastapi-template__F-2deaf64935__child-collection

**Verdict: ACCEPTED**

Feature `F-2deaf64935` — List a User's Items · repository https://github.com/fastapi/full-stack-fastapi-template.git @ `77e550a73bb4` · adapter `fastapi-sqlmodel` · 204.2 s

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
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 0.9375 over 16 valid mutants (15 killed, 1 survived, 0 invalid, 0 equivalent); semantic defects killed 3/3 |

## Tests

- Fail-to-pass: 6 — `test_superuser_lists_exactly_the_users_items`, `test_unknown_user_is_not_found`, `test_user_cannot_read_another_users_items`, `test_user_items_paging_and_count`, `test_user_reads_own_items`, `test_user_without_items_has_empty_collection`
- Pass on the starting code (justified): none
- Unjustified base passes: none
- Base suite: {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: none)
- Reference + tests full suite: {'total': 64, 'passed': 64, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: clean

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | test_superuser_lists_exactly_the_users_items | api, feature |
| AC2 | test_unknown_user_is_not_found | api, negative |
| AC3 | test_user_without_items_has_empty_collection | edge |
| AC4 | test_user_reads_own_items | feature |
| AC5 | test_user_cannot_read_another_users_items | negative |
| AC6 | test_user_items_paging_and_count | edge, feature |

## Mutation analysis

Score **0.9375** = killed 15 / (killed 15 + survived 1). Not counted: 0 invalid, 0 equivalent, 7 over the cap. Semantic defects killed 3/3. Operators with no site in the added lines: AOR, BOOL, LCR.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S4d501dbe | semantic | semantic:no-permission-check | users.py:195 | killed | regular users can read anyone's Items — 1 feature test(s) failed |
| Se4bd48db | semantic | semantic:no-existence-check | users.py:201 | killed | unknown users give an empty page instead of 404 — 1 feature test(s) failed |
| Sf4e07996 | semantic | semantic:missing-owner-filter | users.py:209 | killed | returns every Item instead of the User's — 4 feature test(s) failed |
| M124738a8 | operator | STR | users.py:184 | killed | string literal altered — 6 feature test(s) failed |
| M25f66759 | operator | ROR | users.py:195 | killed | != → == — 3 feature test(s) failed |
| M3ec869b1 | operator | NEG | users.py:195 | killed | negate if condition — 3 feature test(s) failed |
| Mc2300d14 | operator | NEG | users.py:196 | killed | negate if condition — 5 feature test(s) failed |
| M6a5abd50 | operator | NOT | users.py:196 | killed | remove `not` — 5 feature test(s) failed |
| M015ada7a | operator | INT | users.py:198 | killed | integer literal n → n+1 — 1 feature test(s) failed |
| M4413e23f | operator | NONE | users.py:201 | killed | is None → is not None — 4 feature test(s) failed |
| Mf496d56d | operator | STMT | users.py:202 | killed | delete statement — 1 feature test(s) failed |
| M7ff7573c | operator | ROR | users.py:204 | killed | == → != — 3 feature test(s) failed |
| Mcf210a1a | operator | STMT | users.py:206 | killed | delete statement — 4 feature test(s) failed |
| Mad8122e8 | operator | CALL | users.py:210 | killed | desc → asc — 2 feature test(s) failed |
| M607f1ad9 | operator | RET | users.py:216 | killed | return value → None — 4 feature test(s) failed |
| M4da710d5 | operator | INT | users.py:190 | survived | integer literal n → n+1 — all 6 feature tests passed |

## Environment

- Image `forgebench-env-fastapi-template:517ceaca6dc1` (sha256:f6c9498567a8), built from `environment/Dockerfile`
- Base images: `python:3.14-slim` sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f; `ghcr.io/astral-sh/uv:0.9.7` sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142; `pgvector/pgvector:pg16` sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6
- Lockfiles: `uv.lock` b6f25f6aa3090eb1; `pyproject.toml` aa3d765c8786f767; `backend/pyproject.toml` a4fdc75ae9c47e77
- Versions: Python 3.14.10; uv 0.9.7; alembic==1.20.0; annotated-doc==0.0.4
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
