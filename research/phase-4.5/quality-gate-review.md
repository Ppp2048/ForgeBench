# Quality gate and mutation threshold review

Date: 2026-11-24. Data: the 8 packages in `D:\sideproject\tool-builds\phase4\out`. **[O]** = observed,
**[I]** = inferred. **No threshold was changed and no mutant was reclassified for this review.**

## 1. Observed results

| Task | Valid (killed + survived) | Operator mix of valid operator mutants | Semantic | Survivors | Score | Invalid | Not run |
|---|---|---|---|---|---|---|---|
| fastapi child-collection | 16 | STR 1, INT 2, ROR 2, NEG 2, NOT 1, NONE 1, STMT 2, CALL 1, RET 1 | 3/3 | 1 (`limit` 100→101) | 0.9375 | 0 | 7 |
| fastapi title filter | 16 | INT 1, NEG 3, BOOL 4, CALL 3 | 5/5 | 1 (`limit` 100→101) | 0.9375 | 0 | 2 |
| fastapi item uniqueness | 16 | ROR 2, CALL 2, NEG 2, NONE 2, STMT 1, INT 1, STR 1 | 5/5 | 0 | 1.0 | 0 | 5 |
| fastapi users CSV | 16 | STR 4, CALL 2, STMT 5, NONE 1 | 4/4 | 0 | 1.0 | 1 (syntax) | 9 |
| fastapi email filter | 12 | INT 1, NEG 2, BOOL 2, CALL 2, STMT 1 | 4/4 | 1 (`limit` 100→101) | 0.9167 | 0 | 0 |
| petclinic owner delete | 11 | STR 4, STMT 2 | 5/5 | 0 | 1.0 | 0 | 0 |
| petclinic vets CSV | 15 | STR 7, ROR 1, NEG 2, LCR 1 | 4/4 | 0 | 1.0 | 1 (compile) | 6 |
| petclinic telephone uniqueness | 16 | NEG 3, STR 4, STMT 2, NOT 2, BOOL 1, CALL 1 | 3/3 | 3 | 0.8125 | 0 | 2 |

Reruns: 2 per task, 0 flaky across all 16 reruns, 0 timeouts in the final packages [O].

## 2. Questions from the brief

**Are equivalent or practically equivalent mutants counted as survivors?** Yes, deliberately [O]:
- `limit: int = 100 → 101` (3 tasks): an *unchanged* default that is mutated only because the signature line was
  rewritten. Observable with more than 100 rows, so it is **not equivalent**, just untested and irrelevant to the
  feature [I].
- petclinic telephone (3 survivors): default message text never rendered; a blank-telephone branch already blocked by
  `@NotBlank`; `.strip()` on a `\d{10}`-validated field. **Probably equivalent in practice**, but only argued, not
  proven [I].

None were excluded. Statically proven equivalents (identical AST/token stream) are already excluded automatically
and none occurred [O].

**Is the minimum mutant count (6) appropriate?** It is met everywhere (11–16) [O]. It counts semantic defects
together with operator mutants, so the owner-delete task passes with only 6 operator mutants, 4 of them `STR`
(string-literal) mutants [O]. `STR` mutants (append `_X` to a literal) are weak evidence on their own [I].
**Recommendation:** keep 6, and *also* report the operator-mix diversity. Do not raise the threshold now; small
references (7 added lines) legitimately have few mutation sites.

**Do fail-to-pass tests genuinely distinguish baseline from feature behaviour?** For 7 of 8 tasks, yes: base failures
are behavioural (wrong counts, 200 instead of 400, 404/405/422 for a missing endpoint, a redirect instead of an error
page) [O]. For **child-collection, all 6 base failures are a server error** (`RuntimeError: StaticFiles directory …
does not exist`, raised by the catch-all frontend mount) [O]. That still proves the endpoint is absent, but the
signal depends on the frontend not being built [I].

**Are two reruns enough for an initial stability check?** For Phase 5, yes: 0 of 16 reruns flaked, and the tests
use fixed data and no clock or randomness [O]. For a published benchmark, sample at least 5 reruns on a subset, and
run each Harbor oracle trial twice [I].

**Should gates differ by repository?** Not the thresholds [I]. Differences come from the language: petclinic has
fewer operator sites and more `STR` mutants, and the semantic defects compensate. A per-language minimum would
fragment the policy without evidence.

## 3. Recommended policy (for your approval)

1. **Keep the current thresholds** for the initial Harbor integration: score ≥ 0.75, ≥ 6 valid mutants, every valid
   semantic defect killed, ≥ 2 fail-to-pass, 2 reruns, and timeouts never counted in the gate's favour.
2. **Two scores, always reported:** the raw score (every non-statically-equivalent survivor counts) and the score
   after *approved* exclusions. **The gate uses the raw score** until you decide otherwise.
3. **Mutant review states** (new, recorded per mutant in `mutants.json`):

   | State | Who decides | Evidence required |
   |---|---|---|
   | `invalid` | Automatic | Parse/compile failure, or failure before any test ran |
   | `equivalent-static` | Automatic | Identical AST / token stream |
   | `equivalent-reviewed` | **A human reviewer** | Written argument + a reproducing note (why no input can distinguish it) + reviewer + date |
   | `out-of-scope-reviewed` | **A human reviewer** | Mutant touches a value the reference did not change (for example `limit` 100). Prefer fixing the generator over excluding |
   | `survived` | Default | — |

   Reviewed exclusions never apply to semantic defects.
4. **Fail-to-pass failure mode** recorded per test (assertion / HTTP status / server error / collection-or-import
   error). Phase 5: report only. Later (your decision): require at least 2 fail-to-pass tests with a behavioural
   failure mode (assertion or HTTP status).
5. **Generator fix instead of exclusion** for the `limit` survivors: mutate only tokens the reference changed
   (feature-coverage review, item 2).

## 4. Default recommendation evaluated

"Retain the existing thresholds; require evidence-based classification; report the score before and after approved
exclusions" is **supported**, with two additions: operator-mix reporting and fail-to-pass failure-mode reporting.
