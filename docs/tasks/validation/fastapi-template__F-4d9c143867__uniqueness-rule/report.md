# Validation report — fastapi-template__F-4d9c143867__uniqueness-rule

**Verdict: ACCEPTED**

Feature `F-4d9c143867` — Prevent duplicate Item title within the same User · repository https://github.com/fastapi/full-stack-fastapi-template.git @ `77e550a73bb4` · adapter `fastapi-sqlmodel` · 192.4 s

## Quality gate

| Check | Result | Rule | Evidence |
|---|---|---|---|
| spec-unambiguous | pass | requirements are complete, concrete, traceable to tests and do not leak implementation symbols | no findings |
| start-reproducible | pass | the exact starting commit can be checked out cleanly twice with identical trees, and both patches apply to it | commit 77e550a73bb4 tree d307eca14f23 stable=True patches_apply=True |
| base-suite-green | pass | the starting commit's own suite passes in the sandbox (otherwise regressions cannot be attributed) | {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0}; failing: [] |
| reference-passes | pass | all feature tests are collected and pass on the reference implementation | build_error=None; failing=[]; not collected=[] |
| no-regressions | pass | every test that passed at the starting commit still passes with the reference implementation | 0 previously passing test(s) fail: [] |
| fail-to-pass | pass | feature tests fail against the original code unless a written justification says why they guard preserved behaviour | 3 fail at base and pass on reference; unjustified base passes: [] |
| deterministic | pass | feature tests give the same outcome on repeated runs | 2 extra run(s); flaky: [] |
| conventions | pass | the patch passes the repository's own formatter/lint configuration | clean |
| patch-scope | pass | reference touches only source files, tests only test files, and no dependency manifest or lockfile changes | reference: source only; tests: test files only; no dependency files changed |
| detects-defects | pass | mutation score ≥ 0.75 over ≥ 6 valid mutants and every valid hand-written semantic defect is detected | score 1.0 over 16 valid mutants (16 killed, 0 survived, 0 invalid, 0 equivalent); semantic defects killed 5/5 |

## Tests

- Fail-to-pass: 3 — `test_create_rejects_duplicate_title_case_and_space_insensitive`, `test_rule_is_scoped_to_the_items_owner_on_update`, `test_update_to_another_items_title_is_rejected`
- Pass on the starting code (justified): `test_same_title_allowed_for_another_owner` — AC3 guards the per-owner scope (other owners may reuse a title); it passes before and after, `test_update_may_change_case_of_own_title` — AC5 guards that an Item never clashes with itself; it passes before and after, `test_update_without_changing_title_is_allowed` — AC2 guards preserved behaviour (an unchanged title is accepted); it passes before and after
- Unjustified base passes: none
- Base suite: {'total': 58, 'passed': 58, 'failed': 0, 'error': 0, 'skipped': 0} (excluded: none)
- Reference + tests full suite: {'total': 64, 'passed': 64, 'failed': 0, 'error': 0, 'skipped': 0}; regressions: 0
- Reruns: 2, flaky: none
- Lint/format: clean

| Acceptance criterion | Tests | Kinds |
|---|---|---|
| AC1 | test_create_rejects_duplicate_title_case_and_space_insensitive | feature, negative |
| AC2 | test_update_without_changing_title_is_allowed | regression |
| AC3 | test_same_title_allowed_for_another_owner | edge, regression |
| AC4 | test_update_to_another_items_title_is_rejected | feature, negative |
| AC5 | test_update_may_change_case_of_own_title | edge |
| AC6 | test_rule_is_scoped_to_the_items_owner_on_update | edge, negative |

## Mutation analysis

Score **1.0** = killed 16 / (killed 16 + survived 0). Not counted: 0 invalid, 0 equivalent, 5 over the cap. Semantic defects killed 5/5. Operators with no site in the added lines: AOR, BOOL, LCR, NOT, RET.

| Id | Kind | Operator | Location | Status | Detail |
|---|---|---|---|---|---|
| S1a92aa0f | semantic | semantic:global-uniqueness | items.py:22 | killed | titles are unique across all owners — 2 feature test(s) failed |
| S4ee654fa | semantic | semantic:case-sensitive | items.py:23 | killed | comparison ignores case only on one side — 2 feature test(s) failed |
| S5382a8aa | semantic | semantic:self-clash-on-update | items.py:25 | killed | an Item clashes with itself on update — 2 feature test(s) failed |
| S20c162e1 | semantic | semantic:update-not-checked | items.py:115 | killed | renames are never checked — 2 feature test(s) failed |
| S9c1e5afe | semantic | semantic:updater-scope | items.py:118 | killed | renames are checked against the caller's Items, not the owner's — 1 feature test(s) failed |
| M0d8b0c13 | operator | ROR | items.py:22 | killed | == → != — 4 feature test(s) failed |
| M6b780d84 | operator | ROR | items.py:23 | killed | == → != — 6 feature test(s) failed |
| Mb0e8e316 | operator | CALL | items.py:23 | killed | remove .lower() — 2 feature test(s) failed |
| M2c957be4 | operator | CALL | items.py:23 | killed | remove .strip() — 1 feature test(s) failed |
| M6f0d97a7 | operator | NEG | items.py:25 | killed | negate if condition — 2 feature test(s) failed |
| M68ca0749 | operator | NONE | items.py:25 | killed | is not None → is None — 2 feature test(s) failed |
| M63be7d63 | operator | STMT | items.py:26 | killed | delete statement — 2 feature test(s) failed |
| Mbc76cf93 | operator | NEG | items.py:27 | killed | negate if condition — 6 feature test(s) failed |
| M286082b0 | operator | NONE | items.py:27 | killed | is not None → is None — 6 feature test(s) failed |
| M4ed2654e | operator | INT | items.py:29 | killed | integer literal n → n+1 — 3 feature test(s) failed |
| M0b9b3358 | operator | STR | items.py:29 | killed | string literal altered — 3 feature test(s) failed |

## Environment

- Image `forgebench-env-fastapi-template:517ceaca6dc1` (sha256:f6c9498567a8), built from `environment/Dockerfile`
- Base images: `python:3.14-slim` sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f; `ghcr.io/astral-sh/uv:0.9.7` sha256:ba4857bf2a068e9bc0e64eed8563b065908a4cd6bfb66b531a9c424c8e25e142; `pgvector/pgvector:pg16` sha256:131dcf7ff6a900545df8e7e092c270aa8c6db2f2c818e408cb45ec21316b74e6
- Lockfiles: `uv.lock` b6f25f6aa3090eb1; `pyproject.toml` aa3d765c8786f767; `backend/pyproject.toml` a4fdc75ae9c47e77
- Versions: Python 3.14.10; uv 0.9.7; alembic==1.20.0; annotated-doc==0.0.4
- Isolation: docker run --rm, --network none or an --internal network holding only the services, --security-opt no-new-privileges, memory/cpu/pids limits
