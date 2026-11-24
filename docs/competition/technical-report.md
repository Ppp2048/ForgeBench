# ForgeBench: technical report

## 1. Problem

Coding-agent benchmarks need tasks that are realistic, verifiable and fresh. Hand-written tasks are expensive.
Tasks mined from commit history are often trivial, underspecified or tested only weakly. ForgeBench takes a
different route. It reads a real repository at a pinned commit, proposes a feature the codebase is missing but
whose architecture already supports it, and writes the specification, reference implementation and tests. It then
proves the task is sound before exporting it to Harbor.

## 2. Approach

The pipeline has nine stages. Each writes a versioned, checksummed artefact that the next stage reads
([architecture.md](architecture.md)):

repository → intelligence → feature discovery → task specification → reference implementation → tests →
test-quality gate → Harbor export → agent evaluation.

Design choices that matter:

- **No model in the loop.** Analysis, discovery and generation are rule-based and deterministic. The same commit
  gives byte-identical outputs, and generation costs nothing beyond compute. Variety comes from the repository and
  the pattern, not from sampling.
- **Evidence over assertion.** Every fact in the manifest points to file and line evidence. Every gate decision
  records the command, its exit code and its output.
- **Fit the codebase.** Generators copy the repository's own conventions: its read handler, fixtures, status
  codes, cascade rules and formatter. If a convention is ambiguous, for example sibling endpoints disagree on a
  status code, the generator declines rather than guesses.
- **Prove, then export.** A package reaches Harbor only if it passes ten gate checks, including fail-to-pass, no
  regressions, determinism, and mutation and semantic-defect detection. Harbor itself must then confirm oracle
  reward 1, nop reward 0, and reward 0 for every recorded wrong implementation.
- **Sandboxed execution.** Repository code runs only in containers built from its lockfiles, on digest-pinned
  base images, with the network off for tests, mutants and trials.

Methodology details: [methodology.md](methodology.md).

## 3. Results (measured)

All figures come from [results.md](results.md), where each one names its source artefact.

- **Dataset:** 9 accepted tasks from 3 repositories (Python 6, Java 3), 5 patterns, out of 69 discovered
  candidates and 12 attempted.
- **Quality:**
  - task validity 9/9;
  - reference success 9/9;
  - regression pass rate 654/654;
  - mutation score mean 0.964 (min 0.8125);
  - semantic defects detected 37/37;
  - 0 flaky tests.
- **Harbor:** 9/9 valid (lint clean, oracle 1, nop 0, all negatives 0).
- **Reproducibility:**
  - 9/9 tasks pass a 10-check audit recomputed from fresh clones;
  - a from-scratch rerun of the FlashNotes demonstration reproduced the manifest, features, spec, patches and all
    47 Harbor files byte for byte.
- **Failure handling:**
  - 3 real declines (unsupported stack, pattern and variant);
  - 2 injected faults (broken reference, weak tests), both rejected by the gate;
  - 1 tampered package, caught by its checksum.
  - None was exported.
- **Generalisation:** FlashNotes was not used to build ForgeBench.
  - Intelligence and discovery worked on it unchanged.
  - Task generation needed a generalised environment profile and one new adapter.
  - Its first gated task was accepted, with mutation score 0.92 and all 4 semantic defects detected.
- **Cost and time:**
  - $0 of model calls;
  - median 252 s to generate and gate a task on a laptop;
  - about 35 minutes for the whole demonstration, from repository to evaluated Harbor task.
- **Agents:** only baselines and scripted controls were run. Every one matched its expected outcome, with 0
  infrastructure failures. Real-agent success rates are **not measured** yet.

## 4. What the evaluation layer adds

The evaluation layer is Phase 6 ([docs/evaluation/](../evaluation/README.md)). It runs Harbor experiments from a
TOML file and stores every trial in SQLite with Harbor's task checksum. It reports:
- success with Wilson intervals;
- pass@k;
- variance across repeats;
- failure categories;
- difficulty calibration;
- per-task feedback flags (too easy, too hard, non-distinguishing, needs stronger tests, ambiguous).

A policy gate blocks paid model calls unless the experiment explicitly allows them. Scripted control agents
exercise the whole path with known outcomes: replaying recorded mutants, half implementations, coin flips, crashes
and stalls. In this way they found real weaknesses, for example surviving mutants that were then flagged
*needs-stronger-tests*.

## 5. Limitations

Stated in full in [limitations.md](limitations.md). The most important:
- no AI agent has been evaluated;
- 9 tasks is a pipeline demonstration, not a benchmark with statistical power;
- generators cover a fixed set of patterns on FastAPI/SQLModel and Spring MVC/JPA;
- there is no Node/TypeScript environment profile;
- human specification review is still pending.

## 6. Reproducing

[reproducibility.md](reproducibility.md) has the full commands. The shortest path is the demonstration
([demo.md](demo.md)):

```powershell
.venv\Scripts\python.exe scripts\demo.py --repo https://github.com/0010aor/FlashNotes.git --ref 4f0b0de337a6026e6a3f69a673909f07fd4c141d --work out\demo-flashnotes
```

## 7. Next steps

1. Run real agents on the 9 tasks, under an approved spend cap, to calibrate difficulty.
2. Add a Node/TypeScript environment profile and more patterns for the layout-independent adapter (update,
   soft-archive, list-sort).
3. Strengthen the 3 tasks with surviving mutants, for example by asserting error messages, and complete human
   specification review before any publication.
