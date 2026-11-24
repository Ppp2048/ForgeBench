# Feature-history mining investigation

Question: can existing tools find the commits that **introduced a feature** in a real repo?

## Test repository and ground truth

- **more-itertools** (github.com/more-itertools/more-itertools), cloned 2026-11-23 into
  `tool-builds/phase15/repos/more-itertools`; HEAD `e3f79f4` (2026-11-19), 2,550 commits, MIT.
- Ground truth: the project's own changelog `docs/versions.rst` "New functions" lists for
  10.8.0, 11.0.0, 11.1.0, 11.2.0 (15 names), cross-checked against git tags.

## Tools tested

| Tool | Version | License | Tested how |
|---|---|---|---|
| git pickaxe (`git log -S`) | git 2.53 | GPL-2.0 (tool only) | Find first commit adding `def <name>(` |
| git ancestry (`--merges --ancestry-path`, `tag --contains`) | git 2.53 | – | Map commits to their PR merge and first release |
| PyDriller | 2.12 | Apache-2.0 | Custom heuristic over commits (`prototype/mine_features.py`) |
| PyDriller SZZ (`get_commits_last_modified_lines`) | 2.12 | Apache-2.0 | Run on two bug fixes |
| GitHub REST API (unauthenticated) | v3 | – | PR title, body, labels, commit and file counts |

## Results

### git pickaxe + ancestry (known feature → commit, PR, release)

| Feature | Introducing commit | PR merge | First tag | Changelog says |
|---|---|---|---|---|
| `subfactorial` | `842a2b1` "Add subfactorial()" (+tests same commit) | `504b087` PR #1166 | v11.2.0 | 11.2.0 ✓ |
| `argmin`/`argmax` | `fb33cf2` | `5477646` PR #988 | v10.8.0 | 10.8.0 ✓ |
| `running_median` | `6887a7b` | `306aa37` PR #1039 | v10.8.0 | 10.8.0 ✓ |
| `random_ordered_range` | `b8fe920` | `141f38b` PR #1116 | v11.2.0 | 11.2.0 ✓ |
| `derangements` | `f037872` … tests in `4c320ec` (**11 commits**, tests are the 6th) | `c83cff7` PR #938 | **v10.6.0** | **10.8.0 ✗** |

Findings:
1. **The natural feature unit is the PR merge, not a commit.** `derangements` was built over eleven
   commits (code, docs, stubs, then tests a day later, then API changes). A single-commit view would pick a commit
   whose tests do not exist yet.
2. **Changelogs are not reliable ground truth.** `derangements` shipped in v10.6.0 per
   `git tag --contains`, but the changelog lists it under 10.8.0. Tags and merges are the
   authority; changelogs are hints.

### PyDriller heuristic (unknown features → candidates)

`mine_features.py v10.7.0 → v11.2.0`: 356 non-merge commits in **53.7 s**, 25 function-level
candidates in 14 PRs (`tool-builds/phase15/logs/mine_features.json`).

| Measure | Result |
|---|---|
| Changelog functions found | **12 of 15** |
| Missed | `serialize`, `sized_iterator` (classes; the heuristic only looked at functions), `tee` (changelog entry with no new definition) |
| Candidate PRs that are real features | **11 of 14** (79%) |
| False candidates | PR #1142 revert of a removal (`pairwise`), PR #1151 "Move running statistics to recipes", PR #1157 methods `close/send/throw` inside class `serialize` mis-reported as top-level |
| Candidates with tests in the same commit | 14 of 25 |

The false candidates are all distinguishable: a revert/move PR deletes the same definitions
elsewhere, and class methods have a class parent (PyDriller's `lizard` names did not carry it here).

### GitHub PR metadata

`GET /repos/more-itertools/more-itertools/pulls/{1166,1116,1151}` returned titles, bodies, merge
time, commit and file counts. PR #1151's title "Move running statistics to recipes" identifies the
false candidate directly. Labels were empty for all three, so labels cannot be relied on.
Unauthenticated limit: 60 requests/hour, so real use needs a token.

### SZZ is not feature discovery (demonstrated)

| Fix commit | SZZ result |
|---|---|
| `fbd5513` "validate the chunk size in chunked_even" (only added lines) | **nothing**: SZZ needs modified or deleted lines |
| `7847d43` "Don't mask TypeError … in value_chain" | blamed `8dbf8ae` (2020) **"Add new `value_chain` iterator"**, the feature-introducing commit, labelled "bug-inducing" |

SZZ starts from bug fixes and returns whichever commit last touched the fixed lines. It can only
reach features that later had a bug, it gives no feature boundary and no tests, and it conflates
"introduced the feature" with "introduced the bug".

## Other tools considered, not tested

- **GitHub GraphQL / `gh`**: richer PR→issue links; `gh` is not installed. Not needed beyond REST.
- **git-of-theseus, CodeShovel, `git log -L`**: method-history tracking; useful for "how did this
  function evolve", not for discovering new features. Not tested.
- RepoDNA history/timeline (Phase 1): repository-level, no feature boundaries.

## Conclusion

No off-the-shelf tool discovers features. A small ForgeBench component, built on **git** plus
**PyDriller** (or plain `git diff` + tree-sitter/codegraph for symbol diffs), can:
1. walk first-parent merges (PRs) in a tag range,
2. diff each PR against its first parent,
3. keep PRs that add new public symbols **and** add tests that reference them,
4. drop reverts, moves and renames (definitions removed elsewhere in the same PR),
5. optionally enrich with PR title/body from the GitHub API.

The prototype hit 12/15 recall and 79% PR precision before these filters; the misses and false
positives found here are each fixable with a specific rule.

## Limitations

- One repository, Python only, one maintainer style (PRs merged with merge commits). Squash-merged
  or rebased repos have no merge commits; the PR unit must come from commit messages (`(#1135)`)
  or the API instead.
- Feature definition used here is "new public function/class". Behaviour changes to existing
  functions (also features) are not covered.
